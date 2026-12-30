"""The only way to run a model in this research line. The rules of SSOT.md live here as code.

    .venv/bin/python -m research.mathlab.lab freeze C01               # lock spec + code
    .venv/bin/python -m research.mathlab.lab match C01 discovery      # same trades as Codex's own code? no profit shown
    .venv/bin/python -m research.mathlab.lab run C01 discovery        # once; every model is logged as a trial
    .venv/bin/python -m research.mathlab.lab match C01 confirm        # the discovery passers, again before any profit
    .venv/bin/python -m research.mathlab.lab run C01 confirm          # once
    .venv/bin/python -m research.mathlab.lab void C01 "reason"        # a bug was found: results stay logged
    .venv/bin/python -m research.mathlab.lab status

Validation, holdout and forward bars are not reachable from here.
"""

import argparse
import hashlib
import importlib
import re
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from cltester.config import PERIODS, ROOT, TICK_VALUE
from cltester.data import Bars, load_period
from cltester.engine import backtest
from cltester.metrics import daily_pnl
from cltester.metrics import summary as metrics
from cltester.topstep import rolling, trading_days

from . import HERE
from .grid import Grid, past, sess
from .stats import block_p, holm

PHASES = {"discovery": ("2010-06-01", "2018-01-01"), "confirm": ("2018-01-01", "2022-01-01")}
WARMUP_DAYS = 150  # calendar days of earlier bars for the 60-day statistics; no trades are taken there
CAP = 10  # ticks: the entry is a limit this far through the last close, alive for one minute
EXTRA = 1  # stress: ticks lost at entry and again at exit
GATES = {"discovery": {"trades": 120, "years": 5 / 7, "alpha": 0.10},
         "confirm": {"trades": 60, "years": 3 / 4, "alpha": 0.05}}
LOG, TRIALS, MEASURED = HERE / "registry.csv", HERE / "trials.csv", HERE / "measurements.csv"


# --- records ---------------------------------------------------------------------------------------------
def append(path, row: dict) -> None:
    pd.DataFrame([row]).to_csv(path, mode="a", header=not path.exists(), index=False)


def record(action: str, cohort: str, sha: str, note: str = "") -> None:
    append(LOG, {"utc": datetime.now(UTC).isoformat(timespec="seconds"), "action": action, "cohort": cohort,
                 "sha": sha, "note": note})


def events(cohort: str) -> pd.DataFrame:
    """Registry rows of a cohort since its last void."""
    empty = pd.DataFrame(columns=["action", "cohort", "sha"])
    log = pd.read_csv(LOG, dtype=str, keep_default_na=False) if LOG.exists() else empty
    log = log[log["cohort"] == cohort]
    voids = np.flatnonzero(log["action"] == "void")
    return log.iloc[voids[-1] + 1:] if len(voids) else log


def fingerprint(cohort: str) -> str:
    """Everything that can change a result: spec, models (they share helpers), inputs, this lab, the engine and its
    settings, the bars."""
    files = [HERE / "hypotheses" / f"{cohort}.md", *sorted((HERE / "models").glob("c*.py")), HERE / "lab.py",
             HERE / "grid.py", HERE / "stats.py",
             *(ROOT / "cltester" / f"{n}.py" for n in ("engine", "data", "config", "metrics"))]
    files += sorted((HERE / "inputs").glob("*.csv"))
    files += [ROOT / "data" / "cl1" / f"year={y}.parquet" for y in range(2010, 2022)]
    if getattr(module(cohort), "EXTRA", False):  # the cohort uses research.mathlab.extra
        files += [HERE / "extra.py", *sorted((ROOT / "data" / "mathlab").glob("*.parquet"))]
    return hashlib.sha256(b"".join(hashlib.sha256(p.read_bytes()).digest() for p in files)).hexdigest()[:16]


