"""How much yearly Sharpe do costs take, by holding time? Uses only the size of moves, never their direction.

drag = stressed cost per trade x sqrt(trades per year) / standard deviation of the move over the hold.
need = gross Sharpe (before costs) that passes half of all Combines with 1 CL: the net Sharpe feasibility.py asks for at
that average daily swing, plus the drag. Rough: smooth normal days, no stop, idle days averaged in.
Run: .venv/bin/python -m research.mathlab.cost_wall   (discovery bars; 250 or 50 trades a year)
"""

import numpy as np
import pandas as pd

from cltester.config import FEE_ROUND_TURN, TICK_VALUE

from . import HERE
from .feasibility import simulate
from .grid import Grid
from .lab import EXTRA, load

COST = FEE_ROUND_TURN / TICK_VALUE + 2 * EXTRA  # ticks
WINDOWS = [("13:00", "13:29"), ("14:30", "14:59"), ("10:00", "10:29"), ("12:00", "13:29"), ("09:35", "11:34"),
           ("08:30", "13:29"), ("08:30", "14:59"), ("17:00", "14:59")]


def need(sigma: float) -> float:
    """Smallest Sharpe (0.1 steps) that passes at least half the attempts."""
    return next((round(s, 1) for s in np.arange(0, 8, 0.1) if simulate(s, sigma, paths=8000)["pass"] >= 0.5), np.nan)


def main() -> None:
    g = Grid(load("C01", "discovery"))
    rows = []
    for a, b in WINDOWS:
        move = np.where(g.same_sym((a, 0), (b, 0)), g.at(g.close, b) - g.at(g.open, a), np.nan)
        sd = float(np.nanstd(move))
        row = {"enter": a, "leave": b, "sd_ticks": round(sd, 1), "sd_usd": round(sd * TICK_VALUE)}
        for n in (250, 50):
            drag = COST * n**0.5 / sd
            row[f"drag_{n}"] = round(drag, 2)
            row[f"need_{n}"] = round(need(sd * TICK_VALUE * (n / 252) ** 0.5) + drag, 1)
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "results" / "cost_wall.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
