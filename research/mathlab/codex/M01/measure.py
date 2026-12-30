"""Frozen M01/M02 measurements. Run from the repo root with python -m."""
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from cltester.config import PERIODS
from cltester.data import load_period, to_ticks

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
START, END = "2010-06-01", "2018-01-01"
BLOCKS = 12


def load_blocks():
    with patch.dict(PERIODS, {"dev": (START, END)}):
        bars = load_period("dev")
    days = pd.DatetimeIndex(bars["trading_day"].unique()).sort_values()
    bars = bars.loc[
        bars["ct_minute"].between(510, 869),
        ["trading_day", "ct_minute", "ts", "raw_symbol", "open", "high", "low",
         "close", "volume"],
    ].copy()
    minutes = bars["ct_minute"] - 510
    bars["block"] = minutes // 30
    bars["minute"] = minutes % 30
    for price in ("open", "high", "low", "close"):
        bars[price] = to_ticks(bars[price])
    bars["contract"] = pd.factorize(bars["raw_symbol"])[0]
    keys = ["trading_day", "block"]
    blocks = bars.groupby(keys).agg(high=("high", "max"), low=("low", "min"),
                                   volume=("volume", "sum"))
    blocks["range"] = blocks["high"] - blocks["low"]
    first = bars.loc[bars["minute"] == 0].set_index(keys)
    last = bars.loc[bars["minute"] == 29].set_index(keys)
    blocks["open"] = first["open"]
    blocks["close"] = last["close"]
    blocks["first_contract"] = first["contract"]
    blocks["last_contract"] = last["contract"]
    blocks["spread"] = quote_spreads(bars)
    return days, blocks.unstack("block").reindex(days)


def quote_spreads(bars):
    columns = ["ts_recv", "raw_symbol", "bid_px_00", "ask_px_00", "bid_sz_00", "ask_sz_00"]
    paths = sorted((ROOT / "data/mathlab").glob("CL.v.0_bbo-1m_*.parquet"))
    quotes = pd.concat(
        (pd.read_parquet(path, columns=columns, use_threads=False) for path in paths),
        ignore_index=True,
    )
    bid, ask = quotes["bid_px_00"], quotes["ask_px_00"]
    valid = np.isfinite(bid) & np.isfinite(ask) & (ask > bid)
    valid &= (quotes["bid_sz_00"] > 0) & (quotes["ask_sz_00"] > 0)
    quotes = quotes.loc[valid, ["ts_recv", "raw_symbol"]].copy()
    quotes["spread"] = ask[valid] - bid[valid]
    minutes = bars[["ts", "raw_symbol", "trading_day", "block"]].copy()
    minutes["ts_recv"] = minutes.pop("ts") + pd.Timedelta(minutes=1)
    matched = minutes.merge(quotes, on=["ts_recv", "raw_symbol"], validate="one_to_one")
    return matched.groupby(["trading_day", "block"])["spread"].mean()


def usual(values):
    return pd.DataFrame(values).shift().rolling(20, min_periods=14).mean().to_numpy()


def measurements(days, blocks):
    opening, close, first, last, high_low, volume, spread = (
        blocks[name].to_numpy()
        for name in ("open", "close", "first_contract", "last_contract",
                     "range", "volume", "spread")
    )
    moves = close - opening
    x, y = moves[:, :-1], moves[:, 1:]
    pair = (first[:, :-1] == last[:, :-1]) & (first[:, :-1] == first[:, 1:])
    pair &= (first[:, :-1] == last[:, 1:]) & np.isfinite(x) & np.isfinite(y)
    pair &= x != 0
    response = np.sign(x) * y
    range_usual = usual(high_low)
    m01 = pair & np.isfinite(range_usual[:, :-1])
    wide = high_low[:, :-1] > range_usual[:, :-1]

    day_direction = np.sign(x) * np.sign(close[:, :-1] - opening[:, :1])
    day_direction[:, 0] = 0
    releases = pd.read_csv(HERE.parents[1] / "inputs/eia_wpsr.csv",
                           parse_dates=["date"], index_col="date")
    release = np.column_stack([
        days.isin(releases.index[releases["time_ct"] == f"{minute // 60:02}:{minute % 60:02}"])
        for minute in range(510, 840, 30)
    ])
    with np.errstate(divide="ignore", invalid="ignore"):
        features = np.stack([
            np.log(high_low[:, :-1] / range_usual[:, :-1]),
            np.log((volume / usual(volume))[:, :-1]),
            np.log((spread / usual(spread))[:, :-1]),
            np.abs(x) / high_low[:, :-1],
            day_direction,
            release,
        ], axis=-1)
        scale = usual(np.where(pair, np.abs(y), np.nan))
        target = np.clip(np.divide(response, scale, where=scale > 0,
                                   out=np.full_like(response, np.nan)), -5, 5)
    m02 = pair & np.isfinite(features).all(axis=-1) & np.isfinite(target)
    day, block = np.where(m02)
    design = np.column_stack([features[m02], np.eye(BLOCKS - 1)[block]])
    prediction, strongest = ridge_by_year(days.year.to_numpy()[day], design, target[m02])
    signed = np.sign(prediction) * response[m02]

    day_grid = np.broadcast_to(np.arange(len(days))[:, None], pair.shape)
    groups = [
        (day_grid[m01 & wide], response[m01 & wide]),
        (day_grid[m01 & ~wide], response[m01 & ~wide]),
        (day[strongest], signed[strongest]),
        (day, signed),
    ]
    return groups


