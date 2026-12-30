"""Independent test D on CL dev. All prices are integer ticks."""
import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from studies.hl_nesting.codex.round2_compare import summarize

PAIRS = ((240, 60), (60, 15), (15, 5), (5, 1))
CUTOFF = 22 * 60 + 10


def first_fill(extreme, signal, limit, end, through):
    fill = np.full(len(signal), -1, dtype=np.int32)
    active = np.arange(len(signal))
    for offset in range(1, int(np.max(end - signal, initial=0)) + 1):
        minute = signal[active] + offset
        within = minute <= end[active]
        active, minute = active[within], minute[within]
        hit = extreme[minute] >= limit[active] + through
        fill[active[hit]] = minute[hit]
        active = active[~hit]
        if not len(active):
            break
    return fill


def layout(clock, session, group, parent, child):
    start = np.flatnonzero((session % parent == 0) &
                           ((session < 1200) if parent == 240 else True))
    for stage in range(1, parent // child):
        scheduled = clock[start] + stage * child - 1
        signal = np.minimum(np.searchsorted(clock, scheduled), len(clock) - 1)
        valid = ((clock[signal] == scheduled) & (group[signal] == group[start]) &
                 (session[signal] < CUTOFF))
        left, signal = start[valid], signal[valid]
        end = np.searchsorted(clock, clock[left] + parent, side="left") - 1
        yield stage, left, signal, end


def mirror(prices, cuts, rng):
    o, h, l, c = prices
    previous = np.r_[c[0], c[:-1]]
    previous[cuts] = o[cuts]
    sign = rng.choice(np.array([-1, 1], dtype=np.int32), len(c))
    walk = np.cumsum((c - previous) * sign, dtype=np.int32)
    base = np.r_[0, walk[:-1]]
    return (base + sign * (o - previous),
            base + sign * (np.where(sign > 0, h, l) - previous),
            base + sign * (np.where(sign > 0, l, h) - previous), walk)


def run(df):
    clock = (df.ts.array.as_unit("ns").asi8 // 60_000_000_000).astype(np.int32)
    day = pd.factorize(df.trading_day)[0].astype(np.int32)
    year = df.trading_day.dt.year.to_numpy()[np.flatnonzero(np.r_[True, day[1:] != day[:-1]])]
    session = df.sess_minute.to_numpy()
    symbol = pd.factorize(df.raw_symbol)[0]
    cuts = np.flatnonzero(np.r_[True, (day[1:] != day[:-1]) | (symbol[1:] != symbol[:-1])])
    group = np.repeat(np.arange(len(cuts), dtype=np.int32), np.diff(np.r_[cuts, len(day)]))
    group_end = np.r_[cuts[1:], len(day)] - 1
    cutoff_clock = clock + (CUTOFF - session)
    flatten = np.searchsorted(clock, cutoff_clock)
    before_flatten = np.minimum(group_end[group], flatten - 1)
    exit_bound = np.minimum(group_end[group], flatten)
    prices = tuple(to_ticks(df[col]).astype(np.int32) for col in ("open", "high", "low", "close"))
    rng = np.random.default_rng(29122029)
    rows = []
    for path in range(9):
        o, h, l, c = prices if path == 0 else mirror(prices, cuts, rng)
        for parent, child in PAIRS:
            for stage, left, signal, end in layout(clock, session, group, parent, child):
                order_end = np.minimum(end, before_flatten[signal])
                outcomes = {}
                for side, extreme in ((-1, h), (1, -l)):
                    limit = extreme[left].copy()
                    for offset in range(1, stage * child):
                        minute = left + offset
                        valid = minute <= signal
                        limit[valid] = np.maximum(limit[valid], extreme[minute[valid]])
                    for through in (0, 1):
                        fill = first_fill(extreme, signal, limit, order_end, through)
                        filled = fill >= 0
                        fill = fill[filled]
                        entry = limit[filled]
                        better = np.maximum(entry, -side * o[fill])
                        horizons = {"end": end[filled], "hold": np.searchsorted(
                            clock, clock[fill] + parent, side="right") - 1}
                        for horizon, target in horizons.items():
                            exit_at = np.minimum(target, exit_bound[fill])
                            price = np.where(exit_at == flatten[fill], o[exit_at], c[exit_at])
                            gross = entry + side * price
                            outcomes.setdefault((through, horizon), []).append(
                                (day[fill], gross, better - entry))
                for (through, horizon), samples in outcomes.items():
                    ids, gross, improved = map(np.concatenate, zip(*samples, strict=True))
                    n = np.bincount(ids, minlength=len(year))
                    ticks = np.bincount(ids, weights=gross, minlength=len(year))
                    gap = np.bincount(ids, weights=improved, minlength=len(year))
                    days = np.flatnonzero(n)
                    rows.append(pd.DataFrame(dict(path=path, parent=parent, child=child, stage=stage,
                                                  through=through, exit=horizon, day=days, year=year[days],
                                                  n=n[days], ticks=ticks[days], gap_ticks=gap[days])))
        print(f"finished path {path}", flush=True)
    return pd.concat(rows, ignore_index=True)


if __name__ == "__main__":
    assert first_fill(np.array([9, 8, 9, 10]), np.array([0, 0]), np.array([9, 9]),
                      np.array([2, 3]), 1).tolist() == [-1, 3]
    summarize(run(load_period("dev")))
