"""Blind Step 4 trade replay and the separately authorized look."""
import argparse
import csv
import hashlib

import numpy as np
import pandas as pd
from step2_setups import (
    HERE,
    VERSIONS,
    add_session,
    atr_rma,
    load_bars,
    prices,
    replay,
    tf_candles,
)

from cltester.data import Bars, year_path

RUNS = ("full", "sweep", "killzone", "displacement", "location")
TRADE_FIELDS = "version run side end_ts close stop filled fill entry_ts exit exit_ts".split()
LOOK_FIELDS = ("version run group n filled used mean_r mean_ticks mean_d se t "
               "share_stop share_be share_target share_other").split()
TRADES = HERE / "step4_trades.csv"
PARTNERS = HERE / "step4_partners.npz"
SEED = 20270101
FLAT = 1330
STOP, BE, TARGET, OTHER = 1, 2, 3, 4


class Tape:
    def __init__(self, bars):
        self.bars = bars
        self.minute = bars.ts.as_unit("ns").asi8 // 60_000_000_000
        self.slot = self.minute // 5
        self.last = bars.last_of_day | bars.last_of_sym
        self.views = {1: (bars.o, bars.h, bars.l, bars.c),
                      -1: (-bars.o, -bars.l, -bars.h, -bars.c)}

    def trade(self, signal, side, close, risk):
        o, h, l, c = self.views[side]
        limit = close * side
        stop, tp1, target = limit - risk, limit + risk, limit + 3 * risk
        bars = self.bars
        deadline = self.minute[signal] + 6
        for entry in range(signal + 1, min(len(bars), signal + 6)):
            if (self.minute[entry] >= deadline or self.last[entry - 1]
                    or bars.sess_minute[entry] >= FLAT):
                return None
            if l[entry] <= limit:
                fill = min(o[entry], limit)
                break
        else:
            return None

        reason = STOP
        end = entry
        if l[entry] <= stop:
            exit_price = min(fill, stop)
        else:
            reached_tp1 = False
            exit_price, reason = c[entry], OTHER
            if not self.last[entry]:
                for end in range(entry + 1, len(bars)):
                    move = reached_tp1 and stop != limit and self.slot[end] != self.slot[end - 1]
                    if bars.sess_minute[end] >= FLAT:
                        exit_price, reason = o[end], OTHER
                        break
                    if move:
                        if c[end - 1] < limit:
                            exit_price, reason = o[end], BE
                            break
                        stop = limit
                    if o[end] <= stop:
                        exit_price, reason = o[end], STOP
                        break
                    if o[end] >= target:
                        exit_price, reason = o[end], TARGET
                        break
                    if l[end] <= stop:
                        exit_price, reason = stop, STOP
                        break
                    if h[end] >= target:
                        exit_price, reason = target, TARGET
                        break
                    if self.last[end]:
                        exit_price, reason = c[end], OTHER
                        break
                    reached_tp1 |= h[end] >= tp1
        return entry, int(fill * side), end, int(exit_price * side), reason


