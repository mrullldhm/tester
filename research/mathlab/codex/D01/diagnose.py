"""D01 anatomy of saved fills and CL, with no signal generation.

From repo root, in bash:
    (ulimit -v 5000000 && .venv/bin/python -B research/mathlab/codex/D01/diagnose.py)
"""
# ruff: noqa: E402
import os
import sys
from pathlib import Path
from unittest.mock import patch

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "ARROW_NUM_THREADS"):
    os.environ[variable] = "1"
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))

import numpy as np
import pandas as pd
import pyarrow as pa

from cltester.config import PERIODS, ROOT, TICK
from cltester.data import Bars, load_period, to_ticks

END = "2018-01-01"
MINUTE = pd.Timedelta(minutes=1)
HOLDS = [30, 60, 45, 30, 30, None, 120, 90, 90, 90, 90, 60, 60, 60, 60, 60]
PATH = [-30, -15, -5, 1, 5, 15, 30, 60]
COST = 2.404


def cluster(score, day):
    sums = pd.Series(score).groupby(np.asarray(day)).sum().to_numpy()
    n = len(sums)
    return np.linalg.norm(sums) * np.sqrt(n / (n - 1)) if n > 1 else np.nan


def mean(x, day):
    x = np.asarray(x, dtype=float)
    valid = np.isfinite(x)
    if not valid.any():
        return np.nan, np.nan, 0
    x = x[valid]
    avg = x.mean()
    return avg, cluster((x - avg) / len(x), np.asarray(day)[valid]), len(x)


def cell(x, day):
    avg, se, n = mean(x, day)
    return f"{avg:.2f} ± {se:.2f} ({n})"


def corr(x, y, day):
    x = (x - x.mean()) / x.std()
    y = (y - y.mean()) / y.std()
    r = np.mean(x * y)
    score = x * y - r * (x*x + y*y) / 2
    return r, cluster(score / len(x), day)


def quote_spread(frame):
    cols = ["ts_recv", "raw_symbol", "bid_px_00", "ask_px_00", "bid_sz_00", "ask_sz_00"]
    quote = pd.concat([
        pd.read_parquet(p, columns=cols, filters=[("ts_recv", "<", pd.Timestamp(END, tz="UTC"))],
                        use_threads=False)
        for p in sorted((ROOT / "data/mathlab").glob("CL.v.0_bbo-1m_*.parquet"))
    ]).set_index("ts_recv").reindex(pd.DatetimeIndex(frame.ts) + MINUTE)
    width = (quote.ask_px_00 - quote.bid_px_00).to_numpy() / TICK
    good = ((quote.raw_symbol.to_numpy() == frame.raw_symbol.to_numpy()) &
            (quote.bid_sz_00.to_numpy() > 0) & (quote.ask_sz_00.to_numpy() > 0) &
            np.isfinite(width) & (width > 0))
    return np.where(good, width, np.nan)


