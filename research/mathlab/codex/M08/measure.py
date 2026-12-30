"""Run the frozen M08 measurement from the repository root with python -m."""

import json
from itertools import combinations, product
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa

from cltester.data import add_session, load_bars, to_ticks
from research.mathlab.codex.M07.measure import (
    BASES, OUTSIDE, ROOT, SESSIONS, SESSION_OPEN, STATES,
    bar_range, minute, quote_spreads, skill, trailing, windows,
)

HERE = Path(__file__).resolve().parent
BAND = HERE.parents[1] / "measurements/M08_band.json"
BASES = (*BASES, "buy")
BLOCK = 20
COUNTS = {
    "three conditions": 42240,
    "four conditions": 95040,
    "buy, one or two": 1728,
    "extremes": 1152,
    "order of events": 192,
    "hidden regime": 24,
}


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
        grid[name][day, slot] = bars[name] if name == "volume" else to_ticks(bars[name])
    grid["contract"] = np.full(shape, -1, dtype=np.int32)
    grid["contract"][day, slot] = pd.factorize(bars["raw_symbol"])[0]
    quotes = quote_spreads(bars.assign(block=slot))
    grid["spread"] = quotes.unstack("block").reindex(index=days, columns=range(1440)).to_numpy()
    outside = pd.read_csv(ROOT / "data/mathlab/outside.csv", parse_dates=["day"], index_col="day")
    return grid, outside.reindex(days)[list(OUTSIDE)].to_numpy(), pd.DatetimeIndex(days).year.to_numpy()


def block_totals(block, payoff, corner, width, blocks):
    cell = block * width + corner
    return np.stack([
        np.bincount(cell, weights=weights, minlength=blocks * width).reshape(blocks, width)
        for weights in (None, payoff, payoff**2)
    ], axis=0)


def corner_totals(states, median, block, payoff, blocks, size):
    bits = (states > median).astype(np.intp)
    for indices in combinations(range(len(STATES)), size):
        width = 2**size
        corner = bits[:, indices] @ (2 ** np.arange(size - 1, -1, -1))
        totals = block_totals(block, payoff, corner, width, blocks)
        for index, sides in enumerate(product(("low", "high"), repeat=size)):
            label = " & ".join(f"{STATES[k]} {side}" for k, side in zip(indices, sides, strict=True))
            yield label, totals[:, :, index]


def extremes(states, quantiles, block, payoff, blocks):
    for name, values, (lower, upper) in zip(STATES, states.T, quantiles.T, strict=True):
        corner = np.where(values < lower, 0, np.where(values > upper, 1, 2))
        totals = block_totals(block, payoff, corner, 3, blocks)
        yield f"{name} lowest 20%", totals[:, :, 0]
        yield f"{name} highest 20%", totals[:, :, 1]
        yield f"{name} both extremes", totals[:, :, :2].sum(axis=2)
        yield f"{name} middle 60%", totals[:, :, 2]


def order_patterns(grid, session, horizon):
    first, stop = ((value - SESSION_OPEN) % 1440 for value in SESSIONS[session])
    start = np.arange(first, stop - horizon + 1, horizon)
    start = start[start - 1 - horizon >= 0]
    now = start - 1
    boundaries = now[:, None] - horizon * np.arange(4)
    close = grid["close"][:, boundaries.clip(min=0)]
    contract = grid["contract"][:, boundaries.clip(min=0)]
    symbol = grid["contract"][:, start]
    moves = close[:, :, :-1] - close[:, :, 1:]
    ranges = np.stack([
        bar_range(grid, (start[:, None] - horizon * lag + np.arange(horizon)).clip(min=0).T)
        for lag in (1, 2, 3)
    ], axis=-1)
    valid = (boundaries[:, -1] >= 0) & (symbol >= 0) & (contract == symbol[:, :, None]).all(axis=-1)
    valid &= (np.isfinite(moves) & (moves != 0) & np.isfinite(ranges)).all(axis=-1)
    signs = np.sign(moves)
    facts = (signs[:, :, 0] == signs[:, :, 1], signs[:, :, 0] == signs[:, :, 2],
             ranges[:, :, 0] > ranges[:, :, 1], ranges[:, :, 1] > ranges[:, :, 2])
    corner = sum(fact * weight for fact, weight in zip(facts, (8, 4, 2, 1), strict=True))
    return valid, corner


