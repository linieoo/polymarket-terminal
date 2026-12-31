"""What a paper bot took from the real books stays taken.

A paper trade leaves the real order where it is, and a bot that looks again half a second later would take it once more (v26 sold 150
shares into a bid for five that way, on 29 December 2026). So every bot remembers what it had: that much is hidden from it until the
real order shrinks or goes away; what others add is new. The fast bots' simulator does the same (``race.Depletion``)."""

from __future__ import annotations

from dataclasses import dataclass, field

Levels = list[tuple[float, float]]  # price, shares, best first


@dataclass
class Once:
    """A bot that takes each real order only once. It has ``held``, the tokens it holds.

    Every order stands in the books of both tokens: who pays 40c for Yes offers No at 60c. So all of it is noted as offers."""

    had: dict[str, dict[float, float]] = field(default_factory=dict, kw_only=True)  # token -> price -> shares it has taken of what is offered there

    def left(self, m, yes: bool, buy: bool, levels: Levels) -> Levels:
        """What it can still take: ``levels`` are the offers of this side of market ``m`` if it wants to ``buy``, else the bids for it."""
        token = m.yes if yes == buy else m.no
        if buy and token in self.held and token not in self.had:
            self.had[token] = {round(p, 6): n for p, n in levels}  # nothing noted: the program was restarted, so all of it may be ours already
        if not levels or not self.had.get(token):
            return levels
        sizes = {_offered(p, buy): n for p, n in levels}
        had = self.had[token] = _still(self.had[token], sizes)
        return [(p, rest) for p, n in levels if (rest := n - had.get(_offered(p, buy), 0.0)) > 0.01]

    def take(self, m, yes: bool, buy: bool, levels: Levels, shares: float) -> None:
        """Remember which of the ``levels`` these shares came from."""
        had = self.had.setdefault(m.yes if yes == buy else m.no, {})
        for price, size in levels:
            if shares <= 1e-9:
                break
            at = _offered(price, buy)
            had[at] = had.get(at, 0.0) + min(size, shares)
            shares -= size

    def watch(self, books: dict) -> None:
        """Newer books: what has gone from them since is not ours any more, so whatever comes next at that price is new."""
        for token, had in self.had.items():
            if had and (book := books.get(token)) is not None:
                self.had[token] = _still(had, {round(p, 6): n for p, n in book.asks})


def _offered(price: float, buy: bool) -> float:
    """The price of the offer behind a level: a bid is an offer of the other token."""
    return round(price if buy else 1.0 - price, 6)


def _still(had: dict[float, float], sizes: dict[float, float]) -> dict[float, float]:
    return {p: min(n, sizes[p]) for p, n in had.items() if p in sizes}


def first_price(levels: Levels, shares: float) -> float | None:
    """The price down to which the ``levels`` take so many shares: the best one is often a crumb."""
    for price, size in levels:
        shares -= size
        if shares <= 1e-9:
            return price
    return None


__all__ = ["Levels", "Once", "first_price"]
