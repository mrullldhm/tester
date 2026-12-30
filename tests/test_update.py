"""Databento updater: whole-minute end and a quote that covers both paid requests. No network."""

import sys
from types import SimpleNamespace

import pandas as pd
import pytest

from cltester import update


def ts(s):
    return pd.Timestamp(s, tz="UTC")


@pytest.fixture
def client(monkeypatch):
    calls = SimpleNamespace(cost=[], download=[])

    def get_cost(**kw):
        calls.cost.append(kw)
        return 1.0 if kw["schema"] == "ohlcv-1m" else 0.25

    def get_range(**kw):
        calls.download.append(kw)
        ids = pd.Index([1], name="instrument_id")
        if kw["schema"] == "definition":
            df = pd.DataFrame({"raw_symbol": ["CLG7"]}, index=ids).reset_index()
        else:
            df = pd.DataFrame({"ts_event": [kw["start"]], "instrument_id": 1, "open": 80.0, "high": 80.0, "low": 80.0,
                               "close": 80.0, "volume": 1}).set_index("ts_event")
        return SimpleNamespace(to_df=lambda: df)

    fake = SimpleNamespace(
        metadata=SimpleNamespace(get_cost=get_cost,
                                 get_dataset_range=lambda dataset: {"end": "2026-12-29T19:00:48.849630000Z"}),
        timeseries=SimpleNamespace(get_range=get_range))
    monkeypatch.setitem(sys.modules, "databento", SimpleNamespace(Historical=lambda key: fake))
    monkeypatch.setattr(update, "key", lambda name: "x")
    return calls


@pytest.mark.parametrize("end, want", [(None, "2026-12-29 19:00"), ("2026-12-28 10:30:59", "2026-12-28 10:30")])
def test_end_is_cut_to_a_whole_minute(client, end, want):
    out = update.from_databento(ts("2026-12-14 22:00"), ts(end) if end else None, yes=True)
    assert len(out) == 1 and out["raw_symbol"].tolist() == ["CLG7"]
    assert {c["end"] for c in client.cost + client.download} == {ts(want)}


def test_less_than_one_new_minute_requests_nothing(client):
    assert update.from_databento(ts("2026-12-29 19:00"), None, yes=True).empty
    assert client.cost == client.download == []


@pytest.mark.parametrize("symbol, total", [(update.FRONT, "1.7500"), ("CLG7", "1.2500")])
def test_quote_covers_both_requests_before_any_download(client, monkeypatch, capsys, symbol, total):
    # Nov 30 -> Dec 29 can hold 3 front contracts (month difference + 2); a single outright is one
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    with pytest.raises(SystemExit):
        update.from_databento(ts("2026-11-30 22:00"), None, yes=False, symbol=symbol)
    assert client.download == []
    assert f"quoted cost ${total}" in capsys.readouterr().out
    bars, defs = client.cost
    assert (bars["schema"], defs["schema"]) == ("ohlcv-1m", "definition")
    assert defs["start"] == bars["start"] - pd.Timedelta(days=7)
