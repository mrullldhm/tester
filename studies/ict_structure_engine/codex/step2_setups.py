"""Replay the Pine setup engine and the owner swing variant on the discovery bars."""
import csv
import sys
from collections import Counter
from dataclasses import dataclass
from math import floor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from cltester.data import add_session, load_bars, to_ticks
from cltester.indicators import atr_rma, tf_candles, true_range
from cltester.swings import swing_state

SIDES = (1, -1)
VERSIONS = ("owner", "script")
OUTCOMES = ("signal", "location", "expired", "opposite", "broken", "replaced", "open")
FIELDS = "version side sweep_ts arm_ts kind top btm end_ts outcome close stop roll".split()


def prices(candles):
    return tuple(to_ticks(candles[col]) for col in ("open", "high", "low", "close"))


def pivots(high, low, length, *, carry=False):
    result = []
    for values in (high, -low):
        idx = np.full(len(values), -1, dtype=int)
        for i in range(length, len(values) - length):
            v = values[i]
            if v >= values[i-length:i].max() and v > values[i+1:i+length+1].max():
                idx[i + length] = i
        result.append(np.maximum.accumulate(idx) if carry else idx)
    return np.column_stack(result)


def owner_pivots(df, avail, first, ts):
    state = swing_state(df, "5m").iloc[avail]
    indices = np.column_stack([ts.get_indexer(state[f"5m_{col}_ts"]) for col in ("sh", "sl")])
    higher = swing_state(df, "4h")[["4h_sh", "4h_sl"]].to_numpy()
    bounds = np.full((len(first), 2), np.nan)
    valid = first > 0
    bounds[valid] = np.rint(higher[first[valid] - 1] * 100)
    return indices, bounds


def script_bounds(df, first):
    higher = tf_candles(df, "4h")
    _, high, low, _ = prices(higher)
    day = pd.factorize(df["trading_day"])[0]
    block = day * 10 + df["sess_minute"].to_numpy() // 240
    prior = np.searchsorted(block[higher["first"].to_numpy()], block[first]) - 1
    confirmed = pivots(high, low, 5, carry=True)
    bounds = np.full((len(first), 2), np.nan)
    for j, values in enumerate((high, low)):
        valid = np.flatnonzero(prior >= 0)
        idx = confirmed[prior[valid], j]
        known = idx >= 0
        bounds[valid[known], j] = values[idx[known]]
    return bounds


def previous_levels(df, first):
    levels = pd.DataFrame({"high": to_ticks(df["high"]), "low": to_ticks(df["low"])})
    day = df["trading_day"]
    week = day - pd.to_timedelta(day.dt.dayofweek, unit="D")
    result = []
    for period in (day, week):
        extrema = levels.groupby(period).agg({"high": "max", "low": "min"}).shift()
        result.append(extrema.reindex(period.iloc[first]).to_numpy())
    return result


class Structure:
    def __init__(self):
        self.current = [-1, -1]
        self.taken = [set(), set()]
        self.trend = 0

    def step(self, indices, high, low, close):
        self.current = indices
        hi, lo = indices
        up = hi >= 0 and hi not in self.taken[0] and close > high[hi]
        down = lo >= 0 and lo not in self.taken[1] and close < low[lo]
        if up:
            self.taken[0].add(hi)
        if down:
            self.taken[1].add(lo)
        if not (up or down):
            return 0
        side = 1 if up else -1
        event = 2 * side if self.trend == -side else side
        self.trend = side
        return event


@dataclass(eq=False)
class Zone:
    side: int
    born: int
    top: float
    btm: float
    touched: bool = False
    breaker: bool = False
    alive: bool = True

    def overlaps(self, high, low):
        return low <= self.top and high >= self.btm


def trim(zones, side, cap):
    same_side = [z for z in zones if z.side == side]
    for zone in same_side[:-cap]:
        zone.alive = False
        zones.remove(zone)


