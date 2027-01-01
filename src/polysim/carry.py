"""What every bot owned when a paper run stopped, so that the next run goes on from there (``polysim-paper --carry``).

Until 26 December 2026 every restart gave all fast bots a fresh $1,000: a bot on its way to $2,000 fell back, one that had
lost everything came back to life, and a bot that bets a part of its balance could never show where that leads.

It is worked out from the run's own rows (``bot_run``, ``fill``, ``settlement``, ``correction``), so a run that crashed counts as well. They
are read from the copy the dashboard keeps beside the telemetry (a hundredth of its size) and from what the telemetry got
after that. Shares it still held count as what they cost: their result comes after the run and changes nothing any more."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Iterator

from .fastjson import loads

COPY = "dashboard-rows.jsonl"  # dashboard.Kept.NAME
KINDS = (b'"bot_run"', b'"fill"', b'"settlement"', b'"correction"')
RUNS_BACK = 5  # a bot that is not in the last run may have been out for a while; further back it starts afresh


def rows(run: Path) -> Iterator[dict]:
    """The run's rows that move money, in order."""
    src, pos, size = run / "telemetry.jsonl", 0, 0
    try:
        with open(run / COPY, "rb") as fh:
            first = fh.readline()
            head = loads(first)
            if head["dash_src_size"] <= src.stat().st_size:
                pos, size, at = head["dash_src_size"], head["size"], len(first)
    except (OSError, ValueError, KeyError, TypeError):  # no copy, or an old one: the telemetry has it all
        pos = 0
    if pos:
        with open(run / COPY, "rb") as fh:
            fh.seek(at)
            for line in fh:
                at += len(line)
                if at > size:
                    break
                if any(k in line for k in KINDS):
                    yield loads(line)
    with open(src, "rb") as fh:
        fh.seek(pos)
        for line in fh:
            if any(k in line for k in KINDS):
                try:
                    yield loads(line)
                except ValueError:  # cut off when the run was killed
                    continue


def owned(found: Iterable[dict]) -> dict[str, float]:
    """Bot -> dollars at the end of these rows."""
    has: dict[str, float] = {}
    cost: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0, 0.0])  # (bot, asset) -> money in, shares
    done = set()
    for r in found:
        t, bot = r.get("type"), r.get("bot_id")
        if t == "bot_run":
            has[bot] = start_of(r)
        elif t == "fill":
            sign, c = 1.0 if r["side"] == "BUY" else -1.0, cost[bot, r["asset"]]
            c[0] += sign * r["price_u"] * r["size_u"] / 1e12 + float(r.get("fee") or 0)
            c[1] += sign * r["size_u"] / 1e6
        elif t == "settlement" and (key := (bot, r["asset"])) not in done:
            done.add(key)
            has[bot] = has.get(bot, 1000.0) + float(r.get("payout") or 0) - cost.pop(key, [0.0])[0]
        elif t == "correction":  # dollars that were never real (docs/stops.md)
            has[bot] = has.get(bot, 1000.0) + r["usd"]
    for (bot, _), (usd, shares) in cost.items():
        if shares < 0.01 or usd < 0:  # sold, or more money out of it than went in: that much is made already
            has[bot] = has.get(bot, 1000.0) - usd
    return {b: round(max(x, 0.0), 2) for b, x in has.items()}


def start_of(row: dict) -> float:
    """What a bot started a run with, by its ``bot_run`` row (``deposit`` since 26 December 2026)."""
    d = row.get("deposit")
    return float(d if d is not None else (row.get("params") or {}).get("bankroll") or 1000.0)


def carried(out: Path, bots: Iterable[str]) -> dict[str, Decimal]:
    """What each of these bots goes on with. Bots that were in none of the last runs are left out."""
    todo, got = set(bots), {}
    runs = sorted((p for p in out.iterdir() if (p / "telemetry.jsonl").exists()), reverse=True) if out.is_dir() else []
    for run in runs[:RUNS_BACK]:
        if not todo:
            break
        has = owned(rows(run))
        for b in todo & has.keys():
            got[b] = Decimal(str(has[b]))
        todo -= has.keys()
    return got
