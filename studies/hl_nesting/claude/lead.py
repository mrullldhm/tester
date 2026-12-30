# ruff: noqa: E501
"""Follow-up on the only rule consistent on all pairs: fade a one-sided run (post-hoc, in-sample, dev).

Run = the parent before was U, the forming parent is U, the last two children are U (mirror: all D), any stage.
Measured on real bars and on 10 mirrored surrogates, so any bias in the fair-odds formula shows up as non-zero coin.

    PYTHONPATH=. .venv/bin/python -m studies.hl_nesting.claude.lead
"""

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

from .run import FLAT, MIN, PAIRS, D, U, candles, clustered, first_break, letters, surrogate


def measure(h, lo, c, slot, sess, seg, sym, day, last_ok):
    rows = {}
    let = {tf: candles(h, lo, slot, m) for tf, m in MIN.items()}
    for parent, child, pm, cm, _ in PAIRS:
        g, hi, li, first, last = let[child]
        lc = letters(hi, li, first, sym)
        pg, ph, pl, pf, _ = let[parent]
        plet = letters(ph, pl, pf, sym)
        pidx = np.searchsorted(pf, first, side="right") - 1
        gs = pd.Series(hi).groupby(pidx).cummax().to_numpy()
        ls = pd.Series(li).groupby(pidx).cummin().to_numpy()
        q = np.maximum(pidx - 1, 0)
        now = (gs > ph[q]) + 2 * (ls < pl[q])
        base = (pidx > 0) & (last_ok[last] > last) & (slot[last] % cm == cm - 1) & (sym[pf[pidx]] == sym[pf[q]])
        if parent == "4h":
            base &= sess[last] < 1200
        prev1 = np.r_[-1, lc[:-1]]
        up = base & (plet[q] == U) & (now == U) & (prev1 == U) & (lc == U)
        dn = base & (plet[q] == D) & (now == D) & (prev1 == D) & (lc == D)
        i = np.flatnonzero(up | dn)
        fade = np.where(up[i], -1, 1)
        at = last[i]
        brk = first_break(h, lo, at, hi[i], li[i], last_ok[at])
        fair = (c[at] - li[i] + 1) / (hi[i] - li[i] + 2)
        ok = np.isfinite(brk)
        rows[parent, "break edge pts"] = clustered((100 * fade * (brk - fair))[ok], day[at][ok])
        for name, mins in (("next child", cm), ("next parent", pm)):
            end = np.minimum(np.searchsorted(slot, slot[at] + mins, side="right") - 1, last_ok[at])
            rows[parent, name + " ticks"] = clustered((fade * (c[end] - c[at])).astype(float), day[at])
        rows[parent, "n"] = (len(i), np.nan)
    return rows


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int32) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    sym = pd.factorize(df["raw_symbol"])[0]
    seg = day * 1000 + sym
    slot = day * 1440 + sess
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    lens = np.diff(np.r_[s, len(o)])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, lens)
    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    args = (slot, sess, seg, sym, day, last_ok)
    real = measure(h, lo, c, *args)
    coins = []
    for k in range(10):
        # replay the same signs to rebuild the surrogate close
        sg = np.random.default_rng(100 + k).choice([-1, 1], len(o))
        sh, sl = surrogate(o, h, lo, c, sym, np.random.default_rng(100 + k))
        coins.append(measure(sh, sl, np.cumsum(sg * (c - pc)), *args))
    print(f"{'pair':5}{'measure':20}{'real':>9}{'t':>8}{'coin':>9}{'coin sd':>9}")
    for key, (m, se) in real.items():
        v = [x[key][0] for x in coins]
        print(f"{key[0]:5}{key[1]:20}{m:9.2f}{m / se:8.2f}{np.mean(v):9.2f}{np.std(v, ddof=1):9.2f}")


if __name__ == "__main__":
    main()
