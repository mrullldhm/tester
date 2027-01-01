"""Step 3: how good must an entry be? Spec: step3_spec.md. Uses entry times and area heights only, no later price.

    python -m studies.twinframe_confluence.step3
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from cltester.config import COMBINE_50K, FEE_ROUND_TURN, TICK_VALUE

from .run import ENTRIES, HERE, VERSION, discovery, log

COSTS = {"owner": FEE_ROUND_TURN, "stress": FEE_ROUND_TURN + 2 * TICK_VALUE}
MIN_STOP = 20
STRENGTHS = np.round(np.arange(0, 0.601, 0.02), 2)
CHAINS = 4000
LONGEST = 40 * 252  # trading days; a chain without a pass by then counts as never
Z = 2.73  # 8 tries


def stops() -> tuple[pd.DataFrame, np.ndarray]:
    bars = discovery()
    e = pd.read_csv(ENTRIES)
    day = pd.Series(bars["trading_day"].to_numpy(), index=pd.DatetimeIndex(bars["ts"]))
    e["day"] = day.reindex(pd.to_datetime(e["ts"], utc=True)).to_numpy()
    e["stop"] = np.maximum(e["top"] - e["bot"] + 1, MIN_STOP)
    e["version"] = e[VERSION].agg("_".join, axis=1)
    return e.sort_values(["version", "ts"]), np.unique(bars["trading_day"].to_numpy())


def combine(risk: np.ndarray, dates: np.ndarray, s: float, cost: float, seed: int) -> dict:
    """Chains of attempts, each until its first pass, side by side. risk: $ per trading day and trade, 0 = no trade."""
    rng, rules, n = np.random.default_rng(seed), COMBINE_50K, len(dates)
    start = rng.integers(0, n, CHAINS)
    profit, high, best, bill = np.zeros(CHAINS), np.zeros(CHAINS), np.zeros(CHAINS), np.full(CHAINS, np.inf)
    days, fails = np.zeros(CHAINS, int), np.zeros(CHAINS, int)
    first_won, lengths = np.zeros(CHAINS, bool), []
    live = np.arange(CHAINS)
    span = int((dates[-1] - dates[0]) / np.timedelta64(1, "D")) + 1
    for step in range(LONGEST):
        at = (start[live] + step) % n
        floor = np.minimum(high[live] - rules.max_loss, 0.0)
        day, dead = np.zeros(len(live)), np.zeros(len(live), bool)
        for k in range(risk.shape[1]):
            r = risk[at, k]
            on = (r > 0) & ~dead
            won = rng.random(len(live)) < (1 + s) / 2
            day += np.where(on, np.where(won, r, -r) - cost, 0.0)
            dead |= on & (profit[live] + day <= floor)
        days[live] += 1
        profit[live] += day
        high[live] = np.maximum(high[live], profit[live])
        best[live] = np.maximum(best[live], day)
        passed = ~dead & (profit[live] >= np.maximum(rules.profit_target, best[live] / rules.consistency))
        w, d = live[passed], live[dead]
        first_won[w] = fails[w] == 0
        lengths += days[w].tolist()
        last = start[w] + step
        calendar = (dates[last % n] - dates[start[w]]) / np.timedelta64(1, "D") + span * (last // n)
        bill[w] = rules.monthly_fee * (calendar // 30 + 1) + rules.reset_fee * fails[w]
        fails[d] += 1
        profit[d] = high[d] = best[d] = 0.0
        days[d] = 0
        live = live[~passed]
        if not len(live):
            break
    return {"pass_rate": first_won.mean(), "median_days": np.median(lengths) if lengths else np.nan,
            "cost_per_pass": bill.mean()}


def job(a: tuple) -> dict:
    version, entries, case, s, risk, dates, shape = a
    return {"version": version, "entries": entries, "case": case, "s": s, "skill": s * shape,
            **combine(risk, dates, s, COSTS[case], int(s * 100) + 1)}


def verdict(skill: float) -> str:
    for top, word in ((0.12, "reachable"), (0.22, "demanding"), (0.30, "not believable")):
        if skill <= top:
            return word
    return "cannot work"


def main() -> None:
    e, dates = stops()
    jobs, facts = [], {}
    for v, g in e.groupby("version"):
        for entries, x in (("all", g), ("first", g.drop_duplicates("day"))):
            r = x["stop"]
            per_day = x.groupby("day")["stop"].apply(np.array)
            risk = np.zeros((len(dates), int(x.groupby("day").size().max())))
            for i, d in enumerate(dates):
                if d in per_day.index:
                    risk[i, :len(per_day[d])] = per_day[d] * TICK_VALUE
            shape = r.mean() / np.sqrt((r ** 2).mean())
            facts[v, entries] = {"n": len(x), "mean": r.mean(), "median": r.median(), "p10": r.quantile(.1),
                                 "p90": r.quantile(.9), "at_min": (r == MIN_STOP).mean(), "over_100": (r > 100).mean(),
                                 **{f"even_{c}": cost / (r.mean() * TICK_VALUE) for c, cost in COSTS.items()},
                                 "step4_bar": Z / len(x) ** .5}
            jobs += [(v, entries, c, s, risk, dates, shape) for c in COSTS for s in STRENGTHS
                     if entries == "all" or c == "stress"]
    print(pd.DataFrame(facts).T.round(3).to_string())
    print("\nmean stop by year\n", e.pivot_table(index="version", columns=e["day"].dt.year, values="stop")
          .round(1).to_string())
    with ProcessPoolExecutor(3) as pool:
        out = pd.DataFrame(pool.map(job, jobs, chunksize=4))
    out.round(4).to_csv(HERE / "step3_claude.csv", index=False)
    rows = []
    for (v, entries, c), g in out.groupby(["version", "entries", "case"]):
        half = g[g["pass_rate"] >= 0.5].head(1)
        good = g[(g["pass_rate"] >= 0.5) & (g["cost_per_pass"] <= 500)].head(1)
        row = {"version": v, "entries": entries, "case": c, "coin_pass": g["pass_rate"].iloc[0],
               "half_skill": half["skill"].squeeze() if len(half) else np.nan,
               "half_cost": half["cost_per_pass"].squeeze() if len(half) else np.nan}
        if len(good):
            b = good.iloc[0]
            row |= {"need_s": b["s"], "win": (1 + b["s"]) / 2, "need_skill": b["skill"], "pass": b["pass_rate"],
                    "days": b["median_days"], "cost": b["cost_per_pass"],
                    "usd_trade": b["s"] * facts[v, entries]["mean"] * TICK_VALUE, "verdict": verdict(b["skill"])}
        else:
            row["verdict"] = "cannot work"
        rows.append(row)
    print("\n", pd.DataFrame(rows).round(3).to_string(index=False))
    log("step3", "arithmetic, no price after an entry")


if __name__ == "__main__":
    main()
