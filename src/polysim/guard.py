"""Can anybody trade on Polymarket right now?

The exchange stands still now and then: for work on it (five times from 17 to 23 December 2026, 11 to 38 minutes each, one of them
announced nine minutes before), or because something broke (31 December, 11:28 to 11:43 PM in New York: the Polygon chain). It refuses
every order then, while its books stay where they were and the world moves on: to a bot they are full of bargains that nobody can have.
Right after a stop the books are thin and wild.

What shows it is that nobody trades. In the Bitcoin windows somebody does every second or so, day and night (docs/stops.md has the
numbers), so ``QUIET_MS`` without a single trade means that nobody can. ``Guard`` puts that together with the other signs: messages that
arrive late or not at all, orders of our own that are refused or answered slowly, and what the exchange announces. ``why`` is empty while
all is well; otherwise a bot starts nothing new, takes back the orders it has in the book and sells only while orders still go through
(``STILL_OPEN``).

The recorder hears every Bitcoin window and writes the answer down every two seconds (``Watch``), for the programs that don't hear them
(``GuardFile``). The fast bots do, so they have a ``Guard`` of their own, and only the announcements come from that file."""

from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

QUIET_MS = 15_000  # no trade in any Bitcoin window for so long: trading has stopped
AGAIN_MS = 30_000  # after that, others have to trade for so long before we do; so long do we wait after a refusal, too
STOP_MS = 30_000  # a pause this long is remembered as a stop: shorter ones just happen, about twice a day
LATE_MS = 3_000  # the newest message is older than this: what we see is the past (or from the future: our own clock is wrong)
SLOW_MS = 3_000  # the exchange took longer than this to answer an order of ours: as after a refusal
BEFORE_MS = 600_000  # nothing new so long before an announced stop: two whole 5-minute windows, whose bets are over by then
OUTAGE_MS = 3_600_000  # an outage that is still on the status page after this, without a stop in sight, doesn't concern trading

EXCHANGE = "data/exchange.json"  # where the recorder writes it down
EXCHANGE_HELP = "the recorder's file that says whether anybody can trade; without a fresh one the bots wait (empty: trade on regardless)"

STILL_OPEN = ("exchange_announced", "exchange_outage")  # orders still go through: nothing new then, but what a bot holds it may sell
WHY = {"exchange_unknown": "not known yet", "exchange_stopped": "nobody can trade", "exchange_starting": "trading has just begun again",
       "exchange_late": "its messages come late, or our clock is wrong", "exchange_refuses": "it refuses or delays our orders",
       "exchange_announced": "a stop is announced", "exchange_outage": "it reports an outage"}

log = logging.getLogger("polysim.guard")


@dataclass(frozen=True)
class Notice:
    """A stop the exchange announces or, with ``broken``, a major outage it reports. Times in ms."""

    name: str
    start: int
    end: int
    broken: bool = False


class Guard:
    def __init__(self) -> None:
        self.traded: int | None = None  # when somebody last traded, by the exchange's clock
        self.again = 0  # since when they have been trading without a stop
        self.until = 0  # until when the exchange asked us to wait
        self.locked = ""  # refused for a reason that waiting does not cure
        self.lost = 0  # when our own connection last dropped
        self.stops: list[tuple[int, int]] = []  # the last trade before each stop and the first one after it
        self.notices: tuple[Notice, ...] = ()

    # -------------------------------------------------------------- signs
    def trade(self, ts: int) -> None:
        """Somebody traded in a Bitcoin window."""
        last = self.traded
        if last is not None and ts <= last:
            return
        if last is None or last <= self.lost:  # the first we hear of: what was before, nobody knows
            self.again = ts
        elif ts - last >= QUIET_MS:
            self.again = ts
            if ts - last >= STOP_MS:
                # after a restart one trade slips through, then only resting orders count for two minutes: that is one stop
                same = self.stops and last - self.stops[-1][1] < AGAIN_MS
                self.stops.append((self.stops.pop()[0] if same else last, ts))
        self.traded = ts

    def cut(self, now: int) -> None:
        """Our own connection was lost: that nobody is heard to trade means nothing until it is back."""
        self.lost = now

    def refused(self, now: int, status: int, retry_after_s: float | None = None) -> None:
        """The exchange did not take an order, or gave no answer (``status`` 0). A refusal for the order itself (400) is none of these."""
        if status in (401, 403):  # not logged in, or not from here
            self.locked = f"HTTP {status}"
        elif status != 400 and status != 404:
            self.until = max(self.until, now + max(AGAIN_MS, int(1000 * (retry_after_s or 0))))

    def answered(self, now: int, wait_ms: float) -> None:
        if wait_ms > SLOW_MS:
            self.until = max(self.until, now + AGAIN_MS)

    # ------------------------------------------------------------ verdict
    def notice(self, now: int) -> Notice | None:
        """The announcement that counts now: one is done with once the stop it spoke of is over."""
        for n in self.notices:
            start = n.start - (0 if n.broken else BEFORE_MS)
            if start <= now < n.end and not any(a >= start for a, _ in self.stops):
                return n
        return None

    def why(self, now: int, heard: int | None = None) -> str:
        """Why not to trade now (a key of ``WHY``), or "". ``heard``: the exchange time of the newest message."""
        if self.locked:
            return "exchange_refuses"
        if self.traded is None or self.traded <= self.lost:
            return "exchange_unknown"
        if now - self.traded >= QUIET_MS:
            return "exchange_stopped"
        if heard is not None and abs(now - heard) > LATE_MS:
            return "exchange_late"
        if now < self.until:
            return "exchange_refuses"
        if now - self.again < AGAIN_MS:
            return "exchange_starting"
        n = self.notice(now)
        return "" if n is None else "exchange_outage" if n.broken else "exchange_announced"


