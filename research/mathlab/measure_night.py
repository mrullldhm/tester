"""M05: does CL's own past, or the clock, say enough about its next move outside US hours? Spec: measurements/M05.md.

    .venv/bin/python -m research.mathlab.measure_night limits   # strength needed per session, from sizes of moves only
    .venv/bin/python -m research.mathlab.measure_night shifted  # the ruler on data without a link: must find nothing
    .venv/bin/python -m research.mathlab.measure_night look     # once, if codex/M05/result.csv agrees
"""

import hashlib
import sys
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from . import HERE, lab
from .diagnosis.d01 import COST
from .diagnosis.d01_skill import need_net
from .grid import Grid, sess
from .measure import BLOCK, SEED
from .measure_map import scaled

SESSIONS = {"asia": ("18:00", 480), "europe": ("02:00", 360), "us": ("08:30", 360)}
FUTURE, MINUTES = (30, 60, 120, 240), (30, 60, 120, 240)
SETTLE, EVE = sess("13:29"), sess("17:00")
DRAWS, PENALTY, FIRST_SCORED = 5000, 1800.0, 2013
SINGLE = [*(f"{p}m" for p in MINUTES), "session", "us_day", "1d", "5d", "20d"]
JOINT = ["30m", "session", "us_day", "1d", "5d", "20d"]
SHARES = {1.0: 0.798, 0.5: 1.271, 0.2: 1.755, 0.1: 2.063}  # share of signals traded: mean size of a bell-curve signal
LIMITS = HERE / "measurements" / "M05_limits.csv"


def starts(name: str, f: int) -> list[int]:
    first, length = sess(SESSIONS[name][0]), SESSIONS[name][1]
    return list(range(first, first + length - f + 1, f))


def names(g: Grid) -> np.ndarray:
    return np.where(g.sym >= 0, g.sym, np.nan).astype(float)


def ahead(g: Grid, sym: np.ndarray, start: int, f: int) -> np.ndarray:
    last = start + f - 1
    return np.where(sym[:, start] == sym[:, last], g.close[:, last] - g.open[:, start], np.nan)


def table(g: Grid, name: str, f: int) -> pd.DataFrame:
    """One row per day and window: scaled next move Y and the scaled past moves."""
    def before(a: np.ndarray) -> np.ndarray:
        return np.r_[np.nan, a[:-1]]

    sym = names(g)
    settle, contract = g.close[:, SETTLE], sym[:, SETTLE]
    d = pd.Series(np.where(contract == before(contract), settle - before(settle), np.nan)).shift(1)
    us = scaled(before(ahead(g, sym, sess("08:30"), 360)))
    rows = []
    for start in starts(name, f):
        now, c = start - 1, sym[:, start]
        here = sym[:, now] == c
        row = {"day": np.arange(len(g.days)), "slot": start, "Y": scaled(ahead(g, sym, start, f))}
        for p in MINUTES:
            x = np.full(len(c), np.nan)
            if now - p >= EVE:
                x = np.where(here & (sym[:, now - p] == c), g.close[:, now] - g.close[:, now - p], np.nan)
            row[f"{p}m"] = scaled(x)
        row["session"] = scaled(np.where(here & (sym[:, EVE] == c), g.close[:, now] - g.open[:, EVE], np.nan))
        row["us_day"] = us
        today = np.where(here & (before(contract) == c), g.close[:, now] - before(settle), np.nan)
        row["1d"] = scaled(today)
        row["5d"] = scaled(today + d.rolling(4, min_periods=3).sum().to_numpy())
        row["20d"] = scaled(today + d.rolling(19, min_periods=14).sum().to_numpy())
        rows.append(pd.DataFrame(row))
    return pd.concat(rows, ignore_index=True)


def forward(t: pd.DataFrame, years: np.ndarray) -> pd.DataFrame:
    """Ridge on earlier years only, without intercept, so no year's average leaks into the prediction."""
    t = t[np.isfinite(t[["Y", *JOINT]].to_numpy()).all(axis=1)]
    x, y, year = t[JOINT].to_numpy(), t["Y"].to_numpy(), years[t["day"]]
    p = np.full(len(t), np.nan)
    for now in range(FIRST_SCORED, years.max() + 1):
        old, new = year < now, year == now
        mean, std = x[old].mean(axis=0), x[old].std(axis=0)
        z = (x[old] - mean) / std
        beta = np.linalg.solve(z.T @ z + PENALTY * np.eye(len(JOINT)), z.T @ (y[old] - y[old].mean()))
        p[new] = (x[new] - mean) / std @ beta
    return pd.DataFrame({"day": t["day"], "x": p, "Y": y})[np.isfinite(p)]


