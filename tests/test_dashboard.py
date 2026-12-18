"""polysim-dashboard's P&L tracker on made-up telemetry rows."""

from polysim.dashboard import Tracker


def test_tracker_books_one_point_per_settled_window():
    t = Tracker()
    t.row({"type": "fill", "bot_id": "e1", "asset": "U", "side": "BUY", "price_u": 400_000, "size_u": 10_000_000,
           "fee": "0.12", "ts": 1})
    t.row({"type": "settlement", "bot_id": "e1", "market": "m1", "asset": "U", "payout": "10", "ts": 100})
    t.row({"type": "settlement", "bot_id": "e1", "market": "m1", "asset": "D", "payout": "0", "ts": 100})
    t.row({"type": "fill", "bot_id": "e1", "asset": "U2", "side": "BUY", "price_u": 500_000, "size_u": 10_000_000,
           "fee": "0", "ts": 200})
    t.row({"type": "settlement", "bot_id": "e1", "market": "m2", "asset": "U2", "payout": "0", "ts": 300})
    snap = t.snapshot()
    (b,) = snap["bots"]
    assert snap["series"]["e1"] == [(100, 5.88), (300, 0.88)]
    assert b["windows"] == 2 and b["pnl"] == 0.88 and b["max_drawdown"] == 5.0 and b["fills"] == 2


def test_tracker_series_follow_settlement_time_whatever_the_row_order():
    t = Tracker()
    for ts, pay in ((300, "0"), (100, "10")):
        t.row({"type": "fill", "bot_id": "a", "asset": f"U{ts}", "side": "BUY", "price_u": 500_000,
               "size_u": 10_000_000, "fee": "0", "ts": ts - 50})
        t.row({"type": "settlement", "bot_id": "a", "market": f"m{ts}", "asset": f"U{ts}", "payout": pay, "ts": ts})
        t.snapshot()  # a refresh between the two
    assert t.snapshot()["series"]["a"] == [(100, 5.0), (300, 0.0)]


def test_tracker_splits_trading_fees_and_maker_rebate_base():
    t = Tracker()
    t.row({"type": "fill", "bot_id": "m", "asset": "U", "side": "BUY", "liquidity": "maker", "price_u": 600_000,
           "size_u": 10_000_000, "fee": "0", "fee_equivalent": "0.3", "ts": 1})
    t.row({"type": "fill", "bot_id": "m", "asset": "U", "side": "BUY", "liquidity": "taker", "price_u": 500_000,
           "size_u": 10_000_000, "fee": "0.2", "ts": 2})
    t.row({"type": "settlement", "bot_id": "m", "market": "w", "asset": "U", "winner": True, "payout": "20", "ts": 9})
    (b,) = t.snapshot()["bots"]
    assert (b["pnl"], b["trading"], b["fees"], b["rebate_base"]) == (8.8, 9.0, 0.2, 0.3)
    assert (b["maker"], b["taker"], b["capital"]) == (1, 1, 11.2)
    (p,) = t.positions["m"]
    assert p[4:8] == [10.0, 10.0, 20.0, 0.55] and p[10] == 1.0 and p[11:] == [11.2, 9.0, 0.2, 8.8]


def test_thinning_keeps_peaks_and_troughs():
    from polysim.dashboard import thin
    pts = [(i, (i % 97) - (1000 if i == 1234 else 0) + (5000 if i == 777 else 0)) for i in range(5000)]
    t = thin(pts, 500)
    assert len(t) <= 503 and t[0] == pts[0] and t[-1] == pts[-1]
    assert max(y for _, y in t) == 5000 + 777 % 97 and min(y for _, y in t) == (1234 % 97) - 1000
    assert [x for x, _ in t] == sorted(x for x, _ in t)
