"""Could a market that switches regime have fooled us? Artificial data only, no CL price.

    .venv/bin/python -m research.mathlab.diagnosis.regime_sim
1,900 days with 11 half-hour pairs. Moves continue with strength s (a correlation) in one regime and reverse with the
same strength in the other, so the average is zero. A regime lasts L days on average. Printed: skill of a fixed rule,
of a trader who always knows the regime, and of one who follows whatever paid over the last W days; and how well recent
payoff forecasts the next day's.
"""

import numpy as np
import pandas as pd

from .. import HERE

DAYS, PAIRS, RUNS, WINDOWS = 1900, 11, 30, (5, 20, 60)


def world(rng: np.random.Generator, s: float, length: int) -> tuple[np.ndarray, np.ndarray]:
    regime = np.where(np.cumsum(rng.random(DAYS) < 1 / length) % 2 == 0, 1, -1)
    x = rng.normal(size=(DAYS, PAIRS))
    y = s * regime[:, None] * x + np.sqrt(1 - s * s) * rng.normal(size=(DAYS, PAIRS))
    return regime, np.sign(x) * y  # payoff of following the last move


def skill(pay: np.ndarray) -> float:
    return float(pay.mean() / np.sqrt((pay ** 2).mean()))


def main() -> None:
    rng, rows = np.random.default_rng(7), []
    for s in (0.0, 0.05, 0.10, 0.20, 0.30):
        for length in (5, 20, 60, 250):
            runs = []
            for _ in range(RUNS):
                regime, pay = world(rng, s, length)
                row = {"fixed_rule": skill(pay), "regime_known": skill(regime[:, None] * pay)}
                day = pay.sum(axis=1)
                total = np.cumsum(np.r_[0, day])
                for w in WINDOWS:
                    past = total[w:DAYS] - total[:DAYS - w]
                    row[f"adaptive_{w}"] = skill(np.sign(past)[:, None] * pay[w:])
                    row[f"persistence_{w}"] = float(np.corrcoef(past, day[w:])[0, 1])
                runs.append(row)
            rows.append({"strength": s, "days_per_regime": length, **pd.DataFrame(runs).mean()})
    out = pd.DataFrame(rows).round(3)
    out.to_csv(HERE / "results" / "regime_sim.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
