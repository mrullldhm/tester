"""Math-model lab: statistics, no use of later bars, stress costs, and the refusals that stop silent overfitting."""

import numpy as np
import pandas as pd
import pytest

from cltester.data import add_session
from research.mathlab import (
    extra,
    lab,
    measure,
    measure_deep,
    measure_joint,
    measure_map,
    measure_night,
    measure_regime,
)
from research.mathlab.grid import Grid, past, sess
from research.mathlab.inputs.buy import gaps
from research.mathlab.models import c01, c02, c03, c04
from research.mathlab.stats import block_p, holm

MODELS = {**c01.MODELS, **c02.MODELS, **c03.MODELS}


def make_bars(days):
    """Weekdays of random-walk minutes, 17:00 to 15:59 CT, one contract."""
    rng = np.random.default_rng(3)
    ts = [t for d in pd.bdate_range("2012-01-03", periods=days)
          for t in pd.date_range(d - pd.Timedelta(hours=7), periods=1380, freq="min", tz="America/Chicago")]
    c = 9000 + rng.integers(-3, 4, len(ts)).cumsum()
    o = np.r_[9000, c[:-1]]
    return add_session(pd.DataFrame({
        "ts": pd.DatetimeIndex(ts).tz_convert("UTC"), "raw_symbol": "CLG2", "open": o / 100,
        "high": (np.maximum(o, c) + 1) / 100, "low": (np.minimum(o, c) - 1) / 100, "close": c / 100,
        "volume": rng.integers(1, 500, len(ts)), "vendor": "x"}))


@pytest.fixture(scope="module")
def bars():
    return make_bars(270)


def test_block_p_is_fair_without_edge_and_sees_a_real_one():
    rng = np.random.default_rng(1)
    p = [block_p(rng.normal(0, 1, 500), reps=400) for _ in range(300)]
    assert 0.06 < np.mean(np.array(p) <= 0.10) < 0.15
    assert block_p(rng.normal(0.2, 1, 1000), reps=2000) < 0.001


def test_holm():
    assert holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_past_excludes_today():
    assert past(np.arange(5.0), "mean", days=3).tolist()[2:] == [0.5, 1.0, 2.0]


def test_grid_places_clock_times(bars):
    g = Grid(bars)
    i = g.pos[5, sess("09:59")]
    assert bars["ct"][i].strftime("%H:%M") == "09:59"
    assert g.at(g.close, "09:59", 1)[6] == round(bars["close"][i] * 100)


@pytest.mark.parametrize("name", MODELS)
def test_models_use_no_later_bar(bars, name):
    sig = lab.signals(MODELS[name], bars)
    assert len(sig) and sig.index.is_unique
    lab.check_causal(MODELS[name], bars, sig, n=3)


def test_causal_check_catches_a_cheat(bars):
    def cheat(g):
        return [("09:59", np.nan_to_num(np.sign(g.at(g.close, "10:30") - g.at(g.close, "09:59"))).astype(int), 30)]
    with pytest.raises(AssertionError):
        lab.check_causal(cheat, bars, lab.signals(cheat, bars))


def test_stress_costs_two_ticks_and_drops_impossible_fills():
    t = pd.DataFrame({"signal_bar": [1, 2], "entry": [80.0, 80.1], "side": [1, 1], "qty": [1, 1], "net": [100.0, 50.0],
                      "mae": [-10.0, -10.0], "path": [(np.zeros(1), np.zeros(1))] * 2})
    out = lab.stress(t, pd.Series([80.1, 80.1], index=[1, 2]))
    assert out["net"].tolist() == [80.0] and out["path"][0][1][0] == -20


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "LOG", tmp_path / "registry.csv")
    monkeypatch.setattr(lab, "fingerprint", lambda c: "sha1")
    monkeypatch.setattr(lab, "load", lambda cohort, phase: pytest.fail("bars were read"))


