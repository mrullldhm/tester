"""Build the independent H17 discovery trade list."""

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
import pandas as pd
import pyarrow as pa

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))

from cltester.data import add_session, load_bars, to_ticks
from research.mathlab.codex.C02.build import COLUMNS, END, START, check, past, trade
from research.mathlab.codex.C03.build import ratio, stop_distance

SLOTS = np.arange(509, 810, 60)


def change(end, start, close, base, symbol):
    valid = (end >= 0) & (start >= 0) & (symbol[end] == symbol[start])
    return np.where(valid, close[end] - base[start], np.nan)


def features(rows, o, h, low, c, volume, symbol):
    close_1329 = rows[:, 809]
    prior_close = np.r_[-1, close_1329[:-1]]
    daily = change(close_1329, prior_close, c, c, symbol)
    prior_daily = np.r_[np.nan, daily[:-1]]
    sum_daily = past(daily, 20, 14).sum().to_numpy()
    evening = rows[:, 1020]
    overnight = change(rows[:, 509], evening, c, o, symbol)

    # Put 17:00 first so every VWAP and volume window ends at its signal.
    session = np.concatenate((rows[:, 1020:], rows[:, :810]), axis=1)
    minute_volume = np.where(session >= 0, volume[session], 0)
    weighted = (h[session] + low[session] + c[session]) * minute_volume
    x = np.empty((len(rows), len(SLOTS), 15))
    y = np.empty(x.shape[:2])
    scale = np.empty_like(y)
    for slot, t in enumerate(SLOTS):
        end = rows[:, t]
        label = change(rows[:, t + 60], rows[:, t + 1], c, o, symbol)
        s = past(abs(label)).mean().to_numpy()
        s = np.where(s > 0, s, np.nan)
        scale[:, slot] = s
        y[:, slot] = np.clip(label / s, -5, 5)

        move5, move30, move120 = (
            change(end, rows[:, t - n], c, c, symbol) for n in (5, 30, 120)
        )
        n_minutes = 420 + t + 1
        vwap = ratio(weighted[:, :n_minutes].sum(axis=1),
                     3 * minute_volume[:, :n_minutes].sum(axis=1))
        vwap_move = np.where((evening >= 0) & (end >= 0) & (symbol[evening] == symbol[end]),
                             c[end] - vwap, np.nan)
        v30 = minute_volume[:, n_minutes - 30:n_minutes].sum(axis=1)
        relative_volume = ratio(v30, past(v30).mean().to_numpy()) - 1
        values = (move5, move30, move120, overnight, vwap_move, relative_volume * move30,
                  prior_daily, sum_daily, np.r_[np.nan, label[:-1]])
        x[:, slot, :9] = np.clip(np.column_stack(values) / s[:, None], -5, 5)
    x[:, :, 9:] = np.eye(len(SLOTS))
    return x, y, scale


def fit(x, y):
    mean = x.mean(axis=0)
    std = x.std(axis=0)
    # A constant training column carries zero weight.
    std[std == 0] = 1
    z = (x - mean) / std
    beta = np.linalg.solve(z.T @ z + 3000 * np.eye(z.shape[1]), z.T @ y)
    return mean, std, beta


def main():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    check()
    begin = pd.Timestamp("2013-01-01")
    frame = add_session(load_bars(str((START - pd.Timedelta(days=1)).date()), str(END.date())))
    frame = frame.loc[frame.trading_day.between(START, END, inclusive="left")]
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
    del frame

    x, y, scale = features(rows, o, h, low, c, volume, symbol)
    complete = np.isfinite(x).all(axis=2)
    distance = stop_distance(rows, h, low)

    # Remove future bars at a complete interior slot and recompute its inputs.
    day = np.flatnonzero((dates >= begin) & complete[:, 2] & np.isfinite(y[:, 2]))[0]
    prefix = rows[:day + 1].copy()
    prefix[-1, SLOTS[2] + 1:1020] = -1
    prefix_x, prefix_y, prefix_scale = features(prefix, o, h, low, c, volume, symbol)
    assert np.array_equal(prefix_x[-1, 2], x[day, 2])
    assert prefix_scale[-1, 2] == scale[day, 2] and np.isnan(prefix_y[-1, 2])
    assert stop_distance(prefix, h, low)[-1] == distance[day]

    trades = []
    exit_ts = ts[0]
    for year in range(begin.year, END.year):
        train = (dates.year < year)[:, None] & complete & np.isfinite(y)
        score = (dates.year == year)[:, None] & complete
        mean, std, beta = fit(x[train], y[train])
        ticks = ((x[score] - mean) / std) @ beta * scale[score]
        triggered = abs(ticks) > 2.404
        score_days, score_slots = np.nonzero(score)
        prior_count = len(trades)
        for day, slot, move in zip(score_days[triggered], score_slots[triggered], ticks[triggered]):
            i = rows[day, SLOTS[slot]]
            if not np.isfinite(distance[day]) or ts[i] < exit_ts:
                continue
            record = trade(i, 1 if move > 0 else -1, int(distance[day]), 60,
                           ts, clock, o, h, low, c, last)
            if record is not None:
                trades.append(record)
                exit_ts = record[3]
        print(f"{year} training rows {train.sum()} signals {triggered.sum()} trades {len(trades) - prior_count}")

    pd.DataFrame(trades, columns=COLUMNS).to_csv(HERE / "discovery_H17.csv", index=False)


if __name__ == "__main__":
    main()
