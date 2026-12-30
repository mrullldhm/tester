"""Cohort C03: five models, one version each, exactly as written in hypotheses/C03.md. Return format: see c01.py."""

import numpy as np
import pandas as pd

from .. import HERE
from ..grid import Grid, past, sess
from .c01 import NO, _side


def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def releases(g: Grid, time_ct: str) -> np.ndarray:
    cal = pd.read_csv(HERE / "inputs" / "eia_wpsr.csv", parse_dates=["date"])
    return pd.DatetimeIndex(g.days).isin(cal.loc[cal["time_ct"] == time_ct, "date"])


def window(g: Grid, first: str, last: str) -> tuple[slice, np.ndarray]:
    """Columns first..last, and the days on which every bar exists on one contract."""
    w = slice(sess(first), sess(last) + 1)
    s = g.sym[:, w]
    return w, (s >= 0).all(axis=1) & (s == s[:, :1]).all(axis=1)


def h12(g: Grid):
    """Index roll: funds sell the front contract on business days 5-9, into the settlement."""
    settled = np.isfinite(g.at(g.close, "13:29")).astype(int)
    month = pd.DatetimeIndex(g.days).to_period("M")
    nth = 1 + pd.Series(settled).groupby(month).cumsum().to_numpy() - settled
    roll = (nth >= 5) & (nth <= 9) & (month != month[0])  # the first month of the data may start late
    return [("11:59", np.where(roll, -1, 0), 90)]


def h13(g: Grid):
    """Unscheduled jump: follow a 5-minute return far outside local bipower volatility."""
    news = releases(g, "09:30") | releases(g, "10:00")
    z = []
    for k in range(41):
        a, b = clock(509 + 5 * k), clock(514 + 5 * k)  # 08:29-08:34 ... 11:49-11:54
        r = np.where(g.same_sym((a, 0), (b, 0)), g.at(g.close, b) - g.at(g.close, a), NO)
        z.append(r / past(np.abs(r), "mean"))
    done, out = news.copy(), []
    for k in range(6, 41):
        size = np.abs(z[k - 6:k])
        local = np.sqrt(np.pi / 2 * (size[1:] * size[:-1]).mean(axis=0))
        hit = ~done & (np.abs(z[k]) > 4 * np.maximum(local, 1))  # a missing value compares as False
        out.append((clock(514 + 5 * k), _side(z[k], hit), 90))
        done |= hit
    return out


def h14(g: Grid):
    """Noon flow disagreement: heavy volume leans one way while price went the other way."""
    w, ok = window(g, "11:30", "11:59")
    v = g.volume[:, w]
    flow = ((v - v.mean(axis=1, keepdims=True)) * (g.close[:, w] - g.open[:, w])).sum(axis=1)
    drift = g.at(g.close, "11:59") - g.at(g.open, "11:30")
    z = np.where(ok, np.where(flow * drift <= 0, np.abs(flow), 0), NO)
    return [("11:59", _side(flow, z > past(z, "quantile", q=0.8)), 60)]


def h15(g: Grid):
    """Pre-report unwind: the last hour before the EIA report moves back to the earlier volume-weighted price."""
    out = []
    for release, first, last in (("09:30", "07:30", "08:29"), ("10:00", "08:00", "08:59")):
        w, ok = window(g, first, last)
        x = (g.volume[:, w] * (g.close[:, w][:, -1:] - g.close[:, w])).sum(axis=1)
        out.append((last, _side(-x, ok & releases(g, release)), 60))
    return out


def h16(g: Grid):
    """Opening impact asymmetry: price goes where a unit of volume moves it more."""
    w, ok = window(g, "08:30", "08:59")
    r, v = np.nan_to_num(g.close[:, w] - g.open[:, w]), g.volume[:, w]
    with np.errstate(invalid="ignore", divide="ignore"):
        up, down = (np.where(s * r > 0, np.abs(r), 0).sum(axis=1) / np.where(s * r > 0, v, 0).sum(axis=1)
                    for s in (1, -1))
        x = np.where(ok, (up - down) / (up + down), NO)
    return [("08:59", _side(x, np.abs(x) > past(np.abs(x), "quantile", q=0.8)), 60)]


MODELS = {"H12": h12, "H13": h13, "H14": h14, "H15": h15, "H16": h16}
