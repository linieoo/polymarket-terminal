"""polysim-leadlag on a made-up hour: the book moves 200 ms after a Binance
jump, Chainlink is observed 700 ms after it and reaches us 1.6 s after."""

import json

from polysim.leadlag import analyse, load_mids, load_prices

S = 1797256800  # a 5m window start


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def _book(ts, bid, ask):
    return {"event_type": "book", "asset_id": "U", "market": "0xc", "timestamp": str(ts),
            "bids": [{"price": bid, "size": "100"}], "asks": [{"price": ask, "size": "100"}]}


def _pc(ts, changes):
    return {"event_type": "price_change", "market": "0xc", "timestamp": str(ts),
            "price_changes": [{"asset_id": "U", "price": p, "size": s, "side": side} for p, s, side in changes]}


def test_leadlag_measures_book_and_chainlink_delays_after_a_jump(tmp_path):
    t1 = S * 1000 + 60_000  # one minute into the window
    market = [{"ctl": "market", "slug": f"btc-updown-5m-{S}",
               "market": {"slug": f"btc-updown-5m-{S}", "conditionId": "0xc", "clobTokenIds": json.dumps(["U", "D"]),
                          "outcomes": json.dumps(["Up", "Down"])}, "recv_ns": (t1 - 30_000) * 10**6}]
    market.append({"recv_ns": (t1 - 20_000) * 10**6, "raw": json.dumps(_book(t1 - 20_000, "0.49", "0.51"))})
    # 200 ms after the jump print: the ask at 0.51 is lifted, a new bid at 0.51 and ask at 0.53
    market.append({"recv_ns": (t1 + 750) * 10**6, "raw": json.dumps(_pc(t1 + 700, [
        ("0.51", "0", "SELL"), ("0.53", "100", "SELL"), ("0.51", "50", "BUY")]))})
    _write(tmp_path / "market.jsonl", market)

    def bn(ts, px, recv):
        return {"recv_ns": recv * 10**6, "src": "binance",
                "raw": json.dumps({"e": "aggTrade", "T": ts, "p": f"{px:.2f}", "q": "0.1"})}

    def cl(ts, px, recv):
        return {"recv_ns": recv * 10**6, "src": "gravia",
                "raw": json.dumps({"type": "price", "data": {"asset": "btc", "variant": "spot", "price": px,
                                                            "observed_at_ms": ts}})}
    prices = [bn(t1 - 5000, 50000, t1 - 4850), bn(t1, 50000, t1 + 150), bn(t1 + 500, 50030, t1 + 650),
              cl(t1 - 1000, 50000, t1 - 100), cl(t1 + 1200, 50020, t1 + 2100)]
    _write(tmp_path / "prices.jsonl", prices)

    mids, up_of = load_mids([tmp_path / "market.jsonl"])
    assert up_of == {"U": (S, S + 300)} and [m[1] for m in mids["U"]] == [500_000, 520_000]
    out = analyse(mids, up_of, load_prices([tmp_path / "prices.jsonl"]), jump_usd=20)
    assert out["jumps"] == 1 and out["jumps_with_live_window"] == 1
    assert out["book_delay_ms"]["p50"] == 200 and out["book_moved_by"]["250ms"] == 1.0
    assert out["book_moved_by"]["100ms"] == 0.0
    assert out["chainlink_observed_delay_ms"]["p50"] == 700
    assert out["chainlink_received_delay_ms"]["p50"] == 1600
    assert out["lead_print_received_delay_ms"]["p50"] == 150
