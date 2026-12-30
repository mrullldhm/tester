"""Build the independent C03 discovery trade lists."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))

from cltester.data import add_session, load_bars, to_ticks
from research.mathlab.codex.C02.build import COLUMNS, END, START, check, past, trade


def window(rows, symbol, start, end):
    bars = rows[:, start:end + 1]
    valid = (bars >= 0).all(axis=1) & (symbol[bars] == symbol[bars[:, :1]]).all(axis=1)
    return bars, valid


def stop_distance(rows, h, low):
    daytime = rows[:, 510:810]
    present = daytime >= 0
    highs = np.where(present, h[daytime], -np.inf).max(axis=1)
    lows = np.where(present, low[daytime], np.inf).min(axis=1)
    ranges = np.where(present.any(axis=1), highs - lows, np.nan)
    return np.clip(np.rint(past(ranges, 20, 14).mean() / 2), 10, 100).to_numpy()


def settlement_signal(rows, dates):
    months = dates.to_period("M")
    settled = rows[:, 809] >= 0
    monthly_count = pd.Series(settled).groupby(months).cumsum()
    ordinal = 1 + monthly_count.groupby(months).shift(fill_value=0).to_numpy()
    eligible = (months != months[0]) & (ordinal >= 5) & (ordinal <= 9)
    return np.where(eligible & (rows[:, 719] >= 0), -1, 0)


def first_shock(z):
    candidates = np.zeros(z.shape, dtype=bool)
    magnitude = abs(z)
    for k in range(6, z.shape[1]):
        products = magnitude[:, k - 5:k] * magnitude[:, k - 6:k - 1]
        local_scale = np.sqrt(np.pi / 2 * products.mean(axis=1))
        candidates[:, k] = magnitude[:, k] > 4 * np.maximum(local_scale, 1)
    return candidates.argmax(axis=1), candidates.any(axis=1)


def ratio(numerator, denominator):
    return np.divide(numerator, denominator, out=np.full(numerator.shape, np.nan),
                     where=denominator > 0)


def shock_signal(rows, c, symbol, releases):
    ends = rows[:, 514:715:5]
    starts = rows[:, 509:710:5]
    valid = (ends >= 0) & (starts >= 0) & (symbol[ends] == symbol[starts])
    moves = np.where(valid, c[ends] - c[starts], np.nan)
    scale = np.column_stack([past(abs(slot)).mean().to_numpy() for slot in moves.T])
    z = ratio(moves, scale)
    first, crossed = first_shock(z)
    day = np.arange(len(rows))
    return ends[day, first], np.where(crossed & (releases == ""), z[day, first], 0)


def signals(rows, dates, releases, o, c, volume, symbol):
    shock_bar, shock_move = shock_signal(rows, c, symbol, releases)

    bars, valid = window(rows, symbol, 690, 719)
    v = volume[bars]
    bodies = c[bars] - o[bars]
    flow_numerator = bars.shape[1] * (v * bodies).sum(axis=1) - v.sum(axis=1) * bodies.sum(axis=1)
    drift = c[bars[:, -1]] - o[bars[:, 0]]
    z = np.where(valid, np.where(flow_numerator * drift <= 0, abs(flow_numerator), 0) / bars.shape[1], np.nan)
    flow = np.where(z > past(z).quantile(.80).to_numpy(), flow_numerator, 0)

    news_bar = np.full(len(rows), -1, dtype=int)
    news_move = np.zeros(len(rows))
    for release_time, minute in (("09:30", 570), ("10:00", 600)):
        bars, valid = window(rows, symbol, minute - 120, minute - 61)
        eligible = valid & (releases == release_time)
        news_bar[eligible] = bars[eligible, -1]
        close = c[bars[eligible]]
        news_move[eligible] = -(volume[bars[eligible]] * (close[:, -1:] - close)).sum(axis=1)

    bars, valid = window(rows, symbol, 510, 539)
    v = volume[bars]
    bodies = c[bars] - o[bars]
    up = bodies > 0
    down = bodies < 0
    plus = ratio(np.maximum(bodies, 0).sum(axis=1), np.where(up, v, 0).sum(axis=1))
    minus = ratio(-np.minimum(bodies, 0).sum(axis=1), np.where(down, v, 0).sum(axis=1))
    impact = np.where(valid, ratio(plus - minus, plus + minus), np.nan)
    impact_move = np.where(abs(impact) > past(abs(impact)).quantile(.80).to_numpy(), impact, 0)

    return (
        ("H12", 90, rows[:, 719], settlement_signal(rows, dates)),
        ("H13", 90, shock_bar, shock_move),
        ("H14", 60, rows[:, 719], flow),
        ("H15", 60, news_bar, news_move),
        ("H16", 60, rows[:, 539], impact_move),
    )


def check_signals():
    z = np.ones((4, 14))
    z[0, 6:8] = [5.1, 20]
    z[1, :6] = 2
    z[1, 6] = 10
    z[2, 0] = np.nan
    z[2, 6:8] = [5.1, 10]
    z[3, :6] = 0
    z[3, 6] = 4
    first, crossed = first_shock(z)
    assert first.tolist() == [6, 0, 7, 0]
    assert crossed.tolist() == [True, False, True, False]

    dates = pd.DatetimeIndex([*pd.date_range("2010-01-25", periods=7),
                              *pd.date_range("2010-02-01", periods=12)])
    rows = np.full((len(dates), 810), -1)
    rows[:, [719, 809]] = 0
    rows[[8, 12], 809] = -1
    rows[14, 719] = -1
    expected = np.zeros(len(dates), dtype=int)
    expected[[12, 13, 15, 16, 17]] = -1
    assert np.array_equal(settlement_signal(rows, dates), expected)


def main(only=None):
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    check()
    check_signals()
    warm = START - pd.Timedelta(days=150)
    frame = add_session(load_bars(str((warm - pd.Timedelta(days=1)).date()), str(END.date())))
    frame = frame.loc[frame.trading_day.between(warm, END, inclusive="left")]
    ts = pd.DatetimeIndex(frame.ts)
    assert ts.is_monotonic_increasing and ts[-1] < END.tz_localize("UTC")
    days, dates = pd.factorize(frame.trading_day, sort=True)
    clock = frame.ct_minute.to_numpy()
    symbol = pd.factorize(frame.raw_symbol)[0]
    assert (symbol >= 0).all()
    rows = np.full((len(dates), 1440), -1, dtype=np.int32)
    rows[days, clock] = np.arange(len(frame), dtype=np.int32)
    assert np.count_nonzero(rows >= 0) == len(frame)
    o, h, low, c = (to_ticks(frame[col]) for col in ("open", "high", "low", "close"))
    volume = frame.volume.to_numpy(dtype=np.int64)
    last = np.r_[(days[1:] != days[:-1]) | (symbol[1:] != symbol[:-1]), True]

    calendar = pd.read_csv(HERE.parents[1] / "inputs/eia_wpsr.csv", parse_dates=["date"])
    calendar = calendar.loc[calendar.date.between(START, END, inclusive="left")]
    assert calendar.date.is_unique and calendar.time_ct.isin(["09:30", "10:00"]).all()
    releases = calendar.set_index("date").time_ct.reindex(dates).fillna("").to_numpy()

    distance = stop_distance(rows, h, low)
    can_trade = (dates >= START) & np.isfinite(distance)
    for name, hold, indices, moves in signals(rows, dates, releases, o, c, volume, symbol):
        if only is not None and name != only:
            continue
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