def self_check():
    def play(rows, minutes, side=1, boundary=None):
        frame = pd.DataFrame(rows, columns=["open", "high", "low", "close"]) / 100
        frame["ts"] = pd.Timestamp("2017-01-03 10:00", tz="UTC") + pd.to_timedelta(minutes, unit="min")
        frame["trading_day"] = pd.Timestamp("2017-01-03")
        frame["sess_minute"] = 800 + np.array(minutes)
        frame["raw_symbol"] = ["A" if boundary is None or i < boundary else "B"
                               for i in range(len(frame))]
        return Tape(Bars.from_frame(frame)).trade(0, side, 100 * side, 10)

    signal = (100, 100, 100, 100)
    assert play([signal, (85, 130, 84, 120)], [0, 1]) == (1, 85, 1, 85, STOP)
    assert play([signal, (100, 130, 95, 101)], [0, 5]) == (1, 100, 1, 101, OTHER)
    assert play([signal, signal], [0, 6]) is None
    assert play([signal, signal], [0, 1], boundary=1) is None
    assert play([signal, (100, 120, 95, 101), (95, 123, 94, 99)], [0, 4, 5]) == (
        1, 100, 2, 99, OTHER)
    rows = [signal, (100, 102, 95, 100), (100, 110, 95, 99), (103, 108, 100, 101)]
    assert play(rows, [0, 1, 4, 5]) == (1, 100, 3, 103, BE)
    assert play([(-o, -l, -h, -c) for o, h, l, c in rows], [0, 1, 4, 5], -1) == (
        1, -100, 3, -103, BE)
    assert play([signal, signal, (100, 130, 90, 121)], [0, 1, 2]) == (1, 100, 2, 90, STOP)
    mean, se = estimate([1, 3], [0, 1])
    assert mean == 2 and se == 1


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, fields, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)
    tmp.replace(path)


def cached_signals(df, version, run, fingerprint, expected_bars):
    path = HERE / f"step4_replay_{version}_{run}.npz"
    if path.exists():
        with np.load(path) as saved:
            if saved["fingerprint"].item() == fingerprint:
                return saved["signals"]
    print(f"Replaying {version} {run}", flush=True)
    rows, bars = replay(df, version, remove=None if run == "full" else run)
    assert bars["avail"].equals(expected_bars["avail"])
    if run == "full":
        with (HERE / "setups_codex.csv").open(newline="") as file:
            times = bars["ts"].dt.strftime("%Y-%m-%d %H:%M").tolist()
            frozen = [r for r in csv.DictReader(file) if r["version"] == version]
            assert len(rows) == len(frozen)
            for row, baseline in zip(rows, frozen, strict=True):
                assert all(
                    str(times[value] if key.endswith("_ts") else value) == baseline[key]
                    for key, value in row.items()
                )
    signals = np.array([
        (r["end_ts"], r["side"], r["close"], r["stop"], r["roll"])
        for r in rows if r["outcome"] == "signal"
    ], dtype=np.int64).reshape(-1, 5)
    np.savez_compressed(path, fingerprint=fingerprint, signals=signals)
    return signals


def estimate(values, days):
    values = np.asarray(values)
    unique, cluster = np.unique(days, return_inverse=True)
    n, g = len(values), len(unique)
    if not n:
        return np.nan, np.nan
    mean = values.mean()
    if g < 2:
        return mean, np.nan
    score = np.bincount(cluster, weights=values - mean)
    return mean, np.sqrt(g / (g - 1) * (score @ score)) / n


def ruler(partners, days, version):
    rng = np.random.default_rng([SEED, VERSIONS.index(version), 1])
    # Uniform selection among filled partners, with the selected one left out of the benchmark.
    counts = np.isfinite(partners).sum(axis=1)
    assert (counts >= 5).all()
    n = len(counts)
    if n == 0 or len(np.unique(days)) < 2:
        return 0, 0, False
    partners = np.sort(partners, axis=1)
    totals = np.nansum(partners, axis=1)
    rows = np.arange(n)
    null_alarms = found = 0
    for _ in range(1000):
        pick = rng.integers(counts)
        fake = partners[rows, pick]
        diff = fake - (totals - fake) / (counts - 1)
        mean, se = estimate(diff, days)
        null_alarms += abs(mean) > 1.96 * se
        planted = rng.choice(n, round(n / 16), replace=False)
        diff[planted] += 4
        mean, se = estimate(diff, days)
        found += mean > 2.24 * se
    return int(null_alarms), int(found), 30 <= null_alarms <= 70 and found >= 800