def cells(g: Grid, shift: int = 0) -> dict[tuple, tuple]:
    """(session, past, next minutes) -> day, x, Y. shift > 0 moves Y by whole days: no link is left."""
    years = pd.DatetimeIndex(g.days).year.to_numpy()
    out = {}
    for name in SESSIONS:
        for f in FUTURE:
            t = table(g, name, f)
            if shift:
                y = t["Y"].to_numpy().reshape(-1, len(g.days))
                t["Y"] = np.roll(y, shift, axis=1).ravel()
            for p in SINGLE:
                k = np.isfinite(t[p]) & np.isfinite(t["Y"])
                if k.any():
                    out[name, p, f] = t["day"][k].to_numpy(), t[p][k].to_numpy(), t["Y"][k].to_numpy()
            j = forward(t, years)
            out[name, "together", f] = j["day"].to_numpy(), j["x"].to_numpy(), j["Y"].to_numpy()
            if f == 120:
                for start, s in t[np.isfinite(t["Y"])].groupby("slot"):
                    clock = f"{(start // 60 + 17) % 24:02d}:{start % 60:02d}"
                    y = s["Y"].to_numpy() - (s["Y"].mean() if shift else 0)
                    out[name, f"clock {clock}", f] = s["day"].to_numpy(), None, y
    return out


