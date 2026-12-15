"""polysim-marketcal on a made-up window: Up at 0.80/0.82 a minute before
the end, Up wins."""

import json

from polysim.marketcal import collect, table

S = 1797256800


def test_marketcal_samples_the_book_at_checkpoints_and_scores_both_sides(tmp_path):
    end = (S + 300) * 1000
    rows = [{"ctl": "market", "slug": f"btc-updown-5m-{S}",
             "market": {"slug": f"btc-updown-5m-{S}", "conditionId": "0xc", "clobTokenIds": json.dumps(["U", "D"]),
                        "outcomes": json.dumps(["Up", "Down"])}, "recv_ns": S * 10**9}]

    def book(ts, bid, ask):
        return {"recv_ns": ts * 10**6, "raw": json.dumps({
            "event_type": "book", "asset_id": "U", "market": "0xc", "timestamp": str(ts),
            "bids": [{"price": bid, "size": "100"}], "asks": [{"price": ask, "size": "100"}]})}
    rows += [book(S * 1000 + 1000, "0.49", "0.51"), book(end - 70_000, "0.80", "0.82"),
             {"recv_ns": (end + 5000) * 10**6, "raw": json.dumps({
                 "event_type": "market_resolved", "market": "0xc", "assets_ids": ["U", "D"],
                 "winning_asset_id": "U", "timestamp": str(end + 5000)})}]
    p = tmp_path / "m.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    got = {r["secs_left"]: (r["up_bid"], r["up_ask"], r["winner"]) for r in collect([p])}
    assert got[60] == (0.80, 0.82, "Up") and got[90] == (0.49, 0.51, "Up") and got[5] == (0.80, 0.82, "Up")
    assert 600 not in got  # a 5m window has no 10-minute checkpoint
    t = table(collect([p]) * 2)  # merged twice: counted once
    b = t["bins"]["5m 30-60s"]
    assert b["0.80-0.90"]["n"] == 2 and b["0.80-0.90"]["win_rate"] == 1.0  # Up at 0.82 at 60 s and 30 s
    assert b["0.80-0.90"]["pnl_per_share"] == round(1 - 0.82 - 0.05 * 0.82 * 0.18, 4)
    assert b["0.20-0.30"]["win_rate"] == 0.0  # Down at 1 - 0.80
