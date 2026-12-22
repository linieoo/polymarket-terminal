"""Parsing market-channel frames (formats from the Market Channel reference)."""

import json

from polysim.events import ASK, BID, BookSnapshot, LevelUpdate, MarketResolved, TickSizeChange, TradePrint
from polysim.feed import SeqCursor, parse_raw, read_archive
from polysim.recorder import market_from_gamma, window_starts
from polysim.units import to_u

BOOK = {"event_type": "book", "asset_id": "A", "market": "0xc", "timestamp": "1797250000000", "hash": "0x1",
        "bids": [{"price": "0.48", "size": "30"}], "asks": [{"price": "0.52", "size": "25"}]}
PC = {"event_type": "price_change", "market": "0xc", "timestamp": "1797250001450", "price_changes": [
    {"asset_id": "A", "price": "0.50", "size": "150", "side": "BUY", "hash": "h", "epoch": "e1", "seq": 42},
    {"asset_id": "B", "price": "0.50", "size": "150", "side": "SELL", "hash": "h", "epoch": "e1", "seq": 42}]}
LTP = {"event_type": "last_trade_price", "asset_id": "A", "market": "0xc", "price": "0.456",
       "size": "219.217767", "fee_rate_bps": "0", "side": "BUY", "timestamp": "1797250001500"}


def test_parse_each_message_type():
    (b,) = parse_raw(json.dumps(BOOK), recv_ns=5, ingest=1)
    assert isinstance(b, BookSnapshot) and b.ts == 1797250000000 and b.bids == [(to_u("0.48"), to_u("30"))]
    assert b.epoch is None  # the subscribe snapshot is unsequenced
    up, down = parse_raw(json.dumps(PC))
    assert isinstance(up, LevelUpdate) and up.side == BID and up.seq == 42 and up.epoch == "e1"
    assert down.asset == "B" and down.side == ASK
    (t,) = parse_raw(json.dumps(LTP))
    assert isinstance(t, TradePrint) and t.size_u == 219_217_767 and t.price_u == 456_000
    (k,) = parse_raw(json.dumps({"event_type": "tick_size_change", "asset_id": "A", "market": "0xc",
                                 "old_tick_size": "0.01", "new_tick_size": "0.001", "timestamp": "1"}))
    assert isinstance(k, TickSizeChange) and k.new_tick_u == 1000
    (r,) = parse_raw(json.dumps({"event_type": "market_resolved", "id": "1", "market": "0xc", "assets_ids": ["A", "B"],
                                 "winning_asset_id": "A", "winning_outcome": "Up", "timestamp": "2"}))
    assert isinstance(r, MarketResolved) and r.winning_asset == "A"
    assert parse_raw("PONG") == []
    assert len(parse_raw(json.dumps([BOOK, BOOK]))) == 2  # frames can be arrays


def test_seq_cursor_follows_the_sync_rules():
    c = SeqCursor()
    assert c.on_message(BOOK) == set()  # unsequenced baseline
    assert c.on_message(PC) == set()  # adopts (e1, 42)
    nxt = json.loads(json.dumps(PC))
    for e in nxt["price_changes"]:
        e["seq"] = 43
    assert c.on_message(nxt) == set()
    gap = json.loads(json.dumps(PC))
    for e in gap["price_changes"]:
        e["seq"] = 45
    assert c.on_message(gap) == {"A"}  # B has no book yet, so it is dropped
    assert c.on_message(gap) == set()  # resyncing: drop until the book arrives
    c.on_message({**BOOK, "epoch": "e1", "seq": 50})
    assert "A" not in c.resyncing


def test_read_archive_skips_control_lines(tmp_path):
    p = tmp_path / "market-20261213-10.jsonl"
    lines = [{"recv_ns": 1, "ingest": 1, "ctl": "connected", "conn": 1},
             {"recv_ns": 2, "ingest": 2, "conn": 1, "raw": json.dumps(BOOK)},
             {"recv_ns": 3, "ingest": 3, "conn": 1, "raw": json.dumps(LTP)}]
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    evs = list(read_archive([p]))
    assert [type(e).__name__ for e in evs] == ["BookSnapshot", "TradePrint"]
    assert evs[1].recv_ns == 3 and evs[1].ingest == 2  # renumbered in read order


def test_gamma_market_and_windows():
    m = {"slug": "btc-updown-5m-1797156600", "conditionId": "0xabc",
         "clobTokenIds": "[\"111\", \"222\"]", "outcomes": "[\"Up\", \"Down\"]"}
    tm = market_from_gamma(m, 1797156600, 300)
    assert tm.assets == ("111", "222") and tm.outcomes == ("Up", "Down") and tm.end_s == 1797156900
    assert window_starts(1797156899.5, 300) == [1797156600, 1797156900]
    assert window_starts(1797156000, 900, ahead=2) == [1797156000, 1797156900, 1797157800]