def trades():
    df = add_session(load_bars("2010-06-01", "2018-01-01"))
    df = df[df["trading_day"] < "2018-01-01"].reset_index(drop=True)
    minute_bars = Bars.from_frame(df)
    tape = Tape(minute_bars)
    candles = tf_candles(df, "5m")
    _, high, low, close = prices(candles)
    atr = atr_rma(high, low, close, 14).to_numpy()
    avail, first = candles["avail"].to_numpy(), candles["first"].to_numpy()
    next_bar = np.minimum(avail + 1, len(df) - 1)
    day = minute_bars.day_id[first]
    usable = ((avail + 1 < len(df)) & (day == minute_bars.day_id[avail])
              & (day == minute_bars.day_id[next_bar]) & (minute_bars.sess_minute[next_bar] < FLAT))
    ny = pd.DatetimeIndex(candles["ts"]).tz_convert("America/New_York")
    slot = (ny.hour * 12 + ny.minute // 5).to_numpy()
    by_slot = [np.flatnonzero(usable & (slot == s) & np.isfinite(atr)) for s in range(288)]
    times = minute_bars.ts.strftime("%Y-%m-%d %H:%M").tolist()
    data_meta = [year_path(y).stat() for y in range(2010, 2018)]
    fingerprint = repr([(s.st_size, s.st_mtime_ns) for s in data_meta]) + "".join(map(digest, (
        HERE / "step2_setups.py", HERE / "setups_codex.csv", HERE.parents[2] / "cltester/data.py",
        HERE.parents[2] / "cltester/swings.py", HERE.parents[2] / "cltester/indicators.py",
        HERE.parents[2] / "cltester/config.py",
    )))
    records = []
    counts = {}
    ruler_results = {}
    for v, version in enumerate(VERSIONS):
        signals = {run: cached_signals(df, version, run, fingerprint, candles) for run in RUNS}
        excluded = {side: np.zeros(len(candles), dtype=bool) for side in (1, -1)}
        for rows in signals.values():
            for i, side, *_ in rows:
                excluded[side][i] = True
        full = {(i, side) for i, side, _, _, roll in signals["full"] if not roll and usable[i]}
        control_cache = {}
        for run, rows in signals.items():
            under_five = 0
            for i, side, limit, stop, roll in rows:
                if roll or not usable[i]:
                    continue
                risk = int(side * (limit - stop))
                assert risk > 0
                key = (i, side, risk)
                if key not in control_cache:
                    pool = by_slot[slot[i]]
                    lo, hi = np.searchsorted(day[pool], [day[i] - 60, day[i] + 61])
                    window = pool[lo:hi]
                    eligible = window[(day[window] != day[i]) & ~excluded[side][window]
                                      & (atr[window] >= 0.8 * atr[i])
                                      & (atr[window] <= 1.25 * atr[i])]
                    rng = np.random.default_rng([SEED, v, int(i), int(side == 1), risk])
                    picked = rng.choice(eligible, min(20, len(eligible)), replace=False)
                    partner_r = np.full(20, np.nan)
                    for p, j in enumerate(picked):
                        result = tape.trade(avail[j], side, close[j], risk)
                        if result is not None:
                            _, fill, _, exit_price, _ = result
                            partner_r[p] = side * (exit_price - fill) / risk
                    control_cache[key] = partner_r
                partner_r = control_cache[key]
                under_five += np.isfinite(partner_r).sum() < 5
                trade = tape.trade(avail[i], side, limit, risk)
                if trade is None:
                    fields, reason = (0, "", "", "", ""), 0
                else:
                    entry, fill, end, exit_price, reason = trade
                    fields = (1, fill, times[entry], exit_price, times[end])
                row = (version, run, side, times[avail[i]], limit, stop, *fields)
                records.append((row, partner_r, day[i], (i, side) not in full, reason, i))
            counts[version, run] = int(under_five)
        full_controls = [(p, d) for row, p, d, *_ in records
                         if row[:2] == (version, "full") and np.isfinite(p).sum() >= 5]
        control_r = np.array([p for p, _ in full_controls]).reshape(-1, 20)
        control_day = np.array([d for _, d in full_controls])
        alarms, found, passed = ruler(control_r, control_day, version)
        ruler_results[version] = (len(control_day), alarms, found, passed)
        print(f"{version} ruler: {alarms}/1000 null alarms, {found}/1000 planted detections "
              f"({'pass' if passed else 'fail'})", flush=True)

    records.sort(key=lambda rec: (*rec[0][:2], rec[0][3], rec[0][2], rec[-1]))
    rows, control, days, extra, reasons, _ = zip(*records, strict=True)
    write_csv(TRADES, TRADE_FIELDS, rows)
    np.savez_compressed(PARTNERS, trades_digest=digest(TRADES), control=control, days=days,
                        extra=extra, reasons=reasons,
                        ruler_pass=all(result[-1] for result in ruler_results.values()))
    return counts, ruler_results


def write_notes(counts, results):
    notes = [
        "# Step 4 blind replay",
        "",
        "The ruler used control trades for the full setup of each version. "
        "The null gate is 30–70 alarms and the planted gate is at least 800 detections per 1,000 trials.",
        "",
        "| Version | Matched sets | Null alarms | Planted detections | Gate |",
        "|---|---:|---:|---:|---|",
    ]
    for version, (n, alarms, found, passed) in results.items():
        notes.append(f"| {version} | {n} | {alarms}/1000 | {found}/1000 | {'Pass' if passed else 'Fail'} |")
    notes += ["", "| Version | Run | Signals with fewer than five filled controls |", "|---|---|---:|"]
    for (version, run), count in counts.items():
        notes.append(f"| {version} | {run} | {count} |")
    notes += [
        "",
        "## Interpretations",
        "",
        "- The frozen 1m trade rules take precedence over the README’s original Pine exits. "
        "The availability timestamp is the 1m bar open written as `end_ts`. The next observed minute "
        "must be in the candle’s session and before 1330. The first five clock minutes after availability "
        "are eligible for entry, with the engine’s contract and day boundaries.",
        "- For sweep removal the anchor is exactly 20 observed 5m candles before CHoCH. The original "
        "gap rule still excludes the anchor bar, the zone rule includes it, and the roll check uses its "
        "contract at availability. The killzone removal only lifts the arming gate.",
        "- Controls use the New York clock slot of the 5m candle and count trading days with discovery "
        "bars. ATR bounds are inclusive. Same-side signals in any run of the same version are excluded, "
        "including signals rejected by the session or roll rule. Controls have no sweep anchor to roll "
        "check. Same version, candle, side and risk reuse a seeded draw.",
        "- The trades CSV keeps every session-usable, roll-zero signal. Under-five sets are counted above "
        "and dropped from the ruler and look. Full membership for extras is decided by side and 5m candle "
        "before the partner cutoff. The look counts `n` and `filled` after the partner cutoff, and "
        "`used` counts the filled signals used for the estimates. An exit within one tick of C is "
        "break-even for the shares even when it also meets another exit definition.",
        "- The ruler uses every full-run set with at least five filled controls regardless of the real "
        "signal’s fill. It draws one filled partner per set, leaves it out of its own benchmark, "
        "and adds 4R to the nearest whole number to one sixteenth of the sets in the planted trials. "
        "The two-sided cutoffs are 1.96 and 2.24 standard errors, with positive detection required "
        "for the planting. The look uses a day-clustered standard error with a cluster-count correction. "
        "Ablation comparisons use the joint day scores for full minus extra.",
        "",
        "## Limits",
        "",
        "- Clock time and ATR matching can leave directional regime, contract, liquidity and news "
        "differences. Conditioning on fills and dropping thin control sets can change the sample. "
        "Gap-open price improvement and stop-first ordering can favor or penalize groups differently "
        "when their 1m ranges differ.",
        "- The replay permits overlapping trades and recycled controls. Clustering within a signal’s day "
        "cannot account for all dependence across dates caused by reused controls and shared market regimes. "
        "The ruler calibrates its specified randomized experiment only. Planting adds to returns directly "
        "and does not model an effect on fill probability.",
        "- Removing a condition can change which setups replace or cancel each other. Full versus extra "
        "is a comparison of the resulting signal populations and can reflect this path dependence.",
        "",
        "The full replays were checked against the Step 2 setup CSV, field for field. Synthetic tests "
        "cover the trade rules without using real-signal returns. The look remains sealed.",
    ]
    (HERE / "step4_notes.md").write_text("\n".join(notes) + "\n")


def look():
    with np.load(PARTNERS) as saved:
        if not saved["ruler_pass"].item():
            raise SystemExit("Ruler failed. The look remains sealed.")
        if saved["trades_digest"].item() != digest(TRADES):
            raise SystemExit("Trade records do not match the saved controls.")
        control, days, extra, reasons = (saved[k] for k in ("control", "days", "extra", "reasons"))
    frame = pd.read_csv(TRADES)
    retained = np.isfinite(control).sum(axis=1) >= 5
    out = []
    for version in VERSIONS:
        for run in RUNS:
            selected = (frame.version == version) & (frame.run == run) & retained
            if run != "full":
                selected &= extra
            used = (selected & frame.filled.eq(1)).to_numpy()
            rows = frame.loc[used]
            ticks = (rows.side * (rows["exit"] - rows.fill)).to_numpy()
            r = ticks / (rows.close - rows.stop).abs().to_numpy()
            d = r - np.nanmean(control[used], axis=1)
            trade_days = days[used]
            mean_d, se = estimate(d, trade_days)
            t = ratio(mean_d, se)
            outcome = reasons[used].copy()
            outcome[outcome == BE] = OTHER
            outcome[(rows["exit"] - rows.close).abs().to_numpy() <= 1] = BE
            out.append((version, run, "full" if run == "full" else "extra", int(selected.sum()),
                        int(frame.loc[selected, "filled"].sum()), len(d),
                        r.mean() if len(d) else np.nan, ticks.mean() if len(d) else np.nan,
                        mean_d, se, t,
                        *(np.mean(outcome == k) if len(d) else np.nan
                          for k in (STOP, BE, TARGET, OTHER))))
            if run == "full":
                full_d, full_days, full_mean = d, trade_days, mean_d
                stress = {"script": 0.245, "owner": 0.266}[version]
                if t > 2.24:
                    verdict = "MATTERS"
                elif t < -2.24:
                    verdict = "HARMS"
                elif mean_d + 2.24 * se < stress:
                    verdict = "TOO SMALL TO PAY"
                else:
                    verdict = "UNCLEAR"
                print(f"{version}: {verdict}")
            else:
                effect = full_mean - mean_d
                contrast_se = np.nan
                if len(full_d) and len(d):
                    unique, cluster = np.unique(np.r_[full_days, trade_days], return_inverse=True)
                    score = np.bincount(cluster, weights=np.r_[
                        (full_d - full_mean) / len(full_d), -(d - mean_d) / len(d),
                    ])
                    if len(unique) > 1:
                        contrast_se = np.sqrt(len(unique) / (len(unique) - 1) * (score @ score))
                statistic = ratio(effect, contrast_se)
                status = "shown" if abs(statistic) > 2.73 else "not shown"
                print(f"{version} {run}: {effect:.6g}R, SE {contrast_se:.6g}, {status}")
    write_csv(HERE / "step4_look.csv", LOOK_FIELDS,
              ([("" if isinstance(v, (float, np.floating)) and np.isnan(v) else v)
                for v in row] for row in out))


def ratio(mean, se):
    if se == 0:
        return np.copysign(np.inf, mean) if mean else np.nan
    return mean / se


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("trades", "look"))
    if parser.parse_args().mode == "trades":
        self_check()
        write_notes(*trades())
    else:
        look()


if __name__ == "__main__":
    main()
