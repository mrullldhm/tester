"""D01, part 2: the forecast skill the account demands, against the skill our 16 models had. No strategy is run.

    .venv/bin/python -m research.mathlab.diagnosis.d01_skill
Skill = mean gross move / root mean square move of a trade (a correlation-like number; 0 = no foresight, 1 = perfect).
Law: yearly Sharpe after costs = sqrt(trades per year) x (skill - cost / size of move).
"""

import numpy as np
import pandas as pd

from .. import HERE
from ..feasibility import simulate
from .d01 import COST, clustered, trades


def need_net(sigma: float, target: float = 0.5) -> float:
    lo, hi = 0.0, 12.0
    for _ in range(9):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if simulate(mid, sigma, paths=6000)["pass"] >= target else (mid, hi)
    return hi


def main() -> None:
    t = trades()
    rows = {}
    for name, x in t.groupby("model"):
        rms = np.sqrt((x["gross_ticks"] ** 2).mean())
        mean, se = clustered(x["gross_ticks"], x["trading_day"])
        years = 5 if name == "H17" else 7.57
        n = len(x) / years
        sigma = rms * 10 * np.sqrt(n / 252)
        rows[name] = {"trades_year": n, "move": rms, "skill": mean / rms, "se": se / rms, "cost_skill": COST / rms,
                      "needed": need_net(sigma) / np.sqrt(n) + COST / rms}
    have = pd.DataFrame(rows).T
    have["gap_in_se"] = (have["needed"] - have["skill"]) / have["se"]
    print("== skill we had, skill eaten by cost, skill needed to pass half of all Combines with 1 CL")
    print(have.round(3).to_string())
    have.round(4).to_csv(HERE / "results" / "D01" / "skill.csv")

    print("\n== skill needed, by size of move per trade (ticks) and trades a year; 1 CL, cost 2.4 ticks")
    sizes, counts = (15, 25, 40, 60, 90), (25, 50, 100, 250, 500, 1000)
    free = pd.DataFrame({n: {m: need_net(m * 10 * np.sqrt(n / 252)) / np.sqrt(n) for m in sizes} for n in counts})
    table = free.add(COST / free.index.to_series(), axis=0)
    print(table.round(3).to_string())
    table.round(4).to_csv(HERE / "results" / "D01" / "skill_needed.csv")
    print("\n== the same with zero cost: what the account alone demands\n" + free.round(3).to_string())

    print("\n== lowest skill any design can get away with (250 trades a year, best move size), by cost and goal")
    sizes = (6, 8, 10, 15, 20, 25, 30, 40, 60)
    rows = {}
    for goal in (0.35, 0.40, 0.50):
        need = {m: need_net(m * 10, goal) / np.sqrt(250) for m in sizes}
        for cost in (0.4, 1.0, 1.4, 1.9, 2.4):
            best = min(sizes, key=lambda m: need[m] + cost / m)
            rows.setdefault(cost, {})[f"goal {goal:.0%}"] = f"{need[best] + cost / best:.3f} at {best} ticks"
    print(pd.DataFrame(rows).T.to_string())
    pd.DataFrame(rows).T.to_csv(HERE / "results" / "D01" / "skill_floor.csv", index_label="cost_ticks")

    z = have["skill"] / have["se"]
    mean, se = clustered(t["gross_ticks"], t["trading_day"])
    print(f"\npooled gross, all {len(t)} trades: {mean:.2f} ticks, se {se:.2f}; equal weight per model: "
          f"{t.groupby('model')['gross_ticks'].mean().mean():.2f}; sum of t / 4 = {z.sum() / 4:.2f}")
    print("spread of the 16 t-values (1.0 = pure noise around one common mean):", round(float(z.std()), 2))

    follow = ["H01", "H03", "H04", "H06", "H08", "H09", "H10", "H13"]
    big = pd.read_csv(HERE / "results" / "D01" / "paths.csv", parse_dates=["trading_day"])
    print("\n== drift after entry with standard errors: models that follow a move, then all others")
    for name, x in (("follow", big[big["model"].isin(follow)]), ("others", big[~big["model"].isin(follow)])):
        print(name, {k: tuple(round(v, 2) for v in clustered(x[k].dropna(), x.loc[x[k].notna(), "trading_day"]))
                     for k in ("p1", "p5", "p15", "p30", "p60", "p90")})
    for name in ("H03", "H04", "H09", "H13"):
        x = big[(big["model"] == name) & big["p5"].notna()]
        print(name, "first 5 minutes", tuple(round(v, 2) for v in clustered(x["p5"], x["trading_day"])))


if __name__ == "__main__":
    main()
