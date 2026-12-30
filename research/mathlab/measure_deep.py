"""M08: three and four conditions at once, extremes, order of events, hidden regimes. Spec: measurements/M08.md.

    .venv/bin/python -m research.mathlab.measure_deep band    # interval width per family, from shifted histories
    .venv/bin/python -m research.mathlab.measure_deep ruler   # planted effects: are they found?
    .venv/bin/python -m research.mathlab.measure_deep look    # once, if codex/M08/result.parquet agrees
"""

import hashlib
import json
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from itertools import combinations
from multiprocessing import Pool

import numpy as np
import pandas as pd

from cltester.config import ROOT

from . import HERE, lab
from .grid import Grid, sess
from .measure_joint import FUTURE, STATES, group, prepare
from .measure_night import SESSIONS, names, starts

BASES = ("last", "session", "1d", "buy")
BLOCK, LIMIT, MIN_ROWS, MIN_BLOCKS, SHIFTS = 20, 0.16, 200, 20, 400
FIRST_SCORED, ITERATIONS, FLOOR = 2013, 50, 0.05
EVE = sess("17:00")
BAND = HERE / "measurements" / "M08_band.json"
FULL = ROOT / "data" / "mathlab" / "M08_full.parquet"
FAMILIES = ("four conditions", "three conditions", "buy, one or two", "extremes", "order of events", "hidden regime")


def patterns(g: Grid, name: str, f: int) -> np.ndarray:
    """0..15 for the order of the last three windows, -1 where unknown. One row per day and window, as in the table."""
    sym, out = names(g), []
    for start in starts(name, f):
        now = start - 1
        if now - f < EVE:
            continue
        code = np.full(len(g.days), -1)
        if now - 3 * f >= EVE:
            at = [now - k * f for k in range(4)]
            ok = np.all([sym[:, a] == sym[:, start] for a in at], axis=0)
            move = [g.close[:, at[k]] - g.close[:, at[k + 1]] for k in range(3)]
            reach = []
            for k in range(3):
                w = slice(start - (k + 1) * f, start - k * f)
                some = np.isfinite(g.close[:, w]).any(axis=1)
                r = np.full(len(g.days), np.nan)
                r[some] = np.nanmax(g.high[some, w], axis=1) - np.nanmin(g.low[some, w], axis=1)
                reach.append(r)
            ok &= np.isfinite(reach).all(axis=0) & (np.array(move) != 0).all(axis=0)
            bits = [move[0] * move[1] > 0, move[0] * move[2] > 0, reach[0] > reach[1], reach[1] > reach[2]]
            code = np.where(ok, sum(b.astype(int) << i for i, b in enumerate(bits)), -1)
        out.append(code)
    return np.concatenate(out)


