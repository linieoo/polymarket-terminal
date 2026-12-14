"""Chainlink prices through Gravia: parsing, history lines, and their use by the model."""

import json

import pytest

from polysim.chainlink import gravia_key, history_lines, keep_frame, parse_gravia, run_history, subscribe_message
from polysim.events import PriceTick
from polysim.prices import parse_price
from polysim.strategy.fair import TwapModel

PRICE = {"type": "price", "sequence": 7, "source": "chainlink_data_streams", "feed_id": "0xabc",
         "symbol": "btc/usd_twap_60s", "asset": "btc", "quote": "USD", "variant": "twap_60s",
         "twap_window_seconds": 60, "price": "46877.118800826590000000", "valid_from_ms": 1797256799000,
         "observed_at_ms": 1797256800000, "received_at_ms": 1797256800350}


def test_stream_frames_become_price_ticks():
    (t,) = parse_price("gravia", json.dumps(PRICE), recv_ns=1797256800400 * 10**6, ingest=3)
    assert isinstance(t, PriceTick) and t.source == "chainlink_twap60" and t.ts == 1797256800000
    assert t.price == "46877.118800826590000000"
    spot = dict(PRICE, variant="spot", symbol="btc/usd", price="46880.5")
    (s,) = parse_gravia(json.dumps({"type": "snapshot", "prices": [spot, dict(spot, asset="eth")]}))
    assert s.source == "chainlink" and s.price == "46880.5"
    assert parse_gravia(json.dumps({"type": "heartbeat"})) == []
    assert keep_frame(json.dumps(PRICE)) and not keep_frame('{"type":"welcome","account":"x"}')
    sub = json.loads(subscribe_message())
    assert sub["action"] == "subscribe" and {x["variant"] for x in sub["subscriptions"]} == {"spot", "twap_60s"}


def test_history_csv_rows_become_recorder_lines(tmp_path):
    text = ("time,open,high,low,close,trade_count,volume,data_source,received_at\n"
            "1797256800,46877.1,46877.1,46877.1,46877.1,,,chainlink_direct,1797256801\n")
    (line,) = history_lines(text, "twap_60s")
    assert line["src"] == "chainlink_csv" and line["recv_ns"] == 1797256802 * 10**9
    (t,) = parse_price("chainlink_csv", line["raw"], line["recv_ns"])
    assert t.source == "chainlink_twap60" and t.ts == 1797256800000 and t.price == "46877.1"
    calls = []

    def fetch(key, v, a, b):
        calls.append((v, a, b))
        return text
    (path,) = run_history(1797256800, 1797260400, tmp_path, "k", ("spot", "twap_60s"), fetch=fetch, pause_s=0)
    assert [c[0] for c in calls] == ["spot", "twap_60s"] and path.name == "chainlink-20261214.jsonl.gz"


def test_key_comes_from_the_environment_or_a_file_outside_the_repo(tmp_path, monkeypatch):
    monkeypatch.delenv("GRAVIA_API_KEY", raising=False)
    f = tmp_path / ".polysim.env"
    f.write_text("# keys\nGRAVIA_API_KEY='abc123'\n")
    assert gravia_key(f) == "abc123"
    assert gravia_key(tmp_path / "missing") is None
    monkeypatch.setenv("GRAVIA_API_KEY", "fromenv")
    assert gravia_key(f) == "fromenv"


def test_model_prefers_chainlink_and_keeps_the_scale_when_it_goes_quiet():
    m = TwapModel()
    for t in range(0, 10_000, 250):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="chainlink", price="100.0"))
        m.on_tick(PriceTick(asset="btcusd", ts=t + 1, source="coinbase", price="100.6"))
        m.on_tick(PriceTick(asset="btcusd", ts=t + 2, source="binance", price="70.0"))
    assert m.ref.price(9_900) == (100.0, "chainlink")
    for t in range(10_000, 20_000, 250):  # Chainlink stops: Coinbase moved by its gap
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="coinbase", price="101.6"))
        m.on_tick(PriceTick(asset="btcusd", ts=t + 1, source="binance", price="71.0"))
    p, src = m.ref.price(19_900)
    assert src == "coinbase" and p == pytest.approx(101.0, abs=0.01)
    assert m.tape.value(19) == pytest.approx(101.0, abs=0.01)


def test_price_to_beat_from_chainlinks_own_twap_before_the_official_number():
    m = TwapModel()
    for t in range(0, 130_000, 500):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="chainlink", price="100.0"))
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="chainlink_twap60", price="99.5"))
    assert m.k_for(120, None) == (pytest.approx(99.5), "chainlink")
    assert m.k_for(120, 98.0)[1] == "official"
