"""Replaying an archive with a bot attached."""

import json

from polysim.config import SimSettings
from polysim.engine import SimExchange
from polysim.latency import LatencyModel
from polysim.replay import replay
from polysim.telemetry import MemorySink


def _frame(recv_ms, msg):
    return {"recv_ns": recv_ms * 1_000_000, "conn": 1, "raw": json.dumps(msg)}


def test_bot_in_replay_gets_a_race_report_with_its_timeline(tmp_path):
    market = {"slug": "btc-updown-5m-1", "conditionId": "0xc", "clobTokenIds": "[\"A\", \"B\"]"}
    book = {"event_type": "book", "asset_id": "A", "market": "0xc", "timestamp": "1000",
            "bids": [{"price": "0.48", "size": "100"}], "asks": [{"price": "0.52", "size": "100"}]}
    # someone else takes 70 at 1150, before our match at 1000+40 feed +2 think +50 leg +150 delay = 1242
    ltp = {"event_type": "last_trade_price", "asset_id": "A", "market": "0xc", "price": "0.52", "size": "70",
           "side": "BUY", "timestamp": "1150"}
    after = {**book, "timestamp": "1150", "asks": [{"price": "0.52", "size": "30"}]}
    tick = {"event_type": "price_change", "market": "0xc", "timestamp": "5000",
            "price_changes": [{"asset_id": "A", "price": "0.01", "size": "5", "side": "BUY", "hash": "h"}]}
    lines = [{"ctl": "market", "slug": market["slug"], "market": market},
             _frame(1040, book), _frame(1190, ltp), _frame(1191, after), _frame(5040, tick)]
    p = tmp_path / "market-20261213-11.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")

    class Taker:
        done = False

        def on_event(self, ctx, ev):
            if not self.done and ev.asset == "A" and ev.ts == 1000:
                self.done = True
                ctx.buy("A", "0.52", "50", order_type="FAK", think_ms=2)

    ex = SimExchange(SimSettings(), LatencyModel(fixed_ms=50), MemorySink())
    replay([p], {"t": Taker()}, ex=ex)
    (r,) = ex.sink.of_type("race")
    assert (r["seen_ts"], r["send_ts"], r["arrival_ts"], r["match_ts"]) == (1000, 1042, 1092, 1242)
    assert r["feed_delay_ms"] == 40 and r["decision_ms"] == 2
    assert r["outcome"] == "PARTIAL" and r["filled_u"] == 30_000_000 and r["lost_to_trades_u"] == 70_000_000
    assert r["required_lead_ms"] == 93  # the 100 were there until 1149