def make_ob(i, side, pivot, o, h, l, c, atr, obs):
    first = max(0, i - max(1, min(i - pivot, 300)))
    extreme = l if side == 1 else h
    wick = h if side == 1 else l
    window = extreme[first:i][::-1]
    offset = (window.argmin() if side == 1 else window.argmax())
    x = i - 1 - offset
    src = next((j for j in range(x, max(first, x - 2) - 1, -1)
                if side * (c[j] - o[j]) < 0), None)
    if src is None:
        return
    distal = extreme[x]
    proximal = o[src]  # Opposite-color candle's body edge.
    if abs(proximal - distal) < 0.1 * atr:
        proximal = wick[src]
    if abs(proximal - distal) > 1.5 * atr:
        proximal = distal + side * 1.5 * atr
    top, btm = max(proximal, distal), min(proximal, distal)
    if top - btm < 1 or any(
        min(top, z.top) - max(btm, z.btm) > 0.5 * min(top - btm, z.top - z.btm)
        for z in obs if z.side == side and not z.touched and not z.breaker
    ):
        return
    away = side * (extreme[x + 1:i + 1] - proximal) > 0
    touched = bool(away.any() and not away[away.argmax():].all())
    zone = Zone(side, i, top, btm, touched=touched)
    obs.append(zone)
    trim(obs, side, 4)
    return zone


def gap_flags(h, l, c, atr):
    result = np.zeros((len(c), 2), dtype=bool)
    up = l[2:] - h[:-2]
    down = l[:-2] - h[2:]
    result[2:, 0] = (up > 0) & (c[1:-1] > h[:-2]) & (up >= 0.2 * atr[2:])
    result[2:, 1] = (down > 0) & (c[1:-1] < l[:-2]) & (down >= 0.2 * atr[2:])
    return result