def test_run_refuses_unfrozen_changed_and_repeated(desk, monkeypatch):
    with pytest.raises(SystemExit, match="not frozen"):
        lab.run("C01", "discovery")
    lab.freeze("C01")
    with pytest.raises(SystemExit, match="already frozen"):
        lab.freeze("C01")
    with pytest.raises(SystemExit, match="must match first"):
        lab.run("C01", "discovery")
    with pytest.raises(SystemExit, match="finished discovery"):
        lab.run("C01", "confirm")
    lab.record("done discovery", "C01", "sha1")
    with pytest.raises(SystemExit, match="one look"):
        lab.run("C01", "discovery")
    monkeypatch.setattr(lab, "fingerprint", lambda c: "sha2")
    with pytest.raises(SystemExit, match="changed since"):
        lab.run("C01", "discovery")
    lab.record("void", "C01", "sha2", "bug")
    lab.freeze("C01")


def test_phases_stay_inside_dev_and_alpha_is_shared():
    assert max(end for _, end in lab.PHASES.values()) == "2022-01-01"
    assert sum(lab.alpha(f"C{c:02d}", "confirm") for c in range(1, 500)) < 0.05


def test_whole_path_finds_a_planted_edge_and_not_noise(tmp_path, monkeypatch):
    """freeze -> match -> run on fake bars: 10:00-10:30 repeats the direction of 09:50-09:59, 13:00 is noise."""
    df = make_bars(270)
    m, day = df["sess_minute"].to_numpy(), df["trading_day"].factorize()[0]
    before = df[m == sess("09:59")]["close"].to_numpy() - df[m == sess("09:49")]["close"].to_numpy()
    push = np.clip(m - sess("09:59"), 0, 30) * 0.03 * np.sign(before)[day]
    for k in ("open", "high", "low", "close"):
        df[k] = (df[k] + push).round(2)

    def follow(t, back):
        return lambda g: [(t, np.nan_to_num(np.sign(g.at(g.close, t) - g.at(g.close, back))).astype(int), 30)]
    monkeypatch.setattr(lab, "HERE", tmp_path)
    monkeypatch.setattr(lab, "LOG", tmp_path / "registry.csv")
    monkeypatch.setattr(lab, "TRIALS", tmp_path / "trials.csv")
    monkeypatch.setattr(lab, "fingerprint", lambda c: "sha1")
    monkeypatch.setattr(lab, "models", lambda c: {"H01": follow("09:59", "09:49"), "H02": follow("12:59", "12:49")})
    monkeypatch.setattr(lab, "load", lambda cohort, phase: df)
    monkeypatch.setattr(lab, "PHASES", {"discovery": ("2012-01-01", "2013-01-01")})
    monkeypatch.setitem(lab.GATES, "discovery", {"trades": 50, "years": 1, "alpha": 0.10})
    lab.freeze("C01")
    theirs = tmp_path / "codex" / "C01"
    theirs.mkdir(parents=True)
    for name, model in lab.models("C01").items():
        t, _ = lab.trades_of(model, df, lab.Bars.from_frame(df), pd.Timestamp("2012-01-01"))
        t.drop(columns="path").to_csv(theirs / f"discovery_{name}.csv", index=False)
    good = (theirs / "discovery_H01.csv").read_text()
    (theirs / "discovery_H01.csv").write_text("\n".join(good.splitlines()[:-1]))
    with pytest.raises(SystemExit, match="NO MATCH"):
        lab.match("C01", "discovery")
    (theirs / "discovery_H01.csv").write_text(good)
    lab.match("C01", "discovery")
    out = lab.run("C01", "discovery").set_index("id")
    assert out.loc["H01", "verdict"] == "PASS" and out.loc["H02", "verdict"] != "PASS"
    assert len(pd.read_csv(tmp_path / "trials.csv")) == 2
    assert list(lab.entrants("C01", "confirm")) == ["H01"]


