"""Step 3 price-free arithmetic. Run from the repo with .venv/bin/python -B."""
import ctypes as ct
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[2]))

from cltester.config import COMBINE_50K
from cltester.data import add_session, session_minute, year_path

CHAINS = 8000
GRID = range(0, 61, 2)
FEES = {"owner": 404, "stress": 2404}  # cents
START, END = "2010-06-07", "2017-12-29"

# Compile in-process simulation support with the system C++ compiler.
KERNEL = r"""
#include <algorithm>
#include <cstdint>
#include <random>
extern "C" void simulate(const int* offsets, const int* stops, const int* dates,
                         int days, int chains, int fee, double p,
                         int* first_pass, int* durations, int* costs) {
    const int period = dates[days - 1] - dates[0] + 3; // Friday to synthetic Monday
    std::mt19937 random(3102017);
    std::uniform_int_distribution<int> start(0, days - 1);
    const uint64_t cutoff = p * 4294967296.0;
    for (int chain = 0; chain < chains; ++chain) {
        int day = start(random), elapsed = 0, failed = 0, duration = 0;
        int balance = 0, limit = -200000, best = 0; // cents relative to $50,000
        for (;;) {
            ++duration;
            const int opening = balance;
            bool fail = false;
            for (int i = offsets[day]; i < offsets[day + 1]; ++i) {
                const int move = (random() < cutoff ? stops[i] : -stops[i]) * 1000;
                balance += move - fee;
                if (balance <= limit) {
                    fail = true;
                    break;
                }
            }
            if (fail) {
                ++failed;
                balance = best = duration = 0;
                limit = -200000;
            } else {
                limit = std::min(0, std::max(limit, balance - 200000));
                best = std::max(best, balance - opening);
                if (balance >= 300000 && 55LL * balance >= 100LL * best) {
                    first_pass[chain] = failed == 0;
                    durations[chain] = duration;
                    costs[chain] = 49 * (1 + elapsed / 30 + failed);
                    break;
                }
            }
            const int next = (day + 1) % days;
            elapsed += dates[next] - dates[day] + (next == 0 ? period : 0);
            day = next;
        }
    }
}
"""


def load_inputs():
    bars = add_session(pd.concat(
        [pd.read_parquet(year_path(year), columns=["ts"]) for year in range(2010, 2018)],
        ignore_index=True,
    ))
    bars = bars.loc[bars.trading_day.between(START, END)].sort_values("ts")
    days = pd.DatetimeIndex(bars.trading_day.unique())
    assert days.is_monotonic_increasing and days[0].strftime("%Y-%m-%d") == START
    assert days[-1].strftime("%Y-%m-%d") == END and bars.ts.is_unique
    flat = session_minute(COMBINE_50K.flatten)
    bars["before_close"] = bars.sess_minute < flat
    remaining = bars.groupby("trading_day").before_close.transform("sum")
    bars["bars_left"] = (remaining - bars.groupby("trading_day").cumcount() - 1).clip(lower=0)
    entries = pd.read_csv(OUT / "entries_codex.csv", parse_dates=["ts"])
    entries["ts"] = entries.ts.dt.tz_localize("UTC")
    entries = entries.join(bars.set_index("ts")[["trading_day", "before_close", "bars_left"]], on="ts")
    assert entries.trading_day.notna().all() and entries.top.ge(entries.bot).all()
    entries["day"] = days.get_indexer(entries.trading_day)
    entries["raw"] = entries.top - entries.bot + 1
    entries["stop"] = entries.raw.clip(lower=20)
    entries["version"] = entries.swings + "_" + entries.liq + "_" + entries.orders
    return days, entries.sort_values("ts", kind="stable")


