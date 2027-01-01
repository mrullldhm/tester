"""Step 3 arithmetic using setup rows and UTC minute timestamps only."""
import csv
from math import exp, sqrt
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pyarrow as pa

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from cltester.config import COMBINE_50K as RULES, TICK_VALUE
from cltester.data import add_session, session_minute, year_path

START, END = "2010-06-01", "2018-01-01"
CYCLES = 12_000
COSTS = {"owner": 404, "stress": 2404}  # cents
TICK_CENTS = round(TICK_VALUE * 100)
MAX_LOSS = round(RULES.max_loss * 100)
LOCK = round((RULES.mll_lock - RULES.start_balance) * 100)
TARGET = round(RULES.profit_target * 100)
CONSISTENCY_PCT = round(RULES.consistency * 100)


def signals():
    bars = pd.concat(
        [pd.read_parquet(year_path(year), columns=["ts"]) for year in range(2010, 2018)],
        ignore_index=True,
    )
    bars = add_session(bars[bars["ts"].ge(START)].sort_values("ts"))
    bars = bars[bars["trading_day"].lt(END)]
    days, calendar = pd.factorize(bars["trading_day"])
    calendar = calendar.to_numpy(dtype="datetime64[D]").astype(np.int64)
    minutes = pd.DatetimeIndex(bars["ts"]).as_unit("ns").asi8 // 60_000_000_000
    buckets = minutes // 5
    assert np.all(np.diff(minutes) > 0)

    setups = pd.read_csv(HERE / "setups_codex.csv")
    rows = setups[setups["outcome"].eq("signal") & setups["roll"].eq(0)].copy()
    signal_bucket = pd.DatetimeIndex(pd.to_datetime(rows["end_ts"], utc=True)).as_unit("ns").asi8
    signal_bucket = signal_bucket // 300_000_000_000
    first = buckets.searchsorted(signal_bucket, side="left")
    last = buckets.searchsorted(signal_bucket, side="right") - 1
    assert np.all(first <= last) and np.all(buckets[first] == signal_bucket)
    # Match build_candles availability for the 5-minute buckets without loading OHLC.
    complete = last + (minutes[last] % 5 != 4)
    entry = complete + 1
    cutoff = session_minute(RULES.flatten)
    sess_minute = bars["sess_minute"].to_numpy()
    own_session = (complete < len(days)) & (days[complete.clip(max=len(days) - 1)] == days[first])
    next_bar = (entry < len(days)) & (days[entry.clip(max=len(days) - 1)] == days[first])
    before_cutoff = sess_minute[entry.clip(max=len(days) - 1)] < cutoff
    eligible = own_session & next_bar & before_cutoff
    clock_next = own_session & (sess_minute[complete.clip(max=len(days) - 1)] + 1 < cutoff)
    print("Signal counts and eligibility", flush=True)
    for version, original in setups[setups["outcome"].eq("signal")].groupby("version"):
        mask = rows["version"].eq(version).to_numpy()
        print(version, "signals", len(original), "rolled", int(original["roll"].sum()),
              "cross-session completion", int((mask & ~own_session).sum()),
              "no next bar in session", int((mask & own_session & ~next_bar).sum()),
              "cutoff", int((mask & own_session & next_bar & ~before_cutoff).sum()),
              "clock/observed disagreement", int((mask & (eligible != clock_next)).sum()), flush=True)
    rows = rows[eligible].assign(day=days[first[eligible]], ticks=lambda r: (r.close - r.stop).abs())
    assert np.all(rows.ticks > 0) and np.all(rows.ticks % 1 == 0)
    return rows.sort_values("end_ts", kind="stable"), calendar


def probabilities(t):
    a = exp(-2 * t)
    loss = a / (1 + a)
    win = 1 / ((1 + a) * (1 + a + a * a))
    edge = 3 * win - loss
    return loss, win, edge, edge / sqrt(loss + 9 * win)