def alpha(cohort: str, phase: str) -> float:
    """Alpha spending: cohort c gets 1 / (c (c + 1)) of the level, so all cohorts ever run share one error budget."""
    c = int(cohort[1:])
    return GATES[phase]["alpha"] * (1 if phase == "discovery" else 1 / (c * (c + 1)))


# --- signals and trades ----------------------------------------------------------------------------------
def score_start(cohort: str, phase: str) -> pd.Timestamp:
    """First day that counts. A model that learns may need the first years of discovery for training only."""
    return max(pd.Timestamp(PHASES[phase][0]), pd.Timestamp(getattr(module(cohort), "SCORE_FROM", "2010")))


def load(cohort: str, phase: str) -> pd.DataFrame:
    """Bars up to the end of the phase, from the warm-up before it or from the module's HISTORY date."""
    end = pd.Timestamp(PHASES[phase][1])
    first = getattr(module(cohort), "HISTORY", None)
    first = pd.Timestamp(first) if first else pd.Timestamp(PHASES[phase][0]) - pd.Timedelta(days=WARMUP_DAYS)
    df = load_period("dev")
    assert end <= pd.Timestamp(PERIODS["dev"][1])
    keep = (df["trading_day"] >= first) & (df["trading_day"] < end)
    return df[keep].reset_index(drop=True)


def signals(model, df: pd.DataFrame) -> pd.DataFrame:
    """Engine orders for a model. Stop for every model: half the mean 08:30-13:30 range of the last 20 days,
    between 10 and 100 ticks from the last close."""
    g = Grid(df)
    rth = slice(sess("08:30"), sess("13:30"))
    seen = np.isfinite(g.close[:, rth]).any(axis=1)
    span = np.full(len(g.days), np.nan)
    span[seen] = np.nanmax(g.high[seen, rth], axis=1) - np.nanmin(g.low[seen, rth], axis=1)
    stop = np.clip(np.round(past(span, "mean", days=20) / 2), 10, 100)
    rows = []
    for t, side, hold in model(g):
        pos, close = g.pos[:, sess(t)], g.at(g.close, t)
        k = np.flatnonzero((side != 0) & (pos >= 0) & np.isfinite(stop))
        rows.append(pd.DataFrame({"side": side[k], "limit": (close[k] + side[k] * CAP) / 100,
                                  "stop": (close[k] - side[k] * stop[k]) / 100, "hold": hold - 1}, index=pos[k]))
    out = pd.concat(rows).sort_index()
    return out.assign(expire_min=1)


def check_causal(model, df: pd.DataFrame, sig: pd.DataFrame, n: int = 6) -> None:
    """Cut the data right after a signal bar: the same signals must come out. Catches any use of later bars."""
    if sig.empty:
        return
    for i in np.random.default_rng(0).choice(sig.index, min(n, len(sig)), replace=False):
        again = signals(model, df.iloc[:i + 1])
        pd.testing.assert_frame_equal(again, sig.loc[:i], check_dtype=False)


def stress(trades: pd.DataFrame, limits: pd.Series) -> pd.DataFrame:
    """One tick worse at entry and at exit. A trade whose worse entry lies beyond its limit never filled."""
    room = (limits.loc[trades["signal_bar"]].to_numpy() - trades["entry"].to_numpy()) * trades["side"].to_numpy()
    t = trades[np.round(room * 100) >= EXTRA].copy()
    cost = 2 * EXTRA * TICK_VALUE * t["qty"]
    t["net"] -= cost
    t["mae"] -= cost
    t["path"] = [(o - c, w - c) for (o, w), c in zip(t["path"], cost, strict=True)]
    return t


