# ruff: noqa: E501
"""Round 3: the four cases plus the owner's swing. Spec: docs/studies/four_cases/README.md. Dev only.

    PYTHONPATH=. .venv/bin/python -m studies.four_cases.claude.swings
"""

from multiprocessing import get_context

import numpy as np
import pandas as pd

from cltester.config import TICK
from cltester.data import load_period, to_ticks
from cltester.swings import swing_state
from studies.hl_nesting.claude.run import FLAT, bh, clustered, erfc, sqrt

from .run import CHAINS, MIN, OUT, Tape

NAMES = ["taken now", "still above", "old"]
COINS = 4
KEYS = ["part", "tf", "k", "cls", "exit"]


def swing_levels(df, tf, cd, i, side):
    """Per parent row i: frozen swing price in side space, its candle row, and whether a later candle had already broken it."""
    st = swing_state(df, tf)
    col = f"{tf}_{'sh' if side == 1 else 'sl'}"
    first = cd[3]
    before = first[i] - 1
    raw = st[col].to_numpy()[before]
    ts = pd.DatetimeIndex(st[f"{col}_ts"]).as_unit("ns").asi8[before]
    ok = np.isfinite(raw)
    level = np.where(ok, np.round(np.nan_to_num(raw) / TICK), 0).astype(np.int64) * side
    bar = np.searchsorted(pd.DatetimeIndex(df["ts"]).as_unit("ns").asi8, ts)
    row = np.where(ok, np.searchsorted(first, bar, side="right") - 1, 0)
    H = cd[1] if side == 1 else -cd[2]
    check = ok & (H[row] != level)
    assert not check.any(), (tf, side, int(check.sum()))  # the swing price is the extreme of its own candle
    old = np.array([bool(g) and H[r + 1:p].max(initial=-10**12) > v for g, r, p, v in zip(ok, row, i, level, strict=True)])
    return ok, level, row, old


def measure(o, h, lo, c, base, spot=False):
    """Event rows for all parts on one tape."""
    slot, sess, sym, last_ok, year, day = (base[k] for k in ("slot", "sess", "sym", "last_ok", "year", "day"))
    df = base["frame"].assign(open=o * TICK, high=h * TICK, low=lo * TICK, close=c * TICK)
    t = Tape(h, lo, c, base)
    out = []

    def ticks(at, end, side):
        ent = np.minimum(at + 1, len(o) - 1)
        good = (at + 1 <= last_ok[at]) & (end > at)
        return np.where(good, side * (c[np.maximum(end, 0)] - o[ent]), np.nan).astype(float)

    for chain in CHAINS:
        tf, sub = chain[0], chain[1]
        cd = t.cd[tf]
        g, first, last = cd[0], cd[3], cd[4]
        ip = t.parents(tf)
        pos = np.full(len(g), -1)
        pos[ip] = np.arange(len(ip))
        for side in (1, -1):
            ok, level, row, old = swing_levels(df, tf, cd, ip, side)
            ok &= sym[first[row]] == sym[first[ip]]
            H = h if side == 1 else -lo
            seen = np.zeros(len(ip), bool)
            for k in range(1, MIN[tf] // MIN[sub]):
                i, at, dg, fin, _ = t.states(chain[:2], k)
                now = dg[0][:, 0]
                want = 1 if side == 1 else 2
                q = pos[i]
                use = (now == want) & ok[q]
                i, at, fin, q = i[use], at[use], fin[use], q[use]
                top = np.maximum.reduceat(H, np.c_[first[i], at + 1].ravel())[::2]
                cls = np.where(old[q], 2, np.where(top > level[q], 0, 1))
                e1 = np.minimum(last[i], last_ok[at])
                e2 = np.minimum(np.searchsorted(slot, slot[at] + MIN[tf], side="right") - 1, last_ok[at])
                stay = 100.0 * (fin == want)
                fresh = ~seen[q]
                seen[q] = True
                for part, m, kk in (("first", fresh, 0), ("every", np.ones(len(i), bool), k)):
                    for ex, e in (("end", e1), ("+1", e2)):
                        out.append(pd.DataFrame({"part": part, "tf": tf, "k": kk, "cls": cls[m], "exit": ex, "y": ticks(at, e, side)[m],
                                                 "stay": stay[m], "late": year[at[m]] >= 2017, "day": day[at[m]]}))
                if spot and tf == "1h" and side == 1 and k == 2:
                    for w in np.flatnonzero(cls == 0)[[500, 3000]]:
                        r = row[q[w]]
                        print("spot 1h parent", df["ts"].iloc[first[i[w]]], "swing candle", df["ts"].iloc[first[r]], "high", int(cd[1][r]), "left/right highs", int(cd[1][r - 1]), int(cd[1][r + 1]),
                              "max high after it", int(cd[1][r + 1:i[w]].max()), "parent high so far", int(top[w]), "prev high", int(cd[1][i[w] - 1]))
            # the moment the swing itself is taken
            j, stop = first[ip].copy(), np.minimum(last[ip], last_ok[first[ip]])
            at = np.full(len(ip), -1)
            live = np.flatnonzero(ok & ~old)
            while len(live):
                live = live[j[live] <= stop[live]]
                hit = H[j[live]] > level[live]
                at[live[hit]] = j[live[hit]]
                live = live[~hit]
                j[live] += 1
            f = at >= 0
            at, i = at[f], ip[f]
            e1 = np.minimum(last[i], last_ok[at])
            e2 = np.minimum(np.searchsorted(slot, slot[at] + MIN[tf], side="right") - 1, last_ok[at])
            for ex, e in (("end", e1), ("+1", e2)):
                out.append(pd.DataFrame({"part": "moment", "tf": tf, "k": 0, "cls": 0, "exit": ex, "y": ticks(at, e, side), "stay": np.nan,
                                         "late": year[at] >= 2017, "day": day[at]}))
    return pd.concat(out, ignore_index=True)


def base_and_prices():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int64) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    sym = pd.factorize(df["raw_symbol"])[0]
    seg = day * 1000 + sym
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    lens = np.diff(np.r_[s, len(o)])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, lens)
    base = dict(slot=day * 1440 + sess, sess=sess, sym=sym, seg=seg, last_ok=last_ok, year=df["trading_day"].dt.year.to_numpy(), day=day,
                frame=df[["ts", "sess_minute", "trading_day"]].copy())
    return base, o, h, lo, c


