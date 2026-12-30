# ruff: noqa: E501
"""Test E: limit fade at the forming parent's extreme, split by the previous parent. Spec: docs/studies/hl_nesting/README.md, round 3.

    PYTHONPATH=. .venv/bin/python -m studies.hl_nesting.claude.context_fade
"""

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

from .run import FLAT, MIRROR, PAIRS, bh, candles, clustered, erfc, letters, sqrt

E1 = np.array(["inside", "with", "against", "outside"])  # index = letter read in the direction of the level
DRAWS = 8


def measure(o, h, lo, c, slot, sess, sym, seg_end, last_ok, spot=False):
    """{(context, parent, k, exit, fill): (ticks, fill bar)}. seg_end = last bar of the bar's day and contract."""
    out = {}

    def exit_price(O, C, i, target):
        """Close at `target` slot, or the first open at/after 15:10 CT when that comes first."""
        j = np.searchsorted(slot, target, side="right") - 1
        cut = (j > last_ok[i]) & (last_ok[i] < seg_end[i])
        return np.where(cut, O[np.minimum(last_ok[i] + 1, len(O) - 1)], C[np.minimum(j, last_ok[i])])

    for parent, _, pm, cm, kn in PAIRS:
        gid, phi, plo, s, _ = candles(h, lo, slot, pm)
        let = letters(phi, plo, s, sym)
        idx = np.arange(len(s))
        keep = (idx >= 2) & (slot[s] % pm == 0) & (sess[s] < FLAT)
        keep &= (sym[s] == sym[s[np.maximum(idx - 1, 0)]]) & (let[np.maximum(idx - 1, 0)] >= 0)
        if parent == "4h":
            keep &= sess[s] < 1200
        idx = idx[keep]
        s0, prev = s[idx], idx - 1
        pend = gid[idx] * pm + pm - 1  # last slot of the parent
        for k in range(1, kn):
            m = np.searchsorted(slot, gid[idx] * pm + k * cm)
            ok = (m <= last_ok[s0]) & (slot[np.maximum(m - 1, 0)] == gid[idx] * pm + k * cm - 1) & (m > s0)
            a, b, q, pe = s0[ok], m[ok], prev[ok], pend[ok]
            for side, H, O, C, P in ((1, h, o, c, phi), (-1, -lo, -o, -c, -plo)):
                level = np.maximum.reduceat(H, np.c_[a, b].ravel())[::2]
                c1 = let[q] if side == 1 else MIRROR[let[q]]
                beyond = level > P[q]
                for fill, thr in (("touch", 0), ("strict", 1)):
                    at = np.full(len(a), -1)
                    live, j = np.arange(len(a)), b.copy()
                    while len(live):
                        live = live[j[live] <= last_ok[a[live]]]
                        live = live[slot[j[live]] <= pe[live]]
                        hit = H[j[live]] >= level[live] + thr
                        at[live[hit]] = j[live[hit]]
                        live = live[~hit]
                        j[live] += 1
                    f = at >= 0
                    i = at[f]
                    price = np.maximum(O[i], level[f])
                    for name, target in (("parent end", pe[f]), ("+1 parent", slot[i] + pm)):
                        y = price - exit_price(O, C, i, target)
                        for ctx, mask in [("all", np.ones(len(i), bool)), *((E1[v], c1[f] == v) for v in range(4)),
                                          ("beyond", beyond[f]), ("short", ~beyond[f])]:
                            out.setdefault((ctx, parent, k, name, fill), []).append((y[mask], i[mask]))
                    if spot and fill == "strict" and k == kn - 1:
                        r = len(i) // 3
                        p, x = q[f][r], i[r]
                        print("spot", parent, "side", side, "prev2 HL", (int(phi[p - 1]), int(plo[p - 1])), "prev HL", (int(phi[p]), int(plo[p])),
                              E1[c1[f][r]], "level", int(level[f][r]), "raw", int(H[a[f][r]:b[f][r]].max()), "fill bar high", int(H[x]), "fill", int(price[r]),
                              "exit close", int(C[np.searchsorted(slot, pe[f][r], side="right") - 1]))
    return {k: tuple(np.concatenate(z) for z in zip(*v, strict=True)) for k, v in out.items()}


