"""Independent Round 2 listing. Run as a module from the project root."""
from math import erfc

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from studies.four_cases.codex.run import CHAINS, MIRROR, OUT, case
from studies.four_cases.codex.score_paths import wide_listing


def candles(clock, segment, tape, size):
    slot = clock // size
    # Clock uses a session-relative origin. The final 4h slot is 180 minutes.
    first = np.flatnonzero(np.r_[True, np.diff(slot) != 0])
    last = np.r_[first[1:], len(clock)] - 1
    start = slot[first] * size
    end = np.minimum(start + size, (start // 1440) * 1440 + 1380)
    available = last + (clock[last] != end - 1)
    high = np.maximum.reduceat(tape[1], first)
    low = np.minimum.reduceat(tape[2], first)
    clean = segment[first] == segment[last]
    code = np.r_[-1, case(high[1:], low[1:], high[:-1], low[:-1])]
    code[1:][~(clean[1:] & clean[:-1] & (segment[first[1:]] == segment[last[:-1]]))] = -1
    return start, end, last, available, high, low, code


def canonical(progress, walk):
    key = progress.copy()
    reflected = MIRROR[progress]
    direction = np.sign(reflected - key)
    for child in walk:
        other = MIRROR[child]
        direction = np.where(direction == 0, np.sign(other - child), direction)
        key = key * 4 + child
        reflected = reflected * 4 + other
    return np.where(direction < 0, reflected, key), direction


def returns(tape, entry, last, end, cutoff, segment, clock):
    exit_at = np.where(end > (clock[last] // 1440) * 1440 + 1330, cutoff, last)
    exit_at = np.minimum(exit_at, len(clock) - 1)
    flat = end > (clock[last] // 1440) * 1440 + 1330
    good = ((entry <= last) & (clock[entry] % 1440 < 1330)
            & (clock[entry] // 1440 == clock[exit_at] // 1440)
            & (clock[entry] // 1440 == clock[last] // 1440)
            & (segment[entry] == segment[exit_at])
            & (~flat | ((clock[exit_at] % 1440 >= 1330) & (entry < exit_at))))
    value = np.where(flat, tape[0, exit_at], tape[3, exit_at]) - tape[0, entry]
    return np.where(good, value, np.nan)


def observed(tape, frames, chain, k, clock, segment, flatten, *, audit=False):
    pt, ct = chain[:2]
    start, end, last, avail, high, low, final = frames[pt]
    cs, ce, cl, ca, ch, cw, cc = frames[ct]
    parent = np.flatnonzero((final >= 0) & (end - start == pt) & (avail < len(clock)))
    wanted = start[parent] + ct * np.arange(k + 1)[:, None]
    child = np.minimum(np.searchsorted(cs, wanted), len(cs) - 1)
    closed = child[:-1]
    use = ((cs[closed] == wanted[:-1]).all(axis=0) & (cc[closed] >= 0).all(axis=0)
           & (ca[closed[-1]] < len(clock) - 1))
    parent, closed = parent[use], closed[:, use]
    next_child = child[-1, use]
    next_ok = (cs[next_child] == wanted[-1, use]) & (ca[next_child] < len(clock))
    progress = case(ch[closed].max(axis=0), cw[closed].min(axis=0),
                    high[parent - 1], low[parent - 1])
    assert np.all((progress & final[parent]) == progress)
    entry = ca[closed[-1]] + 1
    day = start[parent] // 1440
    next_ticks = returns(tape, entry, cl[next_child], ce[next_child], flatten[day], segment, clock)
    parent_ticks = returns(tape, entry, last[parent], end[parent], flatten[day], segment, clock)
    if audit:
        return start[parent], ca[closed[-1]], entry, last[parent], end[parent]
    return (day, progress, cc[closed], final[parent], np.where(next_ok, cc[next_child], -1),
            np.where(next_ok, next_ticks, np.nan), parent_ticks)


def tick_stats(day, values):
    good = np.isfinite(values)
    n = int(good.sum())
    if not n:
        return 0, np.nan, np.nan, 1.
    values = values[good]
    mean = values.mean()
    _, cluster = np.unique(day[good], return_inverse=True)
    groups = int(cluster.max()) + 1
    residual = np.bincount(cluster, weights=values - mean)
    se = np.linalg.norm(residual) * np.sqrt(groups / (groups - 1)) / n if groups > 1 else np.nan
    p = erfc(abs(mean / se) / np.sqrt(2)) if se > 0 else 1.
    return n, mean, se, p


def frequencies(codes, direction):
    good = codes >= 0
    codes, direction = codes[good], direction[good]
    counts = np.bincount(np.where(direction < 0, MIRROR[codes], codes), minlength=4)
    ties = np.bincount(codes[direction == 0], minlength=4)
    return int(good.sum()), 100 * (counts + (ties[MIRROR] - ties) / 2) / max(1, good.sum())


def summarize(samples, width, learning, prefix):
    day, progress, walk, final, nxt, child_ticks, parent_ticks = samples
    key, direction = canonical(progress, walk[-width:])
    split = ~learning[day]
    order = np.argsort(key * 2 + split)
    for ids in np.split(order, np.flatnonzero(np.diff((key * 2 + split)[order])) + 1):
        if not ids.size:
            continue
        row_key = int(key[ids[0]])
        digits = tuple((row_key // 4 ** i) % 4 + 1 for i in range(width, -1, -1))
        orientation = direction[ids]
        _, f = frequencies(final[ids], orientation)
        next_n, c = frequencies(nxt[ids], orientation)
        ticks = [tick_stats(day[ids], np.where(orientation, orientation * t[ids], np.nan))
                 for t in (child_ticks, parent_ticks)]
        yield (*prefix, digits[0], ''.join(map(str, digits[1:])),
               'judge' if split[ids[0]] else 'learn', len(ids), bool(orientation[0]),
               *f, next_n, *(c if next_n else [np.nan] * 4), *ticks[0], *ticks[1])


def coin(tape, segment, rng):
    sign = rng.integers(0, 2, len(segment), dtype=np.int32) * 2 - 1
    anchor = np.r_[tape[0, 0], tape[3, :-1]]
    reset = np.r_[True, np.diff(segment) != 0]
    anchor[reset] = tape[0, reset]
    move = (tape - anchor) * sign
    move[[1, 2]] = np.where(sign > 0, move[[1, 2]], move[[2, 1]])
    close = np.cumsum(move[3], dtype=np.int32)
    return move + (close - move[3])


def self_check():
    _, mean, se, p = tick_stats(np.array([2, 1, 0]), np.array([3., 2., 1.]))
    assert mean == 2 and np.isclose(se, 1 / np.sqrt(3)) and 0 < p < .001
    progress = np.array([0, 2, 3])
    walk = np.array([[2, 1, 3], [1, 2, 0]])
    key, direction = canonical(progress, walk)
    assert key.tolist() == [6, 25, 60] and direction.tolist() == [-1, -1, 0]
    other_key, other_dir = canonical(MIRROR[progress], MIRROR[walk])
    assert np.array_equal(other_key, key) and np.array_equal(other_dir, -direction)
    assert frequencies(np.array([1]), np.array([0]))[1].tolist() == [0, 50, 50, 0]
    clock = np.array([1328, 1329, 1330, 1331])
    tape = np.array([[10, 11, 12, 13], [11, 12, 13, 14],
                     [9, 10, 11, 12], [11, 12, 13, 14]])
    assert returns(tape, np.array([1]), np.array([3]), np.array([1332]),
                   np.array([2]), np.zeros(4), clock)[0] == 1
    assert np.isnan(returns(tape, np.array([2]), np.array([3]), np.array([1332]),
                            np.array([2]), np.zeros(4), clock)[0])


def main():
    self_check()
    df = load_period('dev')
    day, calendar = pd.factorize(df['trading_day'])
    learning = calendar.year <= 2016
    clock = (day * 1440 + df['sess_minute'].to_numpy()).astype(np.int32)
    symbol = pd.factorize(df['raw_symbol'])[0]
    segment = np.cumsum(np.r_[True, np.diff(symbol) != 0], dtype=np.int32)
    real = np.stack([to_ticks(df[col]).astype(np.int32) for col in ('open', 'high', 'low', 'close')])
    del df, day, symbol
    flatten = np.searchsorted(clock, np.arange(len(calendar)) * 1440 + 1330)
    seed = np.random.default_rng(29122026)
    rows, rival = [], []
    for i in range(9):
        label = 'real' if i == 0 else f'coin{i}'
        tape = real if i == 0 else coin(real, segment, seed)
        frames = {size: candles(clock, segment, tape, size) for size in (1, 5, 15, 60, 240)}
        for chain in CHAINS:
            for k in range(1, chain[0] // chain[1]):
                samples = observed(tape, frames, chain, k, clock, segment, flatten)
                prefix = ('>'.join(map(str, chain)), k, label)
                rows.extend(summarize(samples, k, learning, prefix))
                if k == 3:
                    rival.extend(summarize(samples, 2, learning, prefix))
        print(label, flush=True)
        del frames, tape
    columns = ['chain', 'k', 'tape', 'case_so_far', 'path', 'period', 'n', 'directed',
               *[f'final_{c}_pct' for c in range(1, 5)], 'next_n',
               *[f'next_{c}_pct' for c in range(1, 5)],
               *[f'{h}_{s}' for h in ('child', 'parent') for s in ('n', 'ticks', 'day_se', 'p')]]
    for name, records in (('paths', rows), ('rival2', rival)):
        out = pd.DataFrame(records, columns=columns)
        for h in ('child', 'parent'):
            out[f'{h}_q'] = np.nan
            for _, batch in out[(out.period == 'learn') & out.directed].groupby('tape'):
                p = batch[f'{h}_p'].sort_values()
                q = np.minimum.accumulate((p.to_numpy() * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
                out.loc[p.index, f'{h}_q'] = np.minimum(q, 1)
        wide_listing(out).to_csv(OUT / f'{name}.csv')


if __name__ == '__main__':
    main()