def test_ridge_learns_from_earlier_years_only():
    """Fake bars where every hour from 08:30 repeats the direction of the 30 minutes before it."""
    df = make_bars(560)  # 2012 and 2013, a little of 2014
    m, day = df["sess_minute"].to_numpy(), df["trading_day"].factorize()[0]
    price = df["close"].to_numpy().copy()
    push = np.zeros(len(df))
    for t in c04.SLOTS:
        s = sess(c04.clock(t))
        moved = np.sign(price[m == s] - price[m == s - 30])
        push += np.clip(m - s, 0, 60) * 0.01 * moved[day]
    for k in ("open", "high", "low", "close"):
        df[k] = (df[k] + push).round(2)
    sig = lab.signals(c04.h17, df)
    years = df["trading_day"].dt.year.to_numpy()[sig.index]
    assert years.min() == 2013 and len(sig) > 200  # 2012 only trains
    lab.check_causal(c04.h17, df, sig, n=3)
    c = df["close"].to_numpy()
    ahead = c[np.minimum(sig.index + 60, len(c) - 1)] - c[sig.index]
    assert (np.sign(ahead) == sig["side"]).mean() > 0.6


def test_fingerprint_guards_shared_model_code():
    assert lab.fingerprint("C04") != lab.fingerprint("C03")
    assert lab.score_start("C04", "discovery") == pd.Timestamp("2013-01-01")
    assert lab.score_start("C04", "confirm") == pd.Timestamp("2018-01-01")


def test_delivery_months_cross_the_year_and_decade():
    assert extra.month_no("CLF1", 2010) - extra.month_no("CLZ0", 2010) == 1
    assert extra.month_no("CLF0", 2019) - extra.month_no("CLZ9", 2019) == 1
    assert extra.month_no("CLZ2", 2012) - extra.month_no("CLH2", 2012) == 9


def test_extra_data_lines_up_and_stops_at_the_last_bar(bars, tmp_path, monkeypatch):
    b = bars.iloc[:3000]
    q = pd.DataFrame({"ts_recv": b["ts"] + pd.Timedelta(minutes=1), "raw_symbol": "CLG2",
                      "bid_px_00": b["close"], "ask_px_00": b["close"] + 0.01, "bid_sz_00": 5, "ask_sz_00": 7})
    q.loc[10, "ask_px_00"] = q.loc[10, "bid_px_00"]  # locked
    q.loc[11, "raw_symbol"] = "CLH2"  # another contract than the bar
    q.to_parquet(tmp_path / "CL.v.0_bbo-1m_x.parquet")
    n = pd.DataFrame({"ts_event": b["ts"], "raw_symbol": "CLH2", "close": b["close"] + 0.5, "volume": 1})
    n.loc[20, "raw_symbol"] = "CLZ2"  # not the next month
    n.to_parquet(tmp_path / "CL.v.1_ohlcv-1m_x.parquet")
    monkeypatch.setattr(extra, "FOLDER", tmp_path)
    extra._read.cache_clear()
    g = Grid(b.iloc[:2000])
    quote, after = extra.quotes(g), extra.next_month(g)
    extra._read.cache_clear()
    seen = g.pos >= 0
    assert np.isfinite(quote["bid"][seen]).sum() == 1998 and np.isnan(quote["bid"][~seen]).all()
    assert (quote["bid"][seen] == g.close[seen])[~np.isin(g.pos[seen], [10, 11])].all()
    assert np.isfinite(after).sum() == 1999 and np.nanmax(np.abs(after - g.close - 50)) == 0


def test_missing_pieces_are_found_and_nothing_is_bought_twice():
    have = [("2011-01-01", "2011-04-01"), ("2011-04-01", "2011-05-10")]
    assert gaps(have, "2010-12-01", "2011-08-01") == [
        ("2010-12-01", "2011-01-01"), ("2011-05-10", "2011-07-01"), ("2011-07-01", "2011-08-01")]
    assert gaps(have, "2011-01-01", "2011-05-10") == []


@pytest.mark.parametrize("spec, verdict, opens", [
    ("no measurement", "MATERIAL", False), ("Measurement: M01", "INCONCLUSIVE", False),
    ("Measurement: M02", "MATERIAL", False), ("Measurement: M01", "RETROSPECTIVE", False),
    ("Measurement: M01", "MATERIAL", True)])