def anatomy(frame, b, segment, spread):
    ledger = pd.read_csv(HERE.parents[1] / "trials.csv")
    trials = ledger.loc[ledger.phase.eq("discovery"), ["cohort", "id", "owner_fill_net", "trades", "net"]]
    assert len(trials) == 16 and trials.id.is_unique
    cash = frame.ct_minute.between(510, 809)
    day_range = pd.Series(b.h[cash]).groupby(b.day_id[cash]).max() - pd.Series(
        b.l[cash]).groupby(b.day_id[cash]).min()
    distance = (day_range.reindex(np.unique(b.day_id)).shift().rolling(20, min_periods=14)
                .mean().div(2).round().clip(10, 100).to_numpy())
    anchor = pd.Series(np.arange(len(b))[frame.ct_minute.eq(509)],
                       index=b.day_id[frame.ct_minute.eq(509)])
    last = np.flatnonzero(b.last_of_day | b.last_of_sym)
    ns = b.ts.as_unit("ns").asi8
    clock = frame.ct_minute.to_numpy()
    fills = []
    for trial, hold in zip(trials.itertuples(index=False), HOLDS, strict=True):
        model = trial.id
        t = pd.read_csv(HERE.parent / trial.cohort / f"discovery_{model}.csv",
                        parse_dates=["entry_ts", "exit_ts"])
        entry, exit_ = (b.ts.get_indexer(t[col]) for col in ("entry_ts", "exit_ts"))
        assert (entry > 0).all() and (exit_ >= entry).all()
        day = b.day_id[entry]
        side = t.side.to_numpy()
        price, out = to_ticks(t.entry), to_ticks(t.exit)
        signal = entry - 1
        assert ((b.ts[entry] - b.ts[signal]) == MINUTE).all(), model
        gross = side * (out - price)
        assert abs((gross - .404).sum() * 10 - trial.owner_fill_net) <= .51, model
        cap_drop = side * (price - b.c[signal]) == 10
        assert (~cap_drop).sum() == trial.trades, model
        assert abs((gross[~cap_drop] - COST).sum() * 10 - trial.net) <= .51, model
        t = t.assign(model=model, day=day, year=pd.DatetimeIndex(b.trading_day[entry]).year,
                     gross=gross, cap_drop=cap_drop)
        for h in PATH:
            offset = h if h < 0 else h - 1
            origin = signal if h < 0 else entry
            mark = b.ts.get_indexer(b.ts[origin] + offset * MINUTE)
            valid = (mark >= 0) & (segment[mark] == segment[origin])
            move = side * (b.c[signal] - b.c[mark]) if h < 0 else side * (b.c[mark] - price)
            t[f"p{h}"] = np.where(valid, move, np.nan)
        stop, terminal, vol, trend, quote_cost = [], [], [], [], []
        bars = hold if hold is not None else 900 - clock[entry]
        ends = np.minimum(entry + bars - 1, last[np.searchsorted(last, entry)])
        caps = np.searchsorted(ns, ns[entry] + (910 - clock[entry]).astype("int64") * MINUTE.value)
        for i, j, s, p, d, end, session_cap in zip(entry, exit_, side, price, day, ends, caps, strict=True):
            k = min(end, session_cap)
            level = s * b.c[i - 1] - distance[d]
            adverse = b.l if s == 1 else -b.h
            hits = np.flatnonzero(adverse[i:min(end + 1, session_cap)] <= level)
            stopped = bool(len(hits))
            expected = min(s * (p if j == i else b.o[j]), level) if stopped else (
                s * (b.o[k] if k == session_cap else b.c[k]))
            assert j == (i + hits[0] if stopped else k) and s * out[len(stop)] == expected, model
            stop.append(stopped)
            terminal.append(s * ((b.o[k] if k == session_cap else b.c[k]) - p))
            recent = i - 31
            valid = segment[recent] == segment[i - 1] and ns[i] - ns[recent] == 31 * MINUTE.value
            vol.append(np.sqrt(np.mean(np.diff(b.c[recent:i])**2)) if valid else np.nan)
            a = anchor.get(d, -1)
            trend.append(s * (b.c[i - 1] - b.c[a])
                         if 0 <= a < i - 1 and segment[a] == segment[i - 1] else np.nan)
            exit_quote = j - 1 if stopped or j == session_cap else j
            quote_cost.append(.404 + (spread[i - 1] + spread[exit_quote]) / 2)
        fills.append(t.assign(stop=stop, terminal=terminal, vol=vol, trend=trend, distance=distance[day],
                              spread=spread[signal], quote_cost=quote_cost))
    return pd.concat(fills, ignore_index=True)


