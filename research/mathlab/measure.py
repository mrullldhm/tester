"""Measurements: what must be known before a strategy may be written. Specs in measurements/.

    .venv/bin/python -m research.mathlab.measure            # M01 and M02, once, if codex/M01 agrees
"""

import hashlib
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from . import HERE, extra, lab
from .grid import Grid, past, sess

SPEC = HERE / "measurements" / "M01_M02.md"
BOUND, LEVEL, DRAWS, BLOCK, SEED, PENALTY = 2.4, 0.975, 5000, 20, 20261230, 3000.0
STARTS = [f"{(510 + 30 * b) // 60:02d}:{(510 + 30 * b) % 60:02d}" for b in range(12)]


def usual(x: np.ndarray) -> np.ndarray:
    return past(x, "mean", days=20)


def pairs(g: Grid, quotes: dict | None = None) -> pd.DataFrame:
    """One row per pair of neighbouring half hours."""
    spread = None if quotes is None else quotes["ask"] - quotes["bid"]
    cal = pd.read_csv(HERE / "inputs" / "eia_wpsr.csv", parse_dates=["date"])
    days = pd.DatetimeIndex(g.days)
    move, span, volume, wide = [], [], [], []
    for start in STARTS:
        w = slice(sess(start), sess(start) + 30)
        seen = np.isfinite(g.close[:, w]).any(axis=1)
        r = np.full(len(days), np.nan)
        r[seen] = np.nanmax(g.high[seen, w], axis=1) - np.nanmin(g.low[seen, w], axis=1)
        span.append(r)
        volume.append(np.where(seen, g.volume[:, w].sum(axis=1), np.nan))
        move.append(g.close[:, w.stop - 1] - g.open[:, w.start])
        if spread is not None:
            s, some = spread[:, w], np.isfinite(spread[:, w]).any(axis=1)
            wide.append(np.where(some, np.nansum(s, axis=1) / np.maximum(np.isfinite(s).sum(axis=1), 1), np.nan))
    rows = []
    for b in range(11):
        i, j = sess(STARTS[b]), sess(STARTS[b + 1])
        names = g.sym[:, [i, i + 29, j, j + 29]]
        ok = (names >= 0).all(axis=1) & (names == names[:, :1]).all(axis=1)
        x, y = np.where(ok, move[b], np.nan), np.where(ok, move[b + 1], np.nan)
        with np.errstate(invalid="ignore", divide="ignore"):
            row = {"day": np.arange(len(days)), "year": days.year, "b": b, "x": x, "y": y,
                   "ratio": span[b] / usual(span[b]), "volume": volume[b] / usual(volume[b]),
                   "efficiency": np.abs(x) / span[b],
                   "with_day": np.sign(x) * np.sign(g.close[:, i + 29] - g.open[:, sess("08:30")]) if b else 0.0,
                   "report": days.isin(cal.loc[cal["time_ct"] == STARTS[b], "date"]).astype(float),
                   "usual_y": usual(np.where(x != 0, np.abs(y), np.nan))}
            if spread is not None:
                row["spread"] = wide[b] / usual(wide[b])
        rows.append(pd.DataFrame(row))
    t = pd.concat(rows, ignore_index=True)
    t = t[np.isfinite(t["x"]) & np.isfinite(t["y"]) & (t["x"] != 0)].copy()
    t["response"] = np.sign(t["x"]) * t["y"]
    return t


