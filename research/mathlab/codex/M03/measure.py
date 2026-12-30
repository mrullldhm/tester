"""Independent M03 implementation from the frozen measurement spec."""

import csv
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

from cltester.data import load_period, to_ticks

PAST_MINUTES = (5, 15, 30, 60, 120, 240)
PAST_DAYS = (1, 5, 20)
PAST = (*(f"{p}m" for p in PAST_MINUTES), *(f"{p}d" for p in PAST_DAYS), "together")
FUTURE = (*PAST_MINUTES, 360)


def load():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    bars = load_period("dev")
    bars = bars.loc[bars["trading_day"].between("2010-06-01", "2017-12-31")]
    days, day = np.unique(bars["trading_day"].to_numpy(), return_inverse=True)
    minute = bars["ct_minute"].to_numpy()
    assert np.unique(day * 1440 + minute).size == len(bars)
    shape = (len(days), 1440)
    opening = np.full(shape, np.nan)
    closing = np.full(shape, np.nan)
    contract = np.full(shape, -1, dtype=np.int32)
    opening[day, minute] = to_ticks(bars["open"])
    closing[day, minute] = to_ticks(bars["close"])
    contract[day, minute] = pd.factorize(bars["raw_symbol"])[0]
    return pd.DatetimeIndex(days).year.to_numpy(), opening, closing, contract


def previous(values):
    return pd.Series(values).shift().to_numpy()


def normalize(move):
    usual = pd.DataFrame(np.abs(move)).shift().rolling(20, min_periods=14).mean().to_numpy()
    scaled = np.divide(move, usual, out=np.full_like(move, np.nan), where=usual > 0)
    return np.clip(scaled, -5, 5)


def ridge_by_year(x, y, years):
    prediction = np.empty_like(y)
    for year in np.unique(years):
        held = years == year
        train = x[~held]
        center = train.mean(axis=0)
        scale = train.std(axis=0, ddof=0)
        assert np.all(scale > 0)
        design = (train - center) / scale
        target = y[~held]
        intercept = target.mean()
        coef = np.linalg.solve(design.T @ design + 1800 * np.eye(x.shape[1]),
                               design.T @ (target - intercept))
        prediction[held] = intercept + ((x[held] - center) / scale) @ coef
    return prediction


def moments(x, y, day, n_days):
    return np.column_stack([
        np.bincount(day, weights=value, minlength=n_days)
        for value in (None, x, y, x * x, y * y, x * y)
    ])


def correlation(stats):
    n, x, y, xx, yy, xy = np.moveaxis(stats, -1, 0)
    return (xy - x * y / n) / np.sqrt((xx - x * x / n) * (yy - y * y / n))


def measure(years, opening, closing, contract):
    settle = closing[:, 13 * 60 + 29]
    settle_contract = contract[:, 13 * 60 + 29]
    last_settle = previous(settle)
    last_contract = previous(settle_contract)
    increments = np.where(settle_contract == last_contract, settle - last_settle, np.nan)
    trailing = [
        pd.Series(increments).shift().rolling(days - 1, min_periods=minimum).sum().to_numpy()
        for days, minimum in ((5, 3), (20, 14))
    ]

    cells = {}
    for minutes in FUTURE:
        start = np.arange(8 * 60 + 30, 14 * 60 + 30 - minutes + 1, minutes)
        end = start + minutes - 1
        symbol = contract[:, start]
        valid = symbol >= 0
        y = normalize(np.where(valid & (symbol == contract[:, end]), closing[:, end] - opening[:, start], np.nan))

        now = start - 1
        valid_now = valid & (contract[:, now] == symbol)
        intraday = [
            np.where(valid_now & (contract[:, now - p] == symbol), closing[:, now] - closing[:, now - p], np.nan)
            for p in PAST_MINUTES
        ]
        today = np.where(valid_now & (last_contract[:, None] == symbol), closing[:, now] - last_settle[:, None], np.nan)
        x = np.stack([normalize(move) for move in (*intraday, today, *(today + t[:, None] for t in trailing))], axis=-1)
        for i, label in enumerate(PAST[:-1]):
            predictor = x[:, :, i]
            usable = np.isfinite(predictor) & np.isfinite(y)
            day, _ = np.nonzero(usable)
            cells[label, minutes] = moments(predictor[usable], y[usable], day, len(years))

        usable = np.isfinite(x).all(axis=-1) & np.isfinite(y)
        day, _ = np.nonzero(usable)
        prediction = ridge_by_year(x[usable], y[usable], years[day])
        cells["together", minutes] = moments(prediction, y[usable], day, len(years))
    return cells


def intervals(stats):
    n_days, n_cells, n_moments = stats.shape
    total = stats.sum(axis=0)
    point = correlation(total)

    # Seed 0, with the final 20-day block trimmed to the observed number of days.
    rng = np.random.default_rng(0)
    starts = rng.integers(n_days, size=(5000, (n_days + 19) // 20))
    draws = ((starts[:, :, None] + np.arange(20)) % n_days).reshape(5000, -1)[:, :n_days]
    weights = np.stack([np.bincount(draw, minlength=n_days) for draw in draws]).astype(float)
    assert np.all(weights.sum(axis=1) == n_days)
    boot = correlation((weights @ stats.reshape(n_days, -1)).reshape(-1, n_cells, n_moments))
    error = boot.std(axis=0, ddof=1)
    if not np.isfinite(point).all() or not np.isfinite(error).all() or np.any(error <= 0):
        raise ValueError("Undefined correlation or bootstrap standard error")
    critical = np.quantile(np.max(np.abs(boot - point) / error, axis=1), 0.95, method="linear")
    return total[:, 0].astype(int), point, point - critical * error, point + critical * error


def main():
    cells = measure(*load())
    keys = [(past, minutes) for past in PAST for minutes in FUTURE]
    assert len(cells) == len(keys) == 70
    counts, r, low, high = intervals(np.stack([cells[key] for key in keys], axis=1))
    assert np.all(counts > 1)
    output = Path(__file__).with_name("result.csv")
    temporary = output.with_suffix(".tmp")
    with temporary.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("past", "next", "n", "r", "low", "high"))
        for (past, minutes), n, point, lower, upper in zip(keys, counts, r, low, high, strict=True):
            writer.writerow((past, minutes, n, float(point), float(lower), float(upper)))
    temporary.replace(output)


if __name__ == "__main__":
    main()
