"""Second-contract bars and minute quotes on the same day x minute grid as Grid (data/mathlab, bought 2026-12-30).

A bbo-1m row is a snapshot at the end of a minute (`ts_recv`), so it belongs to the bar that opened one minute earlier.
Nothing after the last bar of the given Grid is returned, so the look-ahead check in lab.py cuts this data as well.
"""

from functools import lru_cache

import numpy as np
import pandas as pd

from cltester.config import ROOT, TICK
from cltester.data import add_session
from cltester.update import MONTHS

FOLDER = ROOT / "data" / "mathlab"


@lru_cache(maxsize=2)
def _read(pattern: str) -> pd.DataFrame:
    df = pd.concat([pd.read_parquet(p) for p in sorted(FOLDER.glob(pattern))], ignore_index=True)
    if "ts_recv" in df:
        df["ts"] = df["ts_recv"] - pd.Timedelta(minutes=1)
        df = df[["ts", "raw_symbol", "bid_px_00", "ask_px_00", "bid_sz_00", "ask_sz_00"]]
    else:
        df = df.rename(columns={"ts_event": "ts"})[["ts", "raw_symbol", "close", "volume"]]
    if not df["ts"].is_unique or (df["ts"] != df["ts"].dt.floor("min")).any():
        raise ValueError(f"{pattern}: times are not unique whole minutes")
    return add_session(df)


def _place(g, df: pd.DataFrame, columns: dict[str, str]) -> dict[str, np.ndarray]:
    df = df[(df["ts"] <= g.last_ts) & df["trading_day"].isin(g.days)]
    d, m = np.searchsorted(g.days, df["trading_day"].to_numpy()), df["sess_minute"].to_numpy()
    out = {}
    for name, column in columns.items():
        a = np.full(g.close.shape, np.nan)
        x = df[column].to_numpy(float)
        a[d, m] = np.round(x / TICK) if "px" in column or column == "close" else x
        out[name] = a
    s = np.full(g.close.shape, "", dtype=object)
    s[d, m] = df["raw_symbol"].to_numpy()
    out["name"] = s
    return out


def month_no(name: str, year: int) -> int:
    """Delivery month as a running number; the one-digit year is the first one not before `year`."""
    y = year + (int(name[3:]) - year) % 10
    return 12 * y + MONTHS.index(name[2])


def next_month(g) -> np.ndarray:
    """Close of the contract after the front one, in ticks. Missing where the second file holds any other contract."""
    b = _place(g, _read("CL.v.1_ohlcv-1m_*.parquet"), {"close": "close"})
    years = pd.DatetimeIndex(g.days).year.to_numpy()
    good = np.zeros(g.close.shape, bool)
    for y in np.unique(years):
        rows = years == y
        front, second = g.name[rows], b["name"][rows]
        ok = (front != "") & (second != "")
        for f, s in {*zip(front[ok], second[ok], strict=True)}:
            if month_no(s, y) - month_no(f, y) == 1:
                good[rows] |= (front == f) & (second == s)
    return np.where(good, b["close"], np.nan)


def quotes(g) -> dict[str, np.ndarray]:
    """Best bid and ask (ticks) and their sizes at the end of each bar; missing if locked, crossed, one-sided or of
    another contract than the bar."""
    q = _place(g, _read("CL.v.0_bbo-1m_*.parquet"),
               {"bid": "bid_px_00", "ask": "ask_px_00", "bid_size": "bid_sz_00", "ask_size": "ask_sz_00"})
    with np.errstate(invalid="ignore"):
        good = (q["name"] == g.name) & (q["ask"] > q["bid"]) & (q["bid_size"] > 0) & (q["ask_size"] > 0)
    return {k: np.where(good, v, np.nan) for k, v in q.items() if k != "name"}
