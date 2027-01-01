"""Balances that go on through a restart of the paper bots (polysim.carry)."""
import json
from decimal import Decimal

from polysim.carry import carried, owned, rows


def fill(bot, asset, side, price, shares, fee=0.0):
    return {"type": "fill", "bot_id": bot, "asset": asset, "side": side, "price_u": int(price * 1e6), "size_u": int(shares * 1e6), "fee": str(fee)}


def settled(bot, asset, payout):
    return {"type": "settlement", "bot_id": bot, "asset": asset, "payout": str(payout)}


def test_what_a_bot_owns_counts_open_shares_at_their_cost():
    run = lambda bot, **more: {"type": "bot_run", "bot_id": bot, "params": {"bankroll": 1000.0}, **more}
    got = owned([run("won"), run("holds", deposit=700.0), run("sold"), run("part"), run("idle", deposit=0.0),
                 fill("won", "u", "BUY", 0.5, 100, 1), settled("won", "u", 100), settled("won", "u", 100),  # told twice, paid once
                 fill("holds", "u", "BUY", 0.9, 100, 0.5),
                 fill("sold", "u", "BUY", 0.5, 100), fill("sold", "u", "SELL", 0.4, 100, 0.2),  # sold, its market still open
                 fill("part", "u", "BUY", 0.5, 100), fill("part", "u", "SELL", 0.8, 80),  # $14 are made whatever the rest does
                 {"type": "correction", "bot_id": "won", "usd": -9.0}, {"type": "correction", "bot_id": "idle", "usd": -3.0}])
    assert got == {"won": 1040.0, "holds": 700.0, "sold": 989.8, "part": 1014.0, "idle": 0.0}


def test_the_next_run_goes_on_from_the_newest_run_that_knew_the_bot(tmp_path):
    def write(name, found, copied=None):
        run = tmp_path / name
        run.mkdir()
        lines = [json.dumps(r) + "\n" for r in found]
        (run / "telemetry.jsonl").write_text("".join(lines) + '{"type": "fill", "bot_id": "a", "si')  # killed while it wrote
        if copied is not None:  # the dashboard's copy: the first rows of the telemetry, and one row that is not safe yet
            body, head = "".join(lines[:copied]), {"dash_src_size": sum(map(len, lines[:copied]))}
            first = json.dumps(head | {"size": 400 + len(body)}).ljust(399) + "\n"
            (run / "dashboard-rows.jsonl").write_text(first + body + lines[copied])
        return run

    start = lambda bot, usd: {"type": "bot_run", "bot_id": bot, "deposit": usd}
    write("20261220-000000", [start("a", 5.0), start("old", 500.0)])
    trade = [fill("a", "x", "BUY", 0.5, 100), settled("a", "x", 100), fill("a", "y", "BUY", 0.5, 100), settled("a", "y", 0)]
    run = write("20261221-000000", [start("a", 1000.0), start("b", 300.0), *trade], copied=4)
    assert owned(rows(run)) == {"a": 1000.0, "b": 300.0}
    (run / "dashboard-rows.jsonl").write_text("nonsense")
    assert owned(rows(run)) == {"a": 1000.0, "b": 300.0}
    (tmp_path / "20261222-000000").mkdir()  # a run that never began
    assert carried(tmp_path, ["a", "b", "old", "new"]) == {"a": Decimal("1000.0"), "b": Decimal("300.0"), "old": Decimal("500.0")}
    assert carried(tmp_path / "none", ["a"]) == {}
