"""Resting limit orders of the slow bots, on paper.

Far under the fair price nobody has to be fast: a bid lies there and waits for
somebody who sells in a hurry (``rest_buy``), and what the bot holds is offered
a little over the fair price (``rest_sell``). Makers pay no fee.

The orders are not in the real book, so a fill is worked out from what happens
around them, on the strict side:

- A real trade at a worse price than ours went through our order: it fills us
  first, up to its size. Trades at our own price serve everybody who was there
  before us first.
- An offer that appears at our bid or under it would have traded with us.
- An order needs ``delay_s`` to arrive and to leave. If the bot's own fair price
  moves past it before that, somebody faster takes all of it, unless there are
  better orders in front of it in the real book: those would be taken first.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

LATE = 0.005  # an order this far on the wrong side of the fair price is worth taking
MIN_SHARES = 5.0
SAME_MS = 50  # a trade can be printed on both tokens of its market, this far apart at most

Print = tuple[float, int, str, float, float]  # when we heard of it, exchange ms, token, price, shares
Key = tuple[str, bool, bool]  # bot, Yes, buy


@dataclass
class Rest:
    """One order. A change (``then``: from when, price, shares; price 0 is a cancel) counts once it has arrived."""

    price: float = 0.0
    shares: float = 0.0
    ahead: float = 0.0  # shares that lay at our price before us
    then: tuple[float, float, float] | None = None
    hit_at: float = -math.inf

    def arrive(self, now: float, there: Callable[[float], float]) -> None:
        if self.then and now >= self.then[0]:
            _, self.price, self.shares = self.then
            self.ahead, self.then = there(self.price), None


@dataclass(frozen=True)
class Hit:
    slug: str
    bot_id: str
    yes: bool
    buy: bool
    price: float
    shares: float
    cause: str  # "through", "queue", "crossed", "late"


def moves(old: float, new: float, buy: bool) -> bool:
    """Away from the fair price at once, towards it only by two cents or more: fewer messages, and the place in the queue is kept."""
    return new != old and (not old or not new or (new < old) == buy or abs(new - old) > 0.015)


class Desk:
    """The resting orders of all bots, by market."""

    def __init__(self, delay_s: float) -> None:
        self.delay_s = delay_s
        self.orders: dict[str, dict[Key, Rest]] = {}
        self.changes: dict[str, int] = {}  # bot -> orders sent or cancelled so far
        self.printed: dict[tuple[str, float, float], tuple[int, str]] = {}  # market, price of Yes, size -> exchange ms, token

    def clear(self) -> None:
        self.orders.clear()

    def traded(self, prints: Iterable[Print], tokens: dict[str, tuple[str, bool]], there) -> list[Hit]:
        """What the trades since the last look did to the orders. ``tokens``: token -> market, Yes; ``there(slug, yes, buy, price)``:
        the shares in the real book at a price."""
        out = []
        for at, ms, token, price, size in prints:
            slug, yes = tokens.get(token, ("", True))
            if slug not in self.orders:
                continue
            of_yes = round(price if yes else 1.0 - price, 6)
            twin = self.printed.get((slug, of_yes, size))
            self.printed[slug, of_yes, size] = (ms, token)
            if twin and twin[1] != token and abs(ms - twin[0]) <= SAME_MS:
                continue
            reached = []
            for (bot_id, o_yes, buy), r in self.orders[slug].items():
                r.arrive(at, lambda p: there(slug, o_yes, buy, p))
                worse = (r.price - (of_yes if o_yes else 1.0 - of_yes)) * (1 if buy else -1)  # the trade's price, next to ours
                if r.price and worse > -1e-6:
                    reached.append((worse, bot_id, o_yes, buy, r))
            left: dict[str, float] = {}  # bot -> what it has not taken yet: a trade meets a bot's best order first
            for worse, bot_id, o_yes, buy, r in sorted(reached, key=lambda x: -x[0]):
                n = left.get(bot_id, size)
                if worse <= 1e-6:
                    first = min(n, r.ahead)
                    r.ahead, n = r.ahead - first, n - first
                got = self._take(slug, bot_id, o_yes, buy, r, n, at, "through" if worse > 1e-6 else "queue")
                left[bot_id] = n - sum(h.shares for h in got)
                out += got
        if len(self.printed) > 5000:
            self.printed.clear()
        return out

    def passed(self, now: float, slug: str, fair: Callable[[str], float], best: Callable[[bool, bool], tuple[float, float] | None],
               offered: Callable[[str, bool, bool], tuple[float, float] | None], there) -> list[Hit]:
        """Orders of one market that the real book or the fair price has moved past. ``best(yes, buy)``: the best price and size on the order's
        own side of the book; ``offered(bot, yes, buy)``: the best one that it could trade with and that its bot has not had yet.
        ``fair(bot)`` is the price the bot itself goes by. Against another one, a bid near the market's price looks late all the time and is
        "taken" where nobody sells (so it was until 22 December 2026)."""
        out = []
        for (bot_id, yes, buy), r in self.orders.get(slug, {}).items():
            r.arrive(now, lambda p: there(slug, yes, buy, p))
            if not r.price:
                continue
            sign, f = (1 if buy else -1), (fair(bot_id) if yes else 1.0 - fair(bot_id))
            front, other = best(yes, buy), offered(bot_id, yes, buy)
            if (r.price - f) * sign > LATE and not (front and (front[0] - r.price) * sign > 1e-6):
                out += self._take(slug, bot_id, yes, buy, r, r.shares, now, "late")
            elif other and (r.price - other[0]) * sign > -1e-6:
                out += self._take(slug, bot_id, yes, buy, r, other[1], now, "crossed")
                r.shares = 0.0  # the offer stays in the real book: it must not trade with us again
        return out

    def _take(self, slug: str, bot_id: str, yes: bool, buy: bool, r: Rest, size: float, at: float, cause: str) -> list[Hit]:
        take = math.floor(min(size, r.shares) * 100 + 1e-6) / 100
        if take <= 0:
            return []
        r.shares, r.hit_at = r.shares - take, at
        if r.then:  # a change under way cannot bring back what is sold
            r.then = (*r.then[:2], min(r.then[2], r.shares))
        return [Hit(slug, bot_id, yes, buy, r.price, take, cause)]

    def place(self, now: float, bot_id: str, slug: str, want: dict[tuple[bool, bool], tuple[float, float]], again_s: float) -> None:
        """Move one bot's orders in one market to ``want``: (Yes, buy) -> price, shares. A bid that was hit is made whole ``again_s`` later."""
        have = self.orders.setdefault(slug, {})
        for side in {(y, b) for i, y, b in have if i == bot_id} | want.keys():
            r = have.setdefault((bot_id, *side), Rest())
            if r.then:
                continue
            price, shares = want.get(side, (0.0, 0.0))
            if side[1] and now - r.hit_at < again_s:
                shares = min(shares, r.shares)
            if shares < MIN_SHARES:
                price = shares = 0.0
            if moves(r.price, price, side[1]) or price and shares > r.shares + 1:
                r.then = (now + self.delay_s, price, shares)
                self.changes[bot_id] = self.changes.get(bot_id, 0) + 1

    def keep(self, slugs: Iterable[str]) -> None:
        """Forget the markets that are not traded any more."""
        for k in self.orders.keys() - set(slugs):
            del self.orders[k]


__all__ = ["Desk", "Hit", "Rest", "moves"]
