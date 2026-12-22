"""What a fill was worth a few seconds later (polysim.marks) and its column on the dashboard."""

import json

from polysim.dashboard import PAGE, Follower, Tracker, merged
from polysim.events import BookSnapshot
from polysim.marks import AFTER_S, BEFORE, Marks, main, worth
from polysim.runner import LocalBook

START = 1797871500
SLUG = f"btc-updown-5m-{START}"


class Exchange:
    def __init__(self):
        self.rows, self.told = [], []

    def listen(self, fn):
        self.told.append(fn)

    def _emit(self, rtype, **fields):
        self.rows.append({"type": rtype, **fields})


def fill(ts, side="BUY", price=0.60, fee="0.12"):
    return {"type": "fill", "bot_id": "a1", "asset": "U", "trade_id": f"t{ts}", "ts": ts, "side": side, "liquidity": "taker",
            "price_u": round(price * 1e6), "size_u": 10_000_000, "fee": fee, "cause": "x"}


def book(bid, ask):
    b = LocalBook()
    b.apply(BookSnapshot(asset="U", ts=1, bids=[(round(bid * 1e6), 10**6)] if bid else [], asks=[(round(ask * 1e6), 10**6)] if ask else []))
    return b


def test_worth_is_the_middle_or_the_side_that_is_left():
    assert worth(590_000, 610_000) == 0.6 and worth(934_000, 935_000) == 0.9345
    assert worth(990_000, None) == 0.99 and worth(None, 10_000) == 0.01
    assert worth(None, None) is None and worth(400_000, 480_000) is None


def test_every_fill_is_followed_for_half_a_minute_but_not_past_the_end():
    ex, books = Exchange(), {"U": book(0.59, 0.61)}
    m = Marks(ex, books, {"U": SLUG})
    t = START * 1000 + 100_000
    ex.told[0](fill(t))
    ex.told[0]({"type": "order_live", "bot_id": "a1"})
    assert m.next == t + 1000
    m.look(t + 1010)
    books["U"] = book(0.62, 0.64)
    m.look(t + 5000)
    m.look(t + 14_999)
    assert not ex.rows and m.next == t + 15_000
    books["U"] = book(0.70, None)
    m.look(t + 40_000)  # the feed was quiet: both are due
    (row,) = ex.rows
    assert row["type"] == "mark" and row["worth"] == [0.6, 0.63, 0.7, 0.7] and row["trade_id"] == f"t{t}" and "cause" not in row
    assert m.next > 10**15
    ex.told[0](fill(START * 1000 + 290_000))
    m.look(START * 1000 + 400_000)
    assert ex.rows[1]["worth"] == [0.7, 0.7, None, None]


def test_the_column_adds_up_buys_and_sales_over_restarts():
    runs = [Tracker(), Tracker()]
    runs[0].row({**fill(1), "type": "mark", "worth": [0.6, 0.63, None, None]})  # 10 x (0.63 - 0.60) - 0.12 = +0.18
    runs[1].row({**fill(2, "SELL"), "type": "mark", "worth": [0.6, 0.65, None, None]})  # 10 x (0.60 - 0.65) - 0.12 = -0.62
    for t in runs:
        t.row(fill(1))
    (b,) = merged(runs).snapshot()["bots"]
    assert b["later"] == -2.2 and b["marks"] == [[2, -1.2], [2, -2.2], [0, None], [0, None]]
    t = Tracker()
    t.row(fill(1))
    assert t.snapshot()["bots"][0]["later"] is None
    assert f"const AFTER={json.dumps(AFTER_S).replace(' ', '')}" in PAGE


def test_older_runs_are_added_up_from_the_books_in_their_telemetry(tmp_path):
    t = START * 1000 + 100_000
    sec = lambda s, bid: [{"type": "features", "mode": "paper", "bot_id": bot, "window": SLUG, "ts": t + 1000 * s + 30, "up_bids": [[bid, 5]],
                           "up_asks": [[round(bid + 0.02, 2), 5]], "down_bids": [], "down_asks": [[0.4, 5]]} for bot in ("a1", "s1")]
    rows = [{"type": "order_link", "mode": "paper", "window": SLUG, "token": "U", "outcome": "Up", "order_id": "o"},
            *sec(0, 0.5), {**fill(t), "mode": "paper"}, *sec(1, 0.59), *sec(5, 0.62), *sec(15, 0.5)]
    old, new, now = (tmp_path / x for x in ("20261217-161250", "20261222-171500", "20261223-080000"))
    for d, x in ((old, rows), (now, []), (new, [{"type": "mark", "mode": "paper", **{k: v for k, v in fill(t).items() if k != "type"}, "worth": [0.6] * 4}])):
        d.mkdir()
        (d / "telemetry.jsonl").write_text("".join(json.dumps({"type": r["type"], **r}) + "\n" for r in x))
    main([str(tmp_path), "--since", "2026"])
    assert json.loads((tmp_path / BEFORE).read_text()) == {
        "a1": [[1, 10.0, -0.12], [1, 10.0, 0.18], [1, 10.0, -1.02], [0, 0.0, 0.0]]}
    f = Follower(tmp_path, None)
    for run in f._runs():
        f._read(run)
    f._read_before()
    (b,) = f._merged().snapshot()["bots"]
    assert b["marks"][0] == [2, -1.2] and b["later"] == 0.3