def test_finished_hour_is_gzipped_and_still_readable(tmp_path):
    from polysim.recorder import compress
    p = tmp_path / "market-20261213-09.jsonl"
    p.write_text(json.dumps({"recv_ns": 1, "ingest": 1, "conn": 1, "raw": json.dumps(LTP)}) + "\n")
    compress(p)
    assert not p.exists()
    (ev,) = list(read_archive([tmp_path / "market-20261213-09.jsonl.gz"]))
    assert ev.size_u == 219_217_767


def test_only_one_recorder_per_folder(tmp_path):
    from polysim.recorder import take_lock
    first = take_lock(tmp_path)
    assert first is not None
    assert take_lock(tmp_path) is None  # a second recorder is refused
    first.close()
    assert take_lock(tmp_path) is not None


def test_archive_writes_gzip_on_a_thread_and_survives_truncation(tmp_path):
    import gzip
    from polysim.recorder import Archive, compress
    seen = []
    a = Archive(tmp_path, on_frame=lambda text, ns: seen.append(text))
    a.write({"ctl": "connected", "conn": 1})
    for _ in range(3):
        a.frame(1, json.dumps(LTP))
    a.close()
    (gz,) = list(tmp_path.glob("market-*.jsonl.gz"))
    assert len(list(read_archive([gz]))) == 3 and len(seen) == 3
    # a crash mid-write leaves a truncated gzip: read what is there
    data = gz.read_bytes()
    gz.write_bytes(data[:-10])
    assert len(list(read_archive([gz]))) <= 3
    # packing an old plain file of the same hour never overwrites the live .gz
    plain = gz.with_name(gz.name[:-3])
    plain.write_text(json.dumps({"raw": json.dumps(LTP)}) + "\n")
    out = compress(plain)
    assert out != gz and out.name.endswith("-0.jsonl.gz") and sorted([out, gz])[0] == out
    assert len(list(read_archive([out]))) == 1
    with gzip.open(out, "rt") as fh:
        assert fh.read().count("\n") == 1


def test_feed_report_pairs_trades_and_times_the_book_after(tmp_path):
    from polysim.feedreport import feed_report
    m = {"slug": "btc-updown-5m-1", "clobTokenIds": "[\"A\", \"B\"]"}
    up = {**LTP, "asset_id": "A", "price": "0.60", "size": "10", "timestamp": "1000"}
    down = {**LTP, "asset_id": "B", "price": "0.40", "size": "10", "timestamp": "1001"}
    book = {**BOOK, "asset_id": "A", "timestamp": "1003", "epoch": "e", "seq": 5}
    pc6 = {**PC, "timestamp": "1004", "price_changes": [{**PC["price_changes"][0], "epoch": "e", "seq": 6}]}
    pc9 = {**PC, "timestamp": "1005", "price_changes": [{**PC["price_changes"][0], "epoch": "e", "seq": 9}]}
    lines = [{"ctl": "market", "slug": m["slug"], "market": m}] + [
        {"recv_ns": (1000 + 50 + i) * 1_000_000, "conn": 1, "raw": json.dumps(x)}
        for i, x in enumerate([up, down, book, pc6, pc9])]
    p = tmp_path / "market-x.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    r = feed_report([p])
    assert r["trades_printed_on_both_tokens"]["paired"] == 2
    assert r["book_after_trade"]["exchange_ms"]["p50"] == 3
    assert r["sequencing"]["gaps"] == 1 and r["sequencing"]["applied"] == 2
    assert r["feed_lag_ms"]["p50"] == 49


def test_feed_report_histogram_percentiles():
    from polysim.feedreport import _Hist, _dist
    xs = [float(i) for i in range(1, 101)] + [2500.4]
    h = _Hist()
    for x in xs:
        h.add(x)
    d = h.dist()
    assert d == {**_dist(xs), "p50": d["p50"]} and abs(d["p50"] - _dist(xs)["p50"]) <= 1
    assert h.over(250) == 1 and h.n == 101


def test_to_u_fast_path_matches_decimal():
    from decimal import Decimal

    from polysim.units import D_MICRO, to_u
    for v in ("0", "0.5", "0.52", "100", "33343.4", "0.000001", "0.0000005", "1.1234567", "12.", "-0.5", "1e-3",
              ".5", "5.00", "007.10", " 1.0", 3, 0.25, Decimal("0.33")) * 2:  # twice: from the cache too
        assert to_u(v) == int((Decimal(str(v)) * D_MICRO).to_integral_value()), v


def test_window_starts_follow_new_york():
    from polysim.windows import slug_window, window_start

    assert window_start(1797890400 + 3599, 3600) == 1797890400
    # 4-hour windows start at 0, 4, 8 ... o'clock in New York: 05:00 UTC in winter, 04:00 UTC in summer
    assert window_start(1797890400, 14400) == 1797886800  # 21 Dec 2026 22:00 UTC -> 21:00
    assert window_start(1783000000, 14400) % 14400 == 0  # July
    assert window_starts(1797890400, 14400) == [1797886800, 1797901200]
    assert slug_window("btc-updown-4h-1797886800") == (1797886800, 14400)
    assert slug_window("btc-updown-15m-1797886800") == (1797886800, 900)
    assert slug_window("bitcoin-above-80k-on-december-22") is None
