"""Runner for the TwinFrame Confluence study. Opens discovery years only; every run is logged in runs.csv.

    python -m studies.twinframe_confluence.run port      events and entries of all versions, no results
    python -m studies.twinframe_confluence.run count     tables from the port
    python -m studies.twinframe_confluence.run match     compare with codex/*_codex.csv
    python -m studies.twinframe_confluence.run charts    10 random entries per version, cut at the entry
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from cltester.config import TICK
from cltester.indicators import tf_candles
from strategies.twinframe_confluence import LIQ, ORDERS, SWINGS, allowed, entries, replay
from studies.ict_structure_engine.run import DISCOVERY, discovery

HERE = Path(__file__).resolve().parent
SEED = 20270101
EVENTS, ENTRIES, LISTS = (HERE / f"{k}_claude.{x}" for k, x in
                          (("events", "csv"), ("entries", "csv"), ("lists", "parquet")))
FMT = "%Y-%m-%d %H:%M"
VERSION = ["swings", "liq", "orders"]


def log(what: str, note: str) -> None:
    path = HERE / "runs.csv"
    row = pd.DataFrame([{"utc": pd.Timestamp.now("UTC").isoformat(timespec="seconds"), "run": what,
                         "from": DISCOVERY[0], "to": DISCOVERY[1], "note": note}])
    row.to_csv(path, mode="a", header=not path.exists(), index=False)


def one(swings: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df = discovery()
    cd, ev, lists = replay(df, swings)
    lists = allowed(df, cd, lists)
    bar_ts = pd.DatetimeIndex(cd["ts"]).floor("5min").strftime(FMT).to_numpy()
    ev.insert(0, "swings", swings)
    ev["ts"] = bar_ts[ev["bar"]]
    got = []
    usable = lists[lists["fresh"] & lists["same_contract"]]
    minute_ts = pd.DatetimeIndex(df["ts"])
    for liq in LIQ:
        for orders in ORDERS:
            e = entries(df, cd, usable[usable["liq"] == liq], orders)
            e["ts"] = minute_ts[e["minute"]].strftime(FMT)
            e["list_ts"] = bar_ts[e["bar"]]
            e["contract"] = df["raw_symbol"].to_numpy()[e["minute"]]
            got.append(e.assign(swings=swings, orders=orders))
    return ev, pd.concat(got), lists.assign(swings=swings, ts=bar_ts[lists["bar"]])


def port() -> None:
    with ProcessPoolExecutor(2) as pool:
        ev, en, li = (pd.concat(x, ignore_index=True) for x in zip(*pool.map(one, SWINGS), strict=True))
    ev = ev[["swings", "liq", "ts", "side", "top", "bot", "score"]].round({"score": 4})
    ev.sort_values(["swings", "liq", "ts", "side"]).to_csv(EVENTS, index=False)
    en = en[[*VERSION, "ts", "side", "top", "bot", "score", "both", "n1", "n2", "list_ts", "contract"]]
    en.round({"score": 4}).sort_values([*VERSION, "ts", "side"]).to_csv(ENTRIES, index=False)
    li.to_parquet(LISTS, index=False)
    log("port", f"{len(ev)} events in 4 settings, {len(en)} entries in 8 versions")


def count() -> None:
    ev, en, li = pd.read_csv(EVENTS), pd.read_csv(ENTRIES), pd.read_parquet(LISTS)
    print("script events per year\n", pd.crosstab([ev.swings, ev.liq], ev.ts.str[:4], margins=True).to_string())
    print("\nentries per year\n", pd.crosstab([en[k] for k in VERSION], en.ts.str[:4], margins=True).to_string())
    en["height"] = en.top - en.bot
    print("\nheight of the area, ticks\n", en.groupby(VERSION)["height"].describe(
        percentiles=[.1, .25, .5, .75, .9]).round(1).to_string())
    print("\nmedian height per year\n", en.pivot_table(index=VERSION, columns=en.ts.str[:4], values="height",
                                                       aggfunc="median").to_string())
    print("\nlong share, both sides in one minute, 1h / 4h zones taking part\n", en.groupby(VERSION).agg(
        long=("side", lambda s: (s > 0).mean()), both=("both", "sum"), n1=("n1", "mean"), n2=("n2", "mean"))
        .round(2).to_string())
    hour = pd.to_datetime(en.ts, utc=True).dt.tz_convert("America/Chicago").dt.hour
    print("\nentry hour CT\n", pd.crosstab([en[k] for k in VERSION], hour).to_string())
    print("\nlisted areas on the right side of price, share that passes\n", li.groupby(["swings", "liq"]).agg(
        rows=("fresh", "size"), fresh=("fresh", "mean"), same_contract=("same_contract", "mean")).round(3).to_string())


def match() -> None:
    for name, ours, key in (("events", EVENTS, ["swings", "liq", "ts", "side"]),
                            ("entries", ENTRIES, [*VERSION, "ts", "side"])):
        a, b = pd.read_csv(ours), pd.read_csv(HERE / "codex" / f"{name}_codex.csv")
        if name == "events":  # Codex labels a candle by its first traded minute, we by the clock
            b["ts"] = pd.to_datetime(b["ts"]).dt.floor("5min").dt.strftime(FMT)
        m = a.merge(b, on=key, how="outer", suffixes=("_a", "_b"), indicator=True)
        print(name, "\n", m.groupby(key[:-2])["_merge"].value_counts().unstack().to_string())
        odd = m[m["_merge"] != "both"].sort_values("ts")
        print(odd.head(6)[[*key, "top_a", "bot_a", "top_b", "bot_b"]].to_string())
        both = m[m["_merge"] == "both"]
        for c in [c for c in ("top", "bot", "score", "both") if c + "_a" in m]:
            bad = (both[c + "_a"] - both[c + "_b"]).abs() > 0.00011
            print(f"  {c}: {int(bad.sum())} differ")
            if bad.any():
                print(both[bad].sort_values("ts").head(3)[[*key, c + "_a", c + "_b"]].to_string())


def charts() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df, en = discovery(), pd.read_csv(ENTRIES)
    (HERE / "charts").mkdir(exist_ok=True)
    frames = {tf: tf_candles(df, tf) for tf in ("1h", "4h")}
    minute = pd.Series(np.arange(len(df)), index=pd.DatetimeIndex(df["ts"]))
    index = []
    for v, g in en.groupby(VERSION):
        for k, r in enumerate(g.sample(10, random_state=SEED).sort_values("ts").itertuples(), 1):
            at = minute[pd.Timestamp(r.ts, tz="UTC")]
            fig, axes = plt.subplots(1, 2, figsize=(15, 6.5))
            for ax, tf, bars in zip(axes, ("4h", "1h"), (60, 70), strict=True):
                cd = frames[tf]
                w = cd[cd["first"] <= at].tail(bars)
                o, h, l, c = (w[x].to_numpy().copy() for x in ("open", "high", "low", "close"))  # noqa: E741
                f = int(w["first"].iloc[-1])  # the open candle: only up to the entry, which stands at the limit
                h[-1], l[-1] = df["high"].iloc[f:at].max(), df["low"].iloc[f:at].min()
                limit = (r.top if r.side > 0 else r.bot) * TICK
                h[-1], l[-1], c[-1] = np.nanmax([h[-1], limit]), np.nanmin([l[-1], limit]), limit
                o[-1] = df["open"].iloc[f]
                x = np.arange(len(w))
                col = np.where(c >= o, "#26a69a", "#ef5350")
                ax.vlines(x, l, h, color=col, lw=1)
                ax.bar(x, np.maximum(np.abs(c - o), TICK / 5), 0.7, np.minimum(o, c), color=col)
                ax.axhspan(r.bot * TICK, r.top * TICK, color="#2962ff", alpha=0.25, label="1h + 4h overlap")
                ax.axhline(limit, color="black", lw=0.9, label=f"limit {limit:.2f}")
                ny = pd.DatetimeIndex(w["ts"]).tz_convert("America/New_York")
                ax.set_xticks(x[::12], [f"{t:%m-%d %H:%M}" for t in ny[::12]], fontsize=8)
                ax.set_title(tf)
                ax.legend(loc="best", fontsize=8)
            t = pd.Timestamp(r.ts, tz="UTC").tz_convert("America/New_York")
            side = "LONG" if r.side > 0 else "SHORT"
            fig.suptitle(f"{'_'.join(v)} {k}/10   {side}   {r.contract}   score {r.score:.1f}   "
                         f"{t:%a %Y-%m-%d %H:%M} New York   (cut at the entry)")
            fig.tight_layout()
            name = f"{'_'.join(v)}_{k:02d}.png"
            fig.savefig(HERE / "charts" / name, dpi=80)
            plt.close(fig)
            index.append({"chart": name, "side": side, "contract": r.contract, "entry_new_york": f"{t:%Y-%m-%d %H:%M}",
                          "top": r.top * TICK, "bottom": r.bot * TICK, "score": r.score})
    pd.DataFrame(index).round(2).to_csv(HERE / "charts" / "index.csv", index=False)
    log("charts", f"10 per version, seed {SEED}")


if __name__ == "__main__":
    {"port": port, "count": count, "match": match, "charts": charts}[sys.argv[1]]()
