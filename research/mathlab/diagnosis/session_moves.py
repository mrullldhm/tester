"""Size of CL moves and the real spread by time of day, discovery bars. No direction is used.

    .venv/bin/python -m research.mathlab.diagnosis.session_moves
"""

import numpy as np
import pandas as pd

from .. import HERE, extra, lab
from ..grid import Grid, sess
from .d01 import COST

WINDOWS = ["17:00-18:59", "19:00-20:59", "21:00-22:59", "23:00-00:59", "01:00-02:59", "03:00-04:59", "05:00-06:59",
           "07:00-08:29", "17:00-20:59", "21:00-00:59", "01:00-04:59", "03:00-06:59", "17:00-01:59", "08:30-10:29",
           "10:30-12:29", "12:30-14:29"]


def main() -> None:
    df = lab.load("C04", "discovery")
    g = Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True))
    q = extra.quotes(g)
    spread, late = q["ask"] - q["bid"], pd.DatetimeIndex(g.days).year >= 2016
    rows = {}
    for name in WINDOWS:
        a, b = name.split("-")
        move = np.where(g.same_sym((a, 0), (b, 0)), g.at(g.close, b) - g.at(g.open, a), np.nan)
        w = slice(sess(a), sess(b) + 1)
        rows[name] = {"rms_all": np.sqrt(np.nanmean(move ** 2)), "rms_2016_17": np.sqrt(np.nanmean(move[late] ** 2)),
                      "spread_all": np.nanmean(spread[:, w]), "spread_2016_17": np.nanmean(spread[late][:, w])}
    t = pd.DataFrame(rows).T.round(2)
    t["cost_skill"] = (COST / t["rms_all"]).round(3)
    t.to_csv(HERE / "results" / "session_moves.csv", index_label="window_ct")
    print(t.to_string())


if __name__ == "__main__":
    main()