def judge(t: pd.DataFrame, days: list, phase: str) -> dict:
    """Statistics of the stressed trades and every gate except the cohort-wide p-value."""
    day = daily_pnl(t, days)
    years = day.groupby(day.index.year).sum()
    years = years[day.groupby(day.index.year).size() > 200]  # full years only
    m, gate = metrics(t, days), GATES[phase]
    drop5 = float(day.drop(day.nlargest(5).index).sum())
    return {"trades": len(t), "net": round(float(day.sum())),
            "per_trade": round(float(t["net"].mean()), 2) if len(t) else 0,
            "pf": m.get("profit_factor", 0), "sharpe": m.get("sharpe_daily_ann", 0),
            "years": f"{int((years > 0).sum())}/{len(years)}", "net_less_best5": round(drop5), "p": block_p(day),
            "other_gates": bool(len(t) >= gate["trades"] and (years > 0).mean() >= gate["years"] and drop5 > 0)}


# --- commands --------------------------------------------------------------------------------------------
def module(cohort: str):
    return importlib.import_module(f".models.{cohort.lower()}", __package__)


def models(cohort: str) -> dict:
    return module(cohort).MODELS


def need_measurement(cohort: str) -> None:
    """Owner, 2026-12-30: no strategy without a measured, material effect behind it. C01-C05 came before this rule."""
    if int(cohort[1:]) <= 5:
        return
    named = re.search(r"^Measurement: (M\d+)$", (HERE / "hypotheses" / f"{cohort}.md").read_text(), re.M)
    known = pd.read_csv(MEASURED).set_index("id")["verdict"] if MEASURED.exists() else {}
    if not named or known.get(named[1]) != "MATERIAL":
        raise SystemExit(f"{cohort}: blocked: the spec must name a measurement with verdict MATERIAL")


def freeze(cohort: str) -> None:
    if (events(cohort)["action"] == "freeze").any():
        raise SystemExit(f"{cohort} is already frozen; a bug fix needs `void` first")
    need_measurement(cohort)
    record("freeze", cohort, fingerprint(cohort), f"{len(models(cohort))} models")


def entrants(cohort: str, phase: str) -> dict:
    """Discovery takes every model of the cohort, confirm only those that passed discovery."""
    todo = models(cohort)
    if phase == "confirm":
        path = HERE / "results" / cohort / "discovery.csv"
        if not (events(cohort)["action"] == "done discovery").any() or not path.exists():
            raise SystemExit(f"{cohort}: confirm needs a finished discovery run")
        disc = pd.read_csv(path).set_index("id")
        todo = {k: v for k, v in todo.items() if disc.loc[k, "verdict"] == "PASS"}
        if not todo:
            raise SystemExit(f"{cohort}: nothing passed discovery, so confirm stays closed")
    return todo


def trades_of(model, df: pd.DataFrame, bars: Bars, start: pd.Timestamp) -> tuple[pd.DataFrame, pd.Series]:
    """Owner-rule trades inside the phase, and the limit price of every order."""
    sig = signals(model, df)
    check_causal(model, df, sig)
    sig = sig[sig.index >= int((df["trading_day"] < start).sum())]
    return backtest(bars, sig), sig["limit"]


