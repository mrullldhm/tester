# ruff: noqa: E501
"""High/low nesting study, Claude side. Spec: docs/studies/hl_nesting/README.md. Dev only.

    PYTHONPATH=. .venv/bin/python -m studies.hl_nesting.claude.run
"""

from math import erfc, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks

OUT = Path(__file__).parent
PAIRS = [("4h", "1h", 240, 60, 4), ("1h", "15m", 60, 15, 4), ("15m", "5m", 15, 5, 3), ("5m", "1m", 5, 1, 5)]
MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240}
I, U, D, O = 0, 1, 2, 3  # bit 0 = took the previous high, bit 1 = took the previous low
MIRROR = np.array([I, D, U, O])
NAME = np.array(list("IUDO"))
FLAT = 22 * 60 + 10  # 15:10 CT in minutes since 17:00 CT
SPLIT = np.datetime64("2017-01-01")


def candles(h, lo, slot, minutes):
    """(gid, high, low, first bar, last bar) per candle; slot = continuous minute, session-aligned."""
    gid = slot // minutes
    start = np.flatnonzero(np.r_[True, gid[1:] != gid[:-1]])
    return gid[start], np.maximum.reduceat(h, start), np.minimum.reduceat(lo, start), start, np.r_[start[1:], len(h)] - 1


def letters(hi, lo, first, sym):
    """Letter of each candle against the one before it; -1 across a contract change."""
    out = np.full(len(hi), -1, dtype=np.int8)
    out[1:] = (hi[1:] > hi[:-1]) + 2 * (lo[1:] < lo[:-1])
    out[1:][sym[first[1:]] != sym[first[:-1]]] = -1
    return out


def anatomy(h, lo, slot, sess):
    """Per pair: share of parents whose high / low sits in child j, and P(high and low both in the end children)."""
    res = {}
    for parent, _, _, cm, n in PAIRS:
        g, hi, li, first, _ = candles(h, lo, slot, cm)
        pg = g // n
        s = np.flatnonzero(np.r_[True, pg[1:] != pg[:-1]])
        s = s[np.r_[s[1:], len(g)] - s == n]  # all children present
        if parent == "4h":
            s = s[sess[first[s]] < 1200]
        kids = s[:, None] + np.arange(n)
        ph, pl = hi[kids].argmax(1), li[kids].argmin(1)
        for j in range(n):
            res[parent, f"high in {j + 1}"] = (ph == j).mean()
            res[parent, f"low in {j + 1}"] = (pl == j).mean()
        res[parent, "opposite ends"] = (((ph == 0) & (pl == n - 1)) | ((pl == 0) & (ph == n - 1))).mean()
        res[parent, "same child"] = (ph == pl).mean()
        # relation persistence: a candle continues the letter of the one before (HL only)
        w = (hi[1:] > hi[:-1]) + 2 * (li[1:] < li[:-1])
        a, b = w[:-1], w[1:]
        res[parent, "child UU or DD"] = (((a == U) & (b == U)) | ((a == D) & (b == D))).sum() / ((a == U) | (a == D)).sum()
        res[parent, "child UD or DU"] = (((a == U) & (b == D)) | ((a == D) & (b == U))).sum() / ((a == U) | (a == D)).sum()
        res[parent, "inside"] = (w == I).mean()
        res[parent, "outside"] = (w == O).mean()
    return res


def surrogate(o, h, lo, c, sym, rng):
    """Each 1m bar mirrored at random around the previous close. Rolls keep a zero gap (no pattern crosses them)."""
    pc = np.r_[o[0], c[:-1]]
    new = np.r_[True, sym[1:] != sym[:-1]]
    pc = np.where(new, o, pc)
    s = np.ones(len(o), dtype=int) if rng is None else rng.choice([-1, 1], len(o))
    base = np.r_[0, np.cumsum(s * (c - pc))[:-1]]
    a, b = s * (h - pc), s * (lo - pc)
    return base + np.maximum(a, b), base + np.minimum(a, b)


