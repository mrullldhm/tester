"""Round 3 CL dev replay. Prices are integer ticks."""
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from studies.hl_nesting.codex.round2_compare import bh
from studies.hl_nesting.codex.round2_edge import CUTOFF, PAIRS, first_fill, mirror
from studies.hl_nesting.codex.run import student_p

CONTEXTS = {
    "E1": ("inside", "with", "against", "outside"),
    "E2": ("short", "beyond"),
    "E3": ("no retreat", "retreat"),
}


def candle_bounds(clock, day, session, parent):
    bucket = day * 6 + session // parent if parent == 240 else clock // parent
    start = np.flatnonzero(np.r_[True, bucket[1:] != bucket[:-1]])
    end = np.r_[start[1:], len(clock)] - 1
    if parent == 240:
        full = session[start] < 1200
        start, end = start[full], end[full]
    return start, end


def contexts(limit, high, low, last_child, prior_child):
    with_level = high[1] > high[0]
    against_level = low[1] > low[0]
    return (with_level + 2 * against_level, (limit > high[1]).astype(int),
            (last_child < prior_child).astype(int))


def stage_layout(clock, session, start, end, run, parent, child):
    current = np.arange(2, len(start))
    left = start[current]
    anchor = clock[left] - session[left] % parent
    same_contract = run[start[current - 2]] == run[left]
    for stage in range(1, parent // child):
        close = anchor + stage * child - 1
        signal = np.minimum(np.searchsorted(clock, close), len(clock) - 1)
        valid = ((clock[signal] == close) & (signal <= end[current]) &
                 same_contract & (run[signal] == run[left]) & (session[signal] < CUTOFF))
        index, left_at, signal, close = current[valid], left[valid], signal[valid], close[valid]
        last = np.searchsorted(clock, close - child + 1)
        if stage == 1:
            prev_end = end[index - 1]
            prev_clock = clock[prev_end] - session[prev_end] % child
            prev = np.searchsorted(clock, prev_clock)
        else:
            prev_end = last - 1
            prev = np.searchsorted(clock, close - 2 * child + 1)
        yield stage, index, left_at, signal, last, prev, prev_end


def extrema(values, left, right, width):
    result = values[left].copy()
    for offset in range(1, width):
        present = left + offset <= right
        result[present] = np.maximum(result[present], values[left[present] + offset])
    return result


def replay(df):
    clock = (df.ts.array.as_unit("ns").asi8 // 60_000_000_000).astype(np.int32)
    day = pd.factorize(df.trading_day)[0].astype(np.int32)
    year = df.trading_day.dt.year.to_numpy()[np.flatnonzero(np.r_[True, day[1:] != day[:-1]])]
    session = df.sess_minute.to_numpy()
    symbol = pd.factorize(df.raw_symbol)[0]
    roll = np.r_[True, symbol[1:] != symbol[:-1]]
    run = np.cumsum(roll, dtype=np.int32)
    cuts = np.flatnonzero(roll | np.r_[True, day[1:] != day[:-1]])
    end_group = np.repeat(np.r_[cuts[1:], len(day)] - 1, np.diff(np.r_[cuts, len(day)]))
    flatten = np.searchsorted(clock, clock + (CUTOFF - session))
    order_end = np.minimum(end_group, flatten - 1)
    exit_end = np.minimum(end_group, flatten)
    prices = tuple(to_ticks(df[col]).astype(np.int32) for col in ("open", "high", "low", "close"))
    layouts = {}
    for parent, child in PAIRS:
        start, end = candle_bounds(clock, day, session, parent)
        layouts[parent] = start, end, list(stage_layout(clock, session, start, end, run, parent, child))

    totals = {}
    rng = np.random.default_rng(29122029)
    for path in range(9):
        o, h, l, c = prices if path == 0 else mirror(prices, cuts, rng)
        for parent, child in PAIRS:
            start, end, layouts_for_pair = layouts[parent]
            full_h = extrema(h, start, end, parent)
            full_l = extrema(-l, start, end, parent)
            for stage, index, left, signal, last, prev, prev_end in layouts_for_pair:
                prior_child_exists = prev <= prev_end
                safe_prev = np.where(prior_child_exists, prev, last)
                deadline = np.minimum(end[index], order_end[signal])
                for side, edge, same, other in ((-1, h, full_h, full_l), (1, -l, full_l, full_h)):
                    limit = extrema(edge, left, signal, stage * child)
                    last_child = extrema(edge, last, signal, child)
                    prior_child = extrema(edge, safe_prev, prev_end, child)
                    labels = contexts(limit, same[[index - 2, index - 1]],
                                      other[[index - 2, index - 1]], last_child, prior_child)
                    labels[2][~prior_child_exists] = -1
                    for through in (0, 1):
                        fill = first_fill(edge, signal, limit, deadline, through)
                        filled = fill >= 0
                        fill = fill[filled]
                        entry = np.maximum(limit[filled], -side * o[fill])
                        exits = (end[index[filled]],
                                 np.searchsorted(clock, clock[fill] + parent, side="right") - 1)
                        for horizon, target in zip(("end", "hold"), exits, strict=True):
                            exit_at = np.minimum(target, exit_end[fill])
                            price = np.where(exit_at == flatten[fill], o[exit_at], c[exit_at])
                            gross = entry + side * price
                            for (test, names), label in zip(CONTEXTS.items(), labels, strict=True):
                                codes = label[filled]
                                for code, name in enumerate(names):
                                    mask = codes == code
                                    ids = day[fill[mask]]
                                    key = parent, child, stage, through, horizon, test, name
                                    if key not in totals:
                                        totals[key] = np.zeros((2, 9, len(year)), dtype=np.int32)
                                    totals[key][0, path] += np.bincount(ids, minlength=len(year))
                                    totals[key][1, path] += np.bincount(
                                        ids, weights=gross[mask], minlength=len(year)).astype(np.int32)
        print(f"finished path {path}", flush=True)
    return totals, year


def clustered_p(mean, influence, present):
    groups = np.count_nonzero(present)
    if groups < 2 or not np.isfinite(mean):
        return 1.0
    se = np.linalg.norm(influence) * np.sqrt(groups / (groups - 1))
    return student_p(abs(mean) / se, groups - 1) if se else float(mean == 0)


def summarize(totals, year):
    rows = []
    for key, (n, ticks) in totals.items():
        for path in range(9):
            row = dict(zip(("parent", "child", "stage", "through", "exit", "test", "context"), key,
                           strict=True), path=path)
            coin = np.arange(1, 9)
            coin = coin[coin != path]
            for period, mask in (("all", year > 0), ("early", year < 2017), ("late", year >= 2017)):
                counts, sums = n[:, mask], ticks[:, mask]
                sizes = counts.sum(axis=1)
                means = np.divide(sums.sum(axis=1), sizes, out=np.full(9, np.nan), where=sizes > 0)
                residual = (sums - counts * means[:, None]) / np.maximum(sizes[:, None], 1)
                baseline = means[coin].mean()
                excess = means[path] - baseline
                row.update({f"{period}_n": sizes[path], f"{period}_gross": means[path],
                            f"{period}_coin": baseline, f"{period}_excess": excess,
                            f"{period}_gross_p": clustered_p(means[path], residual[path], counts[path]),
                            f"{period}_excess_p": clustered_p(
                                excess, residual[path] - residual[coin].mean(axis=0),
                                counts[np.r_[path, coin]].sum(axis=0))})
            annual = np.array([ticks[path, year == y].sum() for y in np.unique(year)])
            row.update(positive_years=(annual > 0).sum(), negative_years=(annual < 0).sum())
            rows.append(row)
    out = pd.DataFrame(rows)
    for _, cells in out[out.through == 1].groupby("path"):
        assert len(cells) == 192
        for stat in ("gross", "excess"):
            out.loc[cells.index, f"early_{stat}_q"] = bh(cells[f"early_{stat}_p"])
    return out


if __name__ == "__main__":
    labels = contexts(np.array([11, 10]), np.array([[9, 9], [10, 10]]),
                      np.array([[3, 3], [2, 4]]), np.array([8, 9]), np.array([9, 9]))
    assert [x.tolist() for x in labels] == [[1, 3], [1, 0], [1, 0]]
    assert first_fill(np.array([9, 8, 9, 10]), np.array([0, 0]), np.array([9, 9]),
                      np.array([2, 3]), 1).tolist() == [-1, 3]
    cells = summarize(*replay(load_period("dev")))
    assert len(cells) == 384 * 9
    cells.to_csv(Path(__file__).with_name("round3_cells.csv"), index=False)
