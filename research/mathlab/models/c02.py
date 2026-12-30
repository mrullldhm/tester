"""Cohort C02: three models, one version each, exactly as written in hypotheses/C02.md. Return format: see c01.py."""

import numpy as np
import pandas as pd

from .. import HERE
from ..grid import Grid, past, sess
from .c01 import NO, _side


def h09(g: Grid):
    """EIA diffusion: follow an extreme first five minutes after the weekly petroleum report."""
    cal = pd.read_csv(HERE / "inputs" / "eia_wpsr.csv", parse_dates=["date"])
    out = []
    for release, before, last in (("09:30", "09:29", "09:34"), ("10:00", "09:59", "10:04")):
        ok = g.same_sym((last, 0), (before, 0))
        r = np.where(ok, g.at(g.close, last) - g.at(g.close, before), NO)
        today = pd.DatetimeIndex(g.days).isin(cal.loc[cal["time_ct"] == release, "date"])
        out.append((last, _side(r, ok & today & (np.abs(r) > past(np.abs(r), "quantile", q=0.9))), 120))
    return out


def h10(g: Grid):
    """Gamma proxy: the morning move continues into the 13:30 settlement on the day after a wide-range day."""
    rth = slice(sess("08:30"), sess("13:30"))
    seen = np.isfinite(g.close[:, rth]).any(axis=1)
    span = np.full(len(g.days), NO)
    span[seen] = np.nanmax(g.high[seen, rth], axis=1) - np.nanmin(g.low[seen, rth], axis=1)
    yesterday = np.r_[NO, span[:-1]]
    ok = g.same_sym(("11:59", 0), ("08:30", 0))
    r = np.where(ok, g.at(g.close, "11:59") - g.at(g.open, "08:30"), NO)
    return [("11:59", _side(r, ok & (yesterday > past(yesterday, "quantile", q=0.8))), 90)]


def h11(g: Grid):
    """Settlement pressure: fade a large move of the last 15 minutes before the 13:30 settlement."""
    ok = g.same_sym(("13:29", 0), ("13:14", 0))
    r = np.where(ok, g.at(g.close, "13:29") - g.at(g.close, "13:14"), NO)
    return [("13:29", _side(-r, ok & (np.abs(r) > past(np.abs(r), "quantile", q=0.8))), 90)]


MODELS = {"H09": h09, "H10": h10, "H11": h11}
