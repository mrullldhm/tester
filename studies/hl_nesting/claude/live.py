# ruff: noqa: E501
"""Live table (after k children, is the parent's high / low already final?) and the block-mirror cause test. Dev only.
Block mirror: whole blocks of b minutes share one random sign, so everything inside a block survives and only the
link between blocks is destroyed. If a gap to the coin closes at block b, the cause lives inside b minutes.

    PYTHONPATH=. .venv/bin/python -m studies.hl_nesting.claude.live
"""

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

from .run import PAIRS, candles

BLOCKS = [1, 5, 15, 60]
DRAWS = 8


def mirrored(o, h, lo, c, pc, sign):
    base = np.r_[0, np.cumsum(sign * (c - pc))[:-1]]
    a, b = sign * (h - pc), sign * (lo - pc)
    return base + np.maximum(a, b), base + np.minimum(a, b)


def stats(h, lo, slot, sess, day_sym, half):
    r = {}
    for parent, _, _, cm, n in PAIRS:
        g, hi, li, first, last = candles(h, lo, slot, cm)
        pg = g // n
        s = np.flatnonzero(np.r_[True, pg[1:] != pg[:-1]])
        s = s[np.r_[s[1:], len(g)] - s == n]
        s = s[day_sym[first[s]] == day_sym[last[s + n - 1]]]  # no contract change inside
        if parent == "4h":
            s = s[sess[first[s]] < 1200]
        kids = s[:, None] + np.arange(n)
        a, b = hi[kids], li[kids]
        ph, pl = a.argmax(1), b.argmin(1)
        late = half[first[s]]
        for k in range(1, n):
            hf, lf = ph < k, pl < k
            both, none = hf & lf, ~hf & ~lf
            for name, m in (("both final", both), ("one final", hf ^ lf), ("none final", none)):
                r[parent, k, name] = m.mean()
                r[parent, k, name + " 2010-16"] = m[~late].mean()
                r[parent, k, name + " 2017-21"] = m[late].mean()
        w = (hi[1:] > hi[:-1]) + 2 * (li[1:] < li[:-1])
        r[parent, 0, "child inside previous"] = (w == 0).mean()
        r[parent, 0, "parent range / mean child range"] = ((a.max(1) - b.min(1)).mean() / (a - b).mean())
    return pd.Series(r)


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int32) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    sym = pd.factorize(df["raw_symbol"])[0]
    half = (df["trading_day"] >= "2017-01-01").to_numpy()
    slot = day * 1440 + sess
    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    args = (slot, sess, day * 1000 + sym, half)
    out = pd.DataFrame({"real": stats(*mirrored(o, h, lo, c, pc, np.ones(len(o), int)), *args)})
    rng = np.random.default_rng(11)
    for b in BLOCKS:
        blk = slot // b
        draws = [stats(*mirrored(o, h, lo, c, pc, rng.choice([-1, 1], int(blk[-1]) + 1)[blk]), *args) for _ in range(DRAWS)]
        out[f"coin{b}m"] = pd.concat(draws, axis=1).mean(axis=1)
        if b == 1:
            out["sd"] = pd.concat(draws, axis=1).std(axis=1)
    print(out.round(3).to_string())


if __name__ == "__main__":
    main()
