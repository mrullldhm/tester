# ruff: noqa: E501
"""Settles one round 3 argument (post-hoc, dev, NOT a candidate: stop entries break the owner's limit-only rule).
Buy stop 1 tick above the forming parent's high (mirror: sell stop), filled at max(open, stop), out at the parent end
or the 15:10 open. Contexts: previous parent inside / with; retreat = child k stops short of child k-1's extreme (Codex E3).

    PYTHONPATH=. .venv/bin/python -m studies.hl_nesting.claude.breakout
"""

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

from .run import FLAT, MIRROR, PAIRS, D, I, U, candles, clustered, letters


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int64) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    year = df["trading_day"].dt.year.to_numpy()
    sym = pd.factorize(df["raw_symbol"])[0]
    del df
    slot, seg = day * 1440 + sess, day * 1000 + sym
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    lens = np.diff(np.r_[s, len(o)])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, lens)
    rows = []
    for parent, _, pm, cm, kn in PAIRS:
        gid, phi, plo, first, _ = candles(h, lo, slot, pm)
        cg, chi, clo, _, _ = candles(h, lo, slot, cm)
        let = letters(phi, plo, first, sym)
        ix = np.arange(2, len(first))
        ix = ix[(sess[first[ix]] < (1200 if parent == "4h" else FLAT)) & (sym[first[ix]] == sym[first[ix - 1]]) & (let[ix - 1] >= 0)]
        for k in range(1, kn):
            m = np.searchsorted(slot, gid[ix] * pm + k * cm)
            a = first[ix]
            ok = (m > a) & (m <= last_ok[a]) & (slot[m - 1] == gid[ix] * pm + k * cm - 1)
            a, b, p = a[ok], m[ok], ix[ok]
            z = np.minimum(np.searchsorted(slot, gid[p] * pm + pm), last_ok[a] + 1)  # first bar not allowed
            j1 = np.searchsorted(cg, gid[p] * kn + k - 1)  # child k
            j0 = j1 - 1
            both = (cg[np.maximum(j0, 0)] == gid[p] * kn + k - 2) if k > 1 else np.zeros(len(p), bool)
            parts = {"all": [], "prev inside": [], "prev with": [], "prev against": [], "retreat": []}
            for side, H, O, C, K in ((1, h, o, c, chi), (-1, -lo, -o, -c, -clo)):
                level = np.maximum.reduceat(H, np.c_[a, b].ravel())[::2]
                at = np.full(len(a), -1)
                live, j = np.arange(len(a)), b.copy()
                while len(live):
                    live = live[j[live] < z[live]]
                    hit = H[j[live]] > level[live]
                    at[live[hit]] = j[live[hit]]
                    live = live[~hit]
                    j[live] += 1
                f = at >= 0
                i, zz = at[f], z[f]
                flat = (sess[np.minimum(zz, len(o) - 1)] >= FLAT) & (slot[np.minimum(zz, len(o) - 1)] <= gid[p[f]] * pm + pm - 1)
                exitp = np.where(flat, O[np.minimum(zz, len(o) - 1)], C[zz - 1])
                y = exitp - np.maximum(O[i], level[f] + 1)
                ctx = let[p[f] - 1] if side == 1 else MIRROR[let[p[f] - 1]]
                masks = {"all": np.ones(len(i), bool), "prev inside": ctx == I, "prev with": ctx == U, "prev against": ctx == D,
                         "retreat": both[f] & (K[j1[f]] < K[j0[f]])}
                for name, q in masks.items():
                    parts[name].append((y[q], i[q]))
            for name, v in parts.items():
                y, i = (np.concatenate(x) for x in zip(*v, strict=True))
                if len(y) < 300:
                    continue
                late = year[i] >= 2017
                y = y.astype(float)
                (e, se), (l2, s2), (al, sa) = (clustered(y[q], day[i[q]]) for q in (~late, late, np.ones(len(y), bool)))
                yrs = pd.Series(y - 0.404).groupby(year[i]).mean()
                rows.append((parent, k, name, len(y), al, al / sa, e, e / se, l2, l2 / s2, al - 0.404, al - 1.404, int((yrs > 0).sum())))
    t = pd.DataFrame(rows, columns=["parent", "k", "context", "n", "gross", "t", "early", "t_e", "late", "t_l", "net fee", "net fee+1 slip", "yrs net>0"])
    print(t.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
