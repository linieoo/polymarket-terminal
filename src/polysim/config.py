"""Platform rules, each with its source and the date it was checked.

Never hard-code these numbers elsewhere. When Polymarket changes a rule, change
it here (or load an override file) and the change is versioned with the code.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal

from .windows import slug_window

RULES_VERSION = "2026-12-14"


@dataclass(frozen=True)
class FeeSchedule:
    """Market ``feeSchedule`` (Gamma) / ``fd`` (CLOB).

    fee = C x rate x (p x (1 - p)) ** exponent, taker only, rounded to 5 dp.
    Source: https://docs.polymarket.com/trading/fees.md (checked 2026-12-12).
    """

    rate: Decimal
    exponent: int = 1
    taker_only: bool = True


@dataclass(frozen=True)
class Tier:
    name: str
    min_weighted_volume: Decimal
    rate: Decimal


# https://docs.polymarket.com/programs/maker-rebates.md (checked 2026-12-12)
MAKER_TIERS: tuple[Tier, ...] = (
    Tier("none", Decimal("0"), Decimal("0")),
    Tier("tier1", Decimal("200000"), Decimal("0.03")),
    Tier("tier2", Decimal("1000000"), Decimal("0.07")),
    Tier("tier3", Decimal("4000000"), Decimal("0.10")),
    Tier("tier4", Decimal("10000000"), Decimal("0.15")),
)

# https://docs.polymarket.com/programs/taker-rebates.md (checked 2026-12-12)
TAKER_TIERS: tuple[Tier, ...] = (
    Tier("none", Decimal("0"), Decimal("0")),
    Tier("gold", Decimal("200000"), Decimal("0.10")),
    Tier("platinum", Decimal("1000000"), Decimal("0.25")),
    Tier("diamond", Decimal("4000000"), Decimal("0.40")),
    Tier("obsidian", Decimal("10000000"), Decimal("0.50")),
    Tier("onyx", Decimal("75000000"), Decimal("0.60")),
)


@dataclass(frozen=True)
class MarketRules:
    """Per-market trading rules used by the simulator."""

    tick_u: int
    min_size_u: int
    fee: FeeSchedule
    # Marketable orders are held this long, re-validated, then matched.
    # 150 ms on crypto up/down; 100 ms planned from 2026-12-18 15:00 UTC.
    # https://docs.polymarket.com/concepts/order-lifecycle.md
    taker_delay_ms: int
    # Crypto markets: resting orders count at once (no minimum age).
    min_order_age_ms: int = 0
    # Whether liquidity on the complementary outcome (Down bids at 1 - p)
    # is matchable against an Up BUY. Unverified; see docs/race-model.md.
    include_complement: bool = False
    # GTD: must be >= 3 min ahead, and expires 60 s early.
    gtd_min_ahead_s: int = 180
    gtd_early_expiry_s: int = 60
    # Announced changes: (from exchange ms, new taker delay ms).
    taker_delay_changes: tuple[tuple[int, int], ...] = ()

    def taker_delay_at(self, t_ms: int) -> int:
        d = self.taker_delay_ms
        for since, value in self.taker_delay_changes:
            if t_ms >= since:
                d = value
        return d


BTC_UPDOWN = MarketRules(
    tick_u=10_000,  # 0.01, live Gamma orderPriceMinTickSize on 2026-12-12
    min_size_u=5_000_000,  # 5 (docs disagree: shares vs USDC); treated as shares
    fee=FeeSchedule(rate=Decimal("0.05"), exponent=1, taker_only=True),
    taker_delay_ms=150,
    # 100 ms from the 2026-12-18 maintenance window, 15:00-16:00 UTC (docs:
    # nex/whats-different, checked 2026-12-14). Start of the window assumed.
    taker_delay_changes=((1797606000000, 100),),
)
# "Crypto: all other markets", hourly and longer windows included, pay a fifth of the 5m/15m fee
# (https://docs.polymarket.com/trading/fees.md, checked 2026-12-22)
CRYPTO_OTHER = replace(BTC_UPDOWN, fee=FeeSchedule(rate=Decimal("0.01")))


def rules_of(slug: str) -> MarketRules:
    """The rules of an Up/Down market, from its slug."""
    w = slug_window(slug)
    return CRYPTO_OTHER if w and w[1] > 900 else BTC_UPDOWN


@dataclass(frozen=True)
class SimSettings:
    """Simulation choices that are not platform rules."""

    # How a drop in displayed size that is not explained by a trade is split
    # between orders ahead of and behind a paper maker order.
    # "pessimistic": cancels come from behind us first (we stay far back).
    # "proportional": split by the sizes ahead and behind.
    # "optimistic": cancels come from ahead of us first.
    queue_model: str = "pessimistic"
    # A trade print is matched to a book decrease at the same price if their
    # exchange timestamps are this close.
    trade_attribution_window_ms: int = 50
    # Wait until the order's own market feed is this far past the match time
    # before resolving it, so that late feed messages are in. NEX hours on
    # 14 Dec: within a market the sequenced stream arrives in order (the only
    # "late" events followed fresh subscribe snapshots, which no longer move
    # the market clock); across markets lateness reaches 7 s, hence a
    # per-market clock.
    resolve_guard_ms: int = 250
    # A market whose feed is quiet still resolves once the whole feed is
    # this far past the match time.
    quiet_market_guard_ms: int = 5000
    # NEX rejects orders past an account's open-order limit. The number is
    # not published; None = no limit.
    open_order_limit: int | None = None
    # Matching-engine processing time added after the taker delay. Not
    # published; calibrate from live acks.
    engine_processing_ms: int = 0
    # Latency offsets (ms, relative to the actual match time) at which every
    # taker order's fillable size is also computed, for the race report.
    race_curve_offsets_ms: tuple[int, ...] = (-500, -250, -100, -50, -20, 0, 20, 50, 100, 250, 500)
    # How long after the match to keep watching for the race report's
    # "slack" (how much later the bot could have been and still filled).
    race_slack_horizon_ms: int = 2000
    # Charge the taker fee as a pUSD debit (True) or as fewer shares on BUY.
    # Not stated in the docs; confirm with one live trade.
    fee_in_pusd: bool = True
    # Paper takers can fill against other bots' resting paper orders.
    bot_crossing: bool = True
    # Isolated bots: every bot trades as if it were the only paper bot. Its
    # takes do not hide liquidity from the others, paper orders do not queue
    # behind or trade with other bots' orders (bot_crossing is ignored), and
    # race reports never count other bots. For testing many variants of a
    # strategy in one replay without them competing for the same shares.
    isolated_bots: bool = False
    # Treat the two outcome books of a binary market as one pool (NEX mirrors
    # every level change onto the other token with the same seq).
    mirrored_books: bool = True
    # Refuse orders that arrive while the recording misses the market's
    # messages (a seq gap or a dropped connection, until the next full book):
    # the book they would meet is unknown.
    reject_in_feed_holes: bool = True
    # Once nobody has traded in any market of the feed for this long, trading has stopped (planned work or
    # an outage, see docs/stops.md): what reached the exchange since the last trade is refused, as the real
    # one does, although its books still show offers. 0: off (a recording of one quiet market).
    halt_ms: int = 0
    # Live, whether a pause is a stop shows only when it is over or ``halt_ms`` long. Orders that arrive
    # later than this after the last trade wait for it; the usual pauses are shorter.
    halt_soon_ms: int = 5000
    # Book history kept behind the newest feed time (ms); None keeps it all. Orders and race
    # reports still open keep what they need. 30 s: at 5k level changes a second the 120 s of
    # before were ~450k objects, and every full garbage collection stopped the paper process
    # for ~0.1-0.2 s to walk them (21 Dec).
    history_keep_ms: int | None = 30_000
    extra: dict = field(default_factory=dict)
