# ruff: noqa: E501
"""Test D: limit fade at the forming parent's extreme. Spec: docs/studies/hl_nesting/README.md, round 2. Dev only.

    PYTHONPATH=. .venv/bin/python -m studies.hl_nesting.claude.edge_fade
"""

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

from .run import FLAT, PAIRS, bh, clustered, erfc, sqrt


def measure(o, h, lo, c, slot, sess, day_sym, last_ok, spot=False):
    """{(parent, k, exit, fill): (ticks per trade, bar of fill)}"""
    n, out = len(o), {}
    for parent, _, pm, cm, kn in PAIRS:
        gid = slot // pm
        s = np.flatnonzero(np.r_[True, gid[1:] != gid[:-1]])
        e = np.r_[s[1:], n]
        keep = (day_sym[s] == day_sym[e - 1]) & (slot[s] % pm == 0)
        if parent == "4h":
            keep &= sess[s] < 1200
        s, e = s[keep], e[keep]
        for k in range(1, kn):
            m = np.searchsorted(slot, slot[s] // pm * pm + k * cm)  # first bar after child k
            ok = (m < e) & (m > s) & (m <= last_ok[s])
            ok &= slot[m - 1] == slot[s] // pm * pm + k * cm - 1  # child k really closed on time
            a, b, z = s[ok], m[ok], np.minimum(e[ok], last_ok[s[ok]] + 1)
            for side, H, _, O, C in ((1, h, lo, o, c), (-1, -lo, -h, -o, -c)):
                level = np.maximum.reduceat(H, np.c_[a, b].ravel())[::2]
                for fill, thr in (("touch", 0), ("strict", 1)):
                    at = np.full(len(a), -1)
                    live, j = np.arange(len(a)), b.copy()
                    while len(live):
                        live = live[j[live] < z[live]]
                        hit = H[j[live]] >= level[live] + thr
                        at[live[hit]] = j[live[hit]]
                        live = live[~hit]
                        j[live] += 1
                    f = at >= 0
                    i = at[f]
                    price = np.maximum(O[i], level[f])  # a gap through the limit fills at the open
                    end1 = z[f] - 1
                    end2 = np.minimum(np.searchsorted(slot, slot[i] + pm, side="right") - 1, last_ok[i])
                    for name, x in (("parent end", end1), ("+1 parent", end2)):
                        out.setdefault((parent, k, name, fill), []).append((price - C[x], i))
                    if spot and k == kn - 1 and fill == "strict" and side == 1:
                        q = len(i) // 2
                        print("spot", parent, dict(start=int(a[f][q]), level=int(level[f][q]), fill_bar=int(i[q]),
                              fill=int(price[q]), end_bar=int(end1[q]), exit=int(C[end1[q]])),
                              "max before", int(H[a[f][q]:b[f][q]].max()), "highs from child:", H[b[f][q]:i[q] + 1][-6:].tolist())
    return {k: (np.concatenate([x[0] for x in v]).astype(float), np.concatenate([x[1] for x in v])) for k, v in out.items()}


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int64) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    year = df["trading_day"].dt.year.to_numpy()
    sym = pd.factorize(df["raw_symbol"])[0]
    slot, seg = day * 1440 + sess, day * 1000 + sym
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, np.diff(np.r_[s, len(o)]))
    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    args = (slot, sess, seg, last_ok)
    real = measure(o, h, lo, c, *args, spot=True)
    coins = []
    for d in range(8):
        sg = np.random.default_rng(200 + d).choice([-1, 1], len(o))
        base = np.r_[0, np.cumsum(sg * (c - pc))[:-1]]
        x, y = sg * (h - pc), sg * (lo - pc)
        sim = measure(base + sg * (o - pc), base + np.maximum(x, y), base + np.minimum(x, y), base + sg * (c - pc), *args)
        coins.append({k: v[0].mean() for k, v in sim.items()})
    rows = []
    for key, (y, i) in real.items():
        m, se = clustered(y, day[i])
        late = year[i] >= 2017
        (m1, s1), (m2, s2) = clustered(y[~late], day[i][~late]), clustered(y[late], day[i][late])
        yr = pd.Series(y).groupby(year[i]).mean()
        coin = np.array([q[key] for q in coins])
        rows.append((*key, len(y), m, se, m / se, m1, m1 / s1, m2, m2 / s2, int((yr > 0).sum()), coin.mean(), coin.std(ddof=1)))
    t = pd.DataFrame(rows, columns=["parent", "k", "exit", "fill", "n", "ticks", "se", "t", "early", "t_e", "late", "t_l", "yrs>0", "coin", "coin_sd"])
    t["bh"] = bh([erfc(abs(v) / sqrt(2)) for v in t["t"]])
    t.to_csv("studies/hl_nesting/claude/edge_fade.csv", index=False)
    print(t.sort_values(["fill", "exit"], kind="stable").round(2).to_string(index=False))


if __name__ == "__main__":
    main()