def clustered(y, day):
    """Mean and day-clustered SE."""
    m = y.mean()
    s = np.bincount(np.unique(day, return_inverse=True)[1], weights=y - m)
    return m, np.sqrt((s**2).sum()) / len(y)


def table(key, y, day, year, group):
    """One row per (group, key): n, mean, t, both halves, years positive in the direction of the mean."""
    rows = []
    df = pd.DataFrame({"g": group, "k": key, "y": y, "day": day, "yr": year})
    df = df[np.isfinite(df["y"])]
    for (g, k), x in df.groupby(["g", "k"], sort=True):
        if len(x) < 300:
            continue
        early = x[x["day"] < SPLIT]
        late = x[x["day"] >= SPLIT]
        if len(early) < 50 or len(late) < 50:
            continue
        m, se = clustered(x["y"].to_numpy(), x["day"].to_numpy())
        m1, s1 = clustered(early["y"].to_numpy(), early["day"].to_numpy())
        m2, s2 = clustered(late["y"].to_numpy(), late["day"].to_numpy())
        yrs = x.groupby("yr")["y"].mean()
        rows.append((g, k, len(x), m, m / se, m1, m1 / s1, m2, m2 / s2, int((np.sign(yrs) == np.sign(m)).sum()), len(yrs)))
    return pd.DataFrame(rows, columns=["group", "state", "n", "mean", "t", "m_early", "t_early", "m_late", "t_late", "yrs", "of"])


