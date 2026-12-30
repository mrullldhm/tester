"""Run the frozen M06 measurement from the repository root with python -m."""
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pyarrow

from research.mathlab.codex.M01 import measure as m01

HERE = Path(__file__).resolve().parent
WINDOWS = ((5, 4), (20, 14), (60, 40))
DRAWS = 5000
BLOCK = 60


def payoffs(blocks):
    opening, close, first, last = (
        blocks[name].to_numpy() for name in ("open", "close", "first_contract", "last_contract")
    )
    moves = close - opening
    x, y = moves[:, :-1], moves[:, 1:]
    pair = (first[:, :-1] == last[:, :-1]) & (first[:, :-1] == first[:, 1:])
    pair &= (first[:, :-1] == last[:, 1:]) & np.isfinite(x) & np.isfinite(y) & (x != 0)
    scale = m01.usual(np.where(pair, np.abs(y), np.nan))
    v = np.divide(np.sign(x) * y, scale, where=pair & (scale > 0),
                  out=np.full_like(y, np.nan))
    v = np.clip(v, -5, 5)
    v[np.isfinite(v).sum(axis=1) < 6] = np.nan
    return v


def totals(columns, samples):
    return (
        np.array([column.sum() for column in columns]),
        np.array([column[samples].sum(axis=1) for column in columns]),
    )


def correlation(totals):
    n, x, y, xx, yy, xy = totals
    return (xy - x * y / n) / np.sqrt((xx - x * x / n) * (yy - y * y / n))


def skill(totals):
    n, signed, squared = totals
    return signed / np.sqrt(n * squared)


def measure(v):
    n_days = len(v)
    rng = np.random.default_rng(0)
    starts = rng.integers(n_days, size=(DRAWS, (n_days + BLOCK - 1) // BLOCK))
    samples = (starts[:, :, None] + np.arange(BLOCK)).reshape(DRAWS, -1)
    samples = samples[:, :n_days] % n_days

    pairs = np.isfinite(v).sum(axis=1)
    daily_sum = np.nansum(v, axis=1)
    squared = np.nansum(v**2, axis=1)
    p = pd.DataFrame(v).mean(axis=1)
    rows = []
    distributions = []
    for window, minimum in WINDOWS:
        r = p.shift().rolling(window, min_periods=minimum).mean().to_numpy()
        both = p.notna().to_numpy() & np.isfinite(r) & (r != 0)
        strong = both & (np.abs(r) >= np.quantile(np.abs(r[both]), 0.8, method="linear"))
        x, y = np.where(both, r, 0), np.where(both, p, 0)
        observed, draws = totals((both, x, y, x*x, y*y, x*y), samples)
        value = correlation(observed)
        assert np.isclose(value, np.corrcoef(r[both], p[both])[0, 1])
        rows.append(("link", window, int(observed[0]), value))
        distributions.append(correlation(draws))

        signed = np.sign(r) * daily_sum
        for kind, mask in (("skill all", both), ("skill strong", strong)):
            observed, draws = totals(tuple(np.where(mask, col, 0)
                                           for col in (pairs, signed, squared)), samples)
            value = skill(observed)
            selected = (np.sign(r[mask, None]) * v[mask])
            assert np.isclose(value, np.nanmean(selected) / np.sqrt(np.nanmean(selected**2)))
            rows.append((kind, window, int(observed[0]), value))
            distributions.append(skill(draws))

    result = pd.DataFrame(rows, columns=["kind", "window", "n", "value"])
    draws = np.column_stack(distributions)
    se = draws.std(axis=0, ddof=1)
    assert np.all(np.isfinite(se) & (se > 0))
    c = np.quantile(np.max(np.abs(draws - result["value"].to_numpy()) / se, axis=1),
                    0.95, method="linear")
    result["low"] = result["value"] - c * se
    result["high"] = result["value"] + c * se
    return result


def main():
    pyarrow.set_cpu_count(1)
    pyarrow.set_io_thread_count(1)
    # M06 only needs the bar endpoints and does not use the quote data.
    with patch.object(m01, "quote_spreads", return_value=np.nan):
        days, blocks = m01.load_blocks()
    assert days.min() >= pd.Timestamp("2010-06-01")
    assert days.max() < pd.Timestamp("2018-01-01")
    result = measure(payoffs(blocks))
    temporary = HERE / "result.tmp"
    result.to_csv(temporary, index=False)
    temporary.replace(HERE / "result.csv")


if __name__ == "__main__":
    main()
