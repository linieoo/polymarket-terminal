"""The fair-value model every strategy bot shares (plan, section 6).

The markets resolve Up when the Chainlink BTC/USD 60-second TWAP at the end
of the window is at least the TWAP at the start (the price to beat, K).
The model runs on the best reference price it has, sampled once a second:
Chainlink BTC/USD itself (through Gravia, see ``chainlink.py``), else
Coinbase BTC-USD, else Binance BTCUSDT, each moved by its learned gap to
the best one. It learns the remaining gap to the official numbers Gamma
publishes for every window (``WindowInfo``):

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

import itertools
import math
from collections import deque
from dataclasses import dataclass

from ..events import PriceTick

TWAP_S = 60
SQRT2 = math.sqrt(2.0)


def norm_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / SQRT2)


def t5_cdf(z: float) -> float:
    """CDF at ``z`` standard deviations of a Student t with 5 degrees of
    freedom, scaled to variance 1: BTC's moves over a few minutes have fatter
    tails than the normal's (fitted 4.6 degrees of freedom, 14-21 Dec)."""
    th = math.atan(z / math.sqrt(3.0))
    c = math.cos(th)
    return 0.5 + (th + math.sin(th) * c * (1.0 + 2.0 / 3.0 * c * c)) / math.pi


# Logistic fit of "the leader lost" on 25,000 five-minute windows, 22 Sep - 14 Dec 2026 (exact Chainlink
# seconds, US open left out): constant, a, a·u, a·u², z, z·u, z², u, u², e, z·e with a = the t5 tail's log odds,
# u = ln(left / 60), e = how far into the last minute (0-1). Script: analysis-data analysis/1221-night/pcal.py
WRONG = (-0.28303, 0.67178, 0.00124, -0.03758, -0.80828, -0.01944, -0.05745, 0.21057, -0.0263, -0.34043, -0.30797)


