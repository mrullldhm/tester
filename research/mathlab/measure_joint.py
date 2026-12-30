"""M07: four gaps in one look: combined conditions, 2-4 hour moves, nights, outside regimes. Spec: measurements/M07.md.

    .venv/bin/python -m research.mathlab.measure_joint band    # width of the intervals, from 200 shifted histories
    .venv/bin/python -m research.mathlab.measure_joint ruler   # planted effects: are they found?
    .venv/bin/python -m research.mathlab.measure_joint look    # once, if codex/M07/result.csv agrees
"""

import hashlib
import sys
from datetime import UTC, datetime
from itertools import combinations

import numpy as np
import pandas as pd

from cltester.config import ROOT

from . import HERE, extra, lab
from .grid import Grid, past, sess
from .measure import SEED
from .measure_map import scaled
from .measure_night import SESSIONS, ahead, names, starts

FUTURE, BASES = (30, 120, 240), ("last", "session", "1d")
STATES = ("range", "volume", "spread", "straight", "slow_vol", "clock", "ovx", "vix", "dollar", "month_gap", "stocks",
          "news")
OUTSIDE = STATES[6:]
SWITCHES = [(), *((a,) for a in STATES), *combinations(STATES, 2)]  # none, 12 single states, 66 pairs
ADAPT = {20: 14, 60: 40}
DRAWS, BLOCK, LIMIT = 5000, 60, 0.16
EVE = sess("17:00")
BAND = HERE / "measurements" / "M07_band.txt"


def usual(x: np.ndarray) -> np.ndarray:
    return past(x, "mean", days=20)


