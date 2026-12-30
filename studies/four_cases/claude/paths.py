# ruff: noqa: E501
"""Round 2: every ordered child path, raw counts. Spec: docs/studies/four_cases/README.md. Dev only.

    PYTHONPATH=. .venv/bin/python -m studies.four_cases.claude.paths
"""

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from studies.hl_nesting.claude.run import FLAT, bh, clustered, erfc, sqrt

from .run import CHAINS, MIN, MIR, OUT, Tape

COINS = 8
SIGN = {1: "H", 2: "L", 0: "I", 3: "B"}  # high only, low only, inside, both


def events(t, o, year, day):
    """One row per parent and child close, already turned into the shown (pooled) version."""
    out = []
    x = t.x
    for chain in CHAINS:
        tf, sub = chain[0], chain[1]
        for k in range(1, MIN[tf] // MIN[sub]):
            i, at, dg, fin, _ = t.states(chain[:2], k, trade=False)
            g, last = t.cd[tf][0], t.cd[tf][4]
            path = dg[1]
            end = np.minimum(last[i], x["last_ok"][at])
            kid_end = np.searchsorted(x["slot"], g[i] * MIN[tf] + (k + 1) * MIN[sub]) - 1
            kid_end = np.minimum(kid_end, end)
            now = dg[0][:, 0]
            ent = np.minimum(at + 1, len(o) - 1)  # cases count every candle; ticks only where an entry before 15:10 CT exists
            nxt = t.case_of(sub, g[i] * (MIN[tf] // MIN[sub]) + k)
            # shown version: broken side = high; else first one-sided child = high only
            one = (path == 1) | (path == 2)
            lead = np.where(one.any(1), path[np.arange(len(path)), one.argmax(1)], 0)
            flip = np.where((now == 1) | (now == 2), now == 2, lead == 2)
            free = ((now == 0) | (now == 3)) & (lead == 0)  # its own mirror: no direction
            sgn = np.where(flip, -1.0, 1.0)
            path = np.where(flip[:, None], MIR[path], path)
            f = lambda v, flip=flip: np.where(flip, MIR[v], v)  # noqa: E731
            code = path @ (4 ** np.arange(k - 1, -1, -1))
            out.append(pd.DataFrame({"tf": tf, "k": k, "now": f(now), "code": code, "free": free, "fin": f(fin), "nxt": np.where(nxt >= 0, f(nxt), -1),
                                     "t_kid": np.where(kid_end > at, sgn * (t.c[kid_end] - o[ent]), np.nan), "t_end": np.where(end > at, sgn * (t.c[end] - o[ent]), np.nan),
                                     "late": year[at] >= 2017, "day": day[at], "bar": at}))
    return pd.concat(out, ignore_index=True)


def shares(ev):
    """Per row and period: n, final and next case %, mean ticks."""
    ev = ev.copy()
    for j in range(4):
        ev[f"fin{j + 1}"] = 100.0 * (ev["fin"] == j)
        ev[f"nxt{j + 1}"] = np.where(ev["nxt"] >= 0, 100.0 * (ev["nxt"] == j), np.nan)
    cols = [f"fin{j}" for j in range(1, 5)] + [f"nxt{j}" for j in range(1, 5)] + ["t_kid", "t_end"]
    g = ev.groupby(["tf", "k", "now", "code", "late"])
    r = g[cols].mean()
    r["n"] = g.size()
    return r


def consistent(r, free):
    """Paths with n >= 100 per period on every chain that can have them and one common sign of ticks."""
    res = {}
    for col in ("t_kid", "t_end"):
        good = []
        for k, tfs in ((1, ["4h", "1h", "15m", "5m"]), (2, ["4h", "1h", "15m", "5m"]), (3, ["4h", "1h", "5m"])):
            q = r[r.index.get_level_values("k") == k].reset_index()
            for (now, code), z in q.groupby(["now", "code"]):
                if (now, k, code) in free:
                    continue
                if len(z) == 2 * len(tfs) and (z["n"] >= 100).all():
                    good.append((k, now, code, abs(np.sign(z[col]).sum()) == len(z), z[col].abs().min(), np.sign(z[col]).iloc[0]))
        res[col] = pd.DataFrame(good, columns=["k", "now", "code", "same", "weakest", "sign"])
    return res


def name(now, code, k):
    return SIGN[now], "-".join(SIGN[code // 4 ** (k - 1 - j) % 4] for j in range(k))


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int64) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    year = df["trading_day"].dt.year.to_numpy()
    sym = pd.factorize(df["raw_symbol"])[0]
    del df
    seg = day * 1000 + sym
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    lens = np.diff(np.r_[s, len(o)])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, lens)
    ctx = dict(slot=day * 1440 + sess, sess=sess, sym=sym, seg=seg, last_ok=last_ok)
    t = Tape(h, lo, c, ctx)
    ev = events(t, o, year, day)
    # spot check: rebuild three 1h rows straight from the minute bars
    for r in ev[(ev["tf"] == "1h") & (ev["k"] == 3)].iloc[[1000, 20000, 40000]].itertuples():
        b0 = ctx["slot"][r.bar] // 60 * 60
        w = [(ctx["slot"] >= u) & (ctx["slot"] < u + 15) for u in range(b0 - 15, b0 + 45, 15)]
        q = [(h[m].max(), lo[m].min()) if m.any() else (-1, -1) for m in w]  # -1: session start, older candle is the reference
        print("spot 1h bar", r.bar, "15m high/low from last of previous hour:", [(int(a), int(b)) for a, b in q], "->", name(r.now, r.code, 3))
    free = {(a.now, a.k, a.code) for a in ev[ev["free"]][["now", "k", "code"]].drop_duplicates().itertuples()}
    real = shares(ev)

    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    coins, coin_cons = [], []
    for d in range(COINS):
        sg = np.random.default_rng(700 + d).choice([-1, 1], len(o))
        base = np.r_[0, np.cumsum(sg * (c - pc))[:-1]]
        a, b = sg * (h - pc), sg * (lo - pc)
        q = shares(events(Tape(base + np.maximum(a, b), base + np.minimum(a, b), base + sg * (c - pc), ctx), base + sg * (o - pc), year, day))
        coins.append(q)
        coin_cons.append({k: int(v["same"].sum()) for k, v in consistent(q, free).items()})
    coin = pd.concat(coins).groupby(level=[0, 1, 2, 3, 4]).mean()

    rows = []
    for key, z in ev.groupby(["tf", "k", "now", "code"]):
        tf, k, now, code = key
        nm = name(now, code, k)
        rec = {"tf": tf, "k": k, "so_far": nm[0], "path": nm[1], "n": len(z), "direction": (now, k, code) not in free}
        for lt, p in ((False, "a"), (True, "b")):
            q = z[z["late"] == lt]
            rec[f"n_{p}"] = len(q)
            if len(q) < 30:
                continue
            r = real.loc[(*key, lt)]
            kc = coin.loc[(*key, lt)] if (*key, lt) in coin.index else None
            for m in [f"fin{j}" for j in range(1, 5)] + [f"nxt{j}" for j in range(1, 5)] + ["t_kid", "t_end"]:
                rec[f"{m}_{p}"] = r[m]
                rec[f"{m}_{p}_coin"] = np.nan if kc is None else kc[m]
            for m in ("t_kid", "t_end"):
                v = q[q[m].notna()]
                if len(v) < 30:
                    continue
                mean, se = clustered(v[m].to_numpy(), v["day"].to_numpy())
                rec[f"{m}_{p}_t"] = mean / se if se else 0.0
        rows.append(rec)
    out = pd.DataFrame(rows)
    out["bh"] = False
    for m in ("t_kid", "t_end"):
        f = out["direction"] & out[f"{m}_a_t"].notna()  # the declared family: every row with a direction
        out[f"bh_{m}"] = False
        out.loc[f, f"bh_{m}"] = bh([erfc(abs(v) / sqrt(2)) for v in out.loc[f, f"{m}_a_t"]])
    out = out.drop(columns="bh")
    out.to_csv(OUT / "paths.csv", index=False, float_format="%.3f")
    print("\nrows", out.groupby("tf").size().to_dict(), "with n >= 100 per period", int(((out["n_a"] >= 100) & (out["n_b"] >= 100)).sum()))

    cons = consistent(real, free)
    for m, v in cons.items():
        print(f"\n{m}: testable on all chains {len(v)}, same sign everywhere {int(v['same'].sum())}; coin paths {[q[m] for q in coin_cons]}")
        for r in v[v["same"]].sort_values("weakest", ascending=False).itertuples():
            nm = name(r.now, r.code, r.k)
            z = out[(out["k"] == r.k) & (out["so_far"] == nm[0]) & (out["path"] == nm[1])].set_index("tf")
            print(f"  so far {nm[0]} path {nm[1]:8}", {tf: (int(a), round(b, 2), round(d, 2)) for tf, a, b, d in zip(z.index, z["n"], z[f"{m}_a"], z[f"{m}_b"], strict=True)})
    for m in ("t_kid", "t_end"):
        f = out[out["direction"] & (out["n_a"] >= 100) & (out["n_b"] >= 100)]
        w = f[f[f"bh_{m}"] & (np.sign(f[f"{m}_a"]) == np.sign(f[f"{m}_b"])) & (f[f"{m}_b_t"].abs() > 1.96)]
        big = f[(f[f"{m}_b"].abs() >= 1.4) & (np.sign(f[f"{m}_a"]) == np.sign(f[f"{m}_b"])) & (f[f"{m}_a"].abs() >= 1.4)]
        print(f"\n{m}: rows with direction {len(f)}, repeat in both periods (BH, then p<0.05): {w.groupby('tf').size().to_dict()}, largest late |ticks| {w[f'{m}_b'].abs().max():.2f}; "
              f"at least 1.4 in both periods, any p: {len(big)}")
        print(big[["tf", "k", "so_far", "path", "n", f"{m}_a", f"{m}_a_t", f"{m}_b", f"{m}_b_t"]].round(2).to_string(index=False))
        print("early-late correlation of row ticks:", {tf: round(q[f"{m}_a"].rank().corr(q[f"{m}_b"].rank()), 2) for tf, q in f.groupby("tf")})
    f = out[(out["n_a"] >= 100) & (out["n_b"] >= 100)]
    print("\nfinal case gap to coin (points, 2017-21): mean |real - coin| over rows", {j: round((f[f"fin{j}_b"] - f[f"fin{j}_b_coin"]).abs().mean(), 1) for j in range(1, 5)},
          "| next child", {j: round((f[f"nxt{j}_b"] - f[f"nxt{j}_b_coin"]).mean(), 1) for j in range(1, 5)})
    z = f[(f["tf"] == "1h") & (f["k"] == 3)]
    print("\n1h after three 15m\n", z[["so_far", "path", "n", "fin1_b", "fin2_b", "fin3_b", "fin4_b", "fin2_b_coin", "nxt1_b", "nxt2_b", "nxt3_b", "nxt4_b", "t_end_a", "t_end_b", "t_end_b_t"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
