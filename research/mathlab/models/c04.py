"""Cohort C04: one walk-forward ridge forecast, exactly as written in hypotheses/C04.md. Return format: see c01.py."""

import numpy as np
import pandas as pd

from ..grid import Grid, past, sess
from .c01 import NO
from .c03 import clock

HISTORY = "2010-06-01"  # bars loaded from here in every phase: earlier years train the model
SCORE_FROM = "2013-01-01"  # the years before only train
SLOTS = [8 * 60 + 29 + 60 * k for k in range(6)]  # signal bars 08:29 ... 13:29
PENALTY = 3000.0
HURDLE = 2.404  # ticks: the stressed cost, $24.04
CLIP = 5.0


def lag(x: np.ndarray, days: int = 1) -> np.ndarray:
    return np.r_[np.full(days, NO), x[:-days]]


def table(g: Grid) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Features [slot, day, feature], label [slot, day] and scale [slot, day] in ticks."""
    def move(t, back):
        a, b = clock(t - back), clock(t)
        return np.where(g.same_sym((a, 0), (b, 0)), g.at(g.close, b) - g.at(g.close, a), NO)

    night = np.where(g.same_sym(("08:29", 0), ("17:00", 0)), g.at(g.close, "08:29") - g.at(g.open, "17:00"), NO)
    daily = np.where(g.same_sym(("13:29", 0), ("13:29", 1)), g.at(g.close, "13:29") - g.at(g.close, "13:29", 1), NO)
    trend = pd.Series(daily).shift(1).rolling(20, min_periods=14).sum().to_numpy()
    typical = np.nan_to_num((g.high + g.low + g.close) / 3)
    xs, ys, scales = [], [], []
    for k, t in enumerate(SLOTS):
        now, enter, leave = clock(t), clock(t + 1), clock(t + 60)
        y = np.where(g.same_sym((enter, 0), (leave, 0)), g.at(g.close, leave) - g.at(g.open, enter), NO)
        scale = past(np.abs(y), "mean")
        w = slice(sess("17:00"), sess(now) + 1)
        with np.errstate(invalid="ignore", divide="ignore"):
            vwap = (typical[:, w] * g.volume[:, w]).sum(axis=1) / g.volume[:, w].sum(axis=1)
        away = np.where(g.same_sym((now, 0), ("17:00", 0)), g.at(g.close, now) - vwap, NO)
        v30 = g.volume[:, sess(now) - 29:sess(now) + 1].sum(axis=1)
        r30 = move(t, 30)
        parts = [move(t, 5), r30, move(t, 120), night, away, (v30 / past(v30, "mean") - 1) * r30, lag(daily), trend,
                 lag(y)]
        with np.errstate(invalid="ignore", divide="ignore"):
            x = np.clip(np.column_stack(parts) / scale[:, None], -CLIP, CLIP)
            ys.append(np.clip(y / scale, -CLIP, CLIP))
        slot = np.zeros((len(y), len(SLOTS)))
        slot[:, k] = 1
        xs.append(np.hstack([x, slot]))
        scales.append(scale)
    return np.array(xs), np.array(ys), np.array(scales)


def fit(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ridge on standardised features, no intercept (the slot columns carry the level)."""
    mean, std = x.mean(axis=0), x.std(axis=0)
    z = (x - mean) / std
    return np.linalg.solve(z.T @ z + PENALTY * np.eye(z.shape[1]), z.T @ y), mean, std


def h17(g: Grid):
    x, y, scale = table(g)
    year = pd.DatetimeIndex(g.days).year.to_numpy()
    ready = np.isfinite(x).all(axis=2)
    forecast = np.full(y.shape, NO)
    for now in np.unique(year[year >= int(SCORE_FROM[:4])]):
        train = ready & np.isfinite(y) & (year < now)
        beta, mean, std = fit(x[train], y[train])
        use = ready & (year == now)
        forecast[use] = ((x[use] - mean) / std) @ beta
    ticks = forecast * scale
    side = np.where(np.abs(ticks) > HURDLE, np.sign(np.nan_to_num(ticks)), 0).astype(int)
    return [(clock(t), side[k], 60) for k, t in enumerate(SLOTS)]


MODELS = {"H17": h17}
