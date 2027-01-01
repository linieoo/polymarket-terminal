"""Trades that could not have happened are taken back without touching what was written (polysim.undo)."""
import json

from dataclasses import asdict, dataclass, field

from polysim.carry import owned
from polysim.desk import Desk
from polysim.slow import Market, SlowBot, SlowPaper
from polysim.undo import main, undo

WHY = "nobody could trade on Polymarket"
STOP = (1_000, 2_000)


def fill(n, bot, asset, side, price, shares, ts, fee=0.0):
    return {"type": "fill", "trade_id": f"s-{n}", "order_id": f"slow-{n}", "bot_id": bot, "asset": asset, "side": side, "price_u": round(price * 1e6),
            "size_u": round(shares * 1e6), "fee": str(fee), "ts": ts, "source": "book", "liquidity": "taker"}


def settled(bot, asset, won, payout, ts=3_000):
    return {"type": "settlement", "bot_id": bot, "asset": asset, "winner": won, "payout": str(payout), "ts": ts}


def fixes(new):
    return {r["bot_id"]: r["usd"] for r in new if r["type"] == "correction"}


def test_what_unreal_trades_made_or_lost_goes_back_as_money():
    rows = [fill(1, "won", "a", "BUY", 0.5, 10, 500), fill(2, "won", "a", "BUY", 0.5, 20, 1_500, 0.1), settled("won", "a", True, 30),
            fill(3, "lost", "b", "BUY", 0.5, 20, 1_500, 0.1), settled("lost", "b", False, 0),
            fill(4, "sold", "c", "BUY", 0.5, 20, 500), fill(5, "sold", "c", "SELL", 0.7, 20, 1_600, 0.2), settled("sold", "c", True, 0),  # held, they pay 20
            fill(6, "fine", "a", "BUY", 0.5, 10, 2_500), settled("fine", "a", True, 10)]
    new = undo(rows, *STOP, WHY, 9_000)
    assert fixes(new) == {"won": -9.9, "lost": 10.1, "sold": 6.2}
    assert [r["type"] for r in new] == ["correction"] * 3 and new[0]["why"] == f"1 trade taken back: {WHY}" and new[0]["ts"] == 9_000
    assert undo(rows + new, *STOP, WHY, 9_500) == []  # once is enough


def test_shares_of_an_open_market_are_given_back_at_their_price():
    rows = [fill(7, "x", "a", "BUY", 0.5, 10, 500), fill(8, "x", "a", "BUY", 0.6, 20, 1_500, 0.2), fill(9, "x", "b", "SELL", 0.4, 5, 1_600, 0.1)]
    rows.insert(0, fill(6, "x", "b", "BUY", 0.3, 5, 400))
    new = undo(rows, *STOP, WHY, 9_000)
    assert [(r["type"], r.get("asset"), r.get("side"), r.get("size_u"), r.get("price_u"), r.get("trade_id")) for r in new[:2]] == [
        ("fill", "b", "BUY", 5_000_000, 380_000, "s-10"), ("fill", "a", "SELL", 20_000_000, 610_000, "s-11")]
    assert all(r["source"] == "void" and r["fee"] == "0" for r in new[:2])
    assert fixes(new) == {"x": 0.0} and new[2]["undoes"] == ["slow-9", "slow-8"]  # the money went back with the shares; the row says why
    assert undo(rows + new, *STOP, WHY, 9_500) == []


def test_what_was_sold_since_is_money_and_the_rest_is_shares():
    rows = [fill(1, "x", "a", "BUY", 0.5, 20, 1_500), fill(2, "x", "a", "SELL", 0.8, 15, 2_500)]  # 15 shares it would not have had to sell
    new = undo(rows, *STOP, WHY, 9_000)
    assert [(r.get("side"), r.get("size_u")) for r in new] == [("SELL", 5_000_000), (None, None)]
    assert fixes(new) == {"x": -4.5}


@dataclass
class Question:
    slug: str
    condition: str
    yes: str
    no: str


@dataclass
class Bot:
    bot_id: str
    cash: float = 1000.0
    held: dict = field(default_factory=dict)
    buys: dict = field(default_factory=dict)
    p: dict = field(default_factory=dict)


class Service(Desk):
    market = Question


def test_the_bots_go_on_as_if_the_trades_had_never_been(tmp_path, capsys):
    for name, info, bot, service, count in (("v", Market("s", "c", "s", "btc", 1.0, 2.0, 9e9, "a", "b", 0.0), SlowBot.make("v"), SlowPaper, lambda b: b.traded["s"][0]),
                                            ("q", Question("s", "c", "a", "b"), Bot("q"), Service, lambda b: b.buys["a"][0])):
        row = lambda *a: fill(*a) | {"market_info": asdict(info), "market": "c", "slug": "s"}
        path = tmp_path / name / "telemetry.jsonl"
        path.parent.mkdir()
        path.write_text("".join(json.dumps(r) + "\n" for r in [row(1, name, "a", "BUY", 0.5, 10, 500), row(2, name, "a", "BUY", 0.6, 20, 1_500)]) + '{"cut o')
        before = path.read_text()
        main([str(path), "1000", "2000", WHY])
        assert path.read_text() == before and "gives back 20 shares at 0.6000 (s)" in capsys.readouterr().out  # so far it has only said so
        main([str(path), "1000", "2000", WHY, "--write"])
        run = service(path.parent, [bot])
        assert bot.cash == 995.0 and [round(x.shares, 6) for x in bot.held.values()] == [10.0] and count(bot) == 1 and run.n == 3


def test_a_fast_bot_is_carried_over_without_them():
    f = lambda *a: fill(*a) | {"source": "real"}
    rows = [{"type": "bot_run", "bot_id": "h", "deposit": 100.0}, f(1, "h", "a", "BUY", 0.5, 80, 1_500, 0.2), settled("h", "a", True, 80)]
    assert owned(rows) == {"h": 139.8} and owned(rows + undo(rows, *STOP, WHY, 9_000)) == {"h": 100.0}