def summary(res, day, late):
    rows = []
    for key, (y, i) in res.items():
        y, lt = y.astype(float), late[i]
        if min(lt.sum(), (~lt).sum()) < 30:
            continue
        m, se = clustered(y, day[i])
        (m1, s1), (m2, s2) = clustered(y[~lt], day[i][~lt]), clustered(y[lt], day[i][lt])
        rows.append((*key, len(y), m, m / se, int((~lt).sum()), m1, m1 / s1, int(lt.sum()), m2, m2 / s2))
    t = pd.DataFrame(rows, columns=["ctx", "parent", "k", "exit", "fill", "n", "ticks", "t", "n_e", "early", "t_e", "n_l", "late", "t_l"])
    t["family"] = (t["fill"] == "strict") & (t["ctx"] != "all")
    t["bh"] = False
    f = t["family"]
    t.loc[f, "bh"] = bh([erfc(abs(v) / sqrt(2)) for v in t.loc[f, "t_e"]])
    return t


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int64) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    year = df["trading_day"].dt.year.to_numpy()
    sym = pd.factorize(df["raw_symbol"])[0]
    del df
    late = year >= 2017
    slot, seg = day * 1440 + sess, day * 1000 + sym
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    lens = np.diff(np.r_[s, len(o)])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, lens)
    seg_end = np.repeat(s + lens - 1, lens)
    args = (slot, sess, sym, seg_end, last_ok)
    real = measure(o, h, lo, c, *args, spot=True)
    t = summary(real, day, late)
    t["yrs"] = [int((np.sign(pd.Series(real[k][0]).groupby(year[real[k][1]]).mean()) == np.sign(real[k][0].mean())).sum())
                for k in t[["ctx", "parent", "k", "exit", "fill"]].itertuples(index=False, name=None)]
    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    keys = ["ctx", "parent", "k", "exit", "fill"]
    sims = []
    for d in range(DRAWS):
        sg = np.random.default_rng(300 + d).choice([-1, 1], len(o))
        base = np.r_[0, np.cumsum(sg * (c - pc))[:-1]]
        x, y = sg * (h - pc), sg * (lo - pc)
        q = summary(measure(base + sg * (o - pc), base + np.maximum(x, y), base + np.minimum(x, y), base + sg * (c - pc), *args), day, late)
        sims.append(q.assign(draw=d))
    sim = pd.concat(sims)
    g = sim.groupby(keys)["ticks"].agg(coin="mean", coin_sd="std").reset_index()
    t = t.merge(g, on=keys, how="left")

    def lead(q, sign):
        """Discovery BH, same sign and p < 0.05 later, in the given direction."""
        return q["family"] & q["bh"] & (sign * q["t_e"] > 0) & (sign * q["t_l"] > 1.96) & (q["n_e"] >= 300) & (q["n_l"] >= 300)

    t["win"], t["lose"] = lead(t, 1), lead(t, -1)
    t.to_csv("studies/hl_nesting/claude/context_fade.csv", index=False)
    f = t[t["family"]]
    print(f"\nstrict cells {len(f)}; positive {int((f['ticks'] > 0).sum())}; positive in both periods {int(((f['early'] > 0) & (f['late'] > 0)).sum())}; "
          f"late >= 1.4: {int((f['late'] >= 1.4).sum())}; win {int(f['win'].sum())}; lose {int(f['lose'].sum())}; "
          f"above own coin by 2 sd: {int(((f['ticks'] - f['coin']) > 2 * f['coin_sd']).sum())}, below by 2 sd: {int(((f['ticks'] - f['coin']) < -2 * f['coin_sd']).sum())}")
    sim["pos2"] = sim["family"] & (sim["early"] > 0) & (sim["late"] > 0)
    print("per coin draw: positive in both periods", sim.groupby("draw")["pos2"].sum().tolist(), "win", [int(lead(q, 1).sum()) for q in sims], "lose", [int(lead(q, -1).sum()) for q in sims])
    for fill in ("strict", "touch"):
        print(f"\n{fill}: ticks minus nothing (gross), then coin")
        print(t[t["fill"] == fill].pivot_table(index=["exit", "ctx"], columns=["parent", "k"], values="ticks").round(2).to_string())
        print(t[t["fill"] == fill].pivot_table(index=["exit", "ctx"], columns=["parent", "k"], values="coin").round(2).to_string())
    print("\nbest strict cells\n", f.sort_values("ticks", ascending=False).head(12).drop(columns=["family", "fill"]).round(2).to_string(index=False))
    print("\nworst strict cells\n", f.sort_values("ticks").head(12).drop(columns=["family", "fill"]).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