def test_no_strategy_without_a_material_measurement(tmp_path, monkeypatch, spec, verdict, opens):
    (tmp_path / "hypotheses").mkdir()
    (tmp_path / "hypotheses" / "C06.md").write_text(f"# C06\n\n{spec}\n")
    (tmp_path / "measurements.csv").write_text(f"id,utc,sha,verdict\nM01,x,y,{verdict}\n")
    monkeypatch.setattr(lab, "HERE", tmp_path)
    monkeypatch.setattr(lab, "MEASURED", tmp_path / "measurements.csv")
    if opens:
        lab.need_measurement("C06")
    else:
        with pytest.raises(SystemExit, match="blocked"):
            lab.need_measurement("C06")


def fake_pairs(wide, narrow, days=1200):
    """Half hours whose next move leans with the last one by `wide` or `narrow` ticks, noise of 30."""
    rng = np.random.default_rng(11)
    n = days * 11
    ratio = np.exp(rng.normal(0, 0.4, n))
    t = pd.DataFrame({"day": np.repeat(np.arange(days), 11), "b": np.tile(np.arange(11), days), "x": 1.0,
                      "ratio": ratio, "volume": np.exp(rng.normal(0, 0.3, n)),
                      "spread": np.exp(rng.normal(0, 0.2, n)), "efficiency": rng.random(n),
                      "with_day": rng.choice([-1.0, 1.0], n), "report": 0.0, "usual_y": 24.0})
    t["report"] = (rng.random(n) < 0.02).astype(float)
    t["year"] = 2010 + t["day"] // 250
    t["response"] = np.where(ratio > 1, wide, narrow) + rng.normal(0, 30, n)
    return t


@pytest.mark.parametrize("wide, narrow, one, two", [
    (0, 0, "IMMATERIAL", "IMMATERIAL"), (8, -8, "MATERIAL", "RETROSPECTIVE"), (2.4, 0, "INCONCLUSIVE", None)])
def test_measurements_see_opposite_effects_that_cancel(monkeypatch, wide, narrow, one, two):
    monkeypatch.setattr(measure, "DRAWS", 600)
    t = fake_pairs(wide, narrow)
    assert measure.m01(t, 1200)[1] == one
    if two:
        assert measure.m02(t, 1200)[1] == two


def test_pairs_measure_what_the_spec_says(bars):
    g = Grid(bars)
    row = measure.pairs(g).query("day == 60 and b == 3").iloc[0]  # 10:00-10:29, then 10:30-10:59
    day = bars[bars["trading_day"] == g.days[60]]
    day = day.set_index(day["ct"].dt.strftime("%H:%M"))
    ticks = 100 * day[["open", "high", "low", "close"]]
    last = ticks.loc["10:00":"10:29"]
    assert row["x"] == pytest.approx(ticks.loc["10:29", "close"] - ticks.loc["10:00", "open"])
    assert row["y"] == pytest.approx(ticks.loc["10:59", "close"] - ticks.loc["10:30", "open"])
    assert row["efficiency"] == pytest.approx(abs(row["x"]) / (last["high"].max() - last["low"].min()))


def test_map_table_matches_raw_bars(bars):
    g = Grid(bars)
    t = measure_map.table(g, 60)
    row = t[(t["day"] == 80)].iloc[2]  # window 10:30-11:29, now = 10:29
    clock = bars["ct"].dt.strftime("%H:%M")
    c = {k: 100 * bars[clock == k].set_index("trading_day")["close"] for k in ("10:29", "10:24", "13:29")}
    five, days = c["10:29"] - c["10:24"], g.days
    assert row["5m"] == pytest.approx(np.clip(five[days[80]] / five.abs()[days[60:80]].mean(), -5, 5))
    past5 = c["10:29"] - c["13:29"].shift(5)  # one contract: today's part plus four days
    assert row["5d"] == pytest.approx(np.clip(past5[days[80]] / past5.abs()[days[60:80]].mean(), -5, 5))
    assert len(t) == 6 * len(days) and len(measure_map.table(g, 240)) == len(days)