class Rows:
    """The rows of one session and window length, with everything that does not depend on the next move."""

    def __init__(self, t: pd.DataFrame, pattern: np.ndarray, days: int):
        x = t[["last", "session", "1d", *STATES]].to_numpy()
        self.use = np.isfinite(x).all(axis=1)  # Y is checked later, because a shift moves it
        s = t.loc[self.use, list(STATES)].round(9)
        y0 = np.isfinite(t["Y"].to_numpy()[self.use])
        self.side = (s > s[y0].median().round(9)).to_numpy().astype(int)
        lo, hi = (s[y0].quantile(q).round(9) for q in (0.2, 0.8))
        self.low, self.high = (s < lo).to_numpy(), (s > hi).to_numpy()
        self.sign = {b: np.sign(t.loc[self.use, b].to_numpy()) for b in BASES[:3]} | {"buy": np.ones(self.use.sum())}
        self.block = t["day"].to_numpy()[self.use] // BLOCK
        self.pattern, self.days = pattern[self.use], days
        self.blocks = -(-days // BLOCK)

    def sums(self, code: np.ndarray, size: int, base: str, y: np.ndarray) -> np.ndarray:
        """[cell, (count, sum, sum of squares), block]; rows with code < 0 or a base of 0 are left out."""
        k = np.isfinite(y) & (self.sign[base] != 0) & (code >= 0)
        i, u = code[k] * self.blocks + self.block[k], self.sign[base][k] * y[k]
        m = size * self.blocks
        return np.stack([np.bincount(i, minlength=m), np.bincount(i, u, m), np.bincount(i, u * u, m)]
                        ).reshape(3, size, self.blocks).transpose(1, 0, 2).astype(float)


def corners(r: Rows, y: np.ndarray, order: int, bases: tuple) -> dict[str, np.ndarray]:
    """All sums for every set of `order` states and every corner (each state high or low)."""
    sets, out = list(combinations(range(len(STATES)), order)), {}
    for base in bases:
        part = np.empty((len(sets) * 2 ** order, 3, r.blocks))
        for i, c in enumerate(sets):
            code = sum(r.side[:, j] << k for k, j in enumerate(c))
            part[i * 2 ** order:(i + 1) * 2 ** order] = r.sums(code, 2 ** order, base, y)
        out[base] = part
    return out


def corner_names(order: int) -> list[str]:
    return [" & ".join(f"{STATES[j]} {'high' if code >> k & 1 else 'low'}" for k, j in enumerate(c))
            for c in combinations(range(len(STATES)), order) for code in range(2 ** order)]


def simple(r: Rows, y: np.ndarray, base: str) -> np.ndarray:
    parts = []
    for j in range(len(STATES)):
        lo, hi = r.low[:, j], r.high[:, j]
        for where in (lo, hi, lo | hi, ~(lo | hi)):
            parts.append(r.sums(np.where(where, 0, -1), 1, base, y))
    return np.concatenate(parts)


SIMPLE_NAMES = [f"{s} {w}" for s in STATES
                for w in ("lowest 20%", "highest 20%", "both extremes", "middle 60%")]
PATTERN_NAMES = [", ".join([("same" if c & 1 else "against") + " as 1 before",
                            ("same" if c & 2 else "against") + " as 2 before",
                            "range " + ("grew" if c & 4 else "shrank"),
                            "before that " + ("grew" if c & 8 else "shrank")]) for c in range(16)]


def hidden(series: np.ndarray, years: np.ndarray, states: int) -> np.ndarray:
    """Forecast of the first series for each day, by a hidden Markov model fitted on earlier years only.

    series: [batch, day, 2]; NaN days are skipped (the state simply moves on). Returns [batch, day], NaN before 2013."""
    batch, days, _ = series.shape
    seen = np.isfinite(series).all(axis=2)
    out = np.full((batch, days), np.nan)
    stay = 0.95
    for now in range(FIRST_SCORED, years.max() + 1):
        end, stop = int((years < now).sum()), int((years <= now).sum())
        train = np.where(seen[:, :end, None], series[:, :end], np.nan)
        mean, std = np.nanmean(train, axis=1, keepdims=True), np.nanstd(train, axis=1, keepdims=True)
        z = np.where(seen[:, :stop, None], (series[:, :stop] - mean) / std, 0.0)
        mu = np.zeros((batch, states, 2))
        mu[:, :, 0] = np.linspace(-0.5, 0.5, states)
        var = np.ones((batch, states, 2))
        move = np.full((batch, states, states), (1 - stay) / (states - 1))
        move[:, range(states), range(states)] = stay
        begin = np.full((batch, states), 1 / states)

        def density(upto: int, mu=mu, var=var, z=z) -> np.ndarray:
            d = z[:, :upto, None, :] - mu[:, None]
            v = var[:, None]
            p = np.exp(-0.5 * (d * d / v + np.log(v)).sum(axis=3))
            return np.where(seen[:, :upto, None], np.maximum(p, 1e-300), 1.0)

        for _ in range(ITERATIONS):
            p = density(end, mu, var)
            a, c = np.empty((end, batch, states)), np.empty((end, batch, 1))
            f = begin * p[:, 0]
            c[0] = f.sum(axis=1, keepdims=True)
            a[0] = f / c[0]
            for d in range(1, end):
                f = np.einsum("bi,bij->bj", a[d - 1], move) * p[:, d]
                c[d] = f.sum(axis=1, keepdims=True)
                a[d] = f / c[d]
            b = np.ones((batch, states))
            pairs = np.zeros((batch, states, states))
            gamma = np.empty((end, batch, states))
            gamma[end - 1] = a[end - 1]
            for d in range(end - 2, -1, -1):
                e = p[:, d + 1] * b / c[d + 1]
                pairs += a[d][:, :, None] * move * e[:, None, :]
                b = np.einsum("bij,bj->bi", move, e)
                gamma[d] = a[d] * b
            w = gamma.transpose(1, 0, 2) * seen[:, :end, None]
            total = w.sum(axis=1)[:, :, None]
            mu = np.einsum("bds,bdk->bsk", w, z[:, :end]) / total
            var = np.maximum(np.einsum("bds,bdk->bsk", w, z[:, :end] ** 2) / total - mu ** 2, FLOOR)
            begin = gamma[0]
            move = pairs / pairs.sum(axis=2, keepdims=True)
        p = density(stop, mu, var)
        f = begin
        for d in range(stop):
            if d >= end:
                out[:, d] = (f * mu[:, :, 0]).sum(axis=1) * std[:, 0, 0] + mean[:, 0, 0]
            f = f * p[:, d]
            f = np.einsum("bi,bij->bj", f / f.sum(axis=1, keepdims=True), move)
    return out


def moved(tables: dict, days: int, shift: int) -> dict[tuple, np.ndarray]:
    """Next moves shifted by whole days: with 80 days or more no link is left."""
    return {k: np.roll(t["Y"].to_numpy().reshape(-1, days), shift, axis=1).ravel() for k, t in tables.items()}


def regimes(tables: dict, years: np.ndarray, ys: list[dict]) -> list[dict[tuple, np.ndarray]]:
    """Hidden-regime sums for every version of the next moves: {(group, base, switch): [1, 3, block]}."""
    days, blocks = len(years), -(-len(years) // BLOCK)
    out = [{} for _ in ys]
    for (name, f), t in tables.items():
        k0 = np.isfinite(t["last"].to_numpy()) & (t["last"].to_numpy() != 0) & np.isfinite(t["range"].to_numpy())
        day, sign, reach = t["day"].to_numpy(), np.sign(t["last"].to_numpy()), t["range"].to_numpy()
        series, pays = [], []
        for one in ys:
            y = one[name, f]
            k = k0 & np.isfinite(y)
            n = np.bincount(day[k], minlength=days)
            with np.errstate(invalid="ignore", divide="ignore"):
                series.append(np.column_stack([np.where(n > 0, np.bincount(day[k], sign[k] * y[k], days) / n, np.nan),
                                               np.where(n > 0, np.bincount(day[k], reach[k], days) / n, np.nan)]))
            pays.append((day[k], sign[k] * y[k]))
        for states in (2, 3):
            guess = hidden(np.array(series), years, states)
            for i, (d, v) in enumerate(pays):
                e, has = guess[i], np.bincount(d, minlength=days) > 0
                strong = np.zeros(days, bool)
                for year in range(FIRST_SCORED, years.max() + 1):
                    k = (years == year) & has
                    strong[k] = np.abs(e[k]) >= np.quantile(np.abs(e[k]), 0.8)
                for which, chosen in (("every day", has & np.isfinite(e)), ("strongest 20% of days", strong)):
                    k = chosen[d] & (e[d] != 0)
                    u, b = np.sign(e[d][k]) * v[k], d[k] // BLOCK
                    m = np.array([[np.bincount(b, minlength=blocks), np.bincount(b, u, blocks),
                                   np.bincount(b, u * u, blocks)]], dtype=float)
                    key = (group(name, f), "last", f"{states} hidden regimes, {which}")
                    out[i][key] = out[i].get(key, 0) + m
    return out


def score(sums: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rows, skill and jackknife standard error; NaN where a cell is too small to judge."""
    n, s, q = sums.sum(axis=2).T
    enough = (n >= MIN_ROWS) & ((sums[:, 0] > 0).sum(axis=1) >= MIN_BLOCKS)
    with np.errstate(invalid="ignore", divide="ignore"):
        est = s / np.sqrt(n * q)
        left = [total[:, None] - part for total, part in ((n, sums[:, 0]), (s, sums[:, 1]), (q, sums[:, 2]))]
        each = left[1] / np.sqrt(left[0] * left[2])
        b = sums.shape[2]
        se = np.sqrt((b - 1) / b * ((each - each.mean(axis=1, keepdims=True)) ** 2).sum(axis=1))
    return n, np.where(enough, est, np.nan), np.where(enough, se, np.nan)


def chunks(rows: dict, y: dict) -> Iterator[tuple[str, str, str, list[str], np.ndarray]]:
    """Family, group, base, names and sums, pooled over the window lengths of a group."""
    def pooled(make, members: list) -> dict[str, np.ndarray]:
        parts = [make(rows[k], y[k][rows[k].use]) for k in members]
        return {b: sum(p[b] for p in parts) for b in parts[0]}

    for name in SESSIONS:
        for members in ([(name, 30)], [(name, 120), (name, 240)]):
            where = group(*members[0])
            jobs = [("three conditions", 3, BASES), ("buy, one or two", 1, ("buy",)), ("buy, one or two", 2, ("buy",))]
            if members[0][1] == 30:
                jobs.append(("four conditions", 4, BASES))
            for family, order, bases in jobs:
                for base, m in pooled(lambda r, v, o=order, b=bases: corners(r, v, o, b), members).items():
                    yield family, where, base, corner_names(order), m
            for base, m in pooled(lambda r, v: {b: simple(r, v, b) for b in BASES}, members).items():
                yield "extremes", where, base, SIMPLE_NAMES, m
            order_sums = pooled(lambda r, v: {b: r.sums(r.pattern, 16, b, v) for b in ("last", "buy")}, members)
            for base, m in order_sums.items():
                yield "order of events", where, base, PATTERN_NAMES, m


def load_all() -> tuple[dict, dict, np.ndarray]:
    df = lab.load("C04", "discovery")
    g = Grid(df[df["trading_day"] >= "2010-06-01"].reset_index(drop=True))
    tables = prepare(g)
    rows = {(s, f): Rows(tables[s, f], patterns(g, s, f), len(g.days)) for s in SESSIONS for f in FUTURE}
    return tables, rows, pd.DatetimeIndex(g.days).year.to_numpy()


SHARED: tuple = ()


def worst(shift: int) -> dict[str, float]:
    tables, rows, years = SHARED
    y = moved(tables, len(years), shift)
    out = dict.fromkeys(FAMILIES[:-1], 0.0)
    for family, _, _, _, m in chunks(rows, y):
        _, est, se = score(m)
        out[family] = max(out[family], float(np.nanmax(np.abs(est / se), initial=0)))
    return out


def band() -> None:
    global SHARED
    SHARED = load_all()
    tables, _, years = SHARED
    shifts = [int(s) for s in np.linspace(80, len(years) - 80, SHIFTS)]
    with Pool(3) as pool:
        found = pd.DataFrame(pool.map(worst, shifts, chunksize=4))
    deep = regimes(tables, years, [moved(tables, len(years), s) for s in shifts])
    found["hidden regime"] = [max(float(np.abs(np.divide(*score(m)[1:]))[0]) for m in one.values()) for one in deep]
    c = found.quantile(1 - 0.05 / len(FAMILIES))
    BAND.write_text(json.dumps(c.round(4).to_dict(), indent=1) + "\n")
    print(found.describe().loc[["50%", "max"]].round(2).to_string(), "\n", c.round(2).to_dict())


def evaluate(tables: dict, rows: dict, years: np.ndarray, y: dict, deep: bool = True) -> pd.DataFrame:
    c, out = json.loads(BAND.read_text()), []
    parts = list(chunks(rows, y))
    if deep:
        parts += [("hidden regime", w, b, [s], m) for (w, b, s), m in regimes(tables, years, [y])[0].items()]
    for family, where, base, labels, m in parts:
        n, est, se = score(m)
        out.append(pd.DataFrame({"family": family, "group": where, "base": base, "switch": labels, "n": n.astype(int),
                                 "skill": est, "low": est - c[family] * se, "high": est + c[family] * se}))
    out = pd.concat(out, ignore_index=True)
    off = (out["low"] > 0) | (out["high"] < 0)
    small = (out["low"] > -LIMIT) & (out["high"] < LIMIT)
    out["verdict"] = np.select([out["skill"].isna(), off & small, off, small],
                               ["TOO FEW", "TOO SMALL", "LEAD", "CLOSED"], "UNRESOLVED")
    return out


def ruler() -> None:
    """Plant effects into real rows whose next moves got random signs. Are exactly these numbers found?"""
    tables, rows, years = load_all()
    rng, days = np.random.default_rng(8), len(years)

    def plant(effect) -> dict:
        out = {}
        for k, t in tables.items():
            y = t["Y"].to_numpy() * rng.choice([-1, 1], len(t))
            add = np.zeros(len(t))
            add[rows[k].use] = effect(rows[k], np.nan_to_num(np.sign(t["last"].to_numpy()))[rows[k].use])
            out[k] = np.clip(y + np.sqrt(np.nanmean(y ** 2)) * add, -5, 5)
        return out

    def report(title: str, family: str, base: str, switch: str, effect) -> None:
        hits = []
        for _ in range(5):
            out = evaluate(tables, rows, years, plant(effect), deep=False)
            hits.append(out[(out["family"] == family) & (out["base"] == base) & (out["switch"] == switch)])
        t = pd.concat(hits)
        seen = t["verdict"].isin(["LEAD", "TOO SMALL"]).groupby(t["group"]).mean().round(1).to_dict()
        print(title, "| seen:", seen, "| wrongly CLOSED:", round(float((t["verdict"] == "CLOSED").mean()), 2))

    def corner(r: Rows, high: list[int], low: int) -> np.ndarray:
        return r.side[:, high].all(axis=1) & (r.side[:, low] == 0)

    i = [STATES.index(c) for c in ("range", "ovx", "stocks", "volume")]
    for size in (0.16, 0.25, 0.35):
        report(f"three conditions, {size}", "three conditions", "last", "range high & ovx high & stocks low",
               lambda r, b, z=size: z * b * corner(r, i[:2], i[2]))
        report(f"four conditions, buy, {size}", "four conditions", "buy",
               "range high & volume high & ovx high & stocks low",
               lambda r, b, z=size: z * corner(r, [*i[:2], i[3]], i[2]))
    j = STATES.index("vix")
    report("both extremes of vix, 0.16", "extremes", "last", "vix both extremes",
           lambda r, b: 0.16 * b * (r.low[:, j] | r.high[:, j]))
    report("order of events, 0.20", "order of events", "last", PATTERN_NAMES[7],
           lambda r, b: 0.20 * b * (r.pattern == 7))
    c = json.loads(BAND.read_text())["hidden regime"]
    for size, length in ((0.16, 60), (0.25, 20), (0.25, 60)):
        ys = []
        for _ in range(12):
            regime, one = np.where(np.cumsum(rng.random(days) < 1 / length) % 2 == 0, 1, -1), {}
            for k, y in moved(tables, days, 0).items():
                lean = regime[tables[k]["day"]] * np.nan_to_num(np.sign(tables[k]["last"].to_numpy()))
                one[k] = np.clip(y * rng.choice([-1, 1], len(y)) + size * np.sqrt(np.nanmean(y ** 2)) * lean, -5, 5)
            ys.append(one)
        got = [{f"{w} {s[:1]}": score(m) for (w, _, s), m in one.items() if s.endswith("every day")}
               for one in regimes(tables, years, ys)]
        print(f"hidden regime {size}, {length} days | skill recovered:",
              {k: round(float(np.mean([one[k][1] for one in got])), 3) for k in got[0]}, "| seen:",
              {k: round(float(np.mean([one[k][1] > c * one[k][2] for one in got])), 2) for k in got[0]})


def look() -> None:
    if (pd.read_csv(lab.MEASURED)["id"] == "M08").any():
        raise SystemExit("M08 was already measured: one look only")
    tables, rows, years = load_all()
    out = evaluate(tables, rows, years, moved(tables, len(years), 0))
    keys = ["family", "group", "base", "switch"]
    theirs = out[keys].merge(pd.read_parquet(HERE / "codex" / "M08" / "result.parquet"), how="left", on=keys)
    bad = (out["n"] != theirs["n"]) | ~(((out["skill"] - theirs["skill"]).abs() < 1e-6) |
                                       (out["skill"].isna() & theirs["skill"].isna()))
    if bad.any():
        raise SystemExit(f"NO MATCH with Codex in {bad.sum()} of {len(out)}; nothing shown or recorded:\n" +
                         out[keys].assign(mine=out["n"], codex=theirs["n"])[bad].groupby(["family", "group", "base"])
                         .agg(count=("mine", "size"), mine=("mine", "sum"), codex=("codex", "sum")).to_string())
    out.to_parquet(FULL, index=False)
    table = out.groupby(["family", "group", "verdict"]).size().unstack(fill_value=0)
    table.to_csv(HERE / "results" / "M08_verdicts.csv")
    top = out[out["verdict"].isin(["LEAD", "TOO SMALL"])]
    pd.concat([top, out.assign(a=(out["skill"] / (out["high"] - out["low"])).abs()).nlargest(60, "a").drop(columns="a")]
              ).drop_duplicates(keys).to_csv(HERE / "results" / "M08_top.csv", index=False)
    v = out["verdict"]
    verdict = "LEAD" if (v == "LEAD").any() else "INCONCLUSIVE" if v.isin(["UNRESOLVED", "TOO FEW"]).any() else "CLOSED"
    spec = b"".join(p.read_bytes() for p in (HERE / "measurements" / "M08.md", BAND, HERE / "measure_deep.py"))
    lab.append(lab.MEASURED, {"id": "M08", "utc": datetime.now(UTC).isoformat(timespec="seconds"),
                              "sha": hashlib.sha256(spec).hexdigest()[:16], "verdict": f"MAP-{verdict}"})
    print(table.to_string(), "\n\n", top.round(3).to_string(index=False), "\n", verdict)
    c = out["family"].map(json.loads(BAND.read_text()))
    gap = ((out["high"] - out["skill"]) / c - theirs["se"]).abs().max()
    print("largest difference between the two standard errors:", round(float(gap), 6))


if __name__ == "__main__":
    {"band": band, "ruler": ruler, "look": look}[sys.argv[1]]()
