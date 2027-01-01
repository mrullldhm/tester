"""Step 3: how good must the setup be? Spec: step3_spec.md. Uses signal dates and stop sizes only, no later price.

    python -m studies.ict_structure_engine.step3
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from cltester.config import COMBINE_50K, FEE_ROUND_TURN, TICK_VALUE

from .run import HERE, OURS, VERSIONS, discovery, log, tradable

COSTS = {"owner": FEE_ROUND_TURN, "stress": FEE_ROUND_TURN + 2 * TICK_VALUE}
STRENGTHS = np.round(np.arange(0, 0.601, 0.02), 2)
PASSES = 4000
YEARS = 7.57  # 2010-06-07 to 2017-12-31
FLATTEN = 1330  # session minute of 15:10 CT


def usable() -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    bars = discovery()
    s = tradable(pd.read_csv(OURS)).copy()
    end = pd.to_datetime(s["end_ts"], utc=True)
    ct = end.dt.tz_convert("America/Chicago")
    next_minute = (ct.dt.hour * 60 + ct.dt.minute + 5 - 17 * 60) % 1440
    slot = bars["ts"].dt.floor("5min")
    day = pd.Series(bars["trading_day"].to_numpy(), index=slot).groupby(level=0).first()
    s["day"] = day.reindex(end).to_numpy()
    s["risk"] = (s["close"] - s["stop"]).abs()
    return s[next_minute < FLATTEN], pd.DatetimeIndex(np.unique(bars["trading_day"].to_numpy()))


def chances(t: float) -> tuple[float, float]:
    return 1 / (1 + np.exp(-2 * t)), 1 / (1 + np.exp(-2 * t) + np.exp(-4 * t))


def edge(t: float) -> tuple[float, float]:
    """Gross average in R, and average / typical move."""
    p, q = chances(t)
    mean = -(1 - p) + 3 * p * q
    return mean, mean / np.sqrt((1 - p) + 9 * p * q)


def combine(stops: list[np.ndarray], dates: np.ndarray, t: float, cost: float, seed: int) -> dict:
    """Chains of attempts, each run until its pass. Whole chains are simulated side by side."""
    rng = np.random.default_rng(seed)
    p, q = chances(t)
    rules = COMBINE_50K
    chains, n = PASSES, len(stops)
    most = max(len(x) for x in stops)
    risk = np.zeros((n, most))
    for i, x in enumerate(stops):
        risk[i, :len(x)] = x * TICK_VALUE
    start = rng.integers(0, n, chains)
    profit, high, best = np.zeros(chains), np.zeros(chains), np.zeros(chains)
    length, fails, total = np.zeros(chains, int), np.zeros(chains, int), np.zeros(chains, int)
    done = np.zeros(chains, bool)
    tries, passes, days_to_pass = 0, 0, []
    first_outcomes: list[bool] = []
    span = int((dates[-1] - dates[0]) / np.timedelta64(1, "D")) + 1
    limit_days = 40 * 252  # a chain that has no pass after 40 years is cut there
    bill = np.full(chains, np.nan)
    for step in range(limit_days):
        live = np.flatnonzero(~done)
        if not len(live):
            break
        at = (start[live] + step) % n
        floor = np.minimum(high[live] - rules.max_loss, 0.0)
        day, dead = np.zeros(len(live)), np.zeros(len(live), bool)
        for k in range(most):
            r = risk[at, k]
            on = (r > 0) & ~dead
            u = rng.random(len(live))
            gain = np.where(u < 1 - p, -r, np.where(u < 1 - p * q, 0.0, 3 * r)) - cost
            day += np.where(on, gain, 0.0)
            dead |= on & (profit[live] + day <= floor)
        length[live] += 1
        total[live] += 1
        profit[live] += day
        high[live] = np.maximum(high[live], profit[live])
        best[live] = np.maximum(best[live], day)
        won = ~dead & (profit[live] >= np.maximum(rules.profit_target, best[live] / rules.consistency))
        for idx, good in ((live[dead], False), (live[won], True)):
            fresh = fails[idx] == 0
            first_outcomes += [good] * int(fresh.sum())
            tries += len(idx)
            passes += len(idx) if good else 0
        w, d = live[won], live[dead]
        days_to_pass += length[w].tolist()
        first, last = start[w], start[w] + total[w] - 1
        calendar = (dates[last % n] - dates[first]) / np.timedelta64(1, "D") + span * (last // n)
        bill[w] = rules.monthly_fee * (calendar // 30 + 1) + rules.reset_fee * fails[w]
        done[w] = True
        fails[d] += 1
        profit[d] = high[d] = best[d] = 0.0
        length[d] = 0
    return {"pass_rate": float(np.mean(first_outcomes)) if first_outcomes else np.nan,
            "median_days": float(np.median(days_to_pass)) if days_to_pass else np.nan,
            "cost_per_pass": float(np.mean(bill)) if done.all() else np.inf}


def job(args: tuple) -> dict:
    version, case, t, stops, dates = args
    mean, skill = edge(t)
    return {"version": version, "case": case, "t": t, "E": mean, "skill": skill,
            **combine(stops, dates, t, COSTS[case], int(t * 100) + 1)}


def verdict(skill: float) -> str:
    for top, word in ((0.12, "reachable"), (0.22, "demanding"), (0.30, "not believable")):
        if skill <= top:
            return word
    return "cannot work"


def main() -> None:
    s, days = usable()
    jobs = []
    for v in VERSIONS:
        x = s[s.version == v]
        r = x["risk"]
        print(f"\n{v}: {len(x)} usable, {len(x) / YEARS:.0f} a year; stop mean {r.mean():.1f} median {r.median():.0f} "
              f"10% {r.quantile(.1):.0f} 90% {r.quantile(.9):.0f} ticks; "
              f"2 standard errors of E: {2 * (2 / len(x)) ** .5:.3f} R")
        by = r.groupby(x["day"].dt.year).agg(["size", "mean", "median"]).round(1)
        print(by.T.to_string())
        for case, cost in COSTS.items():
            print(f"  break-even {case}: {cost / (r.mean() * TICK_VALUE):.3f} R")
        per_day = r.groupby(x["day"]).apply(np.array)
        stops = [per_day.get(d, np.zeros(0)) for d in days]
        jobs += [(v, case, t, stops, days.to_numpy()) for case in COSTS for t in STRENGTHS]
    with ProcessPoolExecutor(3) as pool:
        out = pd.DataFrame(pool.map(job, jobs, chunksize=4))
    out.round(4).to_csv(HERE / "step3_claude.csv", index=False)
    for (v, case), g in out.groupby(["version", "case"]):
        risk = s.loc[s.version == v, "risk"].mean() * TICK_VALUE
        even = g[g["E"] * risk >= COSTS[case]].iloc[0]
        half = g[g["pass_rate"] >= 0.5].iloc[0]
        good = g[(g["pass_rate"] >= 0.5) & (g["cost_per_pass"] <= 500)]
        print(f"\n{v} / {case}: break-even at skill {even['skill']:.3f}; fair coin passes {g.iloc[0]['pass_rate']:.0%}")
        print(g[g["t"].isin([0, 0.06, 0.1, 0.14, 0.2, 0.26, 0.3, 0.4, 0.5, 0.6])].round(3).to_string(index=False))
        print(f"  pass half, any price: skill {half['skill']:.3f}, ${half['cost_per_pass']:.0f} a pass")
        if len(good):
            b = good.iloc[0]
            p, q = chances(b["t"])
            print(f"  NEEDED: E {b['E']:.2f} R = ${b['E'] * risk:.0f} a trade, skill {b['skill']:.3f}, TP1 {p:.0%}, "
                  f"TP3 {p * q:.0%} -> {verdict(b['skill'])}")
        else:
            print("  NEEDED: not reached at t 0.60 -> cannot work")
    log("step3", "arithmetic, no price after a signal")


if __name__ == "__main__":
    main()
