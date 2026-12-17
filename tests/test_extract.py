import csv
import json

from polysim.strategy.extract import extract


def test_extract_tables(tmp_path):
    run = tmp_path / "20261216-000738"
    run.mkdir()
    rows = [
        {"type": "bot_run", "mode": "paper", "bot_id": "f1s", "ts": 1, "strategy": "F", "params": {"usd": 20}},
        {"type": "features", "mode": "paper", "bot_id": "f1s", "ts": 2, "x": 1},
        {"type": "decision", "mode": "paper", "bot_id": "f1s", "ts": 3_600_001, "decision_id": None,
         "window": "w", "action": "hold", "reason": "no_signal"},
        {"type": "decision", "mode": "paper", "bot_id": "f1s", "ts": 3_600_500, "decision_id": None,
         "window": "w", "action": "hold", "reason": "no_signal"},
        {"type": "decision", "mode": "paper", "bot_id": "f1s", "ts": 3_601_000, "decision_id": "f1s-1",
         "window": "w", "action": "buy", "reason": "move", "move_bp": 12.5},
        {"type": "order_link", "mode": "paper", "bot_id": "f1s", "decision_id": "f1s-1", "status": "matched",
         "outcome": "Up", "amount": "20.00", "price": 0.72, "shares": "40", "send_ts": 3_601_000,
         "answer_ts": 3_601_180, "book_age_ms": 40},
        {"type": "fill", "mode": "paper", "bot_id": "f1s", "ts": 3_601_150, "asset": "U", "side": "BUY",
         "price_u": 500_000, "size_u": 40_000_000, "fee": "0.5", "liquidity": "taker", "order_id": "o1"},
        {"type": "window_end", "mode": "paper", "bot_id": "f1s", "ts": 3_700_000, "window": "w", "series": "5m",
         "winner": "Up", "shares_up": 40, "shares_down": 0, "cost": 20, "fees": 0.5, "payout": 40, "pnl": 19.5},
    ]
    (run / "telemetry.jsonl").write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows))
    out = tmp_path / "x"
    s = extract([str(run)], out)
    assert s == {"runs": 1, "windows": 1, "decisions": 1, "fills": 1, "hold_rows": 2, "gaps": 0}
    d = list(csv.DictReader(open(out / "decisions.csv")))[0]
    assert d["status"] == "matched" and d["wait_ms"] == "180" and json.loads(d["fields"])["move_bp"] == 12.5
    h = list(csv.DictReader(open(out / "holds.csv")))[0]
    assert h["reason"] == "no_signal" and h["n"] == "2" and h["hour"] == "3600"
    f = list(csv.DictReader(open(out / "fills.csv")))[0]
    assert float(f["price"]) == 0.5 and float(f["shares"]) == 40
    assert json.loads((out / "runs.json").read_text())["20261216-000738"]["f1s"]["params"] == {"usd": 20}
