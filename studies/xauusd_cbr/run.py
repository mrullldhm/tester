"""Paired gold-only CBR confirmation study. Run from the repository root."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.swings import LOW, UNKNOWN, Candles, detect
from strategies.cbr import EXPIRE_BARS, EXTENSIONS, _extension

SECOND, MINUTE, HOUR = 1000, 60_000, 3_600_000
FEE = 50  # 0.050 USD per ounce
STARTS = (5, 12)


class MissingMinuteCoverage(ValueError):
    pass


def candles(ticks, step):
    bars = ticks.groupby(ticks["ms"] // step * step)["bid"].agg(o="first", h="max", l="min", c="last")
    index = np.arange(len(bars))
    prices = [bars[key].to_numpy() for key in "ohlc"]
    return Candles(
        pd.to_datetime(bars.index, unit="ms", utc=True), *prices, np.full(len(bars), UNKNOWN), index, index, index
    )


def type3(cd):
    # Match CBR's first close beyond each broken swing, using state known at that close.
    _, state = detect(cd)
    sh, sh_i, sl, low_i, prior_i, newest = (
        np.r_[-1, state[key][:-1]] for key in ("sh_price", "sh_candle", "sl_price", "sl_candle", "sl2_candle", "newest")
    )
    crossed = np.flatnonzero((sh_i >= 0) & (cd.c > sh))
    _, first = np.unique(sh_i[crossed], return_index=True)
    signals = crossed[first]
    take = (newest[signals] == LOW) & (prior_i[signals] >= 0) & (sl[signals] < cd.l[prior_i[signals]])
    signals = signals[take]
    return signals, low_i[signals], sh[signals]


def confirmations(cd):
    times = cd.ts.as_unit("ms").asi8
    step = 5 * SECOND
    signal, _, level = type3(cd)
    valid = signal + 1 < len(times)
    signal, level = signal[valid], level[valid]
    held = (times[signal + 1] == times[signal] + step) & (cd.c[signal + 1] > level)
    return times[signal[held]], times[signal[held]] + 2 * step


def simulate(ms, entry_quote, exit_quote, active, expiry, cancel, limit, stop, target):
    if active is None:
        return "no_confirmation", None, None, None, 0.0
    if cancel < len(ms) and ms[cancel] < active:
        return "target_before_entry", None, None, None, 0.0
    start = np.searchsorted(ms, active)
    end = min(cancel, np.searchsorted(ms, expiry))
    touches = np.flatnonzero(entry_quote[start:end] <= limit)
    if not len(touches):
        status = "target_before_entry" if cancel < len(ms) and ms[cancel] < expiry else "untouched"
        return status, None, None, None, 0.0
    fill = start + touches[0]
    exits = np.flatnonzero((exit_quote[fill:] <= stop) | (exit_quote[fill:] >= target))
    end = fill + exits[0] if len(exits) else len(ms) - 1
    status = ("target" if exit_quote[end] >= target else "stop") if len(exits) else "time"
    price = target if status == "target" else exit_quote[end]
    return status, int(ms[fill]), int(ms[end]), int(price), (price - limit - FEE) / (limit - stop)


def session(ticks, day, hour):
    start = day.value // 1_000_000 + hour * HOUR
    end = start + HOUR
    ticks = ticks[ticks["ms"].between(start - HOUR, end + HOUR - 1)]
    ms, bid, ask = (ticks[key].to_numpy() for key in ("ms", "bid", "ask"))
    one = candles(ticks, MINUTE)
    five = candles(ticks, 5 * SECOND)
    minute_times = one.ts.as_unit("ms").asi8
    if not np.array_equal(minute_times, np.arange(start - HOUR, end + HOUR, MINUTE)):
        missing = 180 - len(minute_times)
        raise MissingMinuteCoverage(f"{missing} missing one-minute bars")

    for side in (1, -1):
        cd, fine = (one, five) if side == 1 else (one.mirrored(), five.mirrored())
        entry_quote, exit_quote = (ask, bid) if side == 1 else (-bid, -ask)
        fine_start, fine_end = confirmations(fine)
        signals, lows, _ = type3(cd)
        for i, low in zip(signals, lows, strict=True):
            if not start <= minute_times[i] < end:
                continue
            origin = _extension(cd.h, cd.l, cd.c, low, 0, *EXTENSIONS["e20"])
            if origin < 0:
                continue
            stop = cd.l[low]
            limit = (stop + cd.h[low : i + 1].max()) // 2
            target = (stop + cd.h[origin]) // 2
            if not stop < limit < target:
                continue
            signal = int(minute_times[i] + MINUTE)
            expiry = signal + EXPIRE_BARS * MINUTE
            first_tick = np.searchsorted(ms, signal)
            last_tick = np.searchsorted(ms, expiry)
            target_hits = np.flatnonzero(exit_quote[first_tick:last_tick] >= target)
            cancel = first_tick + target_hits[0] if len(target_hits) else len(ms)
            j = np.searchsorted(fine_start, signal)
            confirm = int(fine_end[j]) if j < len(fine_end) and fine_end[j] < expiry else None
            row = dict(
                session=f"{day.date()} {hour:02d}:00",
                side=side,
                signal_ms=signal,
                origin_ms=int(minute_times[origin]),
                swing_ms=int(minute_times[low]),
                limit=side * limit / 1000,
                stop=side * stop / 1000,
                target=side * target / 1000,
                confirm_ms=confirm,
            )
            for arm, active in (("baseline", signal), ("variant", confirm)):
                status, fill, exit_time, price, net_r = simulate(
                    ms, entry_quote, exit_quote, active, expiry, cancel, limit, stop, target
                )
                row.update(
                    {
                        f"{arm}_status": status,
                        f"{arm}_fill_ms": fill,
                        f"{arm}_exit_ms": exit_time,
                        f"{arm}_r": net_r,
                        f"{arm}_exit": side * price / 1000 if price is not None else None,
                    }
                )
            yield row


def self_check():
    ms = np.arange(4)
    entry = np.array([1010, 1000, 1020, 990])
    exit_quote = np.array([1000, 990, 1010, 980])
    args = (ms, entry, exit_quote)
    assert simulate(*args, 0, 4, 4, 1000, 900, 1100) == ("time", 1, 3, 980, -0.7)
    assert simulate(*args, 2, 3, 4, 1000, 900, 1100)[0] == "untouched"
    assert simulate(*args, 2, 4, 1, 1000, 900, 1100)[0] == "target_before_entry"
    assert simulate(*args, 0, 4, 4, 1000, 995, 1100) == ("stop", 1, 1, 990, -12.0)


def report(rows, session_names):
    for arm in ("baseline", "variant"):
        filled = rows[f"{arm}_fill_ms"].notna()
        values = rows[f"{arm}_r"]
        print(
            arm,
            "fills",
            filled.sum(),
            "total R",
            round(values.sum(), 4),
            "R/setup",
            round(values.mean(), 4),
            "R/fill",
            round(values[filled].mean(), 4),
            "statuses",
            rows[f"{arm}_status"].value_counts().to_dict(),
        )
    paired = rows.assign(delta=rows.variant_r - rows.baseline_r)
    blocks = paired.groupby("session").delta.agg(["sum", "size"]).reindex(session_names, fill_value=0)
    draws = np.random.default_rng(2026).integers(0, len(blocks), (10_000, len(blocks)))
    totals = blocks.to_numpy()[draws].sum(axis=1)
    interval = np.quantile(totals[totals[:, 1] > 0, 0] / totals[totals[:, 1] > 0, 1], [0.025, 0.975])
    both = rows.baseline_fill_ms.notna() & rows.variant_fill_ms.notna()
    print(
        "opportunities",
        len(rows),
        "sessions",
        len(blocks),
        "delta R/setup",
        paired.delta.mean(),
        "95% session bootstrap",
        interval,
    )
    print(
        "confirmations",
        rows.confirm_ms.count(),
        "both filled",
        both.sum(),
        "baseline only",
        (rows.baseline_fill_ms.notna() & ~both).sum(),
        "variant only",
        (rows.variant_fill_ms.notna() & ~both).sum(),
    )
    print(
        "median confirmation seconds",
        ((rows.confirm_ms - rows.signal_ms) / SECOND).median(),
        "median paired fill delay seconds",
        ((rows.loc[both, "variant_fill_ms"] - rows.loc[both, "baseline_fill_ms"]) / SECOND).median(),
    )


def read_week(path):
    ticks = pd.read_csv(path, usecols=["timestamp", "bid", "ask"])
    ts = pd.to_datetime(ticks.pop("timestamp"), utc=True, format="ISO8601")
    ticks["ms"] = ts.dt.as_unit("ms").astype("int64")
    if not ticks.ms.is_monotonic_increasing or not (ticks.ask >= ticks.bid).all():
        raise ValueError(f"{path}: quotes must be ordered with ask >= bid")
    for col in ("bid", "ask"):
        ticks[col] = np.rint(ticks[col] * 1000).astype(np.int64)
    return ticks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weeks", nargs="+", type=Path)
    parser.add_argument("--start", default="2025-08-11", help="first date, inclusive")
    parser.add_argument("--end", default="2025-08-22", help="last date, inclusive")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    self_check()
    days = pd.bdate_range(args.start, args.end, tz="UTC")
    day_ms = 24 * HOUR
    wanted = dict(zip(days.as_unit("ms").asi8 // day_ms, days, strict=True))
    seen, names, opportunities = set(), [], []
    for path in args.weeks:
        ticks = read_week(path)
        for key, quotes in ticks.groupby(ticks.ms // day_ms):
            if key not in wanted:
                continue
            if key in seen:
                raise ValueError(f"duplicate date across archives: {wanted[key].date()}")
            seen.add(key)
            day = wanted[key]
            for hour in STARTS:
                name = f"{day.date()} {hour:02d}:00"
                try:
                    opportunities.extend(session(quotes, day, hour))
                except MissingMinuteCoverage as error:
                    print(f"Excluded {name} UTC: {error}")
                    continue
                names.append(name)
    for key in sorted(wanted.keys() - seen):
        print(f"Excluded both windows for {wanted[key].date()}: no quotes on that date")
    print(f"Full minute coverage in {len(names)} of {len(days) * len(STARTS)} scheduled windows")
    rows = pd.DataFrame(opportunities).sort_values("signal_ms", kind="stable")
    report(rows, names)
    for col in rows.filter(regex="_ms$"):
        rows[col.removesuffix("_ms") + "_utc"] = pd.to_datetime(rows.pop(col), unit="ms", utc=True)
    rows.to_csv(args.out, index=False)


if __name__ == "__main__":
    main()
