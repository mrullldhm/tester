"""M06: does what paid over the last weeks pay tomorrow? Spec: measurements/M06.md.

    .venv/bin/python -m research.mathlab.measure_regime ruler   # shuffled days, then planted regimes
    .venv/bin/python -m research.mathlab.measure_regime look    # once, if codex/M06/result.csv agrees
"""

import hashlib
import sys
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from . import HERE, lab
from .grid import Grid
from .measure import SEED, pairs

WINDOWS, NEED = (5, 20, 60), {5: 4, 20: 14, 60: 40}
DRAWS, BLOCK, LIMIT, MIN_PAIRS, CLIP = 5000, 60, 0.10, 6, 5.0


def payoffs(g: Grid) -> pd.DataFrame:
    t = pairs(g)
    v = np.clip(t["response"] / t["usual_y"].where(t["usual_y"] > 0), -CLIP, CLIP)
    t = pd.DataFrame({"day": t["day"], "v": v}).dropna()
    return t[t.groupby("day")["v"].transform("size") >= MIN_PAIRS].reset_index(drop=True)


def daily(t: pd.DataFrame, days: int) -> dict[str, np.ndarray]:
    """Per day: number of pairs, sum and sum of squares of v."""
    d, v = t["day"].to_numpy(), t["v"].to_numpy()
    return {"n": np.bincount(d, minlength=days).astype(float), "s": np.bincount(d, v, days),
            "q": np.bincount(d, v * v, days)}


def tables(k: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """For each of the nine numbers the per-day sums it is made of: [number, moment, day]."""
    with np.errstate(invalid="ignore", divide="ignore"):
        p = np.where(k["n"] > 0, k["s"] / k["n"], np.nan)
    link, bets = [], []
    for w in WINDOWS:
        r = pd.Series(p).shift(1).rolling(w, min_periods=NEED[w]).mean().to_numpy()
        both = np.isfinite(r) & np.isfinite(p) & (r != 0)
        x, y = np.where(both, r, 0), np.where(both, p, 0)
        link.append([both.astype(float), x, y, x * x, y * y, x * y])
        strong = both & (np.abs(np.where(both, r, 0)) >= np.quantile(np.abs(r[both]), 0.8))
        for days in (both, strong):
            bets.append([np.where(days, k["n"], 0), np.where(days, np.sign(np.where(both, r, 0)) * k["s"], 0),
                         np.where(days, k["q"], 0)])
    return {"link": np.array(link), "bets": np.array(bets)}


def values(t: dict[str, np.ndarray], weight: np.ndarray) -> np.ndarray:
    n, x, y, xx, yy, xy = (t["link"] @ weight).T
    link = (n * xy - x * y) / np.sqrt((n * xx - x * x) * (n * yy - y * y))
    n, s, q = (t["bets"] @ weight).T
    return np.r_[link, s / n / np.sqrt(q / n)]


def measure(k: dict[str, np.ndarray], draws: int = DRAWS) -> pd.DataFrame:
    days, t = len(k["n"]), tables(k)
    est = values(t, np.ones(days))
    rng = np.random.default_rng(SEED)
    boot = np.empty((draws, len(est)))
    for i in range(draws):
        first = rng.integers(0, days, -(-days // BLOCK))
        pick = ((first[:, None] + np.arange(BLOCK)) % days).ravel()[:days]
        boot[i] = values(t, np.bincount(pick, minlength=days).astype(float))
    se = boot.std(axis=0, ddof=1)
    c = np.quantile((np.abs(boot - est) / se).max(axis=1), 0.95)
    kind = ["link"] * 3 + ["skill all", "skill strong"] * 3
    n = np.r_[t["link"][:, 0].sum(axis=1), t["bets"][:, 0].sum(axis=1)].astype(int)
    return pd.DataFrame({"kind": kind, "window": [*WINDOWS, *np.repeat(WINDOWS, 2)], "n": n, "value": est,
                         "low": est - c * se, "high": est + c * se})


def verdict(out: pd.DataFrame) -> str:
    s = out[out["kind"] != "link"]
    if (s["low"] > LIMIT).any():
        return "NEEDS-CONFIRM"
    return "CLOSED" if ((s["low"] > -LIMIT) & (s["high"] < LIMIT)).all() else "INCONCLUSIVE"


def ruler(g: Grid) -> None:
    """Real payoffs in shuffled day order, then with regimes planted by flipping and tilting them."""
    t, days, rng = payoffs(g), len(g.days), np.random.default_rng(1)
    v, d = t["v"].to_numpy(), t["day"].to_numpy()
    base = daily(t, days)
    alarms, verdicts, middle = [], [], []
    for _ in range(100):
        order = rng.permutation(days)
        out = measure({a: b[order] for a, b in base.items()}, draws=300)
        alarms.append(((out["low"] > 0) | (out["high"] < 0)).any())
        verdicts.append(verdict(out))
        middle.append(out["value"].to_numpy())
    print("shuffled days: maps with any number off zero", np.mean(alarms), pd.Series(verdicts).value_counts().to_dict())
    print("  averages (should be 0):", np.mean(middle, axis=0).round(4).tolist())
    size = np.sqrt(np.mean(v ** 2))
    for inside in (0.16, 0.24):
        for length in (20, 60):
            found, link = [], []
            for _ in range(30):
                regime = np.where(np.cumsum(rng.random(days) < 1 / length) % 2 == 0, 1, -1)
                noise = (v * rng.choice([-1, 1], len(v)))
                planted = np.clip(noise + inside * size * regime[d], -CLIP, CLIP)
                out = measure(daily(pd.DataFrame({"day": d, "v": planted}), days), draws=300)
                found.append(verdict(out))
                link.append((out["low"][:3] > 0).any())
            print(f"planted: skill {inside} in regimes of {length} days:", pd.Series(found).value_counts().to_dict(),
                  "| link seen:", np.mean(link))


def look(g: Grid) -> None:
    if (pd.read_csv(lab.MEASURED)["id"] == "M06").any():
        raise SystemExit("M06 was already measured: one look only")
    out = measure(daily(payoffs(g), len(g.days)))
    theirs = out[["kind", "window"]].merge(pd.read_csv(HERE / "codex" / "M06" / "result.csv"), how="left")
    bad = (out["n"] != theirs["n"]) | ~((out["value"] - theirs["value"]).abs() < 1e-6)
    if bad.any():
        show = out[["kind", "window"]].assign(mine=out["n"], codex=theirs["n"], differs=bad)
        raise SystemExit(f"NO MATCH with Codex; nothing recorded or shown:\n{show.to_string()}")
    out.to_csv(HERE / "results" / "M06.csv", index=False)
    spec = (HERE / "measurements" / "M06.md").read_bytes() + (HERE / "measure_regime.py").read_bytes()
    lab.append(lab.MEASURED, {"id": "M06", "utc": datetime.now(UTC).isoformat(timespec="seconds"),
                              "sha": hashlib.sha256(spec).hexdigest()[:16], "verdict": verdict(out)})
    print(out.round(3).to_string(index=False), "\n", verdict(out))
    v = payoffs(g)["v"]
    print("benchmark, always following the last move:", round(float(v.mean() / np.sqrt((v ** 2).mean())), 4))
    gap = (out[["low", "high"]] - theirs[["low", "high"]]).abs().max().max()
    print("largest interval difference:", round(float(gap), 4))


def main() -> None:
    df = lab.load("C04", "discovery")
    {"ruler": ruler, "look": look}[sys.argv[1]](Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True)))


if __name__ == "__main__":
    main()