def strength(m: np.ndarray, clock: np.ndarray) -> np.ndarray:
    """m: sums of 1, x, y, xx, yy, xy in the last axis. Correlation; for clock cells mean(Y) / RMS(Y)."""
    n, x, y, xx, yy, xy = np.moveaxis(m, -1, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = (n * xy - x * y) / np.sqrt((n * xx - x * x) * (n * yy - y * y))
        return np.where(clock, y / np.sqrt(n * yy), r)


def measure(found: dict, days: int, draws: int = DRAWS, block: int = BLOCK) -> pd.DataFrame:
    clock = np.array([x is None for _, x, _ in found.values()])
    sums = []
    for d, x, y in found.values():
        x = np.zeros(len(y)) if x is None else x
        sums.append([np.bincount(d, w, days) for w in (np.ones(len(y)), x, y, x * x, y * y, x * y)])
    sums = np.array(sums)
    r = strength(sums.sum(axis=2), clock)
    rng = np.random.default_rng(SEED)
    boot = np.empty((draws, len(found)))
    for k in range(draws):
        first = rng.integers(0, days, -(-days // block))
        pick = ((first[:, None] + np.arange(block)) % days).ravel()[:days]
        boot[k] = strength(sums @ np.bincount(pick, minlength=days), clock)
    se = boot.std(axis=0, ddof=1)
    c = np.quantile((np.abs(boot - r) / se).max(axis=1), 0.95)
    out = pd.DataFrame(list(found), columns=["session", "past", "next"])
    return out.assign(n=sums[:, 0].sum(axis=1).astype(int), r=r, low=r - c * se, high=r + c * se)


def same_sign_years(found: dict, years: np.ndarray) -> list[str]:
    out = []
    for d, x, y in found.values():
        by = [(y[years[d] == k].mean() if x is None else np.corrcoef(x[years[d] == k], y[years[d] == k])[0, 1])
              for k in np.unique(years[d])]
        total = y.mean() if x is None else np.corrcoef(x, y)[0, 1]
        out.append(f"{sum(np.sign(b) == np.sign(total) for b in by)}/{len(by)}")
    return out


def judge(out: pd.DataFrame) -> pd.DataFrame:
    lim = pd.read_csv(LIMITS).set_index(["session", "next"])
    out["limit"] = [lim.loc[(s, f), "clock" if p.startswith("clock") else "signal"]
                    for s, p, f in zip(out["session"], out["past"], out["next"], strict=True)]
    steady = np.array([int(a) / int(b) >= 0.75 for a, b in (v.split("/") for v in out["years"])])
    lo, hi = out[["low", "low60"]].min(axis=1), out[["high", "high60"]].max(axis=1)  # the wider of two block lengths
    closed = (lo > -out["limit"]) & (hi < out["limit"])
    proven = ((lo > out["limit"]) | (hi < -out["limit"])) & steady
    out["verdict"] = np.where(proven, "PROVEN", np.where(closed, "CLOSED", "UNRESOLVED"))
    return out


def limits(g: Grid) -> None:
    sym, rows = names(g), []
    for name in SESSIONS:
        for f in FUTURE:
            move = np.concatenate([ahead(g, sym, s, f) for s in starts(name, f)])
            rms, k = float(np.sqrt(np.nanmean(move ** 2))), len(starts(name, f))
            need = {}
            for share, size in SHARES.items():
                n = 252 * k * share
                need[share] = (need_net(rms * 10 * np.sqrt(n / 252)) / np.sqrt(n) + COST / rms) / size
            best = min(need, key=need.get)
            rows.append({"session": name, "next": f, "rms_ticks": round(rms, 1), "best_share": best,
                         "signal": round(need[best], 3),
                         "clock": round(need_net(rms * 10) / np.sqrt(252) + COST / rms, 3)})
    out = pd.DataFrame(rows)
    out.to_csv(LIMITS, index=False)
    print(out.to_string(index=False))


def shifted(g: Grid) -> None:
    """How often does any cell exclude zero, or get PROVEN, when there is nothing to find?"""
    hits, means = [], []
    for shift in np.linspace(60, len(g.days) - 60, 60).astype(int):
        out = measure(cells(g, int(shift)), len(g.days), draws=300)
        hits.append(((out["low"] > 0) | (out["high"] < 0)).any())
        means.append(out.assign(kind=out["past"].str.split().str[0]).groupby("kind")["r"].mean())
    print("share of shifted maps with any cell away from zero (should be near 5%):", round(float(np.mean(hits)), 3))
    print("average strength by kind (should be 0):", pd.DataFrame(means).mean().round(4).to_dict())


def look(g: Grid) -> None:
    if (pd.read_csv(lab.MEASURED)["id"] == "M05").any():
        raise SystemExit("M05 was already measured: one look only")
    found = cells(g)
    out = measure(found, len(g.days))
    keys = ["session", "past", "next"]
    theirs = out[keys].merge(pd.read_csv(HERE / "codex" / "M05" / "result.csv"), how="left")
    bad = out[keys].assign(mine=out["n"], codex=theirs["n"], r_differs=~((out["r"] - theirs["r"]).abs() < 1e-6))
    bad = bad[(bad["mine"] != bad["codex"]) | bad["r_differs"]]
    if len(bad):
        raise SystemExit(f"NO MATCH with Codex in {len(bad)} cells; nothing recorded or shown:\n{bad.to_string()}")
    out[["low60", "high60"]] = measure(found, len(g.days), block=60)[["low", "high"]]
    out["years"] = same_sign_years(found, pd.DatetimeIndex(g.days).year.to_numpy())
    out = judge(out)
    out.to_csv(HERE / "results" / "M05.csv", index=False)
    night = out[out["session"] != "us"]["verdict"]
    verdict = "MAP-CLOSED" if (night == "CLOSED").all() else "INCONCLUSIVE"
    if (night == "PROVEN").any():
        verdict = "MAP-PROVEN"
    spec = b"".join((HERE / p).read_bytes() for p in ("measurements/M05.md", "measurements/M05_limits.csv",
                                                      "measure_night.py"))
    lab.append(lab.MEASURED, {"id": "M05", "utc": datetime.now(UTC).isoformat(timespec="seconds"),
                              "sha": hashlib.sha256(spec).hexdigest()[:16], "verdict": verdict})
    print(out.round(3).to_string(index=False))
    print(out.groupby(["session", "verdict"]).size().to_string(), "\n", verdict)
    gap = (out[["low", "high"]] - theirs[["low", "high"]]).abs().max().max()
    print("largest interval difference:", round(float(gap), 4))


def main() -> None:
    what = {"limits": limits, "shifted": shifted, "look": look}[sys.argv[1]]
    df = lab.load("C04", "discovery")
    what(Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True)))


if __name__ == "__main__":
    main()