def leader_wrong(z: float, secs_left: float) -> float:
    """How often a leader ``z`` sds ahead (corrected model) lost, for the last four minutes of a window.
    About half of what the model's own tail says at z 2-3: the model is careful there."""
    left = min(max(secs_left, 10.0), 240.0)
    tail = min(max(1.0 - t5_cdf(abs(z)), 1e-6), 0.5)
    a, u, e, z = math.log(tail / (1.0 - tail)), math.log(left / 60.0), max(0.0, 60.0 - left) / 60.0, min(abs(z), 6.0)
    x = sum(c * v for c, v in zip(WRONG, (1.0, a, a * u, a * u * u, z, z * u, z * z, u, u * u, e, z * e)))
    return 1.0 / (1.0 + math.exp(-x))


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
    """The latest BTC/USD price on one scale: the best-ranked fresh source
    (Chainlink, then Coinbase, then Binance), moved by its running gap to the
    best-ranked source seen so far, so a switch of source does not jump."""

    ORDER = ("chainlink", "coinbase", "binance")
    LEADS = ("coinbase", "binance")  # trade before Chainlink reports (lead_price)

    def __init__(self, order: tuple[str, ...] = ORDER, stale_ms: int = 3000) -> None:
        self.order = order
        self.stale_ms = stale_ms
        self.last: dict[str, tuple[int, float]] = {}  # source -> (source ts ms, price)
        self.gap: dict[tuple[str, str], float] = {}  # (higher, lower) -> EWMA of higher - lower
        # lead_price: each exchange's recent prints, and its gap to Chainlink at the same source time
        self.recent: dict[str, deque] = {s: deque(maxlen=4096) for s in self.LEADS}
        self.lead_gap: dict[str, float] = {}
        self.lead_n: dict[str, int] = {}

    @property
    def primary(self) -> str:
        return next((s for s in self.order if s in self.last), self.order[0])

    def on_tick(self, t: PriceTick) -> None:
        if t.source not in self.order:
            return
        try:
            p = float(t.price)
        except ValueError:
            return
        if p <= 0:
            return
        self.last[t.source] = (t.ts, p)
        rec = self.recent.get(t.source)
        if rec is not None:
            rec.append((t.ts, p))
        elif t.source == "chainlink":
            self._learn_lead_gap(t.ts, p)
        i = self.order.index(t.source)
        for lo in self.order[i + 1:]:  # learned on fresh prints of the higher-ranked source
            if lo in self.last and abs(self.last[lo][0] - t.ts) <= 1000:
                g = p - self.last[lo][1]
                k = (t.source, lo)
                self.gap[k] = g if k not in self.gap else self.gap[k] + 0.02 * (g - self.gap[k])

    def _learn_lead_gap(self, ts: int, p: float) -> None:
        """Chainlink's price at its observation time against each exchange's
        last print at or before that time (not the print we hold when the
        Chainlink tick reaches us ~0.9 s later, which a trend would bias)."""
        for src, rec in self.recent.items():
            at = None
            for t, v in reversed(rec):
                if t <= ts:
                    at = (t, v)
                    break
            if at is None or ts - at[0] > 1000:
                continue
            g = p - at[1]
            n = self.lead_n.get(src, 0)
            self.lead_gap[src] = g if n == 0 else self.lead_gap[src] + 0.05 * (g - self.lead_gap[src])
            self.lead_n[src] = n + 1

    def lead_price(self, now_ms: int, fresh_ms: int = 1500, min_samples: int = 30) -> tuple[float | None, str]:
        """Where Chainlink is now, from the exchanges: the mean of their fresh
        prints moved by their gap to Chainlink. Chainlink reaches us about
        0.9 s after it observes a price (Gravia, 14 Dec), so this is newer than
        its last tick. Falls back to ``price`` without Chainlink or fresh prints."""
        if self.primary != "chainlink":
            return self.price(now_ms)
        vals = []
        for src in self.LEADS:
            got = self.last.get(src)
            if got is None or now_ms - got[0] > fresh_ms or self.lead_n.get(src, 0) < min_samples:
                continue
            vals.append(got[1] + self.lead_gap[src])
        if not vals:
            return self.price(now_ms)
        return sum(vals) / len(vals), "lead"

    def correction(self, src: str) -> float | None:
        top = self.primary
        if src == top:
            return 0.0
        if (top, src) in self.gap:
            return self.gap[(top, src)]
        for m in self.order:
            if (top, m) in self.gap and (m, src) in self.gap:
                return self.gap[(top, m)] + self.gap[(m, src)]
        return None

    def price(self, now_ms: int) -> tuple[float | None, str]:
        for src in self.order:
            got = self.last.get(src)
            if got is not None and now_ms - got[0] <= self.stale_ms:
                c = self.correction(src)
                if c is not None:
                    return got[1] + c, src
        top = self.primary
        if top in self.last:
            return self.last[top][1], top + "-stale"
        return None, ""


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

    def log_rv(self, step: int, n: int) -> float | None:
        """Mean squared log return over ``step`` seconds, per second, of the last
        n closed seconds (or as many as are kept, from 3 x ``step`` on)."""
        m = len(self.vals)
        k = min(n, m - step)
        if k < 2 * step:
            return None
        v = list(itertools.islice(self.vals, m - k - step, m))
        x = list(map(math.log, v))
        return sum((b - a) ** 2 for a, b in zip(x, x[step:])) / (k * step)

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
    p_model: float | None = None  # the model alone, when p_up also weighs in the book (``pool``)
    mid: float | None = None  # the book's Up price used for that


def logit(p: float, clip: float = 1e-4) -> float:
    p = min(max(p, clip), 1.0 - clip)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def pool(p_model: float, mid: float, weight: float) -> float:
    """Logit pool of the model and the book: logit q = (1 - w) logit p + w logit mid.
    14 Dec replays: where the model and the book disagree away from the
    close, the book was right more often than the model (``polysim-calib``)."""
    return sigmoid((1.0 - weight) * logit(p_model) + weight * logit(mid))


