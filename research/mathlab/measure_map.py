"""M03: a map of how much CL's own past says about its next move, by horizon. Spec: measurements/M03.md.

    .venv/bin/python -m research.mathlab.measure_map       # once, if codex/M03/result.csv agrees
"""

import hashlib
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from . import HERE, lab
from .grid import Grid, past, sess
from .measure import BLOCK, SEED

FUTURE = (5, 15, 30, 60, 120, 240, 360)
MINUTES, DAYS = (5, 15, 30, 60, 120, 240), {1: 0, 5: 3, 20: 14}  # days -> values of D needed
LIMIT, DRAWS, PENALTY, CLIP = 0.10, 5000, 1800.0, 5.0
OPEN, END = sess("08:30"), sess("14:30")
SETTLE = sess("13:29")


def scaled(x: np.ndarray) -> np.ndarray:
    usual = past(np.abs(x), "mean", days=20)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.clip(np.where(usual > 0, x / usual, np.nan), -CLIP, CLIP)


def table(g: Grid, f: int) -> pd.DataFrame:
    """One row per day and window of f minutes: scaled next move Y and the nine scaled past moves."""
    def before(a: np.ndarray, k: int) -> np.ndarray:
        return np.r_[np.full(k, np.nan), a[:-k]]

    sym = np.where(g.sym >= 0, g.sym, np.nan).astype(float)
    settle, name = g.close[:, SETTLE], sym[:, SETTLE]
    d = np.where(name == before(name, 1), settle - before(settle, 1), np.nan)
    rows = []
    for start in range(OPEN, END - f + 1, f):
        now, last = start - 1, start + f - 1
        ok = sym[:, start] == sym[:, last]
        row = {"day": np.arange(len(g.days)), "Y": scaled(np.where(ok, g.close[:, last] - g.open[:, start], np.nan))}
        for p in MINUTES:
            same = (sym[:, now] == sym[:, start]) & (sym[:, now - p] == sym[:, start])
            row[f"{p}m"] = scaled(np.where(same, g.close[:, now] - g.close[:, now - p], np.nan))
        same = (sym[:, now] == sym[:, start]) & (before(name, 1) == sym[:, start])
        today = np.where(same, g.close[:, now] - before(settle, 1), np.nan)
        for p, need in DAYS.items():
            more = pd.Series(d).shift(1).rolling(p - 1, min_periods=need).sum().to_numpy() if p > 1 else 0.0
            row[f"{p}d"] = scaled(today + more)
        rows.append(pd.DataFrame(row))
    return pd.concat(rows, ignore_index=True)


def together(t: pd.DataFrame, years: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    t = t[np.isfinite(t.to_numpy()).all(axis=1)]
    x, y, year = t.drop(columns=["day", "Y"]).to_numpy(), t["Y"].to_numpy(), years[t["day"]]
    p = np.empty(len(t))
    for one in np.unique(year):
        out = year == one
        mean, std = x[~out].mean(axis=0), x[~out].std(axis=0)
        z, level = (x - mean) / std, y[~out].mean()
        p[out] = level + z[out] @ np.linalg.solve(z[~out].T @ z[~out] + PENALTY * np.eye(x.shape[1]),
                                                 z[~out].T @ (y[~out] - level))
    return t["day"].to_numpy(), p, y


def cells(g: Grid) -> dict[tuple[str, int], tuple[np.ndarray, np.ndarray, np.ndarray]]:
    years = pd.DatetimeIndex(g.days).year.to_numpy()
    out = {}
    for f in FUTURE:
        t = table(g, f)
        for p in t.columns[2:]:
            k = np.isfinite(t[p]) & np.isfinite(t["Y"])
            out[p, f] = t["day"][k].to_numpy(), t[p][k].to_numpy(), t["Y"][k].to_numpy()
        out["together", f] = together(t, years)
    return out


def correlation(m: np.ndarray) -> np.ndarray:
    """m: sums of 1, x, y, xx, yy, xy in the last axis."""
    n, x, y, xx, yy, xy = np.moveaxis(m, -1, 0)
    return (n * xy - x * y) / np.sqrt((n * xx - x * x) * (n * yy - y * y))


def measure(found: dict, days: int) -> pd.DataFrame:
    sums = np.array([[np.bincount(d, w, days) for w in (np.ones(len(x)), x, y, x * x, y * y, x * y)]
                     for d, x, y in found.values()])  # cell, moment, day
    r = correlation(sums.sum(axis=2))
    rng = np.random.default_rng(SEED)
    boot = np.empty((DRAWS, len(found)))
    for k in range(DRAWS):
        first = rng.integers(0, days, -(-days // BLOCK))
        pick = ((first[:, None] + np.arange(BLOCK)) % days).ravel()[:days]
        boot[k] = correlation(sums @ np.bincount(pick, minlength=days))
    se = boot.std(axis=0, ddof=1)
    c = np.quantile((np.abs(boot - r) / se).max(axis=1), 0.95)
    out = pd.DataFrame({"past": [p for p, _ in found], "next": [f for _, f in found],
                        "n": sums[:, 0].sum(axis=1).astype(int), "r": r, "low": r - c * se, "high": r + c * se})
    inside = (out["low"] > -LIMIT) & (out["high"] < LIMIT)
    out["verdict"] = np.where(inside, "CLOSED", np.where((out["low"] > 0) | (out["high"] < 0), "LEAD", "UNRESOLVED"))
    return out


def main() -> None:
    if (pd.read_csv(lab.MEASURED)["id"] == "M03").any():
        raise SystemExit("M03 was already measured: one look only")
    df = lab.load("C04", "discovery")
    g = Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True))
    out = measure(cells(g), len(g.days))
    theirs = out[["past", "next"]].merge(pd.read_csv(HERE / "codex" / "M03" / "result.csv"), how="left")
    bad = out[["past", "next"]].assign(mine=out["n"], codex=theirs["n"])
    bad["r_differs"] = ~((out["r"] - theirs["r"]).abs() < 1e-6)
    bad = bad[(bad["mine"] != bad["codex"]) | bad["r_differs"]]
    if len(bad):
        raise SystemExit(f"NO MATCH with Codex in {len(bad)} cells; nothing recorded or shown:\n{bad.to_string()}")
    out.to_csv(HERE / "results" / "M03.csv", index=False)
    v = set(out["verdict"])
    verdict = "MAP-LEAD" if "LEAD" in v else "MAP-CLOSED" if v == {"CLOSED"} else "MAP-UNRESOLVED"
    spec = (HERE / "measurements" / "M03.md").read_bytes() + (HERE / "measure_map.py").read_bytes()
    lab.append(lab.MEASURED, {"id": "M03", "utc": datetime.now(UTC).isoformat(timespec="seconds"),
                              "sha": hashlib.sha256(spec).hexdigest()[:16], "verdict": verdict})
    order = list(dict.fromkeys(out["past"]))
    for c in ("r", "low", "high", "verdict"):
        print(f"\n{c}\n{out.pivot(index='past', columns='next', values=c).loc[order].round(3).to_string()}")
    print("\npairs per next window:", out.groupby("next")["n"].max().to_dict())
    print(out["verdict"].value_counts().to_dict(), verdict)
    gap = (out[["low", "high"]] - theirs[["low", "high"]]).abs().max().max()
    print("largest interval difference:", round(float(gap), 4))


if __name__ == "__main__":
    main()
