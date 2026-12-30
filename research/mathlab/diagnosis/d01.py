"""D01: why did 16 models fail? Anatomy of trades that already exist, and of CL itself. No new strategy, no search.

    .venv/bin/python -m research.mathlab.diagnosis.d01
Discovery years only (2010-06..2017). In-sample description: it may shape questions, never prove an edge.
"""

import numpy as np
import pandas as pd

from .. import HERE, extra, lab
from ..grid import Grid, past, sess

COST = 2.404
PATH = (-60, -30, -5, 1, 5, 15, 30, 60, 90)


def trades() -> pd.DataFrame:
    parts = [pd.read_csv(p, parse_dates=["entry_ts", "exit_ts", "trading_day"]).assign(model=p.stem[-3:])
             for p in sorted((HERE / "results").glob("C*/discovery_H*.csv"))]
    t = pd.concat(parts, ignore_index=True)
    t["gross_ticks"] = t["gross"] / 10
    return t


def clustered(x: pd.Series, day: pd.Series) -> tuple[float, float]:
    """Mean and its standard error with trades of one day treated as one draw."""
    m = x.mean()
    return m, float(np.sqrt(((x - m).groupby(day).sum() ** 2).sum()) / len(x))


def show(title: str, df: pd.DataFrame, name: str) -> None:
    df.to_csv(HERE / "results" / "D01" / f"{name}.csv")
    print(f"\n== {title}\n{df.to_string()}")


