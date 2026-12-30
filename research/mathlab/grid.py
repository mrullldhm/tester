"""Bars as a day x minute grid, so a model can say "close at 09:59 CT" and "same clock, last 60 days"."""

import numpy as np
import pandas as pd

from cltester.config import TICK


def sess(hhmm: str) -> int:
    """CT clock time -> minutes since the 17:00 CT open."""
    h, m = map(int, hhmm.split(":"))
    return (h * 60 + m - 17 * 60) % 1440


class Grid:
    """Rows are trading days, columns are session minutes. A missing minute is NaN; pos is -1."""

    def __init__(self, df: pd.DataFrame):
        self.days, d = np.unique(df["trading_day"].to_numpy(), return_inverse=True)
        m = df["sess_minute"].to_numpy()
        shape = (len(self.days), 1440)
        self.pos = np.full(shape, -1)
        self.pos[d, m] = np.arange(len(df))
        self.last_ts = df["ts"].iloc[-1]
        self.name = np.full(shape, "", dtype=object)
        self.name[d, m] = df["raw_symbol"].to_numpy()
        self.sym = np.full(shape, -1)
        self.sym[d, m] = pd.factorize(df["raw_symbol"])[0]
        for name in ("open", "high", "low", "close"):
            a = np.full(shape, np.nan)
            a[d, m] = np.round(df[name].to_numpy() / TICK)  # ticks
            setattr(self, name, a)
        self.volume = np.zeros(shape)
        self.volume[d, m] = df["volume"].to_numpy()

    def at(self, a: np.ndarray, hhmm: str, back: int = 0) -> np.ndarray:
        """Column of `a` at a CT bar, optionally `back` trading days earlier."""
        x = a[:, sess(hhmm)].astype(float)
        return np.r_[np.full(back, np.nan), x[:len(x) - back]] if back else x

    def same_sym(self, *points: tuple[str, int]) -> np.ndarray:
        """True where every (bar, days back) exists and belongs to one contract."""
        s = np.array([self.at(self.sym, t, b) for t, b in points])
        return (s >= 0).all(axis=0) & (s == s[0]).all(axis=0)


def past(x: np.ndarray, how: str, days: int = 60, q: float = 0.5) -> np.ndarray:
    """Statistic over the previous `days` trading days, today excluded. Needs two thirds of them present."""
    r = pd.Series(x).shift(1).rolling(days, min_periods=-(-2 * days // 3))
    return (r.quantile(q) if how == "quantile" else getattr(r, how)()).to_numpy()