def replay(df, version, *, remove=None):
    bars = tf_candles(df, "5m")
    if bars.empty:
        return [], bars
    o, h, l, c = prices(bars)
    first, avail = bars["first"].to_numpy(), bars["avail"].to_numpy()
    ts = pd.DatetimeIndex(bars["ts"])
    bars["ts"] = ts.floor("5min")
    if version == "script":
        external = pivots(h, l, 10, carry=True)
        internal = pivots(h, l, 3, carry=True)
        liquidity = pivots(h, l, 5)
        bounds = script_bounds(df, first)
    else:
        external, bounds = owner_pivots(df, avail, first, ts)
        internal = None
        liquidity = external

    zone_atr = atr_rma(h, l, c, 50).fillna(true_range(h, l, c)).to_numpy()
    risk_atr = atr_rma(h, l, c, 14).to_numpy()
    gaps = gap_flags(h, l, c, zone_atr)
    ny = pd.DatetimeIndex(bars["ts"]).tz_convert("America/New_York")
    minute = ny.hour * 60 + ny.minute
    killzone = np.select([minute >= 1200, (120 <= minute) & (minute < 300),
                          (420 <= minute) & (minute < 600), (810 <= minute) & (minute < 960)],
                         [1, 2, 3, 4])
    previous_day, previous_week = previous_levels(df, first)
    day = bars["day"]
    week = day - pd.to_timedelta(day.dt.dayofweek, unit="D")
    period_changes = {"day": day.ne(day.shift()).to_numpy(),
                      "week": week.ne(week.shift()).to_numpy()}
    symbols = pd.factorize(df["raw_symbol"])[0][avail]
    ext, intr = Structure(), Structure()
    pools = [[], []]
    keys = [{}, {}]
    sweep = [-100, -100]
    spent = [-1, -1]
    newest_pool = [-1, -1]
    last_gap = [-100, -100]
    last_kz = 0
    obs, fvgs, rows = [], [], []
    waiting = None
    row = None

    for i, (high, low, close) in enumerate(zip(h.tolist(), l.tolist(), c.tolist(), strict=True)):
        kz = killzone[i]
        if kz != last_kz and last_kz:
            keys[0][last_kz], keys[1][last_kz] = session_high, session_low
        if kz and kz == last_kz:
            session_high, session_low = max(session_high, high), min(session_low, low)
        else:
            session_high, session_low = high, low
        last_kz = kz

        for j, side in enumerate(SIDES):
            for name, prior in (("day", previous_day), ("week", previous_week)):
                level = prior[i, j]
                # Periods roll by trading-day identity even when extrema are unchanged.
                if period_changes[name][i] and np.isfinite(level):
                    keys[j][name] = level
            wick = high if side == 1 else low
            for name, level in list(keys[j].items()):
                if side * (wick - level) > 0:
                    del keys[j][name]
                    if side * (close - level) < 0:
                        sweep[1 - j] = i
            pool = pools[j]
            for p in range(len(pool) - 1, -1, -1):
                level = pool[p]
                if side * (wick - level) > 0:
                    pool.pop(p)
                    if side * (close - level) < 0:
                        sweep[1 - j] = i
            pivot = liquidity[i, j]
            if pivot > newest_pool[j]:
                newest_pool[j] = pivot
                level = h[pivot] if side == 1 else l[pivot]
                for p, price in enumerate(pool):
                    if abs(price - level) <= 0.1 * zone_atr[i]:
                        pool[p] = side * max(side * price, side * level)
                        break
                else:
                    pool.append(level)
                    if len(pool) > 6:
                        pool.pop(0)

        ext_event = ext.step(external[i], h, l, close)
        int_event = intr.step(internal[i], h, l, close) if internal is not None else 0
        choch = (2 in (ext_event, int_event), -2 in (ext_event, int_event))

        entered = False
        for z in obs[:]:
            distal = z.btm if z.side == 1 else z.top
            if z.side * (close - distal) < 0:
                if z.breaker:
                    z.alive = False
                    obs.remove(z)
                else:
                    z.side = -z.side
                    z.breaker = True
                    z.touched = False
                    z.born = i
            elif not z.touched and z.overlaps(high, low):
                z.touched = True
                if z is waiting:
                    entered = True
        for side in SIDES:
            trim(obs, side, 4)
        new_ob = None
        if ext_event:
            j = int(ext_event < 0)
            new_ob = make_ob(i, SIDES[j], ext.current[j], o, h, l, c, zone_atr[i], obs)

        for z in fvgs[:]:
            if not z.touched and z.overlaps(high, low):
                z.touched = True
                if z is waiting:
                    entered = close >= z.btm if z.side == 1 else close <= z.top
            filled = low <= z.btm if z.side == 1 else high >= z.top
            if filled:
                z.alive = False
                fvgs.remove(z)
            elif z.side == 1:
                z.top = min(z.top, low)
            else:
                z.btm = max(z.btm, high)
        for j, side in enumerate(SIDES):
            if gaps[i, j]:
                last_gap[j] = i
                top, btm = (low, h[i - 2]) if side == 1 else (l[i - 2], high)
                fvgs.append(Zone(side, i, top, btm))
                trim(fvgs, side, 5)

        if waiting is not None:
            side = waiting.side
            outcome = None
            if i - row["arm_ts"] > 30:
                outcome = "expired"
            elif choch[int(side == 1)]:
                outcome = "opposite"
            elif entered:
                upper, lower = bounds[i]
                outcome = "location"
                if remove == "location" or (upper > lower and side * (2 * close - upper - lower) < 0):
                    outcome = "signal"
                    wick = low if side == 1 else high
                    atr = risk_atr[i]
                    stop = side * floor(min(side * wick - 0.25 * atr,
                                            side * close - 0.5 * atr) + 1e-9)
                    row.update(close=close, stop=stop,
                               roll=int(symbols[i] != symbols[row["sweep_ts"]]))
            elif not waiting.alive or waiting.breaker or waiting.touched:
                outcome = "broken"
            if outcome:
                row.update(end_ts=i, outcome=outcome)
                waiting = None

        if i < 50 or (not kz and remove != "killzone") or choch[0] == choch[1]:
            continue
        j = int(choch[1])
        side = SIDES[j]
        since = i - 20 if remove == "sweep" else sweep[j]
        if remove != "sweep" and (i - since > 20 or since == spent[j]):
            continue
        if remove != "displacement" and last_gap[j] < min(i, since + 1):
            continue
        zone = next((z for z in reversed(fvgs)
                     if z.side == side and not z.touched and z.born >= since), None)
        if zone is None and new_ob and new_ob.side == side and not new_ob.touched:
            zone = new_ob
        if zone is not None:
            if waiting is not None:
                row.update(end_ts=i, outcome="replaced")
            waiting = zone
            if remove != "sweep":
                spent[j] = since
            row = dict(version=version, side=side, sweep_ts=since, arm_ts=i,
                       kind="OB" if zone is new_ob else "FVG", top=f"{zone.top:.4f}",
                       btm=f"{zone.btm:.4f}", end_ts=i, outcome="open", close="", stop="", roll=0)
            rows.append(row)
    if waiting is not None:
        row["end_ts"] = len(bars) - 1
    return rows, bars