def densities(values, means, variances):
    # Missing days have unit likelihood and still advance the transition.
    observed = np.isfinite(values).all(axis=1)
    likelihood = np.ones((len(values), len(means)))
    delta = values[observed, None, :] - means
    log_pdf = -0.5 * (np.log(variances) + delta**2 / variances).sum(axis=2)
    likelihood[observed] = np.maximum(np.exp(log_pdf), 1e-300)
    return likelihood


def forward(likelihood, start, transition):
    prior = np.empty_like(likelihood)
    posterior = np.empty_like(likelihood)
    scale = np.empty(len(likelihood))
    predicted = start
    for day, evidence in enumerate(likelihood):
        prior[day] = predicted
        weighted = predicted * evidence
        scale[day] = weighted.sum()
        posterior[day] = weighted / scale[day]
        predicted = posterior[day] @ transition
    return prior, posterior, scale


def fit(values, regimes):
    means = np.column_stack((np.linspace(-0.5, 0.5, regimes), np.zeros(regimes)))
    variances = np.ones_like(means)
    transition = np.full((regimes, regimes), 0.05 / (regimes - 1))
    np.fill_diagonal(transition, 0.95)
    start = np.full(regimes, 1 / regimes)
    observed = np.isfinite(values).all(axis=1)
    samples = values[observed]
    for _ in range(50):
        likelihood = densities(values, means, variances)
        _, posterior, scale = forward(likelihood, start, transition)
        backward = np.ones_like(posterior)
        scaled = likelihood / scale[:, None]
        for day in range(len(values) - 2, -1, -1):
            backward[day] = transition @ (scaled[day + 1] * backward[day + 1])
        gamma = posterior * backward
        gamma /= gamma.sum(axis=1, keepdims=True)
        transitions = transition * (posterior[:-1].T @ (scaled[1:] * backward[1:]))
        transition = transitions / transitions.sum(axis=1, keepdims=True)
        start = gamma[0]
        weights = gamma[observed]
        mass = weights.sum(axis=0)[:, None]
        means = (weights.T @ samples) / mass
        variances = np.maximum(
            (weights[:, :, None] * (samples[:, None, :] - means)**2).sum(axis=0) / mass, 0.05
        )
    return start, transition, means, variances


def hidden(y, last, range_state, years, block, blocks):
    eligible = np.isfinite(y) & np.isfinite(last) & (last != 0) & np.isfinite(range_state)
    raw_payoff = np.sign(last) * y
    values = np.column_stack([
        pd.DataFrame(np.where(eligible, value, np.nan)).mean(axis=1).to_numpy()
        for value in (raw_payoff, range_state)
    ])
    has_rows = eligible.any(axis=1)
    for regimes in (2, 3):
        expected = np.full(len(y), np.nan)
        strong = np.zeros(len(y), dtype=bool)
        for year in np.unique(years[years >= 2013]):
            first = np.searchsorted(years, year)
            stop = np.searchsorted(years, year, side="right")
            earlier = values[:first][has_rows[:first]]
            center, spread = earlier.mean(axis=0), earlier.std(axis=0)
            standardized = (values[:stop] - center) / np.where(spread > 0, spread, 1)
            start, transition, means, variances = fit(standardized[:first], regimes)
            prior, _, _ = forward(densities(standardized, means, variances), start, transition)
            expected[first:stop] = (prior[first:stop] @ means[:, 0]) * spread[0] + center[0]
            days = np.flatnonzero(has_rows[first:stop]) + first
            if days.size:
                magnitude = np.abs(expected[days])
                strong[days] = magnitude >= np.quantile(magnitude, 0.8)

        payoff = raw_payoff * np.sign(expected[:, None])
        for name, days in (("every day", np.isfinite(expected)), ("strongest 20% of days", strong)):
            mask = eligible & days[:, None]
            selected = payoff[mask]
            totals = block_totals(block[mask], selected, np.zeros(selected.size, dtype=int), 1, blocks)
            yield f"{regimes} hidden regimes, {name}", totals[:, :, 0]