def test_map_tells_lead_closed_and_unresolved_apart(monkeypatch):
    monkeypatch.setattr(measure_map, "DRAWS", 500)
    rng = np.random.default_rng(4)
    days = 1900

    def cell(per_day, r):
        d = np.repeat(np.arange(days), per_day)
        x = rng.normal(size=len(d))
        return d, x, r * x + np.sqrt(1 - r * r) * rng.normal(size=len(d))
    out = measure_map.measure({("a", 1): cell(6, 0.25), ("b", 1): cell(12, 0.0), ("c", 1): cell(1, 0.045)}, days)
    assert out["verdict"].tolist()[:2] == ["LEAD", "CLOSED"] and abs(out["r"][0] - 0.25) < 0.03
    few = {("d", 1): tuple(a[:300] for a in cell(1, 0.0))}
    assert measure_map.measure(few, days)["verdict"][0] == "UNRESOLVED"


def test_night_verdicts_and_forward_fit():
    out = pd.DataFrame({"session": "asia", "past": ["1d", "1d", "1d", "5d", "clock 18:00"], "next": 120,
                        "low": [0.10, 0.10, 0.02, -0.03, -0.1], "high": [0.2, 0.2, 0.1, 0.03, 0.1],
                        "years": ["7/8", "5/8", "8/8", "8/8", "4/8"]})
    out["low60"], out["high60"] = out["low"], out["high"]
    assert measure_night.judge(out)["verdict"].tolist() == ["PROVEN", "UNRESOLVED", "UNRESOLVED", "CLOSED", "CLOSED"]
    rng = np.random.default_rng(2)
    x = rng.normal(size=(8000, 6))
    t = pd.DataFrame(x, columns=measure_night.JOINT).assign(day=np.repeat(np.arange(2000), 4), slot=0)
    t["Y"] = 0.3 * x[:, 0] + rng.normal(size=8000)
    years = 2010 + np.arange(2000) // 250
    p = measure_night.forward(t, years)
    assert years[p["day"]].min() == 2013 and np.corrcoef(p["x"], p["Y"])[0, 1] > 0.2
    later = t.copy()
    later.loc[years[later["day"]] == 2017, "Y"] *= -9  # the last year must not change what earlier years were told
    q = measure_night.forward(later, years)
    early = years[p["day"]] < 2017
    assert np.allclose(p["x"][early], q["x"][early])


def test_night_table_matches_raw_bars(bars):
    g = Grid(bars)
    t = measure_night.table(g, "europe", 120)
    row = t[(t["day"] == 90) & (t["slot"] == sess("04:00"))].iloc[0]
    clock = bars["ct"].dt.strftime("%H:%M")
    at = {k: 100 * bars[clock == k].set_index("trading_day")[["open", "close"]]
          for k in ("03:59", "17:00", "05:59", "04:00")}
    session, y = at["03:59"]["close"] - at["17:00"]["open"], at["05:59"]["close"] - at["04:00"]["open"]
    for got, move in ((row["session"], session), (row["Y"], y)):
        assert got == pytest.approx(np.clip(move[g.days[90]] / move.abs()[g.days[70:90]].mean(), -5, 5))


