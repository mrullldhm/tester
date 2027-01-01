"""Step 4: does the setup beat random entries of the same hour, side, stop and volatility? Spec: step4_spec.md (frozen).

    python -m studies.ict_structure_engine.step4 trades   signals and trades of all runs, ruler test, no results shown
    python -m studies.ict_structure_engine.step4 match    compare the trades with Codex's
    python -m studies.ict_structure_engine.step4 look     the one look
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from cltester.data import to_ticks
from cltester.indicators import atr_rma, in_session, tf_candles
from strategies.ict_structure_engine import CONDITIONS, replay

from .run import HERE, VERSIONS, discovery, log

FLATTEN, EXPIRE, PARTNERS, NEAR_DAYS, FEWEST = 1330, 5, 20, 60, 5
SEED = 20270104
RUNS = ("full", *CONDITIONS)
TRADES, CODEX = HERE / "step4_trades.csv", HERE / "codex" / "step4_trades.csv"
PAID_BREAK_EVEN = {"script": 0.245, "owner": 0.266}  # step 3, stress cost
STAMP = "%Y-%m-%d %H:%M"


class Market:
    """1m bars as tick arrays, plus the 5m candles."""

    def __init__(self, df: pd.DataFrame) -> None:
        self.o, self.h, self.l, self.c = (to_ticks(df[k]) for k in ("open", "high", "low", "close"))
        ns = pd.DatetimeIndex(df["ts"]).as_unit("ns").asi8
        self.ts, self.minute = pd.DatetimeIndex(df["ts"]), ns // 60_000_000_000
        self.slot, self.sess = self.minute // 5, df["sess_minute"].to_numpy()
        self.day, sym = pd.factorize(df["trading_day"])[0], pd.factorize(df["raw_symbol"])[0]
        self.last = np.ones(len(df), dtype=bool)
        self.last[:-1] = (self.day[1:] != self.day[:-1]) | (sym[1:] != sym[:-1])
        cd = tf_candles(df, "5m")
        cd = cd[cd["avail"] < len(df)].reset_index(drop=True)
        h, l, c = (to_ticks(cd[k]) for k in ("high", "low", "close"))  # noqa: E741
        self.atr = atr_rma(h, l, c, 14).to_numpy()
        self.close, self.avail = c, cd["avail"].to_numpy()
        opens = pd.DatetimeIndex(cd["ts"]).floor("5min")
        self.stamp = opens.strftime(STAMP).to_numpy()
        ny = opens.tz_convert("America/New_York")
        self.clock = np.asarray(ny.hour * 60 + ny.minute)
        self.cday = self.day[cd["first"].to_numpy()]
        next_minute = self.sess[self.avail] + 1
        self.usable = in_session(df, cd) & (next_minute < FLATTEN)


def simulate(mk: Market, bar: np.ndarray, side: np.ndarray, entry: np.ndarray, risk: np.ndarray) -> dict:
    """Spec section 1 for many independent trades side by side. bar: signal 1m bar. Prices in ticks."""
    size, n = len(bar), len(mk.o)
    C = side * entry
    stop, target, one = C - risk, C + 3 * risk, C + risk
    fill, leave = np.full(size, np.nan), np.full(size, np.nan)
    fill_bar, leave_bar = np.full(size, -1), np.full(size, -1)
    reached, moved = np.zeros(size, bool), np.zeros(size, bool)

    def view(k, j):
        up = side[k] > 0
        return (side[k] * mk.o[j], np.where(up, mk.h[j], -mk.l[j]), np.where(up, mk.l[j], -mk.h[j]), side[k] * mk.c[j])

    live = np.arange(size)
    for step in range(1, 1500):
        j = bar[live] + step
        ok = (j < n) & (leave_bar[live] < 0)
        live, j = live[ok], j[ok]
        if not len(live):
            break
        o, h, l, c = view(live, j)  # noqa: E741
        waiting = fill_bar[live] < 0
        dead = waiting & ((mk.day[j] != mk.day[bar[live]]) | mk.last[j - 1] | (mk.sess[j] >= FLATTEN)
                          | (mk.minute[j] >= mk.minute[bar[live]] + 1 + EXPIRE))
        leave_bar[live[dead]] = n  # never filled
        hit = waiting & ~dead & (l <= C[live])
        k = live[hit]
        fill[k], fill_bar[k] = np.minimum(o[hit], C[k]), j[hit]
        gone = hit & (l <= stop[live])
        out = np.full(len(live), np.nan)
        out[gone] = np.minimum(fill[live[gone]], stop[live[gone]])

        held = ~waiting
        fresh = held & (mk.slot[j] != mk.slot[j - 1]) & reached[live] & ~moved[live]
        below = fresh & (side[live] * mk.c[j - 1] < C[live])
        moved[live[fresh]] = True
        raised = live[fresh & ~below]
        stop[raised] = np.maximum(stop[raised], C[raised])
        s, t = stop[live], target[live]
        for cond, price in ((mk.sess[j] >= FLATTEN, o), (below, o), (o <= s, o), (o >= t, o), (l <= s, s), (h >= t, t)):
            take = held & cond & np.isnan(out)
            out[take] = np.asarray(price, dtype=float)[take]
        end = (held | hit) & mk.last[j] & np.isnan(out)
        out[end] = c[end]
        reached[live[held & (h >= one[live])]] = True
        done = ~np.isnan(out)
        leave[live[done]], leave_bar[live[done]] = out[done], j[done]
    filled = fill_bar >= 0
    return {"filled": filled, "fill": side * fill, "exit": side * leave, "fill_bar": fill_bar,
            "exit_bar": np.where(filled, leave_bar, -1), "ticks": leave - fill, "r": (leave - fill) / risk}


def one_run(args: tuple[str, str]) -> pd.DataFrame:
    version, run = args
    df = discovery()
    mk = Market(df)
    _, s = replay(df, version, None if run == "full" else run)
    s = s[(s["outcome"] == "signal") & ~s["roll"] & mk.usable[s["end"].to_numpy(int)]]
    at, side = s["end"].to_numpy(int), s["side"].to_numpy(int)
    close, stop = s["close"].to_numpy(int), s["stop"].to_numpy(int)
    t = simulate(mk, mk.avail[at], side, close, np.abs(close - stop))
    f = t["filled"]

    def stamp(bars: np.ndarray) -> np.ndarray:
        return np.where(bars >= 0, mk.ts[bars].strftime(STAMP), "")

    return pd.DataFrame({
        "version": version, "run": run, "side": side, "end_ts": mk.stamp[at], "close": close, "stop": stop,
        "filled": f.astype(int), "fill": pd.array(t["fill"], dtype="Int64"), "entry_ts": stamp(t["fill_bar"]),
        "exit": pd.array(t["exit"], dtype="Int64"), "exit_ts": stamp(t["exit_bar"])})


def partners(mk: Market, s: pd.DataFrame, seed: int, avoid: pd.DataFrame | None = None) -> np.ndarray:
    """r of up to PARTNERS filled random entries per signal (rows), NaN where missing. `avoid`: further signals that
    may not serve as a partner."""
    rng = np.random.default_rng(seed)
    where = pd.Series(np.arange(len(mk.stamp)), index=mk.stamp)
    at = where[s["end_ts"]].to_numpy()
    side, risk = s["side"].to_numpy(int), (s["close"] - s["stop"]).abs().to_numpy(int)
    slots = {k: np.flatnonzero((mk.clock == k) & mk.usable & ~np.isnan(mk.atr)) for k in np.unique(mk.clock[at])}
    used = s if avoid is None else pd.concat([s, avoid])
    taken = set(zip(where[used["end_ts"]], used["side"], strict=True))
    row, col, pick = [], [], []
    for i, a in enumerate(at):
        pool = slots[mk.clock[a]]
        gap = np.abs(mk.cday[pool] - mk.cday[a])
        size = mk.atr[pool] / mk.atr[a]
        pool = pool[(gap >= 1) & (gap <= NEAR_DAYS) & (size >= 0.8) & (size <= 1.25)]
        pool = np.array([p for p in pool if (p, side[i]) not in taken], dtype=int)
        chosen = rng.choice(pool, min(PARTNERS, len(pool)), replace=False) if len(pool) else pool
        row += [i] * len(chosen)
        col += range(len(chosen))
        pick += chosen.tolist()
    row, col, pick = np.array(row), np.array(col), np.array(pick)
    t = simulate(mk, mk.avail[pick], side[row], mk.close[pick], risk[row])
    out = np.full((len(s), PARTNERS), np.nan)
    out[row, col] = t["r"]
    return out


def grouped(d: np.ndarray, day: np.ndarray) -> tuple[float, float]:
    """Average and its standard error with signals of one trading day taken together."""
    mean = d.mean()
    sums = np.bincount(pd.factorize(day)[0], weights=d - mean)
    g = len(sums)
    return mean, float(np.sqrt((sums ** 2).sum() * g / (g - 1)) / len(d))


def compare(r: np.ndarray, others: np.ndarray, day: np.ndarray) -> tuple[float, float, int]:
    enough = ~np.isnan(r) & ((~np.isnan(others)).sum(axis=1) >= FEWEST)
    mean, se = grouped(r[enough] - np.nanmean(others[enough], axis=1), day[enough])
    return mean, se, int(enough.sum())


def ruler(others: np.ndarray, day: np.ndarray, seed: int) -> tuple[float, float]:
    """Shares of 1,000 fake setups that raise an alarm: without and with a planted +0.25R."""
    rng = np.random.default_rng(seed)
    full = (~np.isnan(others)).sum(axis=1) > FEWEST
    x, day = others[full], day[full]
    rows = np.arange(len(x))
    false_alarm = found = 0
    for _ in range(1000):
        pick = np.argmax(np.where(np.isnan(x), -1, rng.random(x.shape)), axis=1)
        rest = x.copy()
        rest[rows, pick] = np.nan
        fake = x[rows, pick]
        m, se, _ = compare(fake, rest, day)
        false_alarm += abs(m / se) > 1.96
        m, se, _ = compare(fake + 4 * (rng.random(len(x)) < 1 / 16), rest, day)
        found += m / se > 2.24
    return false_alarm / 1000, found / 1000


def days_of(s: pd.DataFrame, mk: Market) -> np.ndarray:
    return pd.Series(mk.cday, index=mk.stamp)[s["end_ts"]].to_numpy()


def trades() -> None:
    jobs = [(v, r) for v in VERSIONS for r in RUNS]
    with ProcessPoolExecutor(3) as pool:
        out = pd.concat(pool.map(one_run, jobs)).sort_values(["version", "run", "end_ts", "side"], ignore_index=True)
    out.to_csv(TRADES, index=False)
    print(out.groupby(["version", "run"]).agg(signals=("filled", "size"), filled=("filled", "sum")).to_string())
    mk = Market(discovery())
    for v in VERSIONS:
        s = out[(out.version == v) & (out.run == "full")]
        others = partners(mk, s, SEED)
        alarm, found = ruler(others, days_of(s, mk), SEED + 1)
        have = (~np.isnan(others)).sum(axis=1)
        print(f"{v}: partners filled {np.mean(have):.1f} on average, "
              f"{int((have < FEWEST).sum())} signals with too few; "
              f"ruler: false alarms {alarm:.1%} (3-7%), planted effect found {found:.1%} (80%+)")
    log("step4 trades", "ruler test; no result shown")


def match() -> None:
    a, b = pd.read_csv(TRADES), pd.read_csv(CODEX)
    mk = Market(discovery())  # Codex names a signal by the 1m bar that completes its candle
    a["end_ts"] = pd.Series(mk.ts[mk.avail].strftime(STAMP), index=mk.stamp)[a["end_ts"]].to_numpy()
    key = ["version", "run", "side", "end_ts"]
    m = a.merge(b, on=key, how="outer", suffixes=("_a", "_b"), indicator=True)
    print(pd.crosstab([m["version"], m["run"]], m["_merge"]).to_string())
    both = m[m["_merge"] == "both"]
    if both.empty:
        raise SystemExit("no row could be joined")
    print(m[m["_merge"] != "both"].to_string())
    for c in ("close", "stop", "filled", "fill", "entry_ts", "exit", "exit_ts"):
        x, y = both[c + "_a"], both[c + "_b"]
        bad = ~((x == y) | (x.isna() & y.isna()))
        print(f"{c}: {int(bad.sum())} differ")
        if bad.any():
            show = ["fill_a", "fill_b", "entry_ts_a", "entry_ts_b", "exit_ts_a", "exit_ts_b"]
            print(both[bad].head(4)[key + show].to_string())


def look() -> None:
    s = pd.read_csv(TRADES)
    mk = Market(discovery())
    s["r"] = s["side"] * (s["exit"] - s["fill"]) / (s["close"] - s["stop"]).abs()
    s["ticks"] = s["side"] * (s["exit"] - s["fill"])
    rows = []
    for v in VERSIONS:
        full = s[(s.version == v) & (s.run == "full")]
        known = set(zip(full["end_ts"], full["side"], strict=True))
        for run in RUNS:
            g = s[(s.version == v) & (s.run == run)]
            if run != "full":
                g = g[[k not in known for k in zip(g["end_ts"], g["side"], strict=True)]]
            others = partners(mk, g, SEED, full)
            mean, se, used = compare(g["r"].to_numpy(), others, days_of(g, mk))
            f = g[g["filled"] == 1]
            gain = f["side"] * (f["exit"] - f["close"])
            risk = (f["close"] - f["stop"]).abs()
            target, stopped, even = gain >= 3 * risk, gain <= -risk, gain.abs() <= 1
            rows.append({"version": v, "run": run, "group": "full" if run == "full" else "extra", "n": len(g),
                         "filled": len(f), "used": used, "mean_r": f["r"].mean(), "mean_ticks": f["ticks"].mean(),
                         "partner_r": np.nanmean(others), "mean_d": mean, "se": se, "t": mean / se,
                         "share_stop": stopped.mean(), "share_be": (even & ~stopped & ~target).mean(),
                         "share_target": target.mean(), "share_other": (~even & ~stopped & ~target).mean()})
    out = pd.DataFrame(rows)
    out.round(4).to_csv(HERE / "step4_look.csv", index=False)
    print(out.round(3).to_string(index=False))
    for v in VERSIONS:
        g = out[out.version == v].set_index("run")
        m, se = g.loc["full", "mean_d"], g.loc["full", "se"]
        top = m + 2.24 * se
        word = ("MATTERS" if m > 2.24 * se else "HARMS" if m < -2.24 * se
                else "TOO SMALL TO PAY" if top < PAID_BREAK_EVEN[v] else "UNCLEAR")
        print(f"\n{v}: {m:+.3f} R, range {m - 2.24 * se:+.3f} to {top:+.3f} -> {word}")
        for c in CONDITIONS:
            diff, e = m - g.loc[c, "mean_d"], np.hypot(se, g.loc[c, "se"])
            print(f"  {c}: value {diff:+.3f} R, {diff / e:+.2f} standard errors -> "
                  f"{'counts' if abs(diff / e) > 2.73 else 'not shown'}")
    log("step4 look", "the one look")


if __name__ == "__main__":
    {"trades": trades, "match": match, "look": look}[sys.argv[1]]()
