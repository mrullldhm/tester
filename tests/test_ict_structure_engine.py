"""Port checks for strategies/ict_structure_engine.py on made-up bars."""

import numpy as np
import pandas as pd
import pytest

from cltester.data import add_session
from strategies.ict_structure_engine import NONE, Strategy, Structure, _order_block, pivots, replay


def walk(days: int = 45, seed: int = 3) -> pd.DataFrame:
    """Random 1m walk on real session hours, with a contract change in the middle."""
    ts = pd.date_range("2015-03-01 23:00", periods=days * 1440, freq="min", tz="UTC")
    df = add_session(pd.DataFrame({"ts": ts}))
    df = df[(df["sess_minute"] < 1380) & (df["trading_day"].dt.day_of_week < 5)].reset_index(drop=True)
    rng = np.random.default_rng(seed)
    n = len(df)
    c = 6000 + np.cumsum(np.round(rng.standard_t(3, n) * 1.3)).astype(int)
    o = np.r_[c[0], c[:-1]]
    df["open"], df["close"] = o / 100, c / 100
    df["high"] = (np.maximum(o, c) + rng.integers(0, 3, n)) / 100
    df["low"] = (np.minimum(o, c) - rng.integers(0, 3, n)) / 100
    df["volume"], df["raw_symbol"] = 1, np.where(np.arange(n) < n // 2, "CLJ5", "CLK5")
    return df


@pytest.fixture(scope="module")
def bars() -> pd.DataFrame:
    return walk()


@pytest.mark.parametrize("swings", ["script", "owner"])
def test_no_look_ahead(bars, swings):
    _, full = replay(bars, swings)
    assert len(full) > 15 and (full["outcome"] == "signal").any()
    for cut in (len(bars) // 2 + 7, len(bars) * 3 // 4 + 3, len(bars) - 1001):
        cd, part = replay(bars.iloc[:cut], swings)
        done = part[part["outcome"] != "open"].reset_index(drop=True)
        same = full[full["end"] < len(cd)].reset_index(drop=True)
        pd.testing.assert_frame_equal(done, same)


@pytest.mark.parametrize("swings", ["script", "owner"])
def test_setup_shape(bars, swings):
    _, s = replay(bars, swings)
    assert (s["arm"] - s["sweep"]).between(0, 20).all()
    assert (s["end"] - s["arm"]).between(1, 31).all()
    assert not s[["side", "sweep"]].duplicated().any()  # a sweep arms once
    assert (s["arm"].to_numpy()[1:] >= s["end"].to_numpy()[:-1]).all()  # one setup at a time
    sig = s[s["outcome"] == "signal"]
    assert (sig["side"] * (sig["close"] - sig["stop"]) > 0).all()


@pytest.mark.parametrize("swings", ["script", "owner"])
def test_short_mirrors_long(bars, swings):
    flip = bars.copy()
    flip["open"], flip["close"] = 120 - bars["open"], 120 - bars["close"]
    flip["high"], flip["low"] = 120 - bars["low"], 120 - bars["high"]
    _, a = replay(bars, swings)
    _, b = replay(flip, swings)
    assert a["side"].tolist() == (-b["side"]).tolist()
    cols = ["sweep", "arm", "end", "kind", "outcome"]
    pd.testing.assert_frame_equal(a[cols], b[cols])


def test_signals_frame(bars):
    sig = Strategy().signals(bars, {"swings": "script"})
    risk = sig["side"] * (sig["limit"] - sig["stop"])
    np.testing.assert_allclose(sig["side"] * (sig["target"] - sig["limit"]), 3 * risk)


def test_pivot_tie_takes_the_later_bar_and_is_known_late():
    h = np.array([1, 5, 5, 2, 1, 1])
    price, bar, _, _ = pivots(h, h - 1, 2)
    assert price.tolist() == [NONE] * 4 + [5, NONE]
    assert bar[4] == 2


def test_choch_needs_an_opposite_trend_and_breaks_once():
    s = Structure(hi=[10, 0, False], lo=[5, 1, False])
    assert s.step(10) == 0  # at the level is no break
    assert s.step(11) == 1  # from the neutral start: BOS
    assert s.step(12) == 0  # broken once
    assert s.step(4) == -2
    s.hi = [8, 3, False]
    assert s.step(9) == 2


def test_order_block_body_trim_and_return():
    o = np.array([20, 18, 12, 14, 22])
    c = np.array([19, 12, 14, 22, 30])
    h = np.array([21, 19, 15, 23, 31])
    l = np.array([18, 11, 10, 13, 21])  # noqa: E741
    z = _order_block(1, 4, 0, o, h, l, c, 50.0)  # lowest bar 2 is green, bar 1 is the red source
    assert (z.btm, z.top) == (10, 18) and not z.touched
    assert _order_block(1, 4, 0, o, h, l, c, 4.0).top == 16  # cut to 1.5 x ATR
    l[4] = 17  # left the zone? never was above 18 before, so no return
    assert not _order_block(1, 4, 0, o, h, l, c, 50.0).touched
    l[3], l[4] = 19, 18
    assert _order_block(1, 4, 0, o, h, l, c, 50.0).touched
