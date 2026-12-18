import csv
import gzip
import json

from polysim.fillalign import align, load_fills

UP, DN = "11", "22"
START = 1797250200


def test_align_reads_top_of_book_and_markouts(tmp_path):
    act = tmp_path / "a.csv"
    with open(act, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["timestamp", "slug", "type", "side", "outcome", "price", "size", "usdc_size", "token_id"])
        w.writerow([START + 10, f"btc-updown-5m-{START}", "TRADE", "BUY", "Up", "0.48", "10", "4.8", UP])
        w.writerow([START + 10, "eth-updown-5m-1", "TRADE", "BUY", "Up", "0.5", "10", "5", "99"])
    ms = START * 1000
    book = {"event_type": "book", "asset_id": UP, "market": "m", "timestamp": str(ms), "hash": "",
            "bids": [{"price": "0.48", "size": "100"}], "asks": [{"price": "0.52", "size": "100"}]}
    pc = {"event_type": "price_change", "market": "m", "timestamp": str(ms + 12_000), "price_changes": [
        {"asset_id": UP, "price": "0.55", "size": "50", "side": "BUY", "hash": "", "best_bid": "0.55",
         "best_ask": "0.57", "epoch": "e", "seq": 1},
        {"asset_id": UP, "price": "0.52", "size": "0", "side": "SELL", "hash": "", "best_bid": "0.55",
         "best_ask": "0.57", "epoch": "e", "seq": 2},
        {"asset_id": UP, "price": "0.57", "size": "10", "side": "SELL", "hash": "", "best_bid": "0.55",
         "best_ask": "0.57", "epoch": "e", "seq": 3}]}
    tail = {**book, "timestamp": str(ms + 400_000)}
    p = tmp_path / "market-x.jsonl.gz"
    with gzip.open(p, "wt") as fh:
        for i, m in enumerate([book, pc, tail]):
            fh.write(json.dumps({"recv_ns": (ms + i) * 1_000_000, "raw": json.dumps(m)}) + "\n")
    fills = load_fills(act)
    assert len(fills) == 1
    rows, summ = align(fills, [p])
    (r,) = rows
    assert r["bid"] == 0.48 and r["ask"] == 0.52 and r["where"] == "at bid"
    assert r["mid_1s"] == 0.50 and r["mid_5s"] == 0.56
    assert summ["5m all"]["markout_5s_c"] == 8.0


def test_prices_mode_marks_winner_and_moves(tmp_path):
    from polysim.fillalign import Spots, add_prices, price_summary

    act = tmp_path / "w.jsonl.gz"
    rows = [{"type": "TRADE", "timestamp": START - 60, "slug": f"btc-updown-5m-{START}", "side": "BUY",
             "outcome": "Up", "price": 0.5, "size": 10, "usdc_size": 5, "token_id": UP, "transaction_hash": "a"}]
    with gzip.open(act, "wt") as fh:
        fh.write(json.dumps({"src": "activity", "data": rows + rows}) + "\n")
    fills = load_fills(act)
    assert len(fills) == 1
    pr = tmp_path / "prices-x.jsonl.gz"
    t = START * 1000
    lines = [{"recv_ns": (t - 400_000 + i * 1000) * 1_000_000, "src": "binance",
              "raw": json.dumps({"e": "aggTrade", "T": t - 400_000 + i * 1000, "p": str(100000 + i), "q": "1"})}
             for i in range(400)]
    lines.append({"recv_ns": (t + 330_000) * 1_000_000, "src": "gamma",
                  "raw": json.dumps({"slug": f"btc-updown-5m-{START}", "priceToBeat": 100000, "finalPrice": 100050})})
    with gzip.open(pr, "wt") as fh:
        for x in lines:
            fh.write(json.dumps(x) + "\n")
    sp = Spots()
    sp.load([pr])
    rs, _ = align(fills, [])
    add_prices(rs, sp)
    (r,) = rs
    assert r["winner"] == "Up" and r["payout"] == 1.0 and r["bn_mv60_bp"] > 0 and r["ck_vs_k_bp"] is None
    s = price_summary(rs)
    assert s["5m pre-open"]["n"] == 1 and s["5m with 60s move"]["win"] == 1.0