def main() -> None:
    (HERE / "results" / "D01").mkdir(exist_ok=True)
    df = lab.load("C04", "discovery")
    g = Grid(df)
    t = trades()
    q = extra.quotes(g)
    days = pd.DatetimeIndex(g.days)
    d = days.get_indexer(t["trading_day"])
    ct = t["entry_ts"].dt.tz_convert("America/Chicago")
    m = ((ct.dt.hour * 60 + ct.dt.minute - 17 * 60) % 1440).to_numpy()

    # 1. gross edge against friction; the path of price around entry, without stop or exit
    for k in PATH:
        at = m + k - 1  # close of the k-th bar held; negative: k minutes before entry
        same = g.sym[d, at] == g.sym[d, m]
        t[f"p{k}"] = np.where(same, (g.close[d, at] - t["entry"] * 100) * t["side"], np.nan)
    t[["model", "trading_day", *[f"p{k}" for k in PATH]]].to_csv(HERE / "results" / "D01" / "paths.csv", index=False)
    spread = q["ask"] - q["bid"]
    t["spread"] = spread[d, m - 1]
    rows = {}
    for name, x in t.groupby("model"):
        mean, se = clustered(x["gross_ticks"], x["trading_day"])
        stopped = x["reason"].eq("stop")
        rows[name] = {"n": len(x), "gross": mean, "se": se, "t": mean / se, "low95": mean - 1.96 * se,
                      "high95": mean + 1.96 * se, "real_cost": 0.404 + x["spread"].mean(),
                      "hit": (x["gross_ticks"] > 0).mean(), "avg_abs": x["gross_ticks"].abs().mean(),
                      "stop_share": stopped.mean(),
                      **{f"p{k}": x[f"p{k}"].mean() for k in PATH if k > 0}}
    edge = pd.DataFrame(rows).T
    edge["hit_needed"] = 0.5 + COST / 2 / edge["avg_abs"]
    show("gross ticks per trade, 95% interval, real cost, drift after entry", edge.round(2), "edge")

    # did the stop matter? same entries, price at the planned exit time against the realised result
    hold = {"H01": 30, "H03": 60, "H04": 45, "H06": 30, "H07": 30, "H09": 120, "H10": 90, "H11": 90, "H12": 90,
            "H13": 90, "H14": 60, "H15": 60, "H16": 60, "H17": 60, "H18": 60}
    rows = {}
    for name, h in hold.items():
        x = t[t["model"] == name]
        i, j = d[x.index], m[x.index] + h - 1
        free = np.where(g.sym[i, j] == g.sym[i, m[x.index]], (g.close[i, j] - x["entry"] * 100) * x["side"], np.nan)
        diff = pd.Series(x["gross_ticks"].to_numpy() - free, index=x.index)
        mean, se = clustered(diff.dropna(), x.loc[diff.dropna().index, "trading_day"])
        rows[name] = {"with_stop": x["gross_ticks"].mean(), "time_exit_only": np.nanmean(free), "stop_effect": mean,
                      "se": se}
    show("what the stop did", pd.DataFrame(rows).T.round(2), "stop")

    # 2. how many independent bets? daily gross P&L of the models, and the eigenvalues of their correlation
    daily = t.pivot_table(index="trading_day", columns="model", values="gross_ticks", aggfunc="sum").reindex(
        days[days >= "2010-06-01"]).fillna(0)
    ev = np.linalg.eigvalsh(daily.corr().to_numpy())
    print("\n== independent bets among 16 models (participation ratio):", round(ev.sum() ** 2 / (ev ** 2).sum(), 1))
    corr = daily.corr().where(~np.eye(len(ev), dtype=bool)).stack()
    print("largest correlations:", corr.sort_values(ascending=False).iloc[::2].head(6).round(2).to_dict())

    # 3. regimes known before entry, pooled over all models
    rth = slice(sess("08:30"), sess("13:30"))
    seen = np.isfinite(g.close[:, rth]).any(axis=1)
    span = np.full(len(days), np.nan)
    span[seen] = np.nanmax(g.high[seen, rth], axis=1) - np.nanmin(g.low[seen, rth], axis=1)
    level = past(span, "mean", days=20)
    price = np.r_[np.nan, g.at(g.close, "13:29")[:-1]]
    t["vol_pct"] = (level / price * 100)[d]
    follow = np.sign(t["p-30"]) < 0  # price moved the trade's way in the 30 minutes before entry
    t["kind"] = np.where(follow, "with last 30m", "against last 30m")
    t["year"] = t["trading_day"].dt.year
    t["vol"] = pd.cut(t["vol_pct"], [0, 1.5, 2.5, 100], labels=["calm <1.5%", "normal", "wild >2.5%"])
    t["size_z"] = pd.cut(t["p-30"].abs() / level[d], [-1, 0.1, 0.25, 9], labels=["small", "medium", "large"])
    for keys, name in ((["year"], "year"), (["vol"], "vol"), (["kind"], "kind"), (["kind", "vol"], "kind_vol"),
                       (["kind", "size_z"], "kind_size"), (["side"], "side"), (["year", "side"], "year_side")):
        rows = {}
        for k, x in t.groupby(keys, observed=True):
            mean, se = clustered(x["gross_ticks"], x["trading_day"])
            rows[k] = {"gross": mean, "se": se, "n": len(x)}
        show(f"all trades by {name}", pd.DataFrame(rows).T.round(2), f"by_{name}")

    # 4. CL itself: is direction or size predictable? 30-minute blocks 08:30-14:30, one contract
    blocks = np.array([[f"{(510 + 30 * k) // 60:02d}:{(510 + 30 * k) % 60:02d}",
                        f"{(539 + 30 * k) // 60:02d}:{(539 + 30 * k) % 60:02d}"] for k in range(12)])
    r = np.array([np.where(g.same_sym((a, 0), (b, 0)), g.at(g.close, b) - g.at(g.open, a), np.nan) for a, b in blocks])
    z = r / np.array([past(np.abs(x), "mean") for x in r])
    rows = {}
    for name, a in (("direction", z), ("size", np.abs(z))):
        x, y = a[:-1].ravel(), a[1:].ravel()
        ok = np.isfinite(x) & np.isfinite(y)
        rows[f"{name}: next 30m on last 30m"] = {"corr": np.corrcoef(x[ok], y[ok])[0, 1], "n": ok.sum()}
        am, pm = np.nansum(z[:4], axis=0), np.nansum(z[4:8], axis=0)
        am, pm = (am, pm) if name == "direction" else (np.abs(am), np.abs(pm))
        rows[f"{name}: 10:30-12:30 on 08:30-10:30"] = {"corr": np.corrcoef(am, pm)[0, 1], "n": len(am)}
    lagged = pd.DataFrame({"y": span, "x": level}).dropna()
    rows["size: today's range on 20-day mean"] = {"corr": lagged.corr().iloc[0, 1], "n": len(lagged)}
    show("what is predictable", pd.DataFrame(rows).T.round(3), "predictable")

    vr = {}
    c = g.close[:, sess("08:30"):sess("14:30")]
    for lo, hi in ((2010, 2012), (2013, 2015), (2016, 2017)):
        x = c[(days.year >= lo) & (days.year <= hi)]
        one = np.nanvar(np.diff(x, axis=1))
        vr[f"{lo}-{hi}"] = {f"{k}m": np.nanvar(x[:, k:] - x[:, :-k]) / (k * one) for k in (5, 15, 30, 60, 120)}
    show("variance ratio (1 random walk, above trends, below reverses)", pd.DataFrame(vr).T.round(3), "variance_ratio")

    # how big an effect could the tests see? smallest true gross edge found 8 times in 10, one model, 5% one-sided
    edge["detectable"] = 2.49 * edge["se"]
    show("smallest gross edge one test could see (80% power)", edge[["gross", "se", "detectable"]].round(1), "power")


if __name__ == "__main__":
    main()
