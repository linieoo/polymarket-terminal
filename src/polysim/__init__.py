"""polysim: a paper-trading terminal for Polymarket CLOB markets.

The core question it answers for every paper order is whether the bot would
have been in time for the shares on the real exchange. See docs/race-model.md.
"""

from .config import BTC_UPDOWN, RULES_VERSION, SimSettings
from .engine import SimExchange, make_order

__all__ = ["BTC_UPDOWN", "RULES_VERSION", "SimSettings", "SimExchange", "make_order"]
