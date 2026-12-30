"""Generate the independent C01 discovery trade lists."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from cltester.data import add_session, load_bars, to_ticks

START = pd.Timestamp("2010-06-01")
END = pd.Timestamp("2018-01-01")
MINUTE = pd.Timedelta(minutes=1)
H04_SLOTS = range(8 * 60 + 34, 11 * 60 + 55, 5)
H08_SLOTS = range(8 * 60 + 59, 13 * 60, 30)
HOLDS = (30, 30, 60, 45, 45, 30, 30, None)
COLUMNS = ["entry_ts", "side", "entry", "exit_ts", "exit"]


def past(values, days=60, minimum=40):
    return pd.Series(values, dtype=float).shift(1).rolling(days, min_periods=minimum)


def first_crossings(normalized, moves, bands):
    cusum = np.zeros(len(normalized), dtype=int)
    breakout = np.zeros(len(moves), dtype=int)
    for day, slots in enumerate(normalized):
        up = down = 0.0
        for i, z in enumerate(slots):
            if not np.isfinite(z):
                break
            up = max(0, up + z - 0.5)
            down = max(0, down - z - 0.5)
            if up >= 5 or down >= 5:
                cusum[day] = (i + 1) * (1 if up >= 5 else -1)
                break
        for i, (move, band) in enumerate(zip(moves[day], bands[day], strict=True)):
            if not (np.isfinite(move) and np.isfinite(band)):
                continue
            if abs(move) > band:
                breakout[day] = (i + 1) * (1 if move > 0 else -1)
                break
    return cusum, breakout


def signals(rows, o, h, low, c, volume, symbol):
    # Index -1 denotes a missing bar. Mask it before using any fetched value.
    def change(end, start, base=c):
        return np.where(
            (end >= 0) & (start >= 0) & (symbol[end] == symbol[start]),
            c[end] - base[start], np.nan,
        )

    def summed_volume(start, end):
        indices = rows[:, start:end + 1]
        return np.where(indices >= 0, volume[indices], 0).sum(axis=1)

    def fixed(minute, value, condition):
        days = np.flatnonzero(condition & np.isfinite(value) & (value != 0))
        return days, rows[days, minute], np.sign(value[days]).astype(int)

    def crossing(slots, hits):
        days = np.flatnonzero(hits)
        minutes = np.asarray(slots)[np.abs(hits[days]) - 1]
        return days, rows[days, minutes], np.sign(hits[days])

    daytime = rows[:, 510:810]
    present = daytime >= 0
    highs = np.where(present, h[daytime], -np.inf).max(axis=1)
    lows = np.where(present, low[daytime], np.inf).min(axis=1)
    ranges = np.where(present.any(axis=1), highs - lows, np.nan)
    distance = np.clip(np.rint(past(ranges, 20, 14).mean() / 2), 10, 100).to_numpy()

    r1 = change(rows[:, 599], rows[:, 589])
    v1 = summed_volume(590, 599)
    h01 = fixed(599, r1, (abs(r1) >= past(abs(r1)).quantile(.80)) & (v1 >= past(v1).quantile(.80)))

    r2 = change(rows[:, 599], rows[:, 584])
    v2 = summed_volume(585, 599)
    h02 = fixed(599, -r2, (abs(r2) >= past(abs(r2)).quantile(.85)) & (v2 < past(v2).median()))

    overnight_open = rows[:, 1020]
    r3 = change(rows[:, 509], overnight_open, o)
    h03 = fixed(509, r3, abs(r3) > 2 * past(abs(r3)).median())

    normalized = []
    for minute in H04_SLOTS:
        ret = change(rows[:, minute], rows[:, minute - 5])
        sigma = past(ret).std().to_numpy()
        z = np.full(len(rows), np.nan)
        np.divide(ret, sigma, out=z, where=sigma > 0)
        normalized.append(z)

    overnight = np.concatenate((rows[:, 1020:], rows[:, :660]), axis=1)
    weighted_volume = np.where(overnight >= 0, volume[overnight], 0)
    total = weighted_volume.sum(axis=1)
    weighted_price = ((h[overnight] + low[overnight] + c[overnight]) * weighted_volume).sum(axis=1)
    same_contract = ((overnight < 0) | (symbol[overnight] == symbol[overnight_open, None])).all(axis=1)
    last = rows[:, 659]
    recent = change(last, rows[:, 629])
    dev = np.full(len(rows), np.nan)
    np.divide(
        3 * c[last] * total - weighted_price, 3 * total, out=dev,
        where=(overnight_open >= 0) & same_contract & np.isfinite(recent) & (total > 0),
    )
    median_dev = past(dev).median()
    mad = past(abs(dev - median_dev)).median()
    w = recent - past(recent).median()
    h05 = fixed(659, -dev, (abs(dev) > 2 * mad) & (w * np.sign(dev) <= 0))

    previous = np.r_[-1, rows[:-1, 809]]
    r6 = change(rows[:, 779], previous)
    h06 = fixed(779, r6, np.isfinite(r6))

    previous = np.r_[-1, rows[:-1, 899]]
    r7 = change(rows[:, 539], previous)
    h07 = fixed(869, r7, np.isfinite(change(rows[:, 869], rows[:, 539])))

    moves, bands = [], []
    opening = rows[:, 510]
    for minute in H08_SLOTS:
        numerator = change(rows[:, minute], opening, o)
        move = np.full(len(rows), np.nan)
        np.divide(numerator, o[opening], out=move, where=o[opening] != 0)
        moves.append(move)
        bands.append(past(abs(move), 14, 10).mean().to_numpy())
    cusum, breakout = first_crossings(np.column_stack(normalized), np.column_stack(moves), np.column_stack(bands))
    return distance, (h01, h02, h03, crossing(H04_SLOTS, cusum), h05, h06, h07, crossing(H08_SLOTS, breakout))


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
    if hold is None:
        # H08 sizes the hold by the clock, then counts existing bars.
        hold = 900 - clock[fill]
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
    ts = pd.date_range("2017-01-03 20:57", periods=4, freq="min", tz="UTC")
    clock = np.array([897, 898, 899, 900])
    o = np.array([100, 104, 103, 86])
    h = np.array([105, 110, 108, 104])
    low = np.array([95, 100, 95, 80])
    c = np.array([100, 105, 102, 99])
    last = np.array([False, False, False, True])
    args = (ts, clock, o, h, low, c, last)
    assert trade(0, 1, 10, 1, *args) == (ts[1], 1, 1.04, ts[1], 1.05)
    assert trade(0, 1, 10, 2, *args)[3:] == (ts[2], 1.02)
    assert trade(0, 1, 10, None, *args)[3:] == (ts[2], 1.02)
    gap_ts = ts + pd.to_timedelta([0, 0, 1, 1], unit="min")
    gap_clock = clock + np.array([0, 0, 1, 1])
    assert trade(0, 1, 10, None, gap_ts, gap_clock, o, h, low, c, last)[3:] == (gap_ts[2], 1.02)
    assert trade(0, 1, 10, 5, *args)[3:] == (ts[3], .86)
    assert trade(0, -1, 10, 3, *args)[2:] == (1.04, ts[1], 1.10)
    low[1], o[1] = 80, 85
    assert trade(0, 1, 10, 2, *args)[2:] == (.85, ts[1], .85)
    low[1], o[1] = 100, 104
    last[2] = True
    assert trade(0, 1, 10, 5, *args)[3:] == (ts[2], 1.02)
    last[0] = True
    assert trade(0, 1, 10, 1, *args) is None
    last[0] = False
    assert trade(0, 1, 10, 1, ts.delete(1), *args[1:]) is None
    clock[1] = 910
    assert trade(0, 1, 10, 1, *args) is None
    clock[:] = [907, 908, 909, 910]
    last[2] = False
    assert trade(0, 1, 10, 5, *args)[3:] == (ts[3], .86)
    low[1], o[1] = 111, 112
    assert trade(0, 1, 10, 1, *args) is None
    z = np.array([[3., 3., -10.], [1., np.nan, 6.], [-6., 8., 9.]])
    moves = np.array([[1., 2., 3.], [np.nan, 3., 4.], [-2., 3., 4.]])
    bands = np.ones_like(moves)
    bands[1, 1] = np.nan
    cusum, breakout = first_crossings(z, moves, bands)
    assert cusum.tolist() == [2, 0, -1]
    assert breakout.tolist() == [2, 3, -1]


def main():
    check()
    warm = START - pd.Timedelta(days=150)
    frame = add_session(load_bars(str((warm - pd.Timedelta(days=1)).date()), str(END.date())))
    frame = frame.loc[(frame.trading_day >= warm) & (frame.trading_day < END)]
    ts = pd.DatetimeIndex(frame.ts)
    days, dates = pd.factorize(frame.trading_day, sort=True)
    clock = frame.ct_minute.to_numpy()
    symbol = pd.factorize(frame.raw_symbol)[0]
    assert (symbol >= 0).all()
    rows = np.full((len(dates), 1440), -1, dtype=np.int32)
    rows[days, clock] = np.arange(len(frame), dtype=np.int32)
    assert np.count_nonzero(rows >= 0) == len(frame)
    o, h, low, c = (to_ticks(frame[col]) for col in ("open", "high", "low", "close"))
    distance, models = signals(rows, o, h, low, c, frame.volume.to_numpy(), symbol)
    last = np.r_[(days[1:] != days[:-1]) | (symbol[1:] != symbol[:-1]), True]
    discovery = dates >= START
    for number, ((signal_days, indices, sides), hold) in enumerate(zip(models, HOLDS, strict=True), 1):
        records = []
        for day, i, side in zip(signal_days, indices, sides, strict=True):
            if not discovery[day] or not np.isfinite(distance[day]):
                continue
            assert i >= 0
            record = trade(i, side, int(distance[day]), hold, ts, clock, o, h, low, c, last)
            if record is not None:
                records.append(record)
        name = f"H{number:02d}"
        output = Path(__file__).with_name(f"discovery_{name}.csv")
        pd.DataFrame(records, columns=COLUMNS).to_csv(output, index=False)
        print(name, len(records))


if __name__ == "__main__":
    main()
