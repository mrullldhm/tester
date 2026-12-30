"""Blind Round 3 study of point-in-time swing structure."""
import sys
from time import monotonic

import numpy as np
import pandas as pd

from cltester.config import TICK
from cltester.data import load_period, to_ticks
from cltester.swings import build_candles, detect, swing_state
from studies.four_cases.codex.list_paths import candles, coin, frequencies, tick_stats
from studies.four_cases.codex.run import CHAINS, OUT, case

TIMEFRAMES = {240: '4h', 60: '1h', 15: '15m', 5: '5m'}
CLASSES = ('taken now', 'still above', 'old')


def frozen(cd, segment):
    touches = []

    def remember(k, minute, stack):
        touches.append((k, minute, {p.kind: p.candle for p in stack[-2:]},
                        {p.kind: p.candle for p in stack[-4:-2]}))

    _, state = detect(cd, on_touch=remember)
    when = np.r_[cd.avail[1:], len(segment)]
    freeze = cd.first - 1
    source = np.searchsorted(when, freeze, side='right') - 1
    points = np.array([np.where(source >= 0, state[key + '_candle'][source], -1)
                       for key in ('sh', 'sl', 'sh2', 'sl2')])
    for k, minute, latest, prior in touches:
        start, stop = np.searchsorted(freeze, [minute, when[k]])
        points[:, start:stop] = np.array([latest.get(1, -1), latest.get(-1, -1),
                                          prior.get(1, -1), prior.get(-1, -1)])[:, None]
    for point in points:
        present = point >= 0
        assert np.all(cd.avail[point[present] + 1] <= freeze[present])
        point[(segment[cd.first[point]] != segment[cd.first])
              | (segment[cd.last[point]] != segment[cd.first])] = -1
    return points


def first_greater(values):
    next_at = np.full(len(values), len(values), dtype=np.int32)
    stack = []
    for i, value in enumerate(values):
        while stack and value > values[stack[-1]]:
            next_at[stack.pop()] = i
        stack.append(i)
    return next_at


