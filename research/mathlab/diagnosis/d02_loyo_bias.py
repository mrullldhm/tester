"""D02: is M03's only LEAD (all past moves together -> next 240 minutes, r = -0.116) made by the ruler?

    .venv/bin/python -m research.mathlab.diagnosis.d02_loyo_bias
Leave-one-year-out predictions of pure noise correlate NEGATIVELY with the outcome: a year with a high average leaves
a low average in its training years. Here the next moves are shifted by 60 or more whole days against the past moves, so
no real link is left; M03's own code is run on them. Decided before running: artefact if more than 0.7% (5% / 7 cells)
of the shifts give r <= -0.116.
"""

import numpy as np
import pandas as pd

from .. import HERE, lab
from ..grid import Grid
from ..measure_map import table, together


def main() -> None:
    df = lab.load("C04", "discovery")
    g = Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True))
    years = pd.DatetimeIndex(g.days).year.to_numpy()
    seen = pd.read_csv(HERE / "results" / "M03.csv").query("past == 'together'").set_index("next")["r"]
    rows = {}
    for f in (30, 240, 360):
        t = table(g, f)
        slots = len(t) // len(g.days)  # rows: slot after slot, days in order inside each
        y = t["Y"].to_numpy().reshape(slots, -1)
        r = []
        for shift in np.unique(np.linspace(60, len(g.days) - 60, 600).astype(int)):
            _, p, out = together(t.assign(Y=np.roll(y, shift, axis=1).ravel()), years)
            r.append(np.corrcoef(p, out)[0, 1])
        r = np.array(r)
        rows[f] = {"seen": seen[f], "noise_mean": r.mean(), "noise_sd": r.std(), "noise_2.5%": np.quantile(r, 0.025),
                   "noise_97.5%": np.quantile(r, 0.975), "share_as_low": (r <= seen[f]).mean()}
    out = pd.DataFrame(rows).T
    out.to_csv(HERE / "results" / "D02.csv", index_label="next")
    print(out.round(4).to_string())


if __name__ == "__main__":
    main()