def bh(p, q=0.05):
    p = np.asarray(p)
    order = np.argsort(p)
    ok = p[order] <= q * np.arange(1, len(p) + 1) / len(p)
    keep = np.zeros(len(p), dtype=bool)
    if ok.any():
        keep[order[: np.flatnonzero(ok).max() + 1]] = True
    return keep


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int32) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    dayts = df["trading_day"].to_numpy().astype("datetime64[D]")
    did = pd.factorize(dayts)[0].astype(np.int64)
    sym = pd.factorize(df["raw_symbol"])[0]
    slot = did * 1440 + sess
    year = dayts.astype("datetime64[Y]").astype(int) + 1970
    n = len(df)
    del df

    # A. anatomy against surrogates
    real = pd.Series(anatomy(*surrogate(o, h, lo, c, sym, None), slot, sess))  # same roll handling as the surrogates
    rng = np.random.default_rng(7)
    sur = pd.DataFrame([anatomy(*surrogate(o, h, lo, c, sym, rng), slot, sess) for _ in range(20)])
    a = pd.DataFrame({"real": real, "coin": sur.mean(), "sd": sur.std()})
    a["diff_pts"] = 100 * (a["real"] - a["coin"])
    a["z"] = (a["real"] - a["coin"]) / a["sd"]
    a.to_csv(OUT / "anatomy.csv")
    print(a.round(3).to_string())

    # last tradable bar for each bar: before 15:10 CT, same day, same contract
    seg = did * 1000 + sym
    ok = sess < FLAT
    last_ok = np.full(n, -1)
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    e = np.r_[s[1:], n]
    for x, y in zip(s, e, strict=True):
        k = int(ok[x:y].sum())
        last_ok[x:y] = x + k - 1

    def move(at, minutes):
        """Signed ticks from the close of bar `at` to the close `minutes` later, cut at last_ok."""
        end = np.searchsorted(slot, slot[at] + minutes, side="right") - 1
        end = np.minimum(end, last_ok[at])
        return np.where(end > at, c[np.maximum(end, 0)] - c[at], np.nan).astype(float)

    def forming(hi_c, lo_c, first, minutes):
        """Letter so far, at every 1m bar, of the candle of `minutes` holding it, against its predecessor."""
        g = slot // minutes
        gs = pd.Series(h).groupby(g).cummax().to_numpy()
        ls = pd.Series(lo).groupby(g).cummin().to_numpy()
        idx = np.repeat(np.arange(len(first)), np.diff(np.r_[first, n]))
        prev = np.maximum(idx - 1, 0)
        out = (gs > hi_c[prev]) + 2 * (ls < lo_c[prev])
        bad = (idx == 0) | (sym[first[idx]] != sym[first[prev]])
        return np.where(bad, -1, out).astype(np.int8), idx

    cd = {tf: candles(h, lo, slot, m) for tf, m in MIN.items()}
    let = {tf: letters(x[1], x[2], x[3], sym) for tf, x in cd.items()}
    form = {tf: forming(x[1], x[2], x[3], MIN[tf]) for tf, x in cd.items() if tf != "1m"}

    # B. one pair at a time
    frames = []
    for parent, child, pm, cm, k_n in PAIRS:
        g, hi, li, first, last = cd[child]
        at = last
        lc = let[child]
        l1 = np.r_[-1, lc[:-1]]
        fp, pidx = form[parent]
        prevp = np.where(pidx[at] > 0, let[parent][np.maximum(pidx[at] - 1, 0)], -1)
        k = g % k_n
        stage = np.where(k == 0, 0, np.where(k == k_n - 1, 2, 1))
        good = (lc >= 0) & (l1 >= 0) & (prevp >= 0) & (fp[at] >= 0) & (last_ok[at] > at)
        good &= slot[at] % cm == cm - 1  # last minute present: the child is complete at this close
        if parent == "4h":
            good &= sess[at] < 1200
        at, lc, l1, prevp, stage, hi, li = (v[good] for v in (at, lc, l1, prevp, stage, hi, li))
        x = np.stack([prevp, fp[at], l1, lc]).astype(np.int64)  # int8 would wrap in the code below
        code = ((x[0] * 4 + x[1]) * 4 + x[2]) * 4 + x[3]
        m = MIRROR[x]
        mcode = ((m[0] * 4 + m[1]) * 4 + m[2]) * 4 + m[3]
        side = np.where(code < mcode, 1, np.where(code > mcode, -1, 0))  # 0 = own mirror image: no direction
        key = np.minimum(code, mcode) * 3 + stage
        scale = pd.Series(h - lo).ewm(halflife=5000).mean().to_numpy()[at] * np.sqrt(cm)
        # which of the child's extremes breaks first, against fair odds
        brk = first_break(h, lo, at, hi, li, last_ok[at])
        fair = (c[at] - li + 1) / (hi - li + 2)
        frames.append(pd.DataFrame({
            "pair": f"{parent}/{child}", "key": key, "side": side, "day": dayts[at], "yr": year[at],
            "next_child": side * move(at, cm), "next_parent": side * move(at, pm),
            "brk": np.where(np.isfinite(brk), side * (brk - fair) * 100, np.nan), "scale": scale}))
    b = pd.concat(frames, ignore_index=True)
    b = b[b["side"] != 0]

    def label(k):
        st, code = ("first", "mid", "last")[k % 3], k // 3
        x = [code // 64, code // 16 % 4, code // 4 % 4, code % 4]
        return f"prevP={NAME[x[0]]} nowP={NAME[x[1]]} kids={NAME[x[2]]}{NAME[x[3]]} {st}"

    allrows = []
    for out in ("next_child", "next_parent", "brk"):
        t = table(b["key"].to_numpy(), b[out].to_numpy(), b["day"].to_numpy(), b["yr"].to_numpy(), b["pair"].to_numpy())
        t.insert(0, "outcome", out)
        allrows.append(t)
    t = pd.concat(allrows, ignore_index=True)
    t["p"] = [erfc(abs(v) / sqrt(2)) for v in t["t"]]
    t["bh"] = bh(t["p"])
    t["label"] = t["state"].map(label)
    t.to_csv(OUT / "pairs.csv", index=False)
    print("\nB cells", len(t), "BH pass", t.groupby(["outcome", "group"])["bh"].sum().to_dict())
    print(t.groupby(["outcome", "group"])["t"].agg(["size", "std", lambda v: (v.abs() > 1.96).mean()]).round(3).to_string())
    piv = t.pivot_table(index=["outcome", "label"], columns="group", values=["mean", "t", "n"])
    full = piv.dropna()
    same = full[(np.sign(full["mean"]).sum(axis=1).abs() == 4)].copy()
    same["min_t"] = same["t"].abs().min(axis=1)
    same["stouffer"] = same["t"].sum(axis=1) / 2
    print(f"\nstates present in all 4 pairs: {len(full)}; same sign in all 4: {len(same)}; expected by luck {len(full) / 8:.0f}")
    print(same.sort_values("stouffer", key=np.abs, ascending=False).head(25).round(2).to_string())
    for out in ("next_child", "next_parent", "brk"):  # do pairs agree at all? correlation of cell t-values
        w = t[t["outcome"] == out].pivot(index="state", columns="group", values="t").dropna()
        print(f"\ncross-pair correlation of t, {out}, {len(w)} states\n", w.corr().round(2).to_string())

    # C. full stack at 15m closes
    g, hi, li, first, last = cd["15m"]
    at = last[(slot[last] % 15 == 14)]
    x = np.stack([form["4h"][0][at], form["1h"][0][at], form["15m"][0][at], form["5m"][0][at], let["1m"][at]])
    good = (x >= 0).all(0) & (last_ok[at] > at)
    at, x = at[good], x[:, good]
    w = 4 ** np.arange(4, -1, -1)
    code, mcode = w @ x, w @ MIRROR[x]
    side = np.where(code < mcode, 1, np.where(code > mcode, -1, 0))
    key = np.minimum(code, mcode)
    score = ((x == U).astype(int) - (x == D)).sum(0)
    rows, srows = [], []
    for mins in (15, 60, 240):
        y = move(at, mins)
        nz = side != 0
        rows.append(table(key[nz], (side * y)[nz], dayts[at][nz], year[at][nz], np.full(nz.sum(), f"{mins}m")))
        nz = score != 0
        srows.append(table(np.abs(score)[nz], (np.sign(score) * y)[nz], dayts[at][nz], year[at][nz], np.full(nz.sum(), f"{mins}m")))
    t = pd.concat(rows, ignore_index=True)
    t["p"] = [erfc(abs(v) / sqrt(2)) for v in t["t"]]
    t["bh"] = bh(t["p"])
    t["label"] = ["".join(NAME[[k // 256, k // 64 % 4, k // 16 % 4, k // 4 % 4, k % 4]]) for k in t["state"]]
    t.to_csv(OUT / "stack.csv", index=False)
    conf = t[(t["t_early"].abs() > 1.96)]
    print(f"\nC cells {len(t)}, BH pass {t['bh'].sum()}, sd of t {t['t'].std():.2f}; early |t|>1.96: {len(conf)}, "
          f"of which late same sign {(np.sign(conf['m_early']) == np.sign(conf['m_late'])).sum()}, "
          f"late same sign and |t|>1.96 {((np.sign(conf['m_early']) == np.sign(conf['m_late'])) & (conf['t_late'].abs() > 1.96)).sum()}")
    print(t.sort_values("p").head(15).round(2).to_string())
    print("\nalignment score |s| (follow the direction)\n", pd.concat(srows).round(2).to_string())


def first_break(h, lo, at, hi, li, stop):
    """1 = high broken first, 0 = low first, NaN = neither before `stop` or both in one bar. Vectorised by steps."""
    out = np.full(len(at), np.nan)
    live = np.arange(len(at))
    j = at + 1
    while len(live):
        live = live[j[live] <= stop[live]]
        up, dn = h[j[live]] > hi[live], lo[j[live]] < li[live]
        out[live[up & ~dn]] = 1
        out[live[dn & ~up]] = 0
        live = live[~(up | dn)]
        j[live] += 1
    return out


if __name__ == "__main__":
    main()