def tape(d):
    base, o, h, lo, c = base_and_prices()
    if d is None:
        ev = measure(o, h, lo, c, base, spot=True)
        rows = []
        for key, z in ev.groupby(KEYS):
            r = dict(zip(KEYS, key, strict=True))
            for p, q in (("a", z[~z["late"]]), ("b", z[z["late"]])):
                v = q[q["y"].notna()]
                r[f"n_{p}"], r[f"stay_{p}"] = len(v), q["stay"].mean()
                if len(v) >= 30:
                    m, se = clustered(v["y"].to_numpy(), v["day"].to_numpy())
                    r[f"y_{p}"], r[f"t_{p}"] = m, m / se
            rows.append(r)
        return pd.DataFrame(rows)
    sym = base["sym"]
    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    sg = np.random.default_rng(900 + d).choice([-1, 1], len(o))
    b = 10_000 + np.r_[0, np.cumsum(sg * (c - pc))[:-1]]
    x, y = sg * (h - pc), sg * (lo - pc)
    ev = measure(b + sg * (o - pc), b + np.maximum(x, y), b + np.minimum(x, y), b + sg * (c - pc), base)
    r = ev.groupby([*KEYS, "late"])[["y", "stay"]].mean().unstack("late")
    r.columns = ["y_a", "y_b", "stay_a", "stay_b"]
    return r.reset_index()


def same_sign(t):
    """Class/exit rows of the primary part with one sign on all chains and both periods."""
    q = t[t["part"].isin(["first", "moment"])]
    g = q.groupby(["part", "cls", "exit"])
    return [k for k, z in g if len(z) == 4 and abs(np.sign(z[["y_a", "y_b"]].to_numpy()).sum()) == 8]


def main():
    with get_context("spawn").Pool(2, maxtasksperchild=1) as pool:
        real, *coins = pool.map(tape, [None, *range(COINS)], chunksize=1)
    coin = pd.concat(coins).groupby(KEYS)[["y_a", "y_b", "stay_a", "stay_b"]].mean().add_prefix("coin_").reset_index()
    t = real.merge(coin, on=KEYS, how="left")
    t["bh"] = bh([erfc(abs(v) / sqrt(2)) for v in t["t_a"].fillna(0)])
    t["class"] = [NAMES[v] for v in t["cls"]]
    t["repeat"] = t["bh"] & (np.sign(t["y_a"]) == np.sign(t["y_b"])) & (t["t_b"].abs() > 1.96)
    t.to_csv(OUT / "swings.csv", index=False, float_format="%.3f")
    order = {"4h": 0, "1h": 1, "15m": 2, "5m": 3}
    t = t.sort_values(["part", "cls", "exit", "k", "tf"], key=lambda s: s.map(order) if s.name == "tf" else s)
    cols = ["class", "exit", "tf", "k", "n_a", "n_b", "y_a", "t_a", "y_b", "t_b", "coin_y_b", "stay_b", "coin_stay_b", "bh", "repeat"]
    for part in ("first", "moment", "every"):
        print(f"\n{part}\n", t.loc[t["part"] == part, cols].round(2).to_string(index=False))
    print("\ncells", len(t), "| BH in 2010-16:", int(t["bh"].sum()), "| repeat:", int(t["repeat"].sum()), "| repeat and |late| >= 1.4:", int((t["repeat"] & (t["y_b"].abs() >= 1.4)).sum()))
    print("same sign on all chains and both periods: real", [(a, NAMES[b], e) for a, b, e in same_sign(real)], "| coins", [len(same_sign(q)) for q in coins])


if __name__ == "__main__":
    main()