def measure_window(grid, outside, slow, years, session, horizon, blocks):
    y, past, states = windows(grid, outside, slow, session, horizon)
    states = np.round(states, 9)
    complete = np.isfinite(y) & np.isfinite(past).all(axis=0) & np.isfinite(states).all(axis=-1)
    median = np.round(np.median(states[complete], axis=0), 9)
    quantiles = np.round(np.quantile(states[complete], [0.2, 0.8], axis=0), 9)
    block = np.broadcast_to((np.arange(len(y)) // BLOCK)[:, None], y.shape)
    order_valid, order_corner = order_patterns(grid, session, horizon)
    for base, direction in zip(BASES, (*map(np.sign, past), np.ones_like(y)), strict=True):
        use = complete & (direction != 0)
        features, cells, payoff = states[use], block[use], (direction * y)[use]
        families = [("three conditions", corner_totals(features, median, cells, payoff, blocks, 3))]
        if horizon == 30:
            families.append(("four conditions", corner_totals(features, median, cells, payoff, blocks, 4)))
        if base == "buy":
            for count in (1, 2):
                families.append(("buy, one or two", corner_totals(features, median, cells, payoff, blocks, count)))
        families.append(("extremes", extremes(features, quantiles, cells, payoff, blocks)))
        for family, entries in families:
            for label, totals in entries:
                yield (family, base, label), totals

        if base in ("last", "buy"):
            use &= order_valid
            totals = block_totals(block[use], (direction * y)[use], order_corner[use], 16, blocks)
            for index, (first, second, grew, before) in enumerate(product(
                ("against", "same"), ("against", "same"), ("shrank", "grew"), ("shrank", "grew")
            )):
                label = f"{first} as 1 before, {second} as 2 before, range {grew}, before that {before}"
                yield ("order of events", base, label), totals[:, :, index]

    for label, totals in hidden(y, past[0], states[:, :, 0], years, block, blocks):
        yield ("hidden regime", "last", label), totals


def summarize(totals, critical):
    observed = totals.sum(axis=1)
    n = int(observed[0])
    if n < 200 or np.count_nonzero(totals[0]) < 20:
        return n, np.nan, np.nan, np.nan, np.nan
    with np.errstate(divide="ignore", invalid="ignore"):
        point = skill(observed)
        omitted = skill(observed[:, None] - totals)
    se = np.sqrt((len(omitted) - 1) * omitted.var())
    return n, point, point - critical * se, point + critical * se, se


def main():
    band = json.loads(BAND.read_text()) if BAND.exists() else dict.fromkeys(COUNTS, np.nan)
    grid, outside, years = load()
    blocks = (len(years) + BLOCK - 1) // BLOCK
    assert blocks == 98
    us_range = bar_range(grid, slice(minute(8, 30), minute(13, 30)))
    with np.errstate(divide="ignore", invalid="ignore"):
        slow = np.log(trailing(us_range, 5, 4) / trailing(us_range, 60, 40))

    rows = []
    for session in SESSIONS:
        short = measure_window(grid, outside, slow, years, session, 30, blocks)
        long = (
            measure_window(grid, outside, slow, years, session, horizon, blocks)
            for horizon in (120, 240)
        )
        for (family, base, label), totals in short:
            rows.append((family, f"{session} 30m", base, label, *summarize(totals, band[family])))
        for (key, left), (other, right) in zip(*long, strict=True):
            assert key == other
            family, base, label = key
            rows.append((family, f"{session} 2-4h", base, label, *summarize(left + right, band[family])))

    result = pd.DataFrame(rows, columns=["family", "group", "base", "switch", "n", "skill", "low", "high", "se"])
    counts = result.groupby("family").size().to_dict()
    assert counts == COUNTS and not result.duplicated(["family", "group", "base", "switch"]).any()
    temporary = HERE / "result.tmp"
    result.to_parquet(temporary, index=False)
    temporary.replace(HERE / "result.parquet")
    for family, count in COUNTS.items():
        print(f"{family}: {count}")


if __name__ == "__main__":
    main()