def simulate(stops, calendar, cost, loss, win, rng):
    """Each lane starts uniformly on a trading day and retries until its first pass."""
    n = len(calendar)
    period = (np.datetime64(END) - np.datetime64(START)).astype(int)
    active_days = np.flatnonzero(stops[:, 0])
    next_active = np.searchsorted(active_days, np.arange(n))
    skip = np.r_[active_days, active_days[0] + n][next_active] - np.arange(n)
    start = rng.integers(n, size=CYCLES)
    day = start + skip[start]
    attempt_start = start.copy()
    total_days = np.empty(CYCLES, dtype=int)
    paid = np.empty(CYCLES, dtype=int)
    first_pass_days = np.zeros(CYCLES, dtype=int)
    lane = np.arange(CYCLES)
    balance, best, failures = np.zeros((3, CYCLES), dtype=int)
    limit = np.full(CYCLES, -MAX_LOSS)

    while lane.size:
        trading_day = day[lane] % n
        opening = balance[lane]
        net = opening.copy()
        failed = np.zeros(lane.size, dtype=bool)
        for stop in stops[trading_day].T:
            trade = np.flatnonzero((stop > 0) & ~failed)
            if not trade.size:
                break
            u = rng.random(trade.size)
            gross = np.where(u < loss, -stop[trade], np.where(u >= 1 - win, 3 * stop[trade], 0))
            net[trade] += gross - cost
            failed[trade] = net[trade] <= limit[lane[trade]]

        best[lane] = np.maximum(best[lane], net - opening)
        balance[lane] = net
        limit[lane] = np.minimum(LOCK, np.maximum(limit[lane], net - MAX_LOSS))
        passed = ~failed & (net >= TARGET) & (net * CONSISTENCY_PCT >= best[lane] * 100)
        done = lane[passed]
        total_days[done] = day[done] - start[done] + 1
        first = done[failures[done] == 0]
        first_pass_days[first] = day[first] - attempt_start[first] + 1
        elapsed = calendar[day[done] % n] + day[done] // n * period - calendar[start[done]]
        paid[done] = (1 + elapsed // 30) * round(RULES.monthly_fee) + failures[done] * round(RULES.reset_fee)

        reset = lane[failed]
        failures[reset] += 1
        balance[reset] = best[reset] = 0
        limit[reset] = -MAX_LOSS
        attempt_start[reset] = day[reset] + 1
        lane = lane[~passed]
        day[lane] += 1
        day[lane] += skip[day[lane] % n]

    successful = first_pass_days[first_pass_days > 0]
    assert np.all(total_days >= 2) and np.all(paid >= RULES.monthly_fee)
    return len(successful) / CYCLES, np.median(total_days), paid.mean(), np.median(successful)


def main():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    assert np.allclose(probabilities(0), (0.5, 1 / 6, 0, 0))
    rows, calendar = signals()
    print(f"{len(calendar)} discovery trading days", flush=True)
    output = []
    for version, setups in rows.groupby("version"):
        yearly = setups.assign(year=pd.to_datetime(calendar[setups.day], unit="D").year).groupby("year").ticks
        print(version, "stop n, mean, median, p10, p90 by year", flush=True)
        print(pd.concat([yearly.size(), yearly.mean(), yearly.median(), yearly.quantile(.1),
                         yearly.quantile(.9)], axis=1).set_axis(
                             ["n", "mean", "median", "p10", "p90"], axis=1).to_string(), flush=True)
        ticks = setups.ticks.to_numpy()
        print("overall", len(ticks), ticks.mean(), np.quantile(ticks, [.1, .5, .9]), "max", max(ticks),
              "mean/RMS", ticks.mean() / np.sqrt(np.mean(ticks ** 2)),
              "2SE", 2 * sqrt(2 / len(ticks)), flush=True)
        slots = setups.groupby("day").cumcount().to_numpy()
        stops = np.zeros((len(calendar), slots.max() + 1), dtype=np.int64)
        stops[setups.day, slots] = ticks.astype(int) * TICK_CENTS
        print("days with signals", np.count_nonzero(stops[:, 0]), "max signals/day", stops.shape[1], flush=True)
        for case, cost in COSTS.items():
            rng = np.random.default_rng(20270101)
            needed = None
            for step in range(31):
                t = step / 50
                loss, win, edge, skill = probabilities(t)
                rate, days, dollars, first_days = simulate(stops, calendar, cost, loss, win, rng)
                output.append((version, case, f"{t:.2f}", f"{edge:.8f}", f"{skill:.8f}",
                               f"{rate:.8f}", f"{days:g}", f"{dollars:.2f}"))
                if needed is None and rate >= .5 and dollars <= 500:
                    needed = output[-1], first_days
            print(version, case, "break-even E", cost / (ticks.mean() * TICK_CENTS),
                  "needed / median first-attempt pass days", needed, flush=True)
    assert len(output) == 124
    with (HERE / "step3_codex.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("version", "case", "t", "E", "skill", "pass_rate", "median_days", "cost_per_pass"))
        writer.writerows(output)


if __name__ == "__main__":
    main()