def trade_marks(clock, segment, tape, parent_end, last, signal, size):
    entry = np.minimum(signal + 1, len(clock) - 1)
    day = clock[signal] // 1440
    flat = day * 1440 + 1330
    valid = ((entry > signal) & (clock[entry] // 1440 == day)
             & (clock[entry] < flat) & (segment[entry] == segment[signal]))
    boundary = np.flatnonzero(np.r_[np.diff(clock // 1440) | np.diff(segment), True])
    last_trade = boundary[np.searchsorted(boundary, entry)]
    flat_idx = np.searchsorted(clock, flat)
    use_flat = parent_end > flat
    parent_exit = np.where(use_flat, np.minimum(flat_idx, last_trade), last)
    parent_exit_open = use_flat & (flat_idx <= last_trade)
    deadline = np.minimum(clock[entry] + size, flat)
    timed = np.searchsorted(clock, deadline)
    time_exit = np.minimum(timed, last_trade)
    parent_mark = np.where(parent_exit_open, tape[0, parent_exit], tape[3, parent_exit])
    time_mark = np.where(timed <= last_trade, tape[0, time_exit], tape[3, time_exit])
    return (np.where(valid & (entry <= last) & (entry <= parent_exit), parent_mark - tape[0, entry], np.nan),
            np.where(valid, time_mark - tape[0, entry], np.nan))


def score(rows, label, chain, test, k, group, direction, use, final, day, returns, learn):
    for period, in_period in [('learn', learn[day]), ('judge', ~learn[day])]:
        ids = use & in_period
        count, freq = frequencies(final[ids], direction[ids])
        for exit_name, marks in zip(('parent', 'length'), returns, strict=True):
            rows.append((label, chain, test, k, group, exit_name, period, int(ids.sum()), count, *freq,
                         *tick_stats(day[ids], direction[ids] * marks[ids])))


def chain_rows(rows, df, clock, segment, tape, learn, label, chain):
    size, child_size = chain[:2]
    name = '>'.join(map(str, chain))
    tf = TIMEFRAMES[size]
    cd = build_candles(df, tf, include_incomplete=True)
    start, end, last, _, high, low, final = candles(clock, segment, tape, size)
    assert np.array_equal(cd.last, last)
    assert np.array_equal(cd.h, high) and np.array_equal(cd.l, low)
    points = frozen(cd, segment)
    parent = np.arange(len(cd))
    eligible = (end - start == size) & (cd.avail < len(clock))
    eligible &= segment[cd.first] == segment[last]
    day = start // 1440
    crossing = np.full((2, len(cd)), len(clock), dtype=np.int32)
    cross_samples = []
    for side, (extreme, minute) in enumerate(((high, tape[1]), (-low, -tape[2]))):
        point = points[side]
        next_parent = first_greater(extreme)[point]
        for p in parent[eligible & (point >= 0) & (next_parent == parent)]:
            hits = minute[cd.first[p]:last[p] + 1] > extreme[point[p]]
            assert hits.any()
            crossing[side, p] = cd.first[p] + hits.argmax()
        crossing[side, (point >= 0) & (next_parent < parent)] = -1
        take = eligible & (crossing[side] >= 0) & (crossing[side] < len(clock))
        ids = parent[take]
        signal = crossing[side, ids]
        returns = trade_marks(clock, segment, tape, end[ids], last[ids], signal, size)
        cross_samples.append((np.full(len(ids), 1 - 2 * side), final[ids], day[ids], *returns))

    direction, end_case, days, parent_marks, length_marks = map(np.concatenate, zip(*cross_samples))
    score(rows, label, name, "cross", 0, "unbroken", direction, np.ones(len(days), dtype=bool),
          end_case, days, (parent_marks, length_marks), learn)
    if label == 'real':
        limit = min(len(df), 3000)
        prefix = df.iloc[:limit].assign(ts=df["ts"].iloc[:limit].dt.tz_localize("UTC"))
        snapshot = swing_state(prefix, tf)
        subset = np.flatnonzero((cd.first > 0) & (cd.first < limit))
        for side, col in enumerate(('sh', 'sl')):
            p = points[side, subset]
            observed = snapshot[f'{tf}_{col}_ts'].iloc[cd.first[subset] - 1]
            okay = observed.notna().to_numpy()
            retained = p >= 0
            assert np.all(okay[retained])
            assert np.array_equal(observed.array.asi8[retained], cd.ts.asi8[p[retained]])
            if np.all(segment[:limit] == segment[0]):
                assert np.array_equal(okay, retained)

    child_start, _, _, avail, *_ = candles(clock, segment, tape, child_size)
    bars_in_parent = np.repeat(parent, last - cd.first + 1)
    # Offset the running extrema by more than the tape's price range so each parent resets.
    spread = int(tape.max()) - int(tape.min()) + 1
    offset = bars_in_parent * spread
    running_high = np.maximum.accumulate(tape[1] + offset) - offset
    running_low = -np.maximum.accumulate(-tape[2] + offset) + offset
    seen = np.zeros(len(cd), dtype=bool)
    first_signal = np.zeros(len(cd), dtype=int)
    first_direction = np.zeros(len(cd), dtype=int)
    first_class = np.full(len(cd), -1, dtype=int)
    for k in range(1, size // child_size):
        target = start + (k - 1) * child_size
        child = np.minimum(np.searchsorted(child_start, target), len(child_start) - 1)
        signal = np.minimum(avail[child], len(clock) - 1)
        progress = case(running_high[signal], running_low[signal], high[parent - 1], low[parent - 1])
        direction = np.where(progress == 1, 1, -1)
        side = (direction == -1).astype(int)
        moment = (eligible & (final >= 0) & (child_start[child] == target)
                  & (signal <= last) & ((progress == 1) | (progress == 2)))
        primary = moment & ~seen
        seen |= moment
        usable = points[side, parent] >= 0
        hit = crossing[side, parent]
        classes = np.where(hit < 0, 2, np.where(hit <= signal, 0, 1))
        first_signal[primary] = signal[primary]
        first_direction[primary] = direction[primary]
        first_class[primary & usable] = classes[primary & usable]
        marks = trade_marks(clock, segment, tape, end, last, signal, size)
        for group, title in enumerate(CLASSES):
            use = usable & (classes == group)
            score(rows, label, name, 'child', k, title, direction, moment & use, final, day, marks, learn)
    marks = trade_marks(clock, segment, tape, end, last, first_signal, size)
    for group, title in enumerate(CLASSES):
        score(rows, label, name, 'primary', 0, title, first_direction,
              first_class == group, final, day, marks, learn)
    aligned = (((high[points[0]] - high[points[2]]) * first_direction > 0)
               & ((low[points[1]] - low[points[3]]) * first_direction > 0))
    for flag, title in ((True, 'aligned'), (False, 'other')):
        score(rows, label, name, 'rival', 0, title, first_direction,
              seen & (points >= 0).all(axis=0) & (aligned == flag), final, day, marks, learn)


def main():
    started = monotonic()
    assert first_greater([3, 2, 2, 4, 1]).tolist() == [3, 3, 3, 5, 5]
    n, mean, se, _ = tick_stats(np.array([0, 0, 2, 2]), np.array([0., 0., 2., 2.]))
    assert n == 4 and mean == 1 and np.isclose(se, 1)
    df = load_period('dev')
    day, calendar = pd.factorize(df['trading_day'])
    learn = calendar.year <= 2016
    assert day.max() + 1 == len(calendar)
    assert day[learn[day]].max() + 1 == learn.sum()
    clock = (day * 1440 + df['sess_minute'].to_numpy()).astype(np.int32)
    symbol = pd.factorize(df['raw_symbol'])[0]
    segment = np.cumsum(np.r_[True, np.diff(symbol) != 0], dtype=np.int32)
    columns = ['open', 'high', 'low', 'close']
    real = np.stack([to_ticks(df[col]).astype(np.int32) for col in columns])
    df = df[['trading_day', 'sess_minute', *columns]].assign(ts=df["ts"].dt.tz_localize(None))
    print(f'{len(df)} bars, {learn.sum()} learn days, {(~learn).sum()} judge days', flush=True)
    rows = []
    labels = sys.argv[1:] or ['real', 'coin1', 'coin2', 'coin3', 'coin4']
    for label in labels:
        tape = real if label == 'real' else coin(real, segment, np.random.default_rng(29122026 + int(label[4:])))
        for col, ticks in zip(columns, tape, strict=True):
            df[col] = ticks * TICK
        for chain in CHAINS:
            chain_rows(rows, df, clock, segment, tape, learn, label, chain)
            print(label, chain[0], round(monotonic() - started, 1), flush=True)
    out = pd.DataFrame(rows, columns=['tape', 'chain', 'test', 'k', 'class', 'exit', 'period',
                                     'signals', 'case_n', 'case1_pct', 'case2_pct', 'case3_pct',
                                     'case4_pct', 'n', 'ticks', 'day_se', 'p'])
    out['q'] = np.nan
    for _, batch in out[out.period == 'learn'].groupby('tape'):
        assert batch.groupby('test').size().to_dict() == {'primary': 24, 'child': 72, 'cross': 8, 'rival': 16}
        p = batch.p.sort_values()
        q = np.minimum.accumulate((p.to_numpy() * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
        out.loc[p.index, 'q'] = np.minimum(q, 1)
    path = OUT / "swings.csv"
    if sys.argv[1:] and "real" not in labels:
        previous = pd.read_csv(path)
        out = pd.concat([previous[~previous.tape.isin(labels)], out], ignore_index=True)
    out.to_csv(path, index=False)


if __name__ == '__main__':
    main()