def trade_summary(t):
    print("gross ticks [pointwise 95% CI]; path cells mean ± day SE (n)")
    print("Stop distance at clip bounds", cell(100*t.distance.isin([10, 100]), t.day))
    print("Gross loss worse than 100 ticks", cell(100*(t.gross < -100), t.day), "worst", t.gross.min())
    for model, g in t.groupby("model"):
        d = g.day
        avg, se, n = mean(g.gross, d)
        paths = " | ".join(cell(g[f"p{h}"], d) for h in PATH)
        net = g.loc[~g.cap_drop, "gross"] - COST
        print(f"{model} {n} {avg:.2f} [{avg-1.96*se:.2f},{avg+1.96*se:.2f}] SE={se:.2f}"
              f" stressed={net.mean():.2f} cap drops={g.cap_drop.sum()} | {paths}")
        print(f"  stopped {g.stop.sum()}/{n}; timed minus gross {cell(g.terminal-g.gross, d)};"
              f" quote cost {cell(g.quote_cost, d)}; long {cell(g.gross.where(g.side==1), d)};"
              f" short {cell(g.gross.where(g.side==-1), d)}")
        print("  year gross " + " | ".join(f"{y} {cell(z.gross, z.day)}" for y, z in g.groupby("year")))
        tail = net.groupby(d).sum().nlargest(5).sum()
        print(f"  stressed ticks ex best five = {net.sum()-tail:.1f}; "
              f"gross MDE above cost (one-sided 80%, Bonferroni 16) = {COST+3.58*se:.2f}")


