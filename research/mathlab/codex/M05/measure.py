"""Independent implementation of the frozen M05 measurement."""

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

from cltester.data import add_session, load_bars, to_ticks
from research.mathlab.codex.M03.measure import correlation, moments, normalize, previous

WINDOWS = (30, 60, 120, 240)
PAST = (*(f"{minutes}m" for minutes in WINDOWS), "session", "us_day", "1d", "5d", "20d")
TOGETHER = (0, 4, 5, 6, 7, 8)
SESSIONS = {"asia": (18 * 60, 2 * 60), "europe": (2 * 60, 8 * 60),
            "us": (8 * 60 + 30, 14 * 60 + 30)}
SESSION_OPEN = 17 * 60


def load():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    bars = add_session(load_bars("2010-05-31", "2018-01-01"))
    bars = bars.loc[bars["trading_day"].between("2010-06-01", "2017-12-31")]
    days, day = np.unique(bars["trading_day"].to_numpy(), return_inverse=True)
    minute = bars["sess_minute"].to_numpy()
    assert np.unique(day * 1440 + minute).size == len(bars)
    shape = (len(days), 1440)
    opening = np.full(shape, np.nan)
    closing = np.full(shape, np.nan)
    contract = np.full(shape, -1, dtype=np.int32)
    opening[day, minute] = to_ticks(bars["open"])
    closing[day, minute] = to_ticks(bars["close"])
    contract[day, minute] = pd.factorize(bars["raw_symbol"])[0]
    return pd.DatetimeIndex(days).year.to_numpy(), opening, closing, contract


def ridge_by_year(x, y, years):
    penalty = 1800 * np.eye(x.shape[1])
    prediction = np.full_like(y, np.nan)
    for year in np.unique(years[years >= 2013]):
        train = years < year
        held = years == year
        center = x[train].mean(axis=0)
        scale = x[train].std(axis=0, ddof=0)
        assert np.all(scale > 0)
        design = (x[train] - center) / scale
        target = y[train]
        coef = np.linalg.solve(design.T @ design + penalty, design.T @ (target - target.mean()))
        prediction[held] = ((x[held] - center) / scale) @ coef
    return prediction


def measure(years, opening, closing, contract):
    us_open, us_end = ((minute - SESSION_OPEN) % 1440 for minute in SESSIONS["us"])
    us_move = np.where(contract[:, us_open] == contract[:, us_end - 1],
                       closing[:, us_end - 1] - opening[:, us_open], np.nan)
    last_us = previous(us_move)
    settle_minute = (13 * 60 + 29 - SESSION_OPEN) % 1440
    settle = closing[:, settle_minute]
    settle_contract = contract[:, settle_minute]
    last_settle = previous(settle)
    last_contract = previous(settle_contract)
    increments = np.where(settle_contract == last_contract, settle - last_settle, np.nan)
    trailing = [
        pd.Series(increments).shift().rolling(days - 1, min_periods=minimum).sum().to_numpy()
        for days, minimum in ((5, 3), (20, 14))
    ]

    cells = {}
    for session, (first, stop) in SESSIONS.items():
        first, stop = (first - SESSION_OPEN) % 1440, (stop - SESSION_OPEN) % 1440
        for minutes in WINDOWS:
            start = np.arange(first, stop - minutes + 1, minutes)
            end = start + minutes - 1
            now = start - 1
            symbol = contract[:, start]
            valid = symbol >= 0
            y = normalize(np.where(valid & (symbol == contract[:, end]),
                                   closing[:, end] - opening[:, start], np.nan))

            valid_now = valid & (contract[:, now] == symbol)
            intraday = []
            for past in WINDOWS:
                before = now - past
                intraday.append(np.where(
                    (before >= 0) & valid_now & (contract[:, before] == symbol),
                    closing[:, now] - closing[:, before], np.nan,
                ))
            session_move = np.where(valid_now & (contract[:, :1] == symbol),
                                    closing[:, now] - opening[:, :1], np.nan)
            today = np.where(valid_now & (last_contract[:, None] == symbol),
                             closing[:, now] - last_settle[:, None], np.nan)
            raw = (*intraday, session_move, np.broadcast_to(last_us[:, None], y.shape),
                   today, *(today + move[:, None] for move in trailing))
            x = np.stack([normalize(move) for move in raw], axis=-1)
            for label, predictor in zip(PAST, np.moveaxis(x, -1, 0), strict=True):
                usable = np.isfinite(predictor) & np.isfinite(y)
                if usable.any():
                    day, _ = np.nonzero(usable)
                    cells[session, label, minutes] = moments(
                        predictor[usable], y[usable], day, len(years),
                    )

            design = x[:, :, TOGETHER]
            usable = np.isfinite(design).all(axis=-1) & np.isfinite(y)
            day, _ = np.nonzero(usable)
            target = y[usable]
            prediction = ridge_by_year(design[usable], target, years[day])
            scored = np.isfinite(prediction)
            if scored.any():
                cells[session, "together", minutes] = moments(
                    prediction[scored], target[scored], day[scored], len(years),
                )

            if minutes == 120:
                for minute, target in zip(start, y.T, strict=True):
                    day = np.flatnonzero(np.isfinite(target))
                    if day.size:
                        hour, minute = divmod((minute + SESSION_OPEN) % 1440, 60)
                        cells[session, f"clock {hour:02d}:{minute:02d}", minutes] = moments(
                            np.zeros(day.size), target[day], day, len(years),
                        )
    return cells


def statistics(stats, clock):
    point = np.empty(stats.shape[:-1])
    point[..., ~clock] = correlation(stats[..., ~clock, :])
    drift = stats[..., clock, :]
    point[..., clock] = drift[..., 2] / np.sqrt(drift[..., 0] * drift[..., 4])
    return point


def intervals(stats, clock):
    n_days, n_cells, n_moments = stats.shape
    total = stats.sum(axis=0)
    point = statistics(total, clock)
    rng = np.random.default_rng(0)
    starts = rng.integers(n_days, size=(5000, (n_days + 19) // 20))
    draws = ((starts[:, :, None] + np.arange(20)) % n_days).reshape(5000, -1)[:, :n_days]
    weights = np.stack([np.bincount(draw, minlength=n_days) for draw in draws]).astype(float)
    assert np.all(weights.sum(axis=1) == n_days)
    boot = statistics((weights @ stats.reshape(n_days, -1)).reshape(-1, n_cells, n_moments), clock)
    error = boot.std(axis=0, ddof=1)
    if not np.isfinite(point).all() or not np.isfinite(error).all() or np.any(error <= 0):
        raise ValueError("Undefined statistic or bootstrap standard error")
    critical = np.quantile(np.max(np.abs(boot - point) / error, axis=1), 0.95, method="linear")
    return total[:, 0].astype(int), point, point - critical * error, point + critical * error


def main():
    cells = measure(*load())
    clock = np.array([past.startswith("clock ") for _, past, _ in cells])
    counts, r, low, high = intervals(np.stack(list(cells.values()), axis=1), clock)
    output = Path(__file__).with_name("result.csv")
    temporary = output.with_suffix(".tmp")
    with temporary.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("session", "past", "next", "n", "r", "low", "high"))
        for (session, past, minutes), n, point, lower, upper in zip(
            cells, counts, r, low, high, strict=True,
        ):
            writer.writerow((session, past, minutes, n, float(point), float(lower), float(upper)))
    temporary.replace(output)
    print(f"rows={len(cells)}; n={counts.min()}..{counts.max()}")


if __name__ == "__main__":
    main()