def bind_kernel(directory):
    library = Path(directory) / "simulate.so"
    subprocess.run(
        ["c++", "-x", "c++", "-O3", "-shared", "-fPIC", "-o", str(library), "-"],
        input=KERNEL, text=True, check=True,
    )
    kernel = ct.CDLL(str(library)).simulate
    ints = np.ctypeslib.ndpointer(dtype=np.int32, ndim=1, flags="C_CONTIGUOUS")
    kernel.argtypes = [ints, ints, ints, ct.c_int, ct.c_int, ct.c_int, ct.c_double, ints, ints, ints]
    kernel.restype = None
    # Two equal winning days satisfy consistency. A $3,000 first day alone does not.
    dates = np.array([0, 31], dtype=np.int32)
    offsets = np.array([0, 1, 2], dtype=np.int32)
    stops = np.array([300, 300], dtype=np.int32)
    first, duration, cost = (np.empty(64, dtype=np.int32) for _ in range(3))
    kernel(offsets, stops, dates, 2, len(first), 0, 1.0, first, duration, cost)
    assert (first == 1).all() and (duration == 2).all() and set(cost) == {49, 98}
    # Day 0 fails at equality on its first fill; the two winning days pass.
    dates = np.array([0, 1, 2], dtype=np.int32)
    offsets = np.array([0, 2, 4, 6], dtype=np.int32)
    stops = np.array([0, 900, 275, 275, 275, 275], dtype=np.int32)
    kernel(offsets, stops, dates, 3, len(first), 200000, 1.0, first, duration, cost)
    assert (duration == 2).all() and set(zip(first, cost)) == {(0, 98), (1, 49)}
    return kernel


def sweep(kernel, dates, entries, stops, case, version, mode):
    stops = np.asarray(stops, dtype=np.int32)
    assert len(stops) == len(entries) and len(stops) > 0
    offsets = np.r_[0, np.bincount(entries.day, minlength=len(dates)).cumsum()].astype(np.int32)
    first, duration, cost = (np.empty(CHAINS, dtype=np.int32) for _ in range(3))
    factor = stops.mean() / np.sqrt(np.mean(stops.astype(float) ** 2))
    rows = []
    for step in GRID:
        s = step / 100
        kernel(offsets, stops, dates, len(dates), CHAINS, FEES[case], (1 + s) / 2, first, duration, cost)
        rows.append((version, mode, case, s, s * factor, first.mean(), np.median(duration), cost.mean()))
    return rows


def needed(rows):
    return next((row for row in rows if row[5] >= 0.50 and row[7] <= 500), None)


def stop_cell(frame):
    q10, med, q90 = frame.stop.quantile([.1, .5, .9])
    floor = frame.raw.lt(20).mean()
    return f"{frame.stop.mean():.1f}/{med:g}/{q10:g}/{q90:g}/{floor:.0%}"


def main():
    days, entries = load_inputs()
    dates = (days - days[0]).days.to_numpy(dtype=np.int32)
    assert entries.version.nunique() == 8
    results = []
    with TemporaryDirectory(dir=OUT) as directory:
        kernel = bind_kernel(directory)
        for version, group in entries.groupby("version"):
            for mode, subset in (("all", group), ("first", group.drop_duplicates("day"))):
                for case in FEES:
                    rows = sweep(kernel, dates, subset, subset.stop, case, version, mode)
                    results.extend(rows)
                    be = FEES[case] / 1000 / subset.stop.mean()
                    bar = 2.73 / np.sqrt(len(subset))
                    hit = needed(rows)
                    print("gate", version, mode, case, len(subset), f"{be:.4f} {bar:.4f}",
                          hit[3:] if hit else None, flush=True)
                print("stops", version, mode, stop_cell(subset),
                      *(stop_cell(year) for _, year in subset.groupby(subset.trading_day.dt.year)), flush=True)
            before = group.loc[group.before_close]
            print("exposure", version, len(group), group.day.nunique(), group.both.sum(),
                  len(group) - len(before), before.bars_left.le(60).sum(), before.bars_left.le(15).sum(),
                  before.bars_left.le(1).sum(), before.bars_left.median(), group.raw.median(),
                  f"{group.raw.mean():.3f}", f"{group.raw.lt(20).mean():.4f}",
                  group.raw.max(),
                  group.raw.ge(198).sum(), flush=True)
            for label, subset, stops in (
                ("raw", group, group.raw),
                ("no_late", before, before.stop),
                ("last_hour_flat", before, before.stop.where(before.bars_left.gt(60), 0)),
            ):
                hit = needed(sweep(kernel, dates, subset, stops, "stress", version, "all"))
                print("sensitivity", version, label, hit[3:] if hit else None, flush=True)
    columns = "version entries case s skill pass_rate median_days cost_per_pass".split()
    output = pd.DataFrame(results, columns=columns)
    assert len(output) == 992 and not output.duplicated(columns[:4]).any()
    output.to_csv(OUT / "step3_codex.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    main()
