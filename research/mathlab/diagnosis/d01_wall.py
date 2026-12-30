"""D01, part 3: is the skill wall real? Uses the real shapes of existing trades (fat tails, stops, idle days).

    .venv/bin/python -m research.mathlab.diagnosis.d01_wall
Trades of a model lose their own average, get a made-up one, and run through the Combine simulator in shuffled day
order. The made-up average that passes half of all attempts is the skill needed. It is not a result of any model.
"""

from multiprocessing import Pool

import numpy as np
import pandas as pd

from cltester.config import COMBINE_50K
from cltester.topstep import _by_day, run_attempt

from .. import HERE
from .d01 import COST, trades


def pass_rate(t: pd.DataFrame, bonus: float, slots: int, seeds: int = 60, starts: int = 12) -> float:
    x = pd.DataFrame({"trading_day": t["trading_day"], "qty": 1, "net": t["shape"] + bonus,
                      "mae": np.minimum(t["mae_shape"] + bonus, t["shape"] + bonus)})
    lists = list(_by_day(x, COMBINE_50K).values())
    won = done = 0
    for seed in range(seeds):
        rng = np.random.default_rng(seed)
        days = [pd.Timestamp("2000-01-01") + pd.Timedelta(days=k) for k in range(max(slots, 2000))]
        where = rng.choice(len(days), size=int(round(len(lists) * len(days) / slots)), replace=False)
        book = {days[w]: lists[rng.integers(len(lists))] for w in where}
        for k in rng.integers(0, len(days) // 2, starts):
            a = run_attempt(book, days, int(k))
            won += a.outcome == "pass"
            done += a.outcome != "open"
    return won / max(done, 1)


def one(name: str) -> dict:
    t = trades()
    x = t[t["model"] == name].copy()
    mean, rms = x["gross"].mean(), np.sqrt((x["gross"] ** 2).mean())
    x["shape"] = x["gross"] - mean
    x["mae_shape"] = x["mae"] + 4.04 - mean
    slots = 1290 if name == "H17" else 1942
    lo, hi = 0.0, 0.5
    for _ in range(7):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if pass_rate(x, mid * rms - COST * 10, slots) >= 0.5 else (mid, hi)
    return {"model": name, "had": mean / rms, "needed_real_shape": hi,
            "pass_no_gross_edge": pass_rate(x, -COST * 10, slots), "pass_no_edge_no_cost": pass_rate(x, 0, slots)}


def main() -> None:
    with Pool(3) as pool:
        out = pd.DataFrame(pool.map(one, sorted(trades()["model"].unique()), chunksize=1)).set_index("model")
    out["needed_bell_curve"] = pd.read_csv(HERE / "results" / "D01" / "skill.csv", index_col=0)["needed"]
    print(out.round(3).to_string())
    print("average:", out.mean().round(3).to_dict())
    out.round(4).to_csv(HERE / "results" / "D01" / "wall_check.csv")


if __name__ == "__main__":
    main()
