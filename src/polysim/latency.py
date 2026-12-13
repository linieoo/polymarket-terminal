"""Latency and clock model.

Bots run on our host; the matching engine runs on Polymarket's. The simulator
works in exchange-clock milliseconds, so every local timestamp is converted
with the measured clock offset, and every order gets a sampled network leg.

Calibrate ``order_leg_samples_ms`` from real round trips from the bot host
(half the RTT of authenticated CLOB requests on a warm connection), and
``clock_offset_ms`` from NTP. Rounding always goes against the bot.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


@dataclass
class LatencyModel:
    order_leg_samples_ms: list[float] = field(default_factory=list)
    # Log-normal fallback when no samples are loaded.
    median_ms: float = 40.0
    sigma: float = 0.35
    clock_offset_ms: float = 0.0  # local clock minus exchange clock
    fixed_ms: float | None = None  # force a constant leg (tests, what-if runs)
    seed: int = 0
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def sample_order_leg_ms(self) -> int:
        if self.fixed_ms is not None:
            return math.ceil(self.fixed_ms)
        if self.order_leg_samples_ms:
            return math.ceil(self._rng.choice(self.order_leg_samples_ms))
        return math.ceil(self.median_ms * math.exp(self._rng.gauss(0.0, self.sigma)))

    def local_ns_to_exch_ms(self, local_ns: int) -> int:
        return math.ceil(local_ns / 1e6 - self.clock_offset_ms)

    def exch_ms_to_local_ns(self, exch_ms: int) -> int:
        return int((exch_ms + self.clock_offset_ms) * 1e6)
