"""Runner for the ICT Structure Engine study. Opens discovery years only; every run is logged in runs.csv.

    python -m studies.ict_structure_engine.run setups    armed setups of both versions, counts, no results
    python -m studies.ict_structure_engine.run match     compare with codex/setups_codex.csv
    python -m studies.ict_structure_engine.run charts    10 random signals per version, cut at the entry
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.config import TICK
from cltester.data import add_session, load_bars
from cltester.indicators import in_session, tf_candles
from strategies.ict_structure_engine import replay

HERE = Path(__file__).resolve().parent
DISCOVERY = ("2010-06-01", "2018-01-01")  # trading days, end exclusive. Later years are closed: see PROMPT.md
VERSIONS = ("script", "owner")
SEED = 20270101
OURS, THEIRS = HERE / "setups_claude.csv", HERE / "codex" / "setups_codex.csv"
KEY = ["version", "side", "arm_ts"]


def discovery() -> pd.DataFrame:
    df = add_session(load_bars(*DISCOVERY))
    df = df[df["trading_day"] < DISCOVERY[1]].reset_index(drop=True)
    if df["trading_day"].max() >= pd.Timestamp(DISCOVERY[1]):
        raise SystemExit("closed years loaded")
    return df


def log(what: str, note: str) -> None:
    path = HERE / "runs.csv"
    row = pd.DataFrame([{"utc": datetime.now(UTC).isoformat(timespec="seconds"), "run": what,
                         "from": DISCOVERY[0], "to": DISCOVERY[1], "note": note}])
    row.to_csv(path, mode="a", header=not path.exists(), index=False)


def one_version(v: str) -> pd.DataFrame:
    df = discovery()
    cd, s = replay(df, v)
    ts = pd.DatetimeIndex(cd["ts"]).floor("5min").strftime("%Y-%m-%d %H:%M").to_numpy()
    at = {k: s[k].to_numpy(int) for k in ("sweep", "arm", "end")}
    return pd.DataFrame({
        "version": v, "side": s["side"], "sweep_ts": ts[at["sweep"]], "arm_ts": ts[at["arm"]], "kind": s["kind"],
        "top": s["top"].round(4), "btm": s["btm"].round(4), "end_ts": ts[at["end"]], "outcome": s["outcome"],
        "close": s["close"].astype("Int64"), "stop": s["stop"].astype("Int64"), "roll": s["roll"].astype(int),
        "in_session": in_session(df, cd)[at["end"]].astype(int),
        "contract": df["raw_symbol"].to_numpy()[cd["first"].to_numpy()[at["end"]]]})


def setups() -> None:
    with ProcessPoolExecutor(2) as pool:
        out = pd.concat(pool.map(one_version, VERSIONS)).sort_values(["version", "arm_ts"], ignore_index=True)
    out.to_csv(OURS, index=False)
    year = out["arm_ts"].str[:4]
    print(pd.crosstab([out["version"], year], out["outcome"], margins=True).to_string())
    sig = tradable(out)
    print("\ntradable signals\n", pd.crosstab([sig["version"], sig["side"]], sig["arm_ts"].str[:4],
                                             margins=True).to_string())
    print("\nzone\n", pd.crosstab(sig["version"], sig["kind"]).to_string())
    hour = pd.to_datetime(sig["end_ts"], utc=True).dt.tz_convert("America/Chicago").dt.hour
    print("\nentry hour CT\n", pd.crosstab(sig["version"], hour).to_string())
    print("\nroll-marked signals", out.groupby("version")["roll"].sum().to_dict())
    log("setups", "; ".join(f"{v}: {len(sig[sig.version == v])} tradable signals" for v in VERSIONS))


def tradable(s: pd.DataFrame) -> pd.DataFrame:
    return s[(s["outcome"] == "signal") & (s["roll"] == 0) & (s["in_session"] == 1)]


def match() -> None:
    a, b = pd.read_csv(OURS), pd.read_csv(THEIRS)
    cols = [c for c in b.columns if c in a.columns and c not in KEY]
    for v in VERSIONS:
        m = a[a.version == v].merge(b[b.version == v], on=KEY, how="outer", suffixes=("_a", "_b"), indicator=True)
        both = m[m["_merge"] == "both"]
        print(f"{v}: both {len(both)}, only Claude {(m._merge == 'left_only').sum()}, "
              f"only Codex {(m._merge == 'right_only').sum()}")
        print(m[m["_merge"] != "both"].head(5)[[*KEY, "sweep_ts_a", "sweep_ts_b", "_merge"]].to_string())
        for c in cols:
            x, y = both[c + "_a"], both[c + "_b"]
            if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
                bad = ~((x - y).abs().le(0.001) | (x.isna() & y.isna()))
            else:
                bad = x.astype(str) != y.astype(str)
            print(f"  {c}: {int(bad.sum())} differ")
            if bad.any():
                print(both[bad].head(3)[[*KEY, c + "_a", c + "_b"]].to_string())


def charts() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df = discovery()
    (HERE / "charts").mkdir(exist_ok=True)
    sig = tradable(pd.read_csv(OURS))
    index = []
    cd = tf_candles(df, "5m")
    pos = pd.Series(np.arange(len(cd)), index=pd.DatetimeIndex(cd["ts"]).floor("5min").strftime("%Y-%m-%d %H:%M"))
    ny = pd.DatetimeIndex(cd["ts"]).floor("5min").tz_convert("America/New_York")
    for v in VERSIONS:
        pick = sig[sig.version == v].sample(10, random_state=SEED).sort_values("arm_ts")
        for k, r in enumerate(pick.itertuples(), 1):
            sweep, arm, end = pos[r.sweep_ts], pos[r.arm_ts], pos[r.end_ts]
            a = max(0, sweep - 40)
            w = cd.iloc[a:end + 1]
            x = np.arange(a, end + 1)
            up = (w["close"] >= w["open"]).to_numpy()
            col = np.where(up, "#26a69a", "#ef5350")
            fig, ax = plt.subplots(figsize=(13, 6.5))
            ax.vlines(x, w["low"], w["high"], color=col, lw=1)
            ax.bar(x, np.maximum((w["close"] - w["open"]).abs(), TICK / 5), 0.7,
                   np.minimum(w["open"], w["close"]), color=col)
            ax.fill_between([arm, end + 1], r.btm * TICK, r.top * TICK, color="#2962ff", alpha=0.2,
                            label=f"{r.kind} zone")
            for i, name in ((sweep, "sweep"), (arm, "CHoCH / armed"), (end, "entry")):
                ax.axvline(i, color="#888", lw=0.8, ls=":")
                ax.annotate(f"{name}\n{ny[i]:%H:%M}", (i, 1), xycoords=("data", "axes fraction"), ha="center",
                            va="bottom", fontsize=8)
            ax.hlines(r.close * TICK, end - 3, end + 2, color="black", label=f"entry {r.close * TICK:.2f}")
            ax.hlines(r.stop * TICK, end - 3, end + 2, color="red", label=f"stop {r.stop * TICK:.2f}")
            step = max(1, len(x) // 10)
            ax.set_xticks(x[::step], [f"{t:%m-%d %H:%M}" for t in ny[a:end + 1][::step]], fontsize=8)
            side = "LONG" if r.side > 0 else "SHORT"
            ax.set_title(f"{v} {k}/10   {side}   {r.contract}   {ny[end]:%a %Y-%m-%d %H:%M} New York", pad=32)
            ax.legend(loc="best", fontsize=8)
            fig.tight_layout()
            name = f"{v}_{k:02d}.png"
            fig.savefig(HERE / "charts" / name, dpi=90)
            plt.close(fig)
            index.append({"chart": name, "side": side, "contract": r.contract,
                          **{f"{n}_new_york": f"{ny[i]:%Y-%m-%d %H:%M}" for n, i in
                             (("sweep", sweep), ("choch", arm), ("entry", end))},
                          "zone": r.kind, "zone_top": round(r.top * TICK, 3), "zone_bottom": round(r.btm * TICK, 3),
                          "entry": round(r.close * TICK, 2), "stop": round(r.stop * TICK, 2)})
    out = pd.DataFrame(index)
    out.to_csv(HERE / "charts" / "index.csv", index=False)
    print(out.to_string())
    log("charts", f"10 per version, seed {SEED}")


if __name__ == "__main__":
    {"setups": setups, "match": match, "charts": charts}[sys.argv[1]]()