def run(cohort: str, phase: str) -> pd.DataFrame:
    ev, sha = events(cohort), fingerprint(cohort)
    if not (ev["action"] == "freeze").any():
        raise SystemExit(f"{cohort} is not frozen: no result may be seen before the spec is locked")
    if ev.loc[ev["action"] == "freeze", "sha"].iloc[-1] != sha:
        raise SystemExit(f"{cohort}: spec, code or data changed since the freeze")
    if (ev["action"] == f"done {phase}").any():
        raise SystemExit(f"{cohort} {phase} was already run: one look only")
    todo = entrants(cohort, phase)
    if not ((ev["action"] == f"match {phase}") & (ev["sha"] == sha)).any():
        raise SystemExit(f"{cohort} {phase}: Codex's independent trade lists must match first")
    folder = HERE / "results" / cohort
    record(f"start {phase}", cohort, sha)  # logged before any bar is read, so a crash still leaves a trace
    df = load(cohort, phase)
    start = score_start(cohort, phase)
    days = [d for d in trading_days(df) if d >= start]
    bars = Bars.from_frame(df)
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, model in todo.items():
        raw, limits = trades_of(model, df, bars, start)
        t = stress(raw, limits)
        raw.drop(columns="path").to_csv(folder / f"{phase}_{name}.csv", index=False)
        done = rolling(t, days)["outcome"].value_counts()
        passed, failed = done.get("pass", 0), done.get("fail", 0)
        rows.append({"id": name, "owner_fill_net": round(float(raw["net"].sum())),
                     "owner_fill_per_trade": round(float(raw["net"].mean()), 2) if len(raw) else 0,
                     **judge(t, days, phase),
                     "combine_pass_1cl": round(passed / max(1, passed + failed), 3)})
    out = pd.DataFrame(rows)
    out["p_holm"] = out["id"].map(holm(dict(zip(out["id"], out["p"], strict=True))))
    good = out["other_gates"] & (out["p_holm"] <= alpha(cohort, phase))
    out["verdict"] = np.where(good, "PASS", np.where(out["net"] > 0, "WEAK", "DEAD"))
    out.to_csv(folder / f"{phase}.csv", index=False)
    for r in out.to_dict("records"):
        append(TRIALS, {"utc": datetime.now(UTC).isoformat(timespec="seconds"), "cohort": cohort, "phase": phase,
                        "sha": sha, **r})
    record(f"done {phase}", cohort, sha)
    return out


def match(cohort: str, phase: str) -> None:
    """Codex writes codex/<cohort>/<phase>_<id>.csv (entry_ts, side, entry, exit_ts, exit) from the spec alone.
    Prints trade counts only, so a mismatch is debugged without knowing which version earns more."""
    df = load(cohort, phase)
    bars, bad = Bars.from_frame(df), []
    keys = ["entry_ts", "side", "entry", "exit_ts", "exit"]
    for name, model in entrants(cohort, phase).items():
        a = trades_of(model, df, bars, score_start(cohort, phase))[0][keys].copy()
        b = pd.read_csv(HERE / "codex" / cohort / f"{phase}_{name}.csv")[keys]
        for t in (a, b):
            t[["entry", "exit"]] = t[["entry", "exit"]].round(2)
            for k in ("entry_ts", "exit_ts"):
                t[k] = pd.to_datetime(t[k], utc=True).dt.as_unit("ns")
        both = a.merge(b, how="outer", on=keys, indicator=True)["_merge"].value_counts()
        print(f"{name}: same {both['both']}, only Claude {both['left_only']}, only Codex {both['right_only']}")
        if both["left_only"] or both["right_only"]:
            bad.append(name)
    if bad:
        raise SystemExit(f"NO MATCH for {bad}: find the bug; nothing runs until the lists agree")
    record(f"match {phase}", cohort, fingerprint(cohort))


def status() -> None:
    print(LOG.read_text() if LOG.exists() else "nothing frozen yet")
    if TRIALS.exists():
        t = pd.read_csv(TRIALS)
        print(f"trials so far: {len(t)}\n", t.groupby(["cohort", "phase", "verdict"]).size().to_string())


def main() -> None:
    a = argparse.ArgumentParser(prog="lab")
    a.add_argument("command", choices=["freeze", "run", "match", "void", "status"])
    a.add_argument("cohort", nargs="?")
    a.add_argument("arg", nargs="?", help="phase, or the reason for a void")
    x = a.parse_args()
    if x.command == "status":
        return status()
    if not x.cohort or (x.command != "freeze" and not x.arg):
        a.error("cohort and phase/reason needed")
    if x.command in ("run", "match") and x.arg not in PHASES:
        a.error(f"phase must be one of {list(PHASES)}")
    if x.command == "freeze":
        freeze(x.cohort)
    elif x.command == "run":
        print(run(x.cohort, x.arg).to_string(index=False))
    elif x.command == "match":
        match(x.cohort, x.arg)
    else:
        record("void", x.cohort, fingerprint(x.cohort), x.arg)


if __name__ == "__main__":
    main()
