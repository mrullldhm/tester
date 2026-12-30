"""How much edge does the 50K Combine need? Brownian daily P&L, no market data.

Each day P&L ~ N(mu, sigma); the intraday low uses the exact Brownian-bridge minimum. Rules come from
cltester.config.COMBINE_50K (end-of-day trailing MLL with lock, consistency target). Fees are part of mu.
Run: .venv/bin/python -m research.mathlab.feasibility
"""

import numpy as np
import pandas as pd

from cltester.config import COMBINE_50K as R

from . import HERE

PATHS, MAX_DAYS, SEED = 20_000, 1000, 20261230


def simulate(sharpe: float, sigma: float, paths: int = PATHS, seed: int = SEED) -> dict:
    """sharpe: annualised, on daily P&L. sigma: daily P&L standard deviation in $."""
    rng = np.random.default_rng(seed)
    mu = sharpe * sigma / np.sqrt(252)
    profit, high, best = np.zeros(paths), np.zeros(paths), np.zeros(paths)
    floor = np.full(paths, -R.max_loss)
    days = np.full(paths, MAX_DAYS)
    out = np.zeros(paths, dtype=int)  # 0 open, 1 pass, -1 fail
    for d in range(1, MAX_DAYS + 1):
        live = np.flatnonzero(out == 0)
        if not len(live):
            break
        x = rng.normal(mu, sigma, len(live))
        low = (x - np.sqrt(x * x - 2 * sigma**2 * np.log(1 - rng.random(len(live))))) / 2
        failed = profit[live] + low <= floor[live]
        profit[live] += x
        best[live] = np.maximum(best[live], x)
        high[live] = np.maximum(high[live], profit[live])
        floor[live] = np.minimum(high[live] - R.max_loss, R.mll_lock - R.start_balance)
        passed = ~failed & (profit[live] >= np.maximum(R.profit_target, best[live] / R.consistency))
        out[live[failed]], out[live[passed]] = -1, 1
        days[live[failed | passed]] = d
    p = float((out == 1).mean())
    # cost per pass: 30-day billing months on 21 trading days, plus a reset for each fail
    cost = (R.monthly_fee * (days / 21).mean() + R.reset_fee * (1 - p)) / p if p else float("inf")
    return {"sharpe": sharpe, "sigma": sigma, "pass": round(p, 3), "open": round(float((out == 0).mean()), 3),
            "median_days": float(np.median(days)), "cost_per_pass": round(cost)}


def main() -> None:
    t = pd.DataFrame([simulate(s, v) for s in (0, 0.5, 1, 1.5, 2, 3) for v in (150, 300, 500, 800, 1200)])
    t.to_csv(HERE / "results" / "feasibility.csv", index=False)
    for c in ("pass", "median_days", "cost_per_pass"):
        print(f"\n{c}\n{t.pivot(index='sharpe', columns='sigma', values=c)}")


if __name__ == "__main__":
    main()