# ------------------------------------------------------------ announcements
STATUS = "https://api.instatus.com/status/status.polymarket.com/v3/summary.json"  # what status.polymarket.com shows
ELSEWHERE = re.compile(r"perpetual|\bperps\b|no downtime", re.I)  # work that does not stop the prediction markets
HALTING = re.compile(r"(cancel|post)[- ]only|trading\b.{0,40}\b(paused|disabled|halted|stopped|unavailable)", re.I)


def ask_status(url: str = STATUS, timeout: float = 10.0) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "polysim"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def when(text: str) -> int:
    """ms of a time like 2026-12-31T04:23:11.000Z."""
    import datetime
    return int(datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)


def notices_of(summary: dict) -> tuple[Notice, ...]:
    """What the status page says about trading: announced work, and outages that stop it."""
    out, name = [], lambda x: str(x.get("name")).strip()
    for m in summary.get("activeMaintenances") or []:
        if not ELSEWHERE.search(name(m)):
            start = when(m["start"])
            out.append(Notice(name(m), start, start + int(float(m.get("duration") or 60) * 60_000)))
    for i in summary.get("activeIncidents") or []:
        said = f"{name(i)} {(i.get('lastUpdate') or {}).get('message')}"
        if (i.get("impact") == "MAJOROUTAGE" or HALTING.search(said)) and not ELSEWHERE.search(name(i)):
            start = when(i["started"])
            out.append(Notice(name(i), start, start + OUTAGE_MS, broken=True))
    return tuple(out)


# ------------------------------------------------------- for other programs
class Watch:
    """The recorder's side of the file: how things stand, the announcements and the last stops."""

    KEEP = 100

    def __init__(self, guard: Guard, path: Path, ask=ask_status) -> None:
        self.guard, self.path, self.ask = guard, path, ask
        self.since, self.was = 0, None
        before = (read(path) or {}).get("stops", [])
        guard.stops = [(a, b) for a, b, _ in before]
        self.names = {a: name for a, _, name in before}  # a stop's start -> the announcement it belonged to

    def look(self) -> None:
        """Asks the exchange's status page. What it said before counts on while it gives no answer."""
        try:
            self.guard.notices = notices_of(self.ask())
        except Exception as e:  # noqa: BLE001 - a page that is down or has changed must not stop the recorder
            log.warning("status page: %s: %s", type(e).__name__, str(e)[:200])

    def write(self, now: int) -> dict:
        g = self.guard
        why = g.why(now)
        if why != self.was:
            log.info("Polymarket: %s", WHY[why] if why else "open")
            self.was, self.since = why, now
        for a, b in g.stops[-3:]:
            if a not in self.names:
                self.names[a] = next((n.name for n in g.notices if n.start - BEFORE_MS <= b and a <= n.end), "")
        row = {"ts": now, "why": why, "since": self.since, "traded": g.traded, "notices": [asdict(n) for n in g.notices],
               "stops": [[a, b, self.names.get(a, "")] for a, b in g.stops[-self.KEEP:]]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(row))
        os.replace(tmp, self.path)
        return row


def read(path: Path | str) -> dict | None:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


class GuardFile:
    """``Guard.why`` for a program that does not hear the Bitcoin windows itself."""

    OLD_MS = 30_000  # the recorder has not written for so long: nobody knows

    def __init__(self, path: Path | str | None, clock=time.time) -> None:
        self.path, self.clock, self.was = path, clock, ""

    def why(self) -> str:
        if not self.path:
            return ""
        row = read(self.path)
        why = "exchange_unknown" if row is None or self.clock() * 1000 - row["ts"] > self.OLD_MS else row["why"]
        if why != self.was:
            log.info("Polymarket: %s", f"{WHY.get(why, why)}, the bots wait" if why else "open")
            self.was = why
        return why


def notices_in(path: Path | str) -> tuple[Notice, ...]:
    """The announcements in the recorder's file."""
    return tuple(Notice(**n) for n in (read(path) or {}).get("notices", []))


__all__ = ["EXCHANGE", "Guard", "GuardFile", "Notice", "STILL_OPEN", "WHY", "Watch", "notices_in", "notices_of", "read"]
