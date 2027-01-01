"""TwinFrame Confluence port: one test per rule that is easy to get wrong, and no look-ahead."""

import numpy as np
import pandas as pd
import pytest

from cltester.data import add_session
from strategies.twinframe_confluence import (
    SWINGS,
    Area,
    Engine,
    Liquidity,
    Zone,
    allowed,
    entries,
    overlaps,
    pick,
    replay,
)


def engine(bars):
    """bars: (o, h, l, c) per candle, numbered from 1."""
    o, h, l, c = (list(x) for x in zip((0, 0, 0, 0), *bars, strict=True))
    e = Engine(o, h, l, c, None)
    for _ in bars:
        e.close_candle()
    return e


def zone(top, bot, side=1, ob=False, num=1, imp=2.0, **k):
    return Zone(top, bot, side, ob, num, imp, num, **k)


def test_gap_zone_and_flip():
    flat = [(100, 110, 90, 100)] * 5
    e = engine([*flat, (100, 140, 100, 138), (138, 150, 125, 145)])
    gap = [z for z in e.zones if not z.ob]
    assert [(z.top, z.bot, z.side, z.num) for z in gap] == [(125, 110, 1, 6)]
    e = engine([*flat, (100, 140, 100, 138), (138, 150, 125, 145), (145, 146, 100, 105)])
    flipped = [z for z in e.zones if z.inverse]
    assert [(z.top, z.bot, z.side, z.num, z.origin) for z in flipped] == [(125, 110, -1, 8, 6)]
    assert not [z for z in e.zones if not z.inverse and not z.ob and z.side > 0]


def test_early_block_then_confirmed_keeps_bounds():
    bars = [(99, 103, 97, 100), (100, 104, 98, 102), (102, 106, 100, 104), (104, 120, 103, 110), (110, 112, 101, 103),
            (103, 105, 97, 99), (99, 101, 92, 94), (94, 112, 91, 111)]  # 7 is red, 8 closes above it
    e = engine(bars)
    early = [z for z in e.zones if z.ob]
    assert [(z.top, z.bot, z.side, z.num, z.confirmed) for z in early] == [(101, 91, 1, 7, False)]
    e = engine([*bars, (111, 130, 110, 128)])  # close above the swing high 120 of candle 4
    assert e.trend == 1
    block = [z for z in e.zones if z.ob and z.side > 0]
    assert [(z.top, z.bot, z.num, z.confirmed) for z in block] == [(101, 91, 7, True)]


def test_add_deletes_overlap_then_refuses_duplicate():
    e = engine([(100, 110, 90, 100)])
    e.zones = [zone(100, 90, ob=True, num=5), zone(101, 91, ob=True, num=7)]
    e.add(zone(100, 90, ob=True, num=5))
    assert [(z.top, z.num) for z in e.zones] == [(100, 5)]


def test_replacement_resets_touches_except_early_block():
    e = engine([(100, 110, 90, 100)])
    e.zones = [zone(100, 90, touches=2)]
    e.add(zone(101, 90, num=9))
    assert [z.touches for z in e.zones] == [0]
    e.zones = [zone(100, 90, ob=True, touches=2, last_hit=4, confirmed=False)]
    e.add(zone(101, 90, ob=True, num=9))
    assert [(z.touches, z.last_hit) for z in e.zones] == [(2, 4)]


def test_long_contact_is_one_touch():
    e = engine([(100, 110, 90, 100)])
    e.zones = [zone(100, 90)]
    for count, want in ((1, 1), (2, 1), (3, 1), (5, 2)):  # no candle without a hit until 4
        e.count = count
        e.touch(120, 100)
        assert e.zones[0].touches == want


def test_score():
    e = engine([(100, 110, 90, 100)])
    e.trend, e.count = 1, 76
    assert e.score(zone(100, 90, imp=2.0)) == pytest.approx(4 + 3 + 2 + 0.5)
    assert e.score(zone(100, 90, side=-1, imp=0.5, confirmed=False, touches=5)) == 0.0