def verify_prefixes(df, results):
    bars = results["script"][1]
    avail = bars["avail"].to_numpy()
    first = bars["first"].to_numpy()
    last = bars["last"].to_numpy()
    day = df["trading_day"].to_numpy()
    # Cut after arming, around a delayed signal, and well into the sample.
    cuts = {int(len(df) * share) for share in (0.1, 0.5, 0.8)}
    for rows, _ in results.values():
        if rows:
            cuts.add(int(avail[rows[0]["arm_ts"]]) + 1)
        delayed = next((row["end_ts"] for row in rows if row["outcome"] == "signal"
                        and day[avail[row["end_ts"]]] != day[first[row["end_ts"]]]), None)
        if delayed is not None:
            cuts.update((int(last[delayed]) + 1, int(avail[delayed]) + 1))
    for cut in sorted(cuts):
        done = int(np.searchsorted(avail, cut))
        summaries = []
        for version, (full, _) in results.items():
            expected = []
            for row in full:
                if row["arm_ts"] >= done:
                    break
                if row["end_ts"] >= done or row["outcome"] == "open":
                    row = dict(row, end_ts=done - 1, outcome="open", close="", stop="", roll=0)
                expected.append(row)
            actual, candles = replay(df.iloc[:cut], version)
            assert len(candles) == done
            assert actual == expected, (version, df["ts"].iloc[cut - 1])
            summaries.append(f"{version}={len(actual)}")
        print(f"Prefix through {df['ts'].iloc[cut - 1]:%Y-%m-%d %H:%M} UTC: "
              + ", ".join(summaries), flush=True)


def main():
    df = add_session(load_bars("2010-06-01", "2018-01-01"))
    df = df[df["trading_day"] < "2018-01-01"].reset_index(drop=True)
    results = {}
    output = []
    counts = Counter()
    special = Counter()
    for version in VERSIONS:
        rows, bars = replay(df, version)
        results[version] = rows, bars
        times = bars["ts"].dt.strftime("%Y-%m-%d %H:%M").tolist()
        for row in rows:
            assert row["sweep_ts"] <= row["arm_ts"] <= row["end_ts"]
            counts[version, times[row["arm_ts"]][:4], row["outcome"]] += 1
            if row["outcome"] == "signal":
                signal = bars.iloc[row["end_ts"]]
                special[version, "roll"] += row["roll"]
                special[version, "next_session"] += int(df["trading_day"].iat[signal["avail"]] != signal["day"])
                assert row["side"] * (row["close"] - row["stop"]) > 0
            output.append(dict(row, **{key: times[row[key]] for key in ("sweep_ts", "arm_ts", "end_ts")}))
        print(f"{version}: {len(rows)} setups", flush=True)
    assert output == sorted(output, key=lambda row: (row["version"], row["arm_ts"]))
    assert len(output) == len({(row["version"], row["arm_ts"]) for row in output})
    with (HERE / "setups_codex.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    for version in VERSIONS:
        for year in sorted({year for ver, year, _ in counts if ver == version}):
            print("| " + " | ".join([version, year] + [
                str(counts[version, year, outcome]) for outcome in OUTCOMES]) + " |")
    print(dict(special), flush=True)
    if "--check" in sys.argv[1:]:
        verify_prefixes(df, results)


if __name__ == "__main__":
    main()
