"""Build the independent H18 discovery trade list."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

from cltester.data import add_session, load_bars, to_ticks
from research.mathlab.codex.C02.build import COLUMNS, END, MINUTE, START, past, trade
from research.mathlab.codex.C03.build import stop_distance, window

QUOTE_KEY = ["ts_recv", "raw_symbol"]
QUOTE_COLUMNS = ["bid_px_00", "ask_px_00", "bid_sz_00", "ask_sz_00"]


def quote_imbalance(targets, quotes):
    unique = quotes.drop_duplicates(QUOTE_KEY, keep=False)
    joined = targets.merge(unique, on=QUOTE_KEY, how="left", validate="many_to_one")
    bid, ask, bid_size, ask_size = (joined[col].to_numpy(dtype=float) for col in QUOTE_COLUMNS)
    valid = np.isfinite(bid) & np.isfinite(ask) & (ask > bid) & (bid_size > 0) & (ask_size > 0)
    return np.divide(bid_size - ask_size, bid_size + ask_size,
                     out=np.full(len(joined), np.nan), where=valid)


def signal_sides(depth):
    magnitude = abs(depth)
    return np.where(magnitude > past(magnitude).quantile(.80).to_numpy(), np.sign(depth), 0)


def main():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    warm = START - pd.Timedelta(days=150)
    frame = add_session(load_bars(str((warm - pd.Timedelta(days=1)).date()), str(END.date())))
    frame = frame.loc[frame.trading_day.between(warm, END, inclusive="left")].reset_index(drop=True)
    ts = pd.DatetimeIndex(frame.ts)
    assert ts.is_unique and ts.is_monotonic_increasing and ts[-1] < END.tz_localize("UTC")
    days, dates = pd.factorize(frame.trading_day, sort=True)
    clock = frame.ct_minute.to_numpy()
    symbol = pd.factorize(frame.raw_symbol)[0]
    assert (symbol >= 0).all()
    rows = np.full((len(dates), 1440), -1, dtype=np.int32)
    rows[days, clock] = np.arange(len(frame), dtype=np.int32)
    assert np.count_nonzero(rows >= 0) == len(frame)

    bars, complete = window(rows, symbol, 600, 629)
    targets = frame.loc[bars[complete].ravel(), ["ts", "raw_symbol"]].rename(columns={"ts": "ts_recv"})
    targets["ts_recv"] += MINUTE
    paths = sorted((ROOT / "data/mathlab").glob("CL.v.0_bbo-1m_*.parquet"))
    if not paths:
        raise FileNotFoundError("no CL.v.0_bbo-1m parquet files in data/mathlab")
    parts = []
    for path in paths:
        quotes = pd.read_parquet(path, columns=QUOTE_KEY + QUOTE_COLUMNS, use_threads=False,
                                 filters=[("ts_recv", "<", END.tz_localize("UTC"))])
        parts.append(quotes.loc[quotes.ts_recv.isin(targets.ts_recv)])
    quotes = pd.concat(parts, ignore_index=True)

    depth = np.full(len(dates), np.nan)
    depth[complete] = quote_imbalance(targets, quotes).reshape(-1, 30).mean(axis=1)
    side = signal_sides(depth)
    o, h, low, c = (to_ticks(frame[col]) for col in ("open", "high", "low", "close"))
    distance = stop_distance(rows, h, low)
    last = np.r_[(days[1:] != days[:-1]) | (symbol[1:] != symbol[:-1]), True]
    eligible = (dates >= START) & np.isfinite(distance) & (side != 0)
    counts = {year: [0, 0] for year in sorted(quotes.ts_recv.dt.year.unique()) if year >= START.year}
    records = []
    for day in np.flatnonzero(eligible):
        count = counts[dates[day].year]
        count[0] += 1
        record = trade(rows[day, 629], int(side[day]), int(distance[day]), 60,
                       ts, clock, o, h, low, c, last)
        if record is not None:
            records.append(record)
            count[1] += 1

    pd.DataFrame(records, columns=COLUMNS).to_csv(HERE / "discovery_H18.csv", index=False)
    for year, (signals, trades) in counts.items():
        print(f"{year}: {signals} signals, {trades} trades")


if __name__ == "__main__":
    main()