def logratio(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.log(a / b)
    return np.where(np.isfinite(r), r, np.nan)


def table(g: Grid, name: str, f: int, quote: dict, outside: pd.DataFrame) -> pd.DataFrame:
    """One row per day and window: Y, three scaled past moves, twelve states."""
    sym, spread = names(g), quote["ask"] - quote["bid"]
    settle, contract = g.close[:, sess("13:29")], sym[:, sess("13:29")]
    before = np.r_[np.nan, settle[:-1]], np.r_[np.nan, contract[:-1]]
    rth = slice(sess("08:30"), sess("13:30"))
    seen = np.isfinite(g.close[:, rth]).any(axis=1)
    span = np.full(len(g.days), np.nan)
    span[seen] = np.nanmax(g.high[seen, rth], axis=1) - np.nanmin(g.low[seen, rth], axis=1)
    slow = logratio(past(span, "mean", days=5), past(span, "mean", days=60))
    rows = []
    for k, start in enumerate(starts(name, f)):
        now, c = start - 1, sym[:, start]
        if now - f < EVE:
            continue
        w = slice(start - f, start)
        here = sym[:, now] == c
        x = np.where(here & (sym[:, now - f] == c), g.close[:, now] - g.close[:, now - f], np.nan)
        some = np.isfinite(g.close[:, w]).any(axis=1)
        reach, wide = np.full(len(c), np.nan), np.full(len(c), np.nan)
        reach[some] = np.nanmax(g.high[some, w], axis=1) - np.nanmin(g.low[some, w], axis=1)
        quoted = np.isfinite(spread[:, w]).any(axis=1)
        wide[quoted] = np.nanmean(spread[quoted, w], axis=1)
        volume = g.volume[:, w].sum(axis=1)  # 0 without bars
        with np.errstate(invalid="ignore", divide="ignore"):
            straight = np.where(reach > 0, np.abs(x) / reach, np.nan)
        rows.append(pd.DataFrame({
            "day": np.arange(len(g.days)), "Y": scaled(ahead(g, sym, start, f)), "last": scaled(x),
            "session": scaled(np.where(here & (sym[:, EVE] == c), g.close[:, now] - g.open[:, EVE], np.nan)),
            "1d": scaled(np.where(here & (before[1] == c), g.close[:, now] - before[0], np.nan)),
            "range": logratio(reach, usual(reach)), "volume": logratio(volume, usual(volume)),
            "spread": logratio(wide, usual(wide)), "straight": straight, "slow_vol": slow, "clock": float(k),
            **{c2: outside[c2].to_numpy() for c2 in OUTSIDE}}))
    return pd.concat(rows, ignore_index=True)


def group(name: str, f: int) -> str:
    return f"{name} {'30m' if f == 30 else '2-4h'}"


def prepare(g: Grid) -> dict[tuple[str, int], pd.DataFrame]:
    quote = extra.quotes(g)
    outside = pd.read_csv(ROOT / "data" / "mathlab" / "outside.csv", parse_dates=["day"]).set_index("day")
    outside = outside.reindex(pd.DatetimeIndex(g.days))
    return {(s, f): table(g, s, f, quote, outside) for s in SESSIONS for f in FUTURE}


def adaptive(t: pd.DataFrame, base: str, window: int, days: int) -> tuple[np.ndarray, np.ndarray]:
    """Follow or fade the past move, whichever paid over the last `window` days."""
    k = (np.isfinite(t[base]) & np.isfinite(t["Y"])).to_numpy()  # a past move of 0 counts as a payoff of 0
    v, d = np.sign(t[base].to_numpy()[k]) * t["Y"].to_numpy()[k], t["day"].to_numpy()[k]
    n = np.bincount(d, minlength=days)
    with np.errstate(invalid="ignore", divide="ignore"):
        daily = np.where(n > 0, np.bincount(d, v, days) / n, np.nan)
    r = pd.Series(daily).shift(1).rolling(window, min_periods=ADAPT[window]).mean().to_numpy()
    ok = np.isfinite(r[d]) & (r[d] != 0)
    return d[ok], np.sign(r[d][ok]) * v[ok]


def switches(t: pd.DataFrame) -> np.ndarray:
    """+1 / -1 for every row and switch: above or below the median of a state, or the product of two."""
    t = t[list(STATES)].round(9)  # so that ties with the median do not hang on rounding noise
    side = {c: np.where(t[c] > round(t[c].median(), 9), 1.0, -1.0) for c in STATES}
    return np.column_stack([np.prod([side[c] for c in s], axis=0) if s else np.ones(len(t)) for s in SWITCHES])


def numbers(tables: dict, days: int) -> tuple[pd.DataFrame, np.ndarray]:
    """Labels, and for each label the per-day count, sum and sum of squares: [label, moment, day]."""
    found: dict[tuple, np.ndarray] = {}
    for (name, f), t in tables.items():
        full = t[np.isfinite(t.to_numpy()).all(axis=1)]
        w = switches(full)
        for base in BASES:
            k = (full[base] != 0).to_numpy()
            d, y = full["day"].to_numpy()[k], full["Y"].to_numpy()[k]
            pay = (np.sign(full[base].to_numpy()[k]) * y)[:, None] * w[k]
            total = np.zeros((days, pay.shape[1]))
            np.add.at(total, d, pay)
            n, q = np.bincount(d, minlength=days), np.bincount(d, y * y, days)
            for i, s in enumerate(SWITCHES):
                key = (group(name, f), base, " x ".join(s) or "always")
                found[key] = found.get(key, 0) + np.array([n, total[:, i], q])
        for base in ("last", "session"):
            for window in ADAPT:
                d, u = adaptive(t, base, window, days)
                key = (group(name, f), base, f"what paid in {window} days")
                found[key] = found.get(key, 0) + np.array([np.bincount(d, minlength=days), np.bincount(d, u, days),
                                                           np.bincount(d, u * u, days)])
    return pd.DataFrame(list(found), columns=["group", "base", "switch"]), np.array(list(found.values()), dtype=float)


def skill(m: np.ndarray) -> np.ndarray:
    n, s, q = np.moveaxis(m, 1, 0)
    return s / np.sqrt(n * q)


def errors(sums: np.ndarray, draws: int) -> tuple[np.ndarray, np.ndarray]:
    days = sums.shape[2]
    est = skill(sums.sum(axis=2, keepdims=True))[:, 0]
    rng = np.random.default_rng(SEED)
    first = rng.integers(0, days, (draws, -(-days // BLOCK)))
    pick = ((first[:, :, None] + np.arange(BLOCK)) % days).reshape(draws, -1)[:, :days]
    weight = np.array([np.bincount(p, minlength=days) for p in pick], dtype=float).T
    boot = np.concatenate([skill(sums @ weight[:, k:k + 250]) for k in range(0, draws, 250)], axis=1)
    return est, boot.std(axis=1, ddof=1)


def measure(labels: pd.DataFrame, sums: np.ndarray, draws: int = DRAWS) -> pd.DataFrame:
    est, se = errors(sums, draws)
    c = float(BAND.read_text())
    out = labels.assign(n=sums[:, 0].sum(axis=1).astype(int), skill=est, low=est - c * se, high=est + c * se)
    off = (out["low"] > 0) | (out["high"] < 0)
    small = (out["low"] > -LIMIT) & (out["high"] < LIMIT)
    out["verdict"] = np.select([off & small, off, small], ["TOO SMALL", "LEAD", "CLOSED"], "UNRESOLVED")
    return out


def shifted(tables: dict, days: int, shift: int) -> dict:
    """The next moves belong to another day: no link is left."""
    return {k: t.assign(Y=np.roll(t["Y"].to_numpy().reshape(-1, days), shift, axis=1).ravel())
            for k, t in tables.items()}


def band(tables: dict, days: int) -> None:
    """How many standard errors must an interval reach so that only 5% of maps without a link show anything?"""
    worst = []
    for shift in np.linspace(80, days - 80, 200).astype(int):
        est, se = errors(numbers(shifted(tables, days, int(shift)), days)[1], 500)
        worst.append(np.abs(est / se).max())
    c = float(np.quantile(worst, 0.95))
    BAND.write_text(f"{c:.4f}\n")
    print("largest abs(skill)/standard error per shifted map: median", round(float(np.median(worst)), 2), "95%:", c)


def ruler(tables: dict, days: int) -> None:
    rng = np.random.default_rng(2)

    def rerun(change) -> pd.DataFrame:
        return measure(*numbers({k: t.assign(Y=change(t)) for k, t in tables.items()}, days), draws=500)

    out = measure(*numbers(shifted(tables, days, 700), days), draws=500)
    print("half-width by group:", ((out["high"] - out["low"]) / 2).groupby(out["group"]).median().round(3).to_dict())
    for pair in (("range", "ovx"), ("ovx",), ("volume", "month_gap")):
        for s in (0.10, 0.16, 0.20):
            rows = []
            for _ in range(8):
                def change(t, s=s, pair=pair):
                    y = t["Y"].to_numpy() * rng.choice([-1, 1], len(t))
                    sign = np.prod([np.where(t[c] > t[c].median(), 1, -1) for c in pair], axis=0)
                    return np.clip(y + s * np.sqrt(np.nanmean(y ** 2)) * sign * np.sign(t["last"].fillna(0)), -5, 5)
                out = rerun(change)
                hit = out[(out["base"] == "last") & (out["switch"] == " x ".join(pair))]
                hit = hit.set_index("group")["verdict"]
                rows.append(hit.isin(["LEAD", "TOO SMALL"]).to_dict() | {"wrongly CLOSED": (hit == "CLOSED").mean()})
            print(f"planted {pair} {s}: seen in", pd.DataFrame(rows).astype(float).mean().round(2).to_dict())


def look(tables: dict, days: int) -> None:
    if (pd.read_csv(lab.MEASURED)["id"] == "M07").any():
        raise SystemExit("M07 was already measured: one look only")
    out = measure(*numbers(tables, days))
    keys = ["group", "base", "switch"]
    theirs = out[keys].merge(pd.read_csv(HERE / "codex" / "M07" / "result.csv"), how="left")
    bad = (out["n"] != theirs["n"]) | ~((out["skill"] - theirs["skill"]).abs() < 1e-6)
    if bad.any():
        show = out[keys].assign(mine=out["n"], codex=theirs["n"])[bad]
        raise SystemExit(f"NO MATCH with Codex in {bad.sum()} of {len(out)}; nothing shown or recorded:\n"
                         f"{show.head(40).to_string()}")
    out.to_csv(HERE / "results" / "M07.csv", index=False)
    verdict = ("LEAD" if (out["verdict"] == "LEAD").any() else
               "INCONCLUSIVE" if (out["verdict"] == "UNRESOLVED").any() else "CLOSED")
    spec = b"".join(p.read_bytes() for p in (HERE / "measurements" / "M07.md", BAND, HERE / "measure_joint.py"))
    lab.append(lab.MEASURED, {"id": "M07", "utc": datetime.now(UTC).isoformat(timespec="seconds"),
                              "sha": hashlib.sha256(spec).hexdigest()[:16], "verdict": f"MAP-{verdict}"})
    print(out.groupby(["group", "verdict"]).size().unstack(fill_value=0).to_string())
    print("\nlargest by abs(skill)\n", out.reindex(out["skill"].abs().sort_values(ascending=False).index).head(15)
          .round(3).to_string(index=False), "\n", verdict)
    gap = (out[["low", "high"]] - theirs[["low", "high"]]).abs().max().max()
    print("largest interval difference:", round(float(gap), 4))


def main() -> None:
    df = lab.load("C04", "discovery")
    g = Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True))
    {"band": band, "ruler": ruler, "look": look}[sys.argv[1]](prepare(g), len(g.days))


if __name__ == "__main__":
    main()
