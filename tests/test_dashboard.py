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
