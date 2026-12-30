# ruff: noqa: E501
"""The four cases, opened downwards. Spec: docs/studies/four_cases/README.md. Dev only.

    PYTHONPATH=. .venv/bin/python -m studies.four_cases.claude.run
"""

from pathlib import Path

import numpy as np
import pandas as pd

from cltester.data import load_period, to_ticks
from studies.hl_nesting.claude.run import FLAT, bh, candles, clustered, erfc, letters, sqrt

OUT = Path(__file__).parent
MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240}
CHAINS = [("4h", "1h", "15m", "5m"), ("1h", "15m", "5m", "1m"), ("15m", "5m", "1m"), ("5m", "1m")]
MIR = np.array([0, 2, 1, 3])  # case - 1: 0 neither, 1 high only, 2 low only, 3 both
COINS = 4


class Tape:
    """One price path (real or coin) with candle cases on every timeframe."""

    def __init__(self, h, lo, c, ctx):
        self.h, self.lo, self.c, self.x = h, lo, c, ctx
        self.cd = {tf: candles(h, lo, ctx["slot"], m) for tf, m in MIN.items()}
        self.case = {tf: letters(v[1], v[2], v[3], ctx["sym"]).astype(np.int64) for tf, v in self.cd.items()}

    def case_of(self, tf, gid):
        """Case of the candle with this number, -1 when it does not exist."""
        g = self.cd[tf][0]
        j = np.minimum(np.searchsorted(g, gid), len(g) - 1)
        return np.where(g[j] == gid, self.case[tf][j], -1)

    def parents(self, tf, trade=True):
        """Row numbers of usable parents: a true previous candle in the same contract, contract unchanged inside."""
        g, _, _, first, last = self.cd[tf]
        sym, sess = self.x["sym"], self.x["sess"]
        i = np.arange(2, len(g))
        ok = (self.case[tf][i] >= 0) & (sym[first[i]] == sym[last[i]])
        if trade:
            ok &= (self.case[tf][i - 1] >= 0) & (sess[first[i]] < FLAT)
        if tf == "4h":
            ok &= sess[first[i]] < 1200
        return i[ok]

    def states(self, chain, k, trade=True):
        """At child close k: (parent rows, entry bar, [d0, d1, ...] as digit matrices, final case, ticks to the parent's end)."""
        x, tf, sub = self.x, chain[0], chain[1:]
        g, hi, lw, first, last = self.cd[tf]
        n = MIN[tf] // MIN[sub[0]]
        i = self.parents(tf, trade)
        start = g[i] * MIN[tf]
        at = np.searchsorted(x["slot"], start + k * MIN[sub[0]]) - 1  # last bar before the decision time
        ok = x["slot"][at] == start + k * MIN[sub[0]] - 1  # that minute printed: known on time
        ok &= (at < x["last_ok"][first[i]]) if trade else (at < last[i])
        ok &= (at >= first[i]) if k else (x["seg"][at] == x["seg"][first[i]])  # k = 0: same day and contract
        i, start, at = i[ok], start[ok], at[ok]
        if k:
            H = np.maximum.reduceat(self.h, np.c_[first[i], at + 1].ravel())[::2]
            L = np.minimum.reduceat(self.lo, np.c_[first[i], at + 1].ravel())[::2]
            digits = [((H > hi[i - 1]) + 2 * (L < lw[i - 1]))[:, None]]
            kids = np.arange(k)
        else:
            digits = [self.case[tf][i - 1][:, None]]
            kids = np.arange(-n, 0)
        digits.append(self.case_of(sub[0], (start // MIN[sub[0]])[:, None] + kids))
        now = start + k * MIN[sub[0]]
        for tf2, m in zip(sub[1:], (3, 2), strict=False):
            digits.append(self.case_of(tf2, (now // MIN[tf2])[:, None] + np.arange(-m, 0)))
        good = np.all([(d >= 0).all(1) for d in digits], axis=0)
        i, at = i[good], at[good]
        digits = [d[good] for d in digits]
        end = np.minimum(last[i], x["last_ok"][first[i]])
        return i, at, digits, self.case[tf][i], (self.c[end] - self.c[at]).astype(float)


def codes(digits, mirror):
    """Integer code per depth, each including the depths above."""
    out, base = [], np.zeros(len(digits[0]), dtype=np.int64)
    for d in digits:
        for col in (MIR[d] if mirror else d).T:
            base = base * 4 + col
        out.append(base.copy())
    return out


def fit(cs, target, m):
    """Hierarchical shrunk means of target (rows x outcomes) per depth."""
    tables, parent = [], np.repeat(target.mean(0)[None], len(target), 0)
    for code in cs:
        u, inv = np.unique(code, return_inverse=True)
        n = np.bincount(inv)
        s = np.stack([np.bincount(inv, weights=t) for t in target.T], 1)
        up = np.zeros_like(s)
        up[inv] = parent
        est = (s + m * up) / (n[:, None] + m)
        tables.append((u, est))
        parent = est[inv]
    return target.mean(0), tables


def predict(model, cs):
    top, tables = model
    p, out = np.repeat(top[None], len(cs[0]), 0), []
    for (u, est), code in zip(tables, cs, strict=True):
        j = np.minimum(np.searchsorted(u, code), len(u) - 1)
        p = np.where((u[j] == code)[:, None], est[j], p)
        out.append(p)
    return out


def both(st, sel):
    """Selected rows plus their mirror images: codes per depth, one-hot final case, ticks."""
    _, _, dg, fin, mv = st
    dg = [d[sel] for d in dg]
    cs = [np.r_[a, b] for a, b in zip(codes(dg, False), codes(dg, True), strict=True)]
    return cs, np.eye(4)[np.r_[fin[sel], MIR[fin[sel]]]], np.r_[mv[sel], -mv[sel]][:, None]


def f0(tape, day_year):
    late = day_year >= 2017
    rows, prev = [], []
    for tf in ("4h", "1h", "15m", "5m"):
        i = tape.parents(tf)
        f, cs = tape.cd[tf][3][i], tape.case[tf][i]
        for name, q in (("2010-16", ~late[f]), ("2017-21", late[f])):
            rows.append((tf, name, int(q.sum()), *(100 * np.bincount(cs[q], minlength=4) / q.sum())))
        for p in range(4):
            q = tape.case[tf][i - 1] == p
            prev.append((tf, p + 1, int(q.sum()), *(100 * np.bincount(cs[q], minlength=4) / q.sum())))
    cols = ["case1", "case2", "case3", "case4"]
    return pd.DataFrame(rows, columns=["tf", "period", "n", *cols]), pd.DataFrame(prev, columns=["tf", "prev", "n", *cols])


def lookup(tape, year):
    """Final case by case so far at each child close, up/down pooled; both periods."""
    rows = []
    for chain in CHAINS:
        for k in range(1, MIN[chain[0]] // MIN[chain[1]]):
            _, at, dg, fin, _ = tape.states(chain[:2], k)
            now = dg[0][:, 0]
            for name, q in (("10-16", year[at] < 2017), ("17-21", year[at] >= 2017)):
                a, b = now[q], fin[q]
                a, b = np.r_[a, MIR[a]], np.r_[b, MIR[b]]
                for v in (0, 1):
                    f = np.bincount(b[a == v], minlength=4) / (a == v).sum() * 100
                    rows.append((chain[0], k, "nothing broken yet" if v == 0 else "one side broken", name, (a == v).mean() * 100, f[0], f[1] + f[2] if v == 0 else f[1], f[3]))
    return pd.DataFrame(rows, columns=["tf", "after child", "so far", "period", "how often", "ends 1", "ends 2 or 3", "ends 4"])


def f3(tape, year, day):
    """First break of one side: event rows for every chain."""
    out = []
    x = tape.x
    for chain in CHAINS:
        tf, sub = chain[0], chain[1]
        g, hi, lw, first, last = tape.cd[tf]
        i = tape.parents(tf)
        for side, H, L, C, PH, PL in ((1, tape.h, tape.lo, tape.c, hi, lw), (-1, -tape.lo, -tape.h, -tape.c, -lw, -hi)):
            at, dead = np.full(len(i), -1), np.zeros(len(i), bool)
            stop = np.minimum(last[i], x["last_ok"][first[i]])
            live, j = np.arange(len(i)), first[i].copy()
            while len(live):
                live = live[j[live] <= stop[live]]
                up, dn = H[j[live]] > PH[i[live] - 1], L[j[live]] < PL[i[live] - 1]
                at[live[up & ~dn]] = j[live[up & ~dn]]
                live = live[~(up | dn)]
                j[live] += 1
            f = (at >= 0) & (at < stop) & ~dead
            e, p = at[f], i[f]
            child = (x["slot"][e] - g[p] * MIN[tf]) // MIN[sub]
            done = (x["slot"][e] + 1) % MIN[sub] == 0  # the break minute closes its own child: that child is complete
            lastkid = tape.case_of(sub, g[p] * (MIN[tf] // MIN[sub]) + child - 1 + done)
            lastkid = np.where(lastkid >= 0, lastkid if side == 1 else MIR[lastkid], -1)
            fin = tape.case[tf][p] if side == 1 else MIR[tape.case[tf][p]]
            out.append(pd.DataFrame({"tf": tf, "child": child + 1, "kid": lastkid + 1, "stay": 100.0 * (fin == 1),
                                     "ticks": (C[stop[f]] - C[e]).astype(float), "late": year[e] >= 2017, "day": day[e]}))
    d = pd.concat(out, ignore_index=True)
    return d[d["kid"] > 0]


def main():
    df = load_period("dev")
    o, h, lo, c = (to_ticks(df[k]).astype(np.int64) for k in ("open", "high", "low", "close"))
    sess = df["sess_minute"].to_numpy()
    day = pd.factorize(df["trading_day"])[0].astype(np.int64)
    year = df["trading_day"].dt.year.to_numpy()
    sym = pd.factorize(df["raw_symbol"])[0]
    myt = df["ts"].dt.tz_convert("Asia/Kuala_Lumpur").dt.hour.to_numpy()
    del df
    late = year >= 2017
    seg = day * 1000 + sym
    s = np.flatnonzero(np.r_[True, seg[1:] != seg[:-1]])
    lens = np.diff(np.r_[s, len(o)])
    last_ok = np.repeat(s + np.add.reduceat((sess < FLAT).astype(int), s) - 1, lens)
    ctx = dict(slot=day * 1440 + sess, sess=sess, sym=sym, seg=seg, last_ok=last_ok)
    real = Tape(h, lo, c, ctx)
    pc = np.r_[o[0], c[:-1]]
    pc = np.where(np.r_[True, sym[1:] != sym[:-1]], o, pc)
    coins = []
    for d in range(COINS):
        sg = np.random.default_rng(500 + d).choice([-1, 1], len(o))
        base = np.r_[0, np.cumsum(sg * (c - pc))[:-1]]
        a, b = sg * (h - pc), sg * (lo - pc)
        coins.append(Tape(base + np.maximum(a, b), base + np.minimum(a, b), base + sg * (c - pc), ctx))

    base, prev = f0(real, year)
    cb, cp = zip(*(f0(t, year) for t in coins), strict=True)
    num = ["case1", "case2", "case3", "case4"]
    base[[f"coin{j}" for j in range(1, 5)]] = np.mean([q[num].to_numpy() for q in cb], 0)
    prev[[f"coin{j}" for j in range(1, 5)]] = np.mean([q[num].to_numpy() for q in cp], 0)
    print("F0 case share %\n", base.round(1).to_string(index=False))
    print("\nF0 next case % by previous case\n", prev.round(1).to_string(index=False))
    i = real.parents("1h")
    f = real.cd["1h"][3][i]
    hr = pd.DataFrame({"myt": myt[f], "p": np.where(late[f], "17-21", "10-16"), "case": real.case["1h"][i] + 1})
    hr = hr.groupby(["myt", "p"])["case"].value_counts(normalize=True).unstack(["case", "p"]).mul(100).sort_index(axis=1)
    print("\nF0 1h case % by Malaysia hour of the candle open\n", hr.round(0).to_string())

    lk = lookup(real, year)
    lk[["coin 1", "coin 2/3", "coin 4"]] = np.mean([lookup(t, year)[["ends 1", "ends 2 or 3", "ends 4"]].to_numpy() for t in coins], 0)
    print("\nF0 final case % by case so far\n", lk.round(0).to_string(index=False))

    f1, f2 = [], []
    for chain in CHAINS:
        for k in range(MIN[chain[0]] // MIN[chain[1]]):
            st = real.states(chain, k)
            lt = late[st[1]]
            test = both(st, lt)
            m_real = both(st, ~lt)
            parts = []
            for t in coins:
                q = t.states(chain, k)
                parts.append(both(q, ~late[q[1]]))
            m_coin = [np.concatenate(z) for z in zip(*(p[0] for p in parts), strict=True)], np.concatenate([p[1] for p in parts])
            pr = predict(fit(m_real[0], m_real[1], 50), test[0])
            pc_ = predict(fit(m_coin[0], m_coin[1], 50), test[0])
            if k:  # a broken side stays broken: drop impossible cases from both tables
                now = np.r_[st[2][0][lt, 0], MIR[st[2][0][lt, 0]]][:, None]
                can = (np.arange(4) & now) == now
                pr, pc_ = ([v * can / (v * can).sum(1, keepdims=True) for v in z] for z in (pr, pc_))
            nt = int(lt.sum())
            d2 = np.r_[day[st[1][lt]], day[st[1][lt]]]
            for depth, (a, b) in enumerate(zip(pr, pc_, strict=True)):
                la, lb = (-np.log(np.maximum((v * test[1]).sum(1), 1e-9)) for v in (a, b))
                diff, se = clustered(lb - la, d2)
                f1.append((chain[0], k, depth, nt, la.mean(), lb.mean(), 100 * (a.argmax(1) == test[1].argmax(1)).mean(),
                           100 * (b.argmax(1) == test[1].argmax(1)).mean(), diff / se))
            mv = predict(fit(m_real[0], m_real[2], 200), test[0])
            tr = predict(fit(m_real[0], m_real[2], 200), m_real[0])
            for depth, (a, b) in enumerate(zip(mv, tr, strict=True)):
                a, b = a[:nt, 0], b[: int((~lt).sum()), 0]  # originals only; mirror rows are copies
                y, dd = np.sign(a) * test[2][:nt, 0], day[st[1][lt]]
                cut = np.quantile(np.abs(b), 0.9)
                for name, q in (("all", a != 0), ("top10", (np.abs(a) >= cut) & (a != 0))):
                    if q.sum() > 100:
                        m, se = clustered(y[q], dd[q])
                        f2.append((chain[0], k, depth, name, int(q.sum()), m, m / se))
    f1 = pd.DataFrame(f1, columns=["tf", "k", "depth", "n", "loss_real", "loss_coin", "hit_real", "hit_coin", "t"])
    f2 = pd.DataFrame(f2, columns=["tf", "k", "depth", "which", "n", "ticks", "t"])
    f1.to_csv(OUT / "f1.csv", index=False)
    f2.to_csv(OUT / "f2.csv", index=False)
    print("\nF1 log-loss on real 2017-21 candles: table learned from real 2010-16 vs from coins; t of the difference\n", f1.round(4).to_string(index=False))
    print("\nF2 ticks on 2017-21, trading the learned sign\n", f2.pivot_table(index=["which", "tf", "k"], columns="depth", values=["ticks", "t"]).round(2).to_string())

    ev = f3(real, year, day)
    ce = pd.concat([f3(t, year, day) for t in coins], ignore_index=True)
    rows = []
    for key, q in ev.groupby(["tf", "child", "kid"]):
        e, z = q[~q["late"]], q[q["late"]]
        if min(len(e), len(z)) < 100:
            continue
        r = [clustered(v["ticks"].to_numpy(), v["day"].to_numpy()) for v in (e, z)]
        cq = ce[(ce["tf"] == key[0]) & (ce["child"] == key[1]) & (ce["kid"] == key[2])]
        rows.append((*key, len(q), q["stay"].mean(), cq["stay"].mean(), r[0][0], r[0][0] / r[0][1], r[1][0], r[1][0] / r[1][1], cq["ticks"].mean()))
    t = pd.DataFrame(rows, columns=["tf", "child", "last_kid_case", "n", "stay2%", "coin%", "early", "t_e", "late", "t_l", "coin_ticks"])
    t["bh"] = bh([erfc(abs(v) / sqrt(2)) for v in t["t_e"]])
    t.to_csv(OUT / "f3.csv", index=False)
    print("\nF3 first break of the high (mirror pooled): stays case 2?, ticks to the parent's end, following the break\n", t.round(2).to_string(index=False))
    g = pd.concat([ev.assign(src="real"), ce.assign(src="coin")]).groupby(["tf", "src"])[["stay", "ticks"]].mean()
    print("\nall breaks\n", g.round(2).to_string())


if __name__ == "__main__":
    main()
