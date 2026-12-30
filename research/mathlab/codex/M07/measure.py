"""Run the frozen M07 measurement from the repository root with python -m."""

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

from cltester.data import add_session, load_bars, to_ticks
from research.mathlab.codex.M01.measure import ROOT, quote_spreads, usual
from research.mathlab.codex.M05.measure import SESSION_OPEN, SESSIONS, normalize, previous
from research.mathlab.codex.M06.measure import BLOCK, DRAWS, skill

HERE = Path(__file__).resolve().parent
BASES = ("last", "session", "1d")
OUTSIDE = ("ovx", "vix", "dollar", "month_gap", "stocks", "news")
STATES = ("range", "volume", "spread", "straight", "slow_vol", "clock", *OUTSIDE)
PAIRS = tuple(combinations(range(len(STATES)), 2))
SWITCHES = ("always", *STATES, *(f"{STATES[a]} x {STATES[b]}" for a, b in PAIRS))
ADAPTIVE = ((20, 14), (60, 40))
LABELS = [
    (base, switch) for base in BASES for switch in SWITCHES
] + [
    (base, f"what paid in {window} days") for base in BASES[:2] for window, _ in ADAPTIVE
]
CRITICAL = 4.63


def minute(hour, minute_of_hour=0):
    return (60 * hour + minute_of_hour - SESSION_OPEN) % 1440


def load():
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    bars = add_session(load_bars("2010-05-31", "2018-01-01"))
    bars = bars.loc[bars["trading_day"].between("2010-06-01", "2017-12-31")]
    days, day = np.unique(bars["trading_day"], return_inverse=True)
    slot = bars["sess_minute"].to_numpy()
    assert np.unique(day * 1440 + slot).size == len(bars)

    shape = (len(days), 1440)
    grid = {}
    for name in ("open", "close", "high", "low", "volume"):
        grid[name] = np.full(shape, 0.0 if name == "volume" else np.nan)
        values = bars[name] if name == "volume" else to_ticks(bars[name])
        grid[name][day, slot] = values
    grid["contract"] = np.full(shape, -1, dtype=np.int32)
    grid["contract"][day, slot] = pd.factorize(bars["raw_symbol"])[0]

    # A single minute per block preserves M01 quote matching and validity.
    quotes = quote_spreads(bars.assign(block=slot))
    grid["spread"] = quotes.unstack("block").reindex(index=days, columns=range(1440)).to_numpy()
    outside = pd.read_csv(ROOT / "data/mathlab/outside.csv", parse_dates=["day"], index_col="day")
    return grid, outside.reindex(days)[list(OUTSIDE)].to_numpy()


def bar_range(grid, window):
    high = np.fmax.reduce(grid["high"][:, window], axis=1)
    low = np.fmin.reduce(grid["low"][:, window], axis=1)
    return high - low


def trailing(values, window, minimum):
    return pd.Series(values).shift().rolling(window, min_periods=minimum).mean().to_numpy()


def windows(grid, outside, slow, session, horizon):
    first, stop = ((value - SESSION_OPEN) % 1440 for value in SESSIONS[session])
    starts = np.arange(first, stop - horizon + 1, horizon)
    keep = starts - 1 - horizon >= 0
    clock = np.flatnonzero(keep)
    start = starts[keep]
    now = start - 1
    end = start + horizon - 1
    before = now - horizon

    opening, closing, contract = (grid[name] for name in ("open", "close", "contract"))
    symbol = contract[:, start]
    y = normalize(np.where((symbol >= 0) & (symbol == contract[:, end]),
                           closing[:, end] - opening[:, start], np.nan))
    valid_now = (symbol >= 0) & (symbol == contract[:, now])
    close = closing[:, now]
    settle = minute(13, 29)
    last = np.where(valid_now & (symbol == contract[:, before]), close - closing[:, before], np.nan)
    session_move = np.where(valid_now & (symbol == contract[:, :1]), close - opening[:, :1], np.nan)
    day_move = np.where(valid_now & (symbol == previous(contract[:, settle])[:, None]),
                        close - previous(closing[:, settle])[:, None], np.nan)

    lookback = start[:, None] - horizon + np.arange(horizon)
    ranges = bar_range(grid, lookback.T)
    volume = grid["volume"][:, lookback].sum(axis=-1)
    quotes = grid["spread"][:, lookback]
    quote_count = np.isfinite(quotes).sum(axis=-1)
    spread = np.divide(np.nansum(quotes, axis=-1), quote_count,
                       where=quote_count > 0, out=np.full_like(y, np.nan))
    with np.errstate(divide="ignore", invalid="ignore"):
        states = np.stack([
            *(np.log(value / usual(value)) for value in (ranges, volume, spread)),
            np.abs(last) / ranges,
            np.broadcast_to(slow[:, None], y.shape),
            np.broadcast_to(clock, y.shape),
            *(np.broadcast_to(series[:, None], y.shape) for series in outside.T),
        ], axis=-1)
    return y, tuple(normalize(value) for value in (last, session_move, day_move)), states