def test_regime_measure_sees_planted_regimes_only():
    rng = np.random.default_rng(3)
    days = 1900
    d = np.repeat(np.arange(days), 11)
    regime = np.where(np.arange(days) // 40 % 2 == 0, 1, -1)
    noise = rng.normal(size=len(d))
    flat, waves = (measure_regime.measure(measure_regime.daily(pd.DataFrame({"day": d, "v": v}), days), draws=300)
                   for v in (noise, noise + 0.3 * regime[d]))
    assert measure_regime.verdict(flat) == "CLOSED" and measure_regime.verdict(waves) == "NEEDS-CONFIRM"
    assert abs((noise + 0.3 * regime[d]).mean()) < 0.02 and waves["value"][0] > 0.3  # the plain average hides it


def test_regime_signal_uses_only_earlier_days():
    k = {"n": np.full(100, 11.0), "s": np.random.default_rng(0).normal(size=100), "q": np.full(100, 11.0)}
    changed = {a: b.copy() for a, b in k.items()}
    changed["s"][80:] *= -3
    a, b = (measure_regime.tables(x)["link"][:, 1] for x in (k, changed))
    assert np.array_equal(a[:, :81], b[:, :81]) and not np.array_equal(a[:, 81:], b[:, 81:])


def test_joint_switches_cover_all_pairs_and_split_at_the_median():
    rng = np.random.default_rng(5)
    t = pd.DataFrame(rng.normal(size=(400, 12)), columns=measure_joint.STATES)
    w = measure_joint.switches(t)
    assert w.shape == (400, 1 + 12 + 66) and set(np.unique(w)) == {-1.0, 1.0} and (w[:, 0] == 1).all()
    i = measure_joint.SWITCHES.index(("range", "ovx"))
    both = (t["range"] > t["range"].median()) == (t["ovx"] > t["ovx"].median())
    assert np.array_equal(w[:, i], np.where(both, 1.0, -1.0))


def test_joint_verdicts(monkeypatch, tmp_path):
    (tmp_path / "band").write_text("4.6")
    monkeypatch.setattr(measure_joint, "BAND", tmp_path / "band")
    rng = np.random.default_rng(6)
    days, per_day = 1900, 10

    def sums(s):
        u = (rng.normal(size=(days, per_day)) + s)
        return np.array([np.full(days, per_day), u.sum(axis=1), (u ** 2).sum(axis=1)])
    labels = pd.DataFrame({"group": ["g"] * 4, "base": ["b"] * 4, "switch": list("abcd")})
    few = sums(0.0)
    few[:, 200:] = 0
    out = measure_joint.measure(labels, np.array([sums(0.0), sums(0.08), sums(0.3), few], dtype=float), draws=500)
    assert out["verdict"].tolist() == ["CLOSED", "TOO SMALL", "LEAD", "UNRESOLVED"]


def test_hidden_regime_model_finds_regimes_and_uses_only_earlier_days(monkeypatch):
    monkeypatch.setattr(measure_deep, "ITERATIONS", 15)
    rng = np.random.default_rng(9)
    days = 1100
    years = 2010 + np.arange(days) // 250  # 2010 to 2014
    regime = np.where(np.arange(days) // 40 % 2 == 0, 1, -1)
    a = np.column_stack([0.8 * regime + rng.normal(size=days), rng.normal(size=days)])
    a[rng.random(days) < 0.03] = np.nan
    b = a.copy()
    b[1000:] *= -5
    e = measure_deep.hidden(np.array([a, b]), years, 2)
    scored = years >= 2013
    assert np.isnan(e[:, ~scored]).all() and (np.sign(e[0][scored]) == regime[scored]).mean() > 0.8
    assert np.allclose(e[0][750:1001], e[1][750:1001]) and not np.allclose(e[0][1001:], e[1][1001:])


def test_corner_sums_count_the_named_corner(bars):
    n = 5000
    rng = np.random.default_rng(10)
    t = pd.DataFrame(rng.normal(size=(n, 15)), columns=["last", "session", "1d", *measure_deep.STATES])
    t["day"], t["Y"] = np.arange(n) % 1000, rng.normal(size=n)
    r = measure_deep.Rows(t, np.full(n, -1), 1000)
    m = measure_deep.corners(r, t["Y"].to_numpy(), 3, ("last", "buy"))
    i = measure_deep.corner_names(3).index("range high & ovx low & news high")
    k = (t["range"] > t["range"].median()) & ~(t["ovx"] > t["ovx"].median()) & (t["news"] > t["news"].median())
    assert m["buy"][i].sum(axis=1)[:2] == pytest.approx([k.sum(), t["Y"][k].sum()])
    assert m["last"][i].sum(axis=1)[1] == pytest.approx((np.sign(t["last"]) * t["Y"])[k].sum())


def test_order_pattern_names_match_their_codes(bars):
    g = Grid(bars)
    codes = measure_deep.patterns(g, "us", 30).reshape(-1, len(g.days))
    day, clock = bars[bars["trading_day"] == g.days[50]], lambda t: t.strftime("%H:%M")
    c = day.set_index(day["ct"].map(clock))["close"]
    m = [c["09:59"] - c["09:29"], c["09:29"] - c["08:59"], c["08:59"] - c["08:29"]]
    code = codes[3, 50]  # the window that starts at 10:00
    assert (code & 1 == 1) == (m[0] * m[1] > 0) and (code & 2 == 2) == (m[0] * m[2] > 0)
