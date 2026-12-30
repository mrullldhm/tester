"""Build the independent C02 discovery trade lists."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from cltester.data import add_session, load_bars, to_ticks

START = pd.Timestamp("2010-06-01")
END = pd.Timestamp("2018-01-01")
MINUTE = pd.Timedelta(minutes=1)
COLUMNS = ["entry_ts", "side", "entry", "exit_ts", "exit"]


def past(values, days=60, minimum=40):
    return pd.Series(values, dtype=float).shift(1).rolling(days, min_periods=minimum)


def signals(rows, releases, o, h, low, c, symbol):
    def change(end, start, base):
        return np.where(
            (end >= 0) & (start >= 0) & (symbol[end] == symbol[start]),
            c[end] - base[start], np.nan,
        )

    daytime = rows[:, 510:810]
    present = daytime >= 0
    highs = np.where(present, h[daytime], -np.inf).max(axis=1)
    lows = np.where(present, low[daytime], np.inf).min(axis=1)
    ranges = np.where(present.any(axis=1), highs - lows, np.nan)
    distance = np.clip(np.rint(past(ranges, 20, 14).mean() / 2), 10, 100).to_numpy()

    news_bar = np.full(len(rows), -1, dtype=int)
    news_move = np.zeros(len(rows))
    for release_time, minute in (("09:30", 570), ("10:00", 600)):
        end = rows[:, minute + 4]
        move = change(end, rows[:, minute - 1], c)
        magnitude = abs(move)
        eligible = (releases == release_time) & (magnitude > past(magnitude).quantile(.90).to_numpy())
        news_bar[eligible] = end[eligible]
        news_move[eligible] = move[eligible]

    yesterday = np.r_[np.nan, ranges[:-1]]
    momentum_bar = rows[:, 719]
    momentum = change(momentum_bar, rows[:, 510], o)
    volatile = yesterday > past(yesterday).quantile(.80).to_numpy()

    settlement_bar = rows[:, 809]
    settlement = change(settlement_bar, rows[:, 794], c)
    magnitude = abs(settlement)
    large_move = magnitude > past(magnitude).quantile(.80).to_numpy()
    return distance, (
        ("H09", 120, news_bar, news_move),
        ("H10", 90, momentum_bar, np.where(volatile, momentum, 0)),
        ("H11", 90, settlement_bar, np.where(large_move, -settlement, 0)),
    )


def trade(i, side, distance, hold, ts, clock, o, h, low, c, last):
    fill = i + 1
    if last[i] or ts[fill] - ts[i] != MINUTE or clock[fill] >= 910:
        return None
    limit = side * c[i] + 10
    stop = side * c[i] - distance
    extreme = low if side == 1 else h
    if side * extreme[fill] > limit:
        return None
    entry = min(side * o[fill], limit)
    for j in range(fill, len(o)):
        if j > fill and clock[j] >= 910:
            price = side * o[j]
        elif side * extreme[j] <= stop:
            price = min(entry if j == fill else side * o[j], stop)
        elif last[j] or j - fill == hold - 1:
            price = side * c[j]
        else:
            continue
        return ts[fill], side, side * entry / 100, ts[j], side * price / 100
    raise AssertionError("missing final bar flag")


def check():
    ts = pd.to_datetime(["2017-01-03 20:57", "2017-01-03 20:58", "2017-01-03 21:00"], utc=True)
    clock = np.array([897, 898, 900])
    o = np.array([100, 104, 86])
    h = np.array([105, 110, 104])
    low = np.array([95, 100, 80])
    c = np.array([100, 105, 99])
    last = np.array([False, False, True])
    args = (ts, clock, o, h, low, c, last)
    assert trade(0, 1, 10, 1, *args) == (ts[1], 1, 1.04, ts[1], 1.05)
    assert trade(0, 1, 10, 2, *args)[3:] == (ts[2], .86)
    assert trade(0, -1, 10, 2, *args)[2:] == (1.04, ts[1], 1.10)
    assert trade(1, 1, 10, 2, *args) is None


def main():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    check()
    warm = START - pd.Timedelta(days=150)
    frame = add_session(load_bars(str((warm - pd.Timedelta(days=1)).date()), str(END.date())))
    frame = frame.loc[frame.trading_day.between(warm, END, inclusive="left")]
    ts = pd.DatetimeIndex(frame.ts)
    days, dates = pd.factorize(frame.trading_day, sort=True)
    clock = frame.ct_minute.to_numpy()
    symbol = pd.factorize(frame.raw_symbol)[0]
    assert (symbol >= 0).all()
    rows = np.full((len(dates), 1440), -1, dtype=np.int32)
    rows[days, clock] = np.arange(len(frame), dtype=np.int32)
    assert np.count_nonzero(rows >= 0) == len(frame)
    o, h, low, c = (to_ticks(frame[col]) for col in ("open", "high", "low", "close"))
    last = np.r_[(days[1:] != days[:-1]) | (symbol[1:] != symbol[:-1]), True]

    calendar = pd.read_csv(HERE.parents[1] / "inputs/eia_wpsr.csv", parse_dates=["date"])
    calendar = calendar.loc[calendar.date.between(START, END, inclusive="left")]
    assert calendar.date.is_unique and calendar.time_ct.isin(["09:30", "10:00"]).all()
    releases = calendar.set_index("date").time_ct.reindex(dates).fillna("").to_numpy()
    distance, models = signals(rows, releases, o, h, low, c, symbol)
    can_trade = (dates >= START) & np.isfinite(distance)
    for name, hold, indices, moves in models:
        records = []
        for day in np.flatnonzero(can_trade & np.isfinite(moves) & (moves != 0)):
            i = indices[day]
            assert i >= 0
            side = 1 if moves[day] > 0 else -1
            record = trade(i, side, int(distance[day]), hold, ts, clock, o, h, low, c, last)
            if record is not None:
                records.append(record)
        pd.DataFrame(records, columns=COLUMNS).to_csv(HERE / f"discovery_{name}.csv", index=False)
        print(name, len(records))


if __name__ == "__main__":
    main()