def draws(groups: list[pd.DataFrame], days: int) -> np.ndarray:
    """Bootstrap means, one row per draw and one column per group, days drawn in blocks of 20."""
    total = np.array([np.bincount(t["day"], t["response"], days) for t in groups])
    count = np.array([np.bincount(t["day"], minlength=days) for t in groups])
    rng = np.random.default_rng(SEED)
    out = np.empty((DRAWS, len(groups)))
    for k in range(DRAWS):
        first = rng.integers(0, days, -(-days // BLOCK))
        pick = ((first[:, None] + np.arange(BLOCK)) % days).ravel()[:days]
        out[k] = total[:, pick].sum(axis=1) / count[:, pick].sum(axis=1)
    return out


def intervals(estimate: np.ndarray, boot: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    se = boot.std(axis=0, ddof=1)
    c = np.quantile((np.abs(boot - estimate) / se).max(axis=1), LEVEL)
    return estimate - c * se, estimate + c * se


def m01(t: pd.DataFrame, days: int) -> tuple[pd.DataFrame, str]:
    t = t[np.isfinite(t["ratio"])]
    parts = [t[t["ratio"] > 1], t[t["ratio"] <= 1]]
    boot = draws(parts, days)
    boot = np.column_stack([boot, boot[:, 0] - boot[:, 1]])
    mean = [p["response"].mean() for p in parts]
    est = np.array([*mean, mean[0] - mean[1]])
    lo, hi = intervals(est, boot)
    rms = [np.sqrt((p["response"] ** 2).mean()) for p in parts] + [np.nan]
    out = pd.DataFrame({"n": [*map(len, parts), len(t)], "mean": est, "low": lo, "high": hi, "skill": est / rms},
                       index=["M01 wide", "M01 narrow", "M01 difference"])
    beyond = ((lo[:2] > BOUND) | (hi[:2] < -BOUND)).any()
    inside = ((lo[:2] > -BOUND) & (hi[:2] < BOUND)).all()
    apart = lo[2] > 0 or hi[2] < 0
    return out, "MATERIAL" if beyond and apart else "IMMATERIAL" if inside else "INCONCLUSIVE"


def predict(t: pd.DataFrame) -> pd.DataFrame:
    """Leave-one-year-out ridge prediction of the scaled response."""
    with np.errstate(invalid="ignore", divide="ignore"):
        x = np.column_stack([np.log(t[["ratio", "volume", "spread"]]), t[["efficiency", "with_day", "report"]],
                             *[(t["b"] == b).astype(float) for b in range(11)]]).astype(float)
        target = np.clip(t["response"] / t["usual_y"], -5, 5).to_numpy()
    ok = np.isfinite(x).all(axis=1) & np.isfinite(target)
    t, x, target = t[ok].copy(), x[ok], target[ok]
    t["p"] = 0.0
    for year in t["year"].unique():
        out = (t["year"] == year).to_numpy()
        mean, std = x[~out].mean(axis=0), x[~out].std(axis=0)
        z, level = (x - mean) / std, target[~out].mean()
        beta = np.linalg.solve(z[~out].T @ z[~out] + PENALTY * np.eye(z.shape[1]), z[~out].T @ (target[~out] - level))
        t.loc[out, "p"] = level + z[out] @ beta
    cut = t["p"].abs().groupby(t["year"]).transform(lambda v: v.quantile(0.8))
    t["top"] = t["p"].abs() >= cut
    t["response"] *= np.sign(t["p"])
    return t


def m02(t: pd.DataFrame, days: int) -> tuple[pd.DataFrame, str]:
    t = predict(t)
    rows, bounds = {}, None
    for name, part in (("M02 strongest 20%", t[t["top"]]), ("M02 all", t)):
        est = np.array([part["response"].mean()])
        lo, hi = intervals(est, draws([part], days))
        bounds = bounds or (lo[0], hi[0])
        rows[name] = {"n": len(part), "mean": est[0], "low": lo[0], "high": hi[0],
                      "skill": est[0] / np.sqrt((part["response"] ** 2).mean())}
    lo, hi = bounds
    inside = lo > -BOUND and hi < BOUND
    return pd.DataFrame(rows).T, "RETROSPECTIVE" if lo > BOUND else "IMMATERIAL" if inside else "INCONCLUSIVE"


def main() -> None:
    done = pd.read_csv(lab.MEASURED)
    if done["id"].isin(["M01", "M02"]).any():
        raise SystemExit("M01 and M02 were already measured: one look only")
    df = lab.load("C04", "discovery")
    df = df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True)
    g = Grid(df)
    t = pairs(g, extra.quotes(g))
    a, verdict1 = m01(t, len(g.days))
    b, verdict2 = m02(t, len(g.days))
    out = pd.concat([a, b])
    theirs = pd.read_csv(HERE / "codex" / "M01" / "result.csv", index_col=0)
    if (out["n"] != theirs["n"]).any() or (out["mean"] - theirs["mean"]).abs().max() > 1e-6:
        gap = (out["mean"] - theirs["mean"]).abs()
        worst = pd.DataFrame({"n differs": out["n"] != theirs["n"], "mean differs": gap > 1e-6})
        raise SystemExit(f"NO MATCH with Codex; nothing recorded or shown:\n{worst}")
    out.to_csv(HERE / "results" / "M01_M02.csv")
    sha = hashlib.sha256(SPEC.read_bytes() + (HERE / "measure.py").read_bytes()).hexdigest()[:16]
    for name, verdict in (("M01", verdict1), ("M02", verdict2)):
        lab.append(lab.MEASURED, {"id": name, "utc": datetime.now(UTC).isoformat(timespec="seconds"), "sha": sha,
                                  "verdict": verdict})
    print(out.round(3).to_string(), "\nM01:", verdict1, "\nM02:", verdict2)
    print("largest difference between the two interval codes, ticks:",
          round(float((out[["low", "high"]] - theirs[["low", "high"]]).abs().max().max()), 3))


if __name__ == "__main__":
    main()