def dependence(t, days):
    kept = t.loc[~t.cap_drop].assign(net=lambda x: x.gross - COST)
    wide = kept.groupby(["day", "model"]).net.sum().unstack().reindex(days)
    active = wide.notna().sum(axis=1)
    daily = wide.fillna(0)
    r = daily.corr().to_numpy()
    rank = np.trace(r)**2 / np.sum(r*r)
    blocked_r = daily.groupby(np.arange(len(daily)) // 10).sum().corr().to_numpy()
    block_rank = np.trace(blocked_r)**2 / np.sum(blocked_r**2)
    ii, jj = np.triu_indices(len(r), 1)
    overlap, same_side, coloss = [], [], []
    sides = np.sign(kept.groupby(["day", "model"]).side.sum().unstack().reindex(days))
    for i, j in zip(ii, jj, strict=True):
        a, b = wide.iloc[:, i], wide.iloc[:, j]
        both = a.notna() & b.notna()
        n = int(both.sum())
        if n:
            same_side.append((sides.iloc[:, i][both] == sides.iloc[:, j][both]).sum())
            overlap.append(n)
        if n >= 30:
            loss_a, loss_b = a[both] < 0, b[both] < 0
            excess = (loss_a - loss_a.mean()) * (loss_b - loss_b.mean())
            coloss.append(excess)
            r_loss, se_loss = corr(loss_a, loss_b, a[both].index)
            print(a.name, b.name, "shared", n, f"co-loss excess {excess.mean():.3f}",
                  f"loss correlation {r_loss:.3f} ± {se_loss:.3f}")
    print(f"Days active {(active>0).sum()}/{len(days)}, >=2 {(active>=2).sum()}; "
          f"co-active pair-days {sum(overlap)}, same-side {sum(same_side)/sum(overlap):.3f}; "
          f"flat-inclusive P&L correlation median {np.median(r[ii,jj]):.3f}, "
          f"min/max {r[ii,jj].min():.3f}/{r[ii,jj].max():.3f}; effective rank {rank:.2f}"
          f" (10-session sums {block_rank:.2f})")
    pooled = pd.concat(coloss)
    print("Pooled co-loss excess percentage points", cell(100*pooled, pooled.index))
    for index in [np.argmin(r[ii, jj]), np.argmax(r[ii, jj])]:
        i, j = ii[index], jj[index]
        a, b = daily.iloc[:, i], daily.iloc[:, j]
        print(a.name, b.name, "daily P&L correlation (day SE)", corr(a, b, days))

    # Within-model slopes remove model intercepts, with observation-weighted trade days.
    print("Within-model stressed ticks by regime, coefficient ± day SE")
    for key, label, x in [
        ("vol", "above own median prior 30m RMS", t.vol > t.groupby("model").vol.transform("median")),
        ("spread", "entry spread > 1 tick", t.spread > 1.01),
        ("trend", "aligned with cash-session move", t.trend > 0),
        ("year", "per calendar year", t.year - 2010),
        ("side", "long vs short", t.side > 0),
    ]:
        g = kept.assign(x=x).dropna(subset=[key])
        if key == "trend":
            g = g.loc[g.trend.ne(0)]
        u = g.x.astype(float) - g.groupby("model").x.transform("mean")
        y = g.net - g.groupby("model").net.transform("mean")
        denom = np.dot(u, u)
        beta = np.dot(u, y) / denom
        print(label, f"{beta:.2f} ± {cluster(u*(y-beta*u)/denom, g.day):.2f}", len(g))


def market(frame, b, segment):
    print("CL around fixed 11:00 CT close boundary, adjacent same-length windows")
    anchors = np.flatnonzero(frame.ct_minute.eq(659))
    print("minutes n sign-hit% (SE) return-r (SE) absolute-return-r (SE) range-r (SE) VR (SE)")
    for h in (5, 15, 30, 60, 120):
        a = anchors[(segment[anchors-h] == segment[anchors+h]) &
                    (b.ts[anchors+h] - b.ts[anchors-h] == 2*h*MINUTE)]
        d = b.day_id[a]
        left = a[:, None] + np.arange(-h + 1, 1)
        right = a[:, None] + np.arange(1, h + 1)
        prev = b.c[a] - b.c[a-h]
        future = b.c[a+h] - b.c[a]
        nonzero = (prev != 0) & (future != 0)
        agree = 100 * (np.sign(prev[nonzero]) == np.sign(future[nonzero]))
        past_range = b.h[left].max(axis=1) - b.l[left].min(axis=1)
        next_range = b.h[right].max(axis=1) - b.l[right].min(axis=1)
        minute = b.c[right] - b.c[right-1]
        # Delta method for the ratio of centered per-day variance contributions.
        longer = (future - future.mean())**2
        shorter = ((minute - minute.mean())**2).mean(axis=1) * h
        vr = longer.mean() / shorter.mean()
        vr_se = cluster((longer - vr*shorter) / (len(a)*shorter.mean()), d)
        def fmt(pair):
            value, se = pair[:2]
            return f"{value:.3f} ± {se:.3f}"
        print(h, len(d), fmt(mean(agree, d[nonzero])), fmt(corr(prev, future, d)),
              fmt(corr(abs(prev), abs(future), d)), fmt(corr(past_range, next_range, d)), fmt((vr, vr_se)))
        if h == 30:
            daily = pd.Series(past_range, index=b.day_id[a]).reindex(np.unique(b.day_id))
            scaled = daily / daily.shift().rolling(60, min_periods=40).mean()
            years = pd.DatetimeIndex(b.trading_day[a]).year
            for y in np.unique(years):
                keep = years == y
                print(y, "30m range", cell(past_range[keep], d[keep]),
                      "60d scaled", cell(scaled.loc[d[keep]], d[keep]))


def main():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    assert np.allclose(mean([0, 2, 4], [0, 0, 1])[:2], [2, 4/3])
    with patch.dict(PERIODS, {"dev": (PERIODS["dev"][0], END)}):
        frame = load_period("dev")
    assert frame.ts.max() < pd.Timestamp(END, tz="UTC")
    b = Bars.from_frame(frame)
    segment = np.r_[0, np.cumsum(b.last_of_day[:-1] | b.last_of_sym[:-1])]
    t = anatomy(frame, b, segment, quote_spread(frame))
    trade_summary(t)
    dependence(t, np.unique(b.day_id))
    market(frame, b, segment)


if __name__ == "__main__":
    main()