def ridge_by_year(year, design, target):
    prediction = np.empty(len(year))
    strongest = np.zeros(len(year), dtype=bool)
    penalty = 3000 * np.eye(design.shape[1])
    for held_out in np.unique(year):
        test = year == held_out
        train = design[~test]
        center = train.mean(axis=0)
        scale = train.std(axis=0, ddof=0)
        scale[scale == 0] = 1
        train = (train - center) / scale
        intercept = target[~test].mean()
        coef = np.linalg.solve(train.T @ train + penalty, train.T @ (target[~test] - intercept))
        prediction[test] = intercept + ((design[test] - center) / scale) @ coef
        absolute = np.abs(prediction[test])
        strongest[test] = absolute >= np.quantile(absolute, 0.8, method="linear")
    return prediction, strongest


def summarize(groups, n_days):
    rng = np.random.default_rng(0)
    starts = rng.integers(n_days, size=(5000, (n_days + 19) // 20))
    samples = (starts[:, :, None] + np.arange(20)).reshape(5000, -1)[:, :n_days] % n_days
    n = [len(response) for _, response in groups]
    means = [response.mean() for _, response in groups]
    rms = [np.sqrt(np.mean(response ** 2)) for _, response in groups]
    draws = []
    for day, response in groups[:3]:
        totals = np.bincount(day, weights=response, minlength=n_days)
        counts = np.bincount(day, minlength=n_days)
        draws.append(totals[samples].sum(axis=1) / counts[samples].sum(axis=1))
    m01_draws = np.column_stack([draws[0], draws[1], draws[0] - draws[1]])
    m01_means = np.array([means[0], means[1], means[0] - means[1]])
    se = m01_draws.std(axis=0, ddof=1)
    c = np.quantile((np.abs(m01_draws - m01_means) / se).max(axis=1), 0.975)
    m01_widths = c * se
    se = draws[2].std(ddof=1)
    m02_width = np.quantile(np.abs(draws[2] - means[2]) / se, 0.975) * se

    rows = []
    for count, mean, width, denominator in zip(
        [n[0], n[1], n[0] + n[1], n[2], n[3]],
        [*m01_means, means[2], means[3]],
        [*m01_widths, m02_width, np.nan],
        [rms[0], rms[1], np.nan, rms[2], rms[3]],
        strict=True,
    ):
        rows.append((count, mean, mean - width, mean + width, mean / denominator))
    return pd.DataFrame(
        rows, columns=["n", "mean", "low", "high", "skill"],
        index=["M01 wide", "M01 narrow", "M01 difference", "M02 strongest 20%", "M02 all"],
    )


def main():
    days, blocks = load_blocks()
    result = summarize(measurements(days, blocks), len(days))
    assert result["n"].gt(0).all()
    assert result.loc["M01 difference", "n"] == result.iloc[:2]["n"].sum()
    assert result.loc["M02 strongest 20%", "n"] <= result.loc["M02 all", "n"]
    output = HERE / "result.csv"
    temporary = output.with_suffix(".tmp")
    result.to_csv(temporary)
    temporary.replace(output)


if __name__ == "__main__":
    main()
