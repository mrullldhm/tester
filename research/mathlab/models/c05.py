"""Cohort C05: one model on displayed size, exactly as written in hypotheses/C05.md. Return format: see c01.py."""

import numpy as np

from .. import extra
from ..grid import Grid, past
from .c01 import _side
from .c03 import window

EXTRA = True  # bids and offers from data/mathlab are part of the freeze


def h18(g: Grid):
    """Persistent depth: price drifts away from the side where more size rests for half an hour."""
    w, ok = window(g, "10:00", "10:29")
    q = extra.quotes(g)
    bid, ask = q["bid_size"][:, w], q["ask_size"][:, w]
    x = np.where(ok, ((bid - ask) / (bid + ask)).mean(axis=1), np.nan)  # one missing quote makes the day missing
    return [("10:29", _side(x, np.abs(x) > past(np.abs(x), "quantile", q=0.8)), 60)]


MODELS = {"H18": h18}
