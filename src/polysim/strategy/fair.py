"""The fair-value model every strategy bot shares (plan, section 6).

The markets resolve Up when the Chainlink BTC/USD 60-second TWAP at the end
of the window is at least the TWAP at the start (the price to beat, K).
Chainlink's own stream needs keys we do not have, so the model runs on a
public reference price (Coinbase BTC-USD, Binance BTCUSDT as a fallback)
sampled once a second, and learns the gap to Chainlink from the official
numbers Gamma publishes for every window (``WindowInfo``):

- ``basis``: official K minus our own TWAP over the same 60 s, smoothed
  over windows;
- ``twap_err``: how far a single window's gap strays from that basis
  (the noise of our TWAP against Chainlink's), added to the model's spread.

With log price a random walk of volatility sigma per root-second, and r
seconds to the end T:

- r > 60: the final TWAP is normal around the current price S with variance
  sigma^2 (r - 60 + 60/3);
- r <= 60: the first 60 - r seconds of the average are fixed (mean A), so
  the mean is ((60 - r) A + r S) / 60 and the variance sigma^2 r^3 / (3 * 60^2).

P(Up) = P(final >= K) = Phi((mean - K) / sd).
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

from ..events import PriceTick

TWAP_S = 60
SQRT2 = math.sqrt(2.0)


def norm_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / SQRT2)


def norm_ppf(p: float) -> float:
    """Inverse of the normal CDF (Acklam's rational approximation, |error| < 1.2e-9)."""
    if not 0.0 < p < 1.0:
        raise ValueError(p)
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    lo = 0.02425
    if p < lo:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - lo:
        return -norm_ppf(1 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
        (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


class RefPrice:
    """The latest public BTC/USD price: the primary source while it is fresh,
    otherwise another source moved by the running gap between the two."""

    def __init__(self, primary: str = "coinbase", stale_ms: int = 3000) -> None:
        self.primary = primary
        self.stale_ms = stale_ms
        self.last: dict[str, tuple[int, float]] = {}  # source -> (source ts ms, price)
        self.gap: dict[str, float] = {}  # source -> EWMA of primary - source

    def on_tick(self, t: PriceTick) -> None:
        try:
            p = float(t.price)
        except ValueError:
            return
        if p <= 0:
            return
        self.last[t.source] = (t.ts, p)
        if t.source != self.primary:  # the gap is learned on fresh primary prints only
            return
        prim = (t.ts, p)
        for src, (ts, q) in self.last.items():
            if src != self.primary and abs(ts - prim[0]) <= 1000:
                g = prim[1] - q
                self.gap[src] = g if src not in self.gap else self.gap[src] + 0.02 * (g - self.gap[src])

    def price(self, now_ms: int) -> tuple[float | None, str]:
        prim = self.last.get(self.primary)
        if prim is not None and now_ms - prim[0] <= self.stale_ms:
            return prim[1], self.primary
        best = None
        for src, (ts, q) in self.last.items():
            if src != self.primary and now_ms - ts <= self.stale_ms and (best is None or ts > best[0]):
                best = (ts, q + self.gap.get(src, 0.0), src)
        if best is not None:
            return best[1], best[2]
        return (prim[1], self.primary + "-stale") if prim is not None else (None, "")


class SecondTape:
    """The reference price once a second: the value for second s is the last
    price seen before the end of s, carried forward over quiet seconds."""

    def __init__(self, keep_s: int = 1500) -> None:
        self.keep_s = keep_s
        self.first: int | None = None  # oldest second kept
        self.vals: deque[float] = deque()
        self.cur_sec: int | None = None  # the newest (still open) second
        self.cur: float | None = None

    def update(self, ts_ms: int, price: float) -> None:
        sec = ts_ms // 1000
        if self.cur_sec is None:
            self.first, self.cur_sec, self.cur = sec, sec, price
            return
        if sec < self.cur_sec:  # late print: counts for the open second
            self.cur = price
            return
        while self.cur_sec < sec:  # close the open second and any quiet ones
            self.vals.append(self.cur)
            self.cur_sec += 1
        self.cur = price
        while len(self.vals) > self.keep_s:
            self.vals.popleft()
            self.first += 1

    def value(self, sec: int) -> float | None:
        if self.first is None:
            return None
        if sec >= (self.cur_sec or 0):
            return self.cur
        i = sec - self.first
        return self.vals[i] if 0 <= i < len(self.vals) else None

    def twap(self, a: int, b: int) -> float | None:
        """Mean of the samples for seconds a .. b-1 (closed seconds only)."""
        if self.first is None or b <= a or a < self.first or b > (self.cur_sec or 0):
            return None
        i, j = a - self.first, b - self.first
        return sum(self.vals[k] for k in range(i, j)) / (j - i)

    def covered(self, a: int, b: int) -> bool:
        return self.first is not None and a >= self.first and b <= (self.cur_sec or 0)

    def sigma(self, n: int) -> float | None:
        """Realised volatility of log price per root-second over the last n closed seconds."""
        m = len(self.vals)
        if m < 3:
            return None
        k = min(n, m - 1)
        s = 0.0
        prev = self.vals[m - k - 1]
        for i in range(m - k, m):
            v = self.vals[i]
            r = math.log(v / prev)
            s += r * r
            prev = v
        return math.sqrt(s / k)


@dataclass
class Fair:
    p_up: float
    mean: float  # expected final TWAP, our price scale
    sd: float  # its standard deviation incl. our TWAP noise
    k: float  # price to beat, our price scale
    secs_left: float


class TwapModel:
    """Reference tape, volatility and the Chainlink gap, shared by every
    window a bot follows."""

    def __init__(self, sigma_floor: float = 1.5e-5, sigma_weights: tuple[float, float, float] = (0.0, 0.5, 0.5),
                 basis_alpha: float = 0.2, twap_err0: float = 8.0, twap_err_floor: float = 2.0,
                 primary: str = "coinbase", lag_s: int = 1) -> None:
        self.ref = RefPrice(primary)
        self.tape = SecondTape()
        self.sigma_floor = sigma_floor
        self.sigma_weights = sigma_weights  # weights of the 10 s, 60 s and 300 s variances
        self.basis_alpha = basis_alpha
        self.basis = 0.0  # Chainlink TWAP minus ours, USD
        self.twap_err = twap_err0  # spread of a single window's gap around the basis, USD
        self.twap_err_floor = twap_err_floor
        self.calibrations = 0
        # The official TWAP "at t" matched our per-second Coinbase samples best over the
        # seconds t-61 .. t-2, i.e. prices up to one second before t (14 Dec, 32 numbers)
        self.lag_s = lag_s
        self._sig_cache: tuple[int | None, dict] = (None, {})

    # ----------------------------------------------------------- inputs
    def on_tick(self, t: PriceTick) -> None:
        self.ref.on_tick(t)
        if t.source == self.ref.primary or self.ref.primary not in self.ref.last:
            p, _ = self.ref.price(t.ts)
        else:
            prim_ts = self.ref.last[self.ref.primary][0]
            if t.ts - prim_ts <= self.ref.stale_ms:
                return  # the primary is fresh: the tape follows it alone
            p, _ = self.ref.price(t.ts)
        if p is not None:
            self.tape.update(t.ts, p)

    def own_twap_at(self, sec: int) -> float | None:
        """Our version of the official 60 s TWAP at ``sec``: the per-second
        samples of seconds sec-60-lag .. sec-1-lag."""
        return self.tape.twap(sec - TWAP_S - self.lag_s, sec - self.lag_s)

    def calibrate(self, start_s: int, official_k: float) -> dict | None:
        """Learn the Chainlink gap from one official price to beat."""
        own = self.own_twap_at(start_s)
        if own is None:
            return None
        gap = official_k - own
        before = (self.basis, self.twap_err)
        if self.calibrations == 0:
            self.basis = gap
        else:
            dev = gap - self.basis
            self.basis += self.basis_alpha * dev
            self.twap_err = max(self.twap_err_floor,
                                math.sqrt((1 - self.basis_alpha) * self.twap_err ** 2 + self.basis_alpha * dev * dev))
        self.calibrations += 1
        return {"own_twap": own, "official": official_k, "gap": gap, "basis_before": before[0],
                "twap_err_before": before[1], "basis": self.basis, "twap_err": self.twap_err}

    # ---------------------------------------------------------- outputs
    def sigmas(self) -> dict[str, float | None]:
        key = self.tape.cur_sec
        if self._sig_cache[0] == key:
            return self._sig_cache[1]
        out = {"s10": self.tape.sigma(10), "s60": self.tape.sigma(60), "s300": self.tape.sigma(300)}
        w = self.sigma_weights
        var, tot = 0.0, 0.0
        for wi, k in zip(w, ("s10", "s60", "s300")):
            if out[k] is not None and wi > 0:
                var += wi * out[k] ** 2
                tot += wi
        model = math.sqrt(var / tot) if tot > 0 else None
        out["model"] = max(model, self.sigma_floor) if model is not None else None
        self._sig_cache = (key, out)
        return out

    def k_for(self, start_s: int, official: float | None) -> tuple[float | None, str]:
        """The price to beat on our scale: the official one moved by the basis,
        else our own TWAP at the start."""
        if official is not None:
            return official - self.basis, "official"
        own = self.own_twap_at(start_s)
        return (own, "own") if own is not None else (None, "")

    def fair(self, now_ms: int, start_s: int, end_s: int, k: float, k_src: str,
             spot: float | None = None) -> Fair | None:
        if spot is None:
            spot, _ = self.ref.price(now_ms)
        sig = self.sigmas()["model"]
        if spot is None or sig is None or k is None:
            return None
        now_s = now_ms / 1000.0
        secs_left = end_s - now_s
        end_s -= self.lag_s  # the averaging window closes this much before the official time
        r = end_s - now_s
        if r > TWAP_S:
            mean = spot
            var_log = sig * sig * (r - TWAP_S + TWAP_S / 3.0)
        elif r > 0:
            a0 = end_s - TWAP_S
            done_to = min(int(now_s), self.tape.cur_sec if self.tape.cur_sec is not None else a0)
            done = max(0, done_to - a0)  # closed seconds of the final minute
            avg = self.tape.twap(a0, done_to) if done > 0 else None
            if avg is None:
                done = 0
            rest = TWAP_S - done  # seconds of the average still open (>= r when our tape lags)
            mean = (done * avg + rest * spot) / TWAP_S if done else spot
            var_log = sig * sig * rest ** 3 / (3.0 * TWAP_S ** 2)
        else:
            own = self.tape.twap(end_s - TWAP_S, end_s)
            mean = own if own is not None else spot
            var_log = 0.0
        # our TWAPs stray from Chainlink's: once for the final, once more if K is our own
        err2 = self.twap_err ** 2 * (2 if k_src == "own" else 1)
        sd = math.sqrt(spot * spot * var_log + err2)
        p = norm_cdf((mean - k) / sd) if sd > 0 else (1.0 if mean >= k else 0.0)
        return Fair(p_up=p, mean=mean, sd=sd, k=k, secs_left=secs_left)


__all__ = ["Fair", "RefPrice", "SecondTape", "TwapModel", "norm_cdf", "norm_ppf", "TWAP_S"]
