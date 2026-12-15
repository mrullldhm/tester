"""Compare the three first-15-minute continuation interpretations on XAUUSD."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from studies.xauusd_cbr.run import HOUR, MINUTE, candles, read_week, self_check, simulate, type3

START = "2025-09-01"
END = "2025-12-31"
ARMS = ("wick_only", "entry_only", "both")


def opportunity(quotes, day):
    ms, bid, ask = (quotes[key].to_numpy() for key in ("ms", "bid", "ask"))
    bars = candles(quotes, MINUTE)
    times = bars.ts.as_unit("ms").asi8
    start = day.value // 1_000_000 + HOUR
    side = int(np.sign(bars.c[59] - bars.o[0]))
    if side == 0:
        return None
    cd = bars if side == 1 else bars.mirrored()
    entry_quote, exit_quote = (ask, bid) if side == 1 else (-bid, -ask)
    stop = cd.l[:60].min() - 1
    signals, lows, _ = type3(cd)

    for i, swing in zip(signals, lows, strict=True):
        if not 60 < i < 120 or not 60 <= swing < i:
            continue
        wick = 60 + int(np.argmin(cd.l[60 : i + 1]))
        if wick == i or cd.l[swing] != cd.l[wick] or not stop < cd.l[wick] < cd.o[60]:
            continue
        if cd.l[wick] > cd.c[59]:
            continue
        limit = (cd.l[swing] + cd.h[swing : i + 1].max()) // 2
        if limit <= stop:
            continue

        cutoff = start + 15 * MINUTE
        signal = int(times[i] + MINUTE)
        expiry = signal + 15 * MINUTE
        target = limit + 2 * (limit - stop)
        begin = np.searchsorted(ms, signal)
        end = np.searchsorted(ms, expiry)
        target_hits = np.flatnonzero(exit_quote[begin:end] >= target)
        cancel = begin + target_hits[0] if len(target_hits) else len(ms)
        early_wick = times[wick] < cutoff
        row = dict(
            day=str(day.date()),
            side=side,
            signal_ms=signal,
            wick_ms=int(times[wick]),
            early_wick=early_wick,
            limit=float(side * limit / 1000),
            stop=float(side * stop / 1000),
            target=float(side * target / 1000),
        )
        for arm, needs_wick, needs_entry in (
            ("wick_only", True, False),
            ("entry_only", False, True),
            ("both", True, True),
        ):
            if needs_wick and not early_wick:
                outcome = ("wick_cutoff", None, None, None, 0.0)
            elif needs_entry and signal >= cutoff:
                outcome = ("entry_cutoff", None, None, None, 0.0)
            else:
                outcome = simulate(
                    ms,
                    entry_quote,
                    exit_quote,
                    signal,
                    min(expiry, cutoff) if needs_entry else expiry,
                    cancel,
                    limit,
                    stop,
                    target,
                )
            status, fill, exit_time, price, result = outcome
            row.update(
                {
                    f"{arm}_status": status,
                    f"{arm}_fill_ms": fill,
                    f"{arm}_exit_ms": exit_time,
                    f"{arm}_exit": float(side * price / 1000) if price is not None else None,
                    f"{arm}_r": result,
                }
            )
        return row
    return None


def score(rows, complete):
    for field in ("fill_ms", "exit_ms", "r"):
        assert (rows[f"entry_only_{field}"].fillna(-1) == rows[f"both_{field}"].fillna(-1)).all(), (
            f"entry-only and both disagree on {field}"
        )
    for arm in ARMS:
        filled = rows[f"{arm}_fill_ms"].notna()
        values = rows[f"{arm}_r"]
        print(
            arm,
            "fills",
            filled.sum(),
            "net R",
            values.sum(),
            "R/setup",
            values.mean(),
            "R/fill",
            values[filled].mean(),
            rows[f"{arm}_status"].value_counts().to_dict(),
        )
    paired = rows.assign(delta=rows.wick_only_r - rows.entry_only_r)
    blocks = (
        paired.assign(setups=1).set_index("day")[["wick_only_r", "delta", "setups"]].reindex(complete, fill_value=0)
    )
    draws = np.random.default_rng(2026).integers(0, len(blocks), (10_000, len(blocks)))
    totals = blocks.to_numpy()[draws].sum(axis=1)
    totals = totals[totals[:, 2] > 0]
    intervals = np.quantile(totals[:, :2] / totals[:, 2, None], [0.025, 0.975], axis=0)
    print("wick-only R/setup 95% session bootstrap", intervals[:, 0])
    print(
        "wick minus entry R/setup",
        paired.delta.mean(),
        "95% session bootstrap",
        intervals[:, 1],
    )
    late = rows.wick_only_fill_ms.notna() & rows.entry_only_fill_ms.isna()
    print("additional later fills", late.sum(), "net R", rows.loc[late, "wick_only_r"].sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weeks", nargs="+", type=Path)
    parser.add_argument("--start", default=START, help="first date, inclusive")
    parser.add_argument("--end", default=END, help="last date, inclusive")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    self_check()

    days = pd.bdate_range(args.start, args.end, tz="UTC")
    day_ms = 24 * HOUR
    wanted = dict(zip(days.as_unit("ms").asi8 // day_ms, days, strict=True))
    seen, complete, results = set(), [], []
    for path in args.weeks:
        ticks = read_week(path)
        for key, quotes in ticks.groupby(ticks.ms // day_ms):
            if key not in wanted:
                continue
            day = wanted[key]
            if key in seen:
                raise ValueError(f"duplicate archive date: {day.date()}")
            seen.add(key)
            sample = quotes[quotes.ms < key * day_ms + 3 * HOUR]
            if (sample.ms // MINUTE).nunique() != 180:
                print(f"Excluded {day.date()}: incomplete minute coverage")
                continue
            complete.append(str(day.date()))
            result = opportunity(sample, day)
            if result is not None:
                results.append(result)
    for key in sorted(wanted.keys() - seen):
        print(f"Excluded {wanted[key].date()}: no quotes")
    rows = pd.DataFrame(results)
    print(f"Complete sessions: {len(complete)}/{len(days)}. Common eligible setups: {len(rows)}.")
    score(rows, complete)
    for col in rows.filter(regex="_ms$"):
        rows[col.removesuffix("_ms") + "_utc"] = pd.to_datetime(rows.pop(col), unit="ms", utc=True)
    rows.to_csv(args.out, index=False)


if __name__ == "__main__":
    main()