def moments(payoff):
    return np.stack((np.isfinite(payoff).sum(axis=1),
                     np.nansum(payoff, axis=1), np.nansum(payoff**2, axis=1)))


def daily_totals(y, bases, states):
    complete = np.isfinite(y) & np.isfinite(bases).all(axis=0) & np.isfinite(states).all(axis=-1)
    states = np.round(states, 9)
    selected = states[complete]
    assert len(selected) > 0
    medians = np.round(np.median(selected, axis=0), 9)
    sides = np.where(states > medians, 1, -1)
    sides = np.moveaxis(sides, -1, 0)
    switches = (1, *sides, *(sides[a] * sides[b] for a, b in PAIRS))

    totals = []
    for base in bases:
        payoff = np.where(complete & (base != 0), np.sign(base) * y, np.nan)
        totals.extend(moments(payoff * switch) for switch in switches)

    for base in bases[:2]:
        payoff = np.sign(base) * y
        daily = pd.DataFrame(payoff).mean(axis=1).to_numpy()
        for window, minimum in ADAPTIVE:
            recent = trailing(daily, window, minimum)
            signal = np.where(recent != 0, np.sign(recent), np.nan)
            totals.append(moments(payoff * signal[:, None]))
    return np.stack(totals, axis=-1)


def bootstrap_weights(n_days):
    rng = np.random.default_rng(0)
    starts = rng.integers(n_days, size=(DRAWS, (n_days + BLOCK - 1) // BLOCK))
    indices = ((starts[:, :, None] + np.arange(BLOCK)) % n_days).reshape(DRAWS, -1)[:, :n_days]
    weights = np.stack([np.bincount(draw, minlength=n_days) for draw in indices]).astype(float)
    assert np.all(weights.sum(axis=1) == n_days)
    return weights


def intervals(totals, weights):
    observed = totals.sum(axis=1)
    point = skill(observed)
    draws = skill(tuple(weights @ statistic for statistic in totals))
    width = CRITICAL * draws.std(axis=0, ddof=1)
    assert np.all(np.isfinite(point) & np.isfinite(width))
    return observed[0].astype(int), point, point - width, point + width


def main():
    grid, outside = load()
    us_range = bar_range(grid, slice(minute(8, 30), minute(13, 30)))
    with np.errstate(divide="ignore", invalid="ignore"):
        slow = np.log(trailing(us_range, 5, 4) / trailing(us_range, 60, 40))
    weights = bootstrap_weights(len(slow))

    rows = []
    for session in SESSIONS:
        by_horizon = [daily_totals(*windows(grid, outside, slow, session, horizon))
                      for horizon in (30, 120, 240)]
        for span, totals in (("30m", by_horizon[0]), ("2-4h", by_horizon[1] + by_horizon[2])):
            numbers = intervals(totals, weights)
            rows.extend((f"{session} {span}", *label, *values)
                        for label, values in zip(LABELS, zip(*numbers, strict=True), strict=True))

    result = pd.DataFrame(rows, columns=["group", "base", "switch", "n", "skill", "low", "high"])
    assert len(result) == 1446 and not result.duplicated(["group", "base", "switch"]).any()
    temporary = HERE / "result.tmp"
    result.to_csv(temporary, index=False)
    temporary.replace(HERE / "result.csv")
    print(len(result))


if __name__ == "__main__":
    main()
