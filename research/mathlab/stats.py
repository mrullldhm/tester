"""Significance tests used by the gates. Inputs are net P&L per trading day, flat days included."""

import numpy as np


def block_p(daily, block: int = 10, reps: int = 10_000, seed: int = 20261230) -> float:
    """One-sided p-value for mean > 0: centred circular block bootstrap."""
    x = np.asarray(daily, float)
    n, k = len(x), -(-len(x) // block)
    c = np.r_[0.0, np.cumsum(np.r_[x, x[:block]] - x.mean())]
    sums = c[block:block + n] - c[:n]  # sum of each circular block
    rng = np.random.default_rng(seed)
    boot = np.array([sums[rng.integers(0, n, k)].sum() for _ in range(reps)]) / (k * block)
    return float((1 + (boot >= x.mean()).sum()) / (reps + 1))


def holm(p: dict[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values (family-wise error over the whole cohort)."""
    out, worst = {}, 0.0
    for k, (name, v) in enumerate(sorted(p.items(), key=lambda kv: kv[1])):
        worst = max(worst, min(1.0, v * (len(p) - k)))
        out[name] = worst
    return out