class TwapModel:
    """Reference tape, volatility and the Chainlink gap, shared by every
    window a bot follows.

    ``vol`` 1: volatility from one-second returns over the last 60 and 300 s,
    normal tails. Chainlink's price is smoothed, so its one-second returns are
    correlated and this understates how far BTC moves in minutes. Over all
    1,990 5m windows of 14-21 Dec the real error was 1.5-1.6 times the
    model's sd before 19 Dec and 1.9 times in the calm days after: the model
    was far too sure of the favourite, and its edges were mostly this mistake.

    ``vol`` 2: one-second returns over a minute, ten-second returns over 5 and
    90 minutes, pulled towards the usual level (``VOL2``), and fat tails
    (``t5_cdf``). Fitted on half of 17-19 Dec; its sd was within 1-7 % of the
    real error on every other day of the week."""

    # ln variance per second = c + a ln rv(1 s, 1 min) + b ln rv(10 s, 5 min) + d ln rv(10 s, 90 min),
    # rv = mean squared log return over that step, per second
    VOL2 = (-3.22, 0.24, 0.30, 0.26)
    # rv's usual level (median of 14-21 Dec) for the part of each span not on the tape yet, after a restart
    VOL2_USUAL = (3.6e-9, 7.3e-9, 9.7e-9)
    VOL2_SPANS = ((1, 60), (10, 300), (10, 5400))
    VOL2_SLOW_S = 10  # the 90-minute term is worked out this often (0.4 ms of CPU)

    def __init__(self, sigma_floor: float = 1.5e-5, sigma_weights: tuple[float, float, float] = (0.0, 0.5, 0.5),
                 basis_alpha: float = 0.2, twap_err0: float = 8.0, twap_err_floor: float = 0.5,
                 order: tuple[str, ...] = RefPrice.ORDER, lag_s: int | None = None, lead: bool = False,
                 vol: int = 1) -> None:
        self.ref = RefPrice(order)
        self.lead = lead  # the open part of the average follows the exchanges' nowcast (RefPrice.lead_price)
        self.vol = vol
        self.tape = SecondTape(5420 if vol == 2 else 1500)
        self._slow: tuple[int, float] | None = None  # (second, 90-minute rv) for vol 2
        self.cl_twap = SecondTape()  # Chainlink's own 60 s TWAP, when the stream is there
        self.sigma_floor = sigma_floor
        self.sigma_weights = sigma_weights  # weights of the 10 s, 60 s and 300 s variances
        self.basis_alpha = basis_alpha
        self.basis = 0.0  # Chainlink TWAP minus ours, USD
        self.twap_err = twap_err0  # spread of a single window's gap around the basis, USD
        self.twap_err_floor = twap_err_floor
        self.calibrations = 0
        self._lag = lag_s  # None: by source, see ``lag_s``
        self._sig_cache: tuple[object, dict] = (object(), {})  # not None: cur_sec is None before the first tick
        self._last_tick = None  # (source, ts, price) of the last tick taken: a shared model gets each tick once per bot
        self._calibrated: dict[int, dict] = {}  # window start -> calibration (a shared model learns each start once)

    # ----------------------------------------------------------- inputs
    def on_tick(self, t: PriceTick) -> None:
        key = (t.source, t.ts, t.price)
        if key == self._last_tick:
            return
        self._last_tick = key
        if t.source == "chainlink_twap60":
            try:
                self.cl_twap.update(t.ts, float(t.price))
            except ValueError:
                pass
            return
        self.ref.on_tick(t)
        p, src = self.ref.price(t.ts)
        if p is not None and src == t.source:  # the tape follows the source in use
            self.tape.update(t.ts, p)

    @property
    def lag_s(self) -> int:
        """How far the official TWAP's 60 seconds end before its time stamp, on
        our per-second tape. Measured 14 Dec (288 official numbers): Chainlink
        spot over t-62 .. t-3 (sd $0.23); public exchanges best 3-4 s back."""
        if self._lag is not None:
            return self._lag
        return 2 if self.ref.primary == "chainlink" else 3

    def chainlink_twap_at(self, sec: int) -> float | None:
        """Chainlink's own 60 s TWAP at ``sec`` (its last value in that second), if streamed."""
        if self.cl_twap.cur_sec is None or not self.cl_twap.first <= sec <= self.cl_twap.cur_sec:
            return None
        return self.cl_twap.value(sec)

    def own_twap_at(self, sec: int) -> float | None:
        """Our version of the official 60 s TWAP at ``sec``: the per-second
        samples of seconds sec-60-lag .. sec-1-lag."""
        return self.tape.twap(sec - TWAP_S - self.lag_s, sec - self.lag_s)

    def calibrate(self, start_s: int, official_k: float) -> dict | None:
        """Learn the Chainlink gap from one official price to beat."""
        if start_s in self._calibrated:
            return self._calibrated[start_s]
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
        if len(self._calibrated) > 500:
            self._calibrated.clear()
        out = self._calibrated[start_s] = {"own_twap": own, "official": official_k, "gap": gap, "basis_before": before[0],
                "twap_err_before": before[1], "basis": self.basis, "twap_err": self.twap_err}
        return out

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
        if self.vol == 2:
            model = self._vol2()
        out["model"] = max(model, self.sigma_floor) if model is not None else None
        self._sig_cache = (key, out)
        return out

    def _rv(self, i: int) -> float | None:
        """``VOL2_SPANS[i]``'s rv; the seconds not on the tape yet count as the usual level."""
        step, span = self.VOL2_SPANS[i]
        usual = self.VOL2_USUAL[i]
        n = min(span, len(self.tape.vals) - step)
        got = self.tape.log_rv(step, span)
        if got is None:
            return None
        return max((n * got + (span - n) * usual) / span, usual / 50)  # a frozen price is no certainty

    def _vol2(self) -> float | None:
        sec = self.tape.cur_sec
        if self._slow is None or not 0 <= sec - self._slow[0] < self.VOL2_SLOW_S:
            rv = self._rv(2)
            if rv is None:
                return None
            self._slow = (sec, rv)
        fast, mid = self._rv(0), self._rv(1)
        if fast is None or mid is None:
            return None
        c, a, b, d = self.VOL2
        return math.exp(0.5 * (c + a * math.log(fast) + b * math.log(mid) + d * math.log(self._slow[1])))

    def k_for(self, start_s: int, official: float | None) -> tuple[float | None, str]:
        """The price to beat on our scale: the official one moved by the basis,
        else our own TWAP at the start."""
        if official is not None:
            return official - self.basis, "official"
        cl = self.chainlink_twap_at(start_s)
        if cl is not None:
            return cl - self.basis, "chainlink"
        own = self.own_twap_at(start_s)
        return (own, "own") if own is not None else (None, "")

    def fair(self, now_ms: int, start_s: int, end_s: int, k: float, k_src: str,
             spot: float | None = None) -> Fair | None:
        if spot is None:
            spot, _ = self.ref.lead_price(now_ms) if self.lead else self.ref.price(now_ms)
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
        cdf = t5_cdf if self.vol == 2 else norm_cdf
        p = cdf((mean - k) / sd) if sd > 0 else (1.0 if mean >= k else 0.0)
        return Fair(p_up=p, mean=mean, sd=sd, k=k, secs_left=secs_left)


__all__ = ["Fair", "RefPrice", "SecondTape", "TwapModel", "leader_wrong", "logit", "norm_cdf", "norm_ppf", "pool", "sigmoid", "t5_cdf", "TWAP_S"]
