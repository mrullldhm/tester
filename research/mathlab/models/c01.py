"""Cohort C01: six models, one version each, exactly as written in hypotheses/C01.md.

Each function returns a list of (time, side, hold): after the bar at `time` closes, enter in the direction `side`
(+1, -1, 0 = nothing; one value per day) and leave `hold` minutes after entry.
"""

import numpy as np

from ..grid import Grid, past, sess

NO = np.nan


def _side(direction: np.ndarray, ok: np.ndarray) -> np.ndarray:
    return np.where(ok & np.isfinite(direction), np.sign(np.nan_to_num(direction)), 0).astype(int)


def h01(g: Grid):
    """Volume-conditioned impact: follow a big 10-minute move made on big volume."""
    r = g.at(g.close, "09:59") - g.at(g.close, "09:49")
    v = g.volume[:, sess("09:50"):sess("10:00")].sum(axis=1)
    ok = g.same_sym(("09:59", 0), ("09:49", 0))
    r = np.where(ok, r, NO)
    big = (np.abs(r) >= past(np.abs(r), "quantile", q=0.8)) & (v >= past(v, "quantile", q=0.8))
    return [("09:59", _side(r, ok & big), 30)]


def h03(g: Grid):
    """Overnight repricing: follow the session-to-date move when it is over twice its usual size."""
    r = g.at(g.close, "08:29") - g.at(g.open, "17:00")
    ok = g.same_sym(("08:29", 0), ("17:00", 0))
    r = np.where(ok, r, NO)
    return [("08:29", _side(r, ok & (np.abs(r) > 2 * past(np.abs(r), "median"))), 60)]


def h04(g: Grid):
    """CUSUM drift change on standardised 5-minute returns from 08:30, first trigger before noon."""
    ends = [f"{8 + (34 + 5 * k) // 60:02d}:{(34 + 5 * k) % 60:02d}" for k in range(42)]  # 08:34 ... 11:59
    n = len(g.days)
    up, dn, done = np.zeros(n), np.zeros(n), np.zeros(n, bool)
    prev, out = "08:29", []
    alive = np.ones(n, bool)
    for t in ends:
        ok = g.same_sym((t, 0), (prev, 0))
        r = np.where(ok, g.at(g.close, t) - g.at(g.close, prev), NO)
        z = r / past(r, "std")
        alive &= np.isfinite(z)
        z = np.nan_to_num(z)
        up, dn = np.maximum(0, up + z - 0.5), np.maximum(0, dn - z - 0.5)
        hit = alive & ~done & ((up >= 5) | (dn >= 5))
        if t != "11:59":  # the trigger bar must close before noon
            out.append((t, np.where(hit, np.where(up >= 5, 1, -1), 0), 45))
        done |= hit
        prev = t
    return out


def h06(g: Grid):
    """Settlement momentum: the move since yesterday's 13:30 settlement continues in the last half hour before it."""
    r = g.at(g.close, "12:59") - g.at(g.close, "13:29", 1)
    return [("12:59", _side(r, g.same_sym(("12:59", 0), ("13:29", 1))), 30)]


def h07(g: Grid):
    """First half-hour (with the overnight gap) predicts the last half-hour of US equity hours."""
    r = g.at(g.close, "08:59") - g.at(g.close, "14:59", 1)
    ok = g.same_sym(("08:59", 0), ("14:59", 1), ("14:29", 0))
    return [("14:29", _side(r, ok), 30)]


def h08(g: Grid):
    """Noise area: follow the first half-hourly close outside open x (1 +/- usual move at that clock time)."""
    o = g.at(g.open, "08:30")
    done, out = np.zeros(len(g.days), bool), []
    for k in range(9):  # 08:59, 09:29, ... 12:59
        m = 8 * 60 + 59 + 30 * k
        t = f"{m // 60:02d}:{m % 60:02d}"
        ok = g.same_sym((t, 0), ("08:30", 0))
        move = np.where(ok, g.at(g.close, t) / o - 1, NO)
        hit = ok & ~done & (np.abs(move) > past(np.abs(move), "mean", days=14))
        out.append((t, _side(move, hit), 15 * 60 - (m + 1)))  # leave at 15:00 CT
        done |= hit
    return out


MODELS = {"H01": h01, "H03": h03, "H04": h04, "H06": h06, "H07": h07, "H08": h08}