def test_overlap_depends_on_list_order_and_needs_both_timeframes():
    a, b = engine([(100, 110, 90, 100)]), engine([(100, 110, 90, 100)])
    a.zones = [zone(40, 0), zone(140, 100)]
    assert overlaps(a, b) == []
    b.zones = [zone(140, 0)]
    got = {(x.top, x.bot) for x in overlaps(a, b)}
    assert got == {(40, 0), (140, 100)}  # the 4h zone as a start takes 0-40 first and can then not take 100-140


def test_pick_drops_near_areas_of_any_side():
    def area(top, bot, side):
        return Area(top, bot, side, 5.0, False, [])
    got = pick([(5.0, area(100, 90, 1)), (6.0, area(112, 105, -1)), (4.0, area(85, 80, 1))], 5.0)
    assert [(s, a.top) for s, a in got] == [(6.0, 112), (5.0, 100), (4.0, 85)]  # a distance of exactly tol is allowed
    got = pick([(5.0, area(100, 90, 1)), (6.0, area(112, 104, -1))], 5.0)
    assert [a.top for _, a in got] == [112]


def test_pierced_pool_counts_until_decided():
    q = Liquidity()
    q.add(100, -1, 0, 0.0)
    q.update(1, 105, 99, 99)
    assert q.near(1, 101, 95, 0.0)
    q.update(2, 101, 98, 99)
    assert not q.near(1, 101, 95, 0.0) and q.pools == []
    q.add(100, -1, 3, 0.0)
    q.update(4, 105, 99, 100)  # closes back at the level: swept, stays in the list, no longer counts
    assert not q.near(1, 101, 95, 0.0) and len(q.pools) == 1


def walk(days=40, seed=3):
    ts = pd.date_range("2012-01-02 23:00", periods=days * 1440, freq="1min", tz="UTC")
    rng = np.random.default_rng(seed)
    c = 10000 + np.cumsum(rng.integers(-4, 5, len(ts)))
    o = np.r_[c[0], c[:-1]]
    df = pd.DataFrame({"ts": ts, "raw_symbol": np.where(np.arange(len(ts)) < len(ts) // 2, "CLG2", "CLH2"),
                       "open": o / 100, "high": (np.maximum(o, c) + 2) / 100, "low": (np.minimum(o, c) - 2) / 100,
                       "close": c / 100, "volume": 1})
    df = add_session(df)
    return df[df["sess_minute"] < 1380].reset_index(drop=True)


@pytest.mark.parametrize("swings", SWINGS)
def test_no_look_ahead(swings):
    df = walk()
    cd, ev, li = replay(df, swings)
    assert len(ev) and len(li)
    for cut in (len(df) * 2 // 3 + 7, len(df) - 1234):
        cd2, ev2, li2 = replay(df.iloc[:cut].reset_index(drop=True), swings)
        n = len(cd2)
        pd.testing.assert_frame_equal(ev[ev.bar < n].reset_index(drop=True), ev2)
        pd.testing.assert_frame_equal(li[li.bar < n].reset_index(drop=True), li2)


def test_entries_reach_the_limit_inside_day_and_contract():
    df = walk()
    cd, _, li = replay(df)
    li = allowed(df, cd, li)
    assert not li["same_contract"].all()
    use = li[li.fresh & li.same_contract & (li.liq == "liq")]
    e = entries(df, cd, use, "all")
    assert len(e) > 5
    for r in e.itertuples():
        bar, at = df.iloc[r.minute], df.iloc[cd["last"][r.bar]]
        assert bar.low <= r.top / 100 + 1e-9 if r.side > 0 else bar.high >= r.bot / 100 - 1e-9
        assert bar.trading_day == at.trading_day and bar.raw_symbol == at.raw_symbol and bar.sess_minute < 1330
        assert cd["avail"][r.bar] < r.minute <= cd["avail"][r.bar + 1]
    assert len(entries(df, cd, use, "best")) <= len(e)


def test_owner_swing_that_returns_keeps_its_mark():
    e = engine([(100, 110, 90, 100)])
    e.swings = {2: (120, 5, 80, 4), 3: (130, 9, 80, 4), 4: (120, 5, 80, 4), 5: (125, 7, 80, 4)}
    for k in (2, 3, 4, 5):
        e._owner_swings(k)
        assert e.level[1] == e.swings[k][:2]
    assert e.broken[1] == {7}  # 5 came back unbroken; 7 is older than 9 and was never shown before
