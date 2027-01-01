"""What every strategy bot shares: windows, the fair-value model, positions,
order helpers and the telemetry tables of the plan (section 7).

A strategy subclasses ``StrategyBot`` and writes ``act(ctx, w, fair, feats)``,
called at most every ``eval_ms`` per window on book changes and price ticks.
It talks to the exchange only through ``ctx.client`` (the SDK's order
methods), so the same code runs on the paper exchange and live.

Telemetry rows (``ctx.log``), joined by bot_id, window and decision_id:

- ``bot_run``: once at start: strategy, params, their hash, code version.
- ``features``: once a second per window: the three clocks, seconds left,
  price to beat (ours and official), reference price, volatilities, model
  P(Up), top five levels of both books, positions.
- ``decision``: every evaluation that acts, and holds at most once a second
  per window and reason: action, reason code, edges before and after fees,
  Kelly size, size used and what clipped it.
- ``order_link``: every order and cancel request with its decision_id,
  send time, answer time, status and error text.
- ``k_calib`` / ``final_calib``: our TWAP against the official start and end
  prices of each window.
- ``window_end``: at resolution: winner, our positions, cost, fees, payout.

The exchange's own records (fills, races, settlements) complete the picture.
"""

from __future__ import annotations

import math

import hashlib
import json
import re
import os
import subprocess
from collections import deque
from dataclasses import dataclass, field, replace
from itertools import islice
from pathlib import Path

from ..api import BEFORE_SENDING, not_placed
from ..events import BookSnapshot, LevelUpdate, MarketResolved, PriceTick, WindowInfo
from ..guard import STILL_OPEN
from ..windows import slug_window
from .fair import Fair, TwapModel, pool

TICK = 0.01
FINE = 0.001  # the finest price step: markets switch to it near 0 and 1 (from 23 Dec 2026 below 10c and above 90c)
MIN_SHARES = 5.0
PULL_AGAIN_MS = 5000  # the exchange did not take our cancel: ask again after this


def taker_fee(p: float, rate: float = 0.05) -> float:
    """Per share, in pUSD (plan: fee = C x 0.05 x p x (1 - p))."""
    return rate * p * (1.0 - p)


def kelly_fraction(q: float, p: float, fee: float) -> float:
    """Full-Kelly share of bankroll for buying at p with win probability q."""
    if p >= 1.0:
        return 0.0
    return max(0.0, (q - p - fee) / (1.0 - p))


def max_buy_price(q: float, edge_min: float, rate: float = 0.05, step: float = FINE) -> float | None:
    """The highest price that still leaves ``edge_min`` after the fee, a multiple of ``step``. Markets that move in
    whole cents floor it to the highest whole cent that leaves ``edge_min`` (``price_arg``)."""
    n = int((q - edge_min) / step + 1e-6)  # the fee only lowers it
    while n >= 1:
        p = round(n * step, 6)
        if q - p - taker_fee(p, rate) >= edge_min:
            return p
        n -= 1
    return None


def min_sell_price(q: float, edge_min: float, rate: float = 0.05, step: float = FINE) -> float | None:
    """The lowest price that pays ``edge_min`` more than ``q`` after the fee, a multiple of ``step``."""
    n = max(1, math.ceil((q + edge_min) / step - 1e-6))
    while n * step < 1.0 - 1e-9:
        p = round(n * step, 6)
        if p - taker_fee(p, rate) - q >= edge_min - 1e-12:
            return p
        n += 1
    return None


def code_version() -> str:
    v = os.environ.get("POLYSIM_GIT_SHA")
    if v:
        return v
    try:
        here = Path(__file__).resolve().parent
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=here, capture_output=True, text=True,
                              timeout=5).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


@dataclass
class Window:
    slug: str
    series: str
    start_s: int
    end_s: int
    market_id: str
    up: str
    down: str
    k_official: float | None = None
    k_seen: float | None = None  # Chainlink's own TWAP at the start, kept for windows longer than the tape
    final_official: float | None = None
    winner: str | None = None  # "Up" / "Down"
    k_calibrated: bool = False
    final_logged: bool = False
    ended: bool = False
    last_eval: int = -10**15
    last_features: int = -10**15
    spent_usd: float = 0.0
    buys: int = 0  # taker buys that got shares
    last_buy: int = -10**15
    unknown: bool = False  # a buy got no answer: it may have been filled, so this window gets no other
    last_pull: int = -10**15
    last_fair: Fair | None = None
    holds: dict = field(default_factory=dict)  # reason -> last log time
    recent: deque = field(default_factory=deque)  # a bot's own short memory of this window

    def token(self, outcome: str) -> str:
        return self.up if outcome == "Up" else self.down

    def outcome(self, token: str) -> str:
        return "Up" if token == self.up else "Down"


def window_from_market(m: dict) -> Window | None:
    slug = m.get("slug", "")
    times = slug_window(slug)
    if times is None:
        return None
    toks, outs = m.get("tokens") or [], m.get("outcomes") or []
    if len(toks) != 2:
        return None
    named = dict(zip(outs, toks)) if len(outs) == 2 else {}
    up, down = named.get("Up", toks[0]), named.get("Down", toks[1])
    return Window(slug=slug, series=slug.split("-")[-2], start_s=times[0], end_s=sum(times),
                  market_id=m.get("market_id", ""), up=up, down=down)


def top_levels(levels: dict[int, int], n: int, best_first_high: bool) -> list[list[float]]:
    ps = sorted(levels, reverse=best_first_high)[:n]
    return [[p / 1e6, round(levels[p] / 1e6, 6)] for p in ps]


_SHARED_MODELS: dict | None = None


def share_models(on: bool = True) -> None:
    """Bots built after this with the same model settings use one TwapModel
    (live paper: every bot sees each price tick at the same moment, so N
    copies only cost CPU). Not for replays with per-bot clocks."""
    global _SHARED_MODELS
    _SHARED_MODELS = {} if on else None


class StrategyBot:
    strategy = "base"
    defaults: dict = {
        "series": "5m",  # comma list of 5m, 15m, 1h, 4h
        "eval_ms": 250,  # at most one evaluation per window this often
        "features_ms": 1000,  # features row cadence per window; 0 = none (bots on one model log the same rows)
        "hold_log_ms": 10000,  # a hold is logged when its reason first shows in a window, then at most this often
        # no new orders while our own process is this far behind the feed (frames waiting to be
        # handled: the lag catcher's own delay); 0 = off. Replays have no such lag.
        "max_host_lag_ms": 1000,
        "bankroll": 1000.0,  # for Kelly sizing (the demo deposit)
        "deposit": 0.0,  # on paper: the dollars it starts with (0: what the run gives everyone)
        "kelly_frac": 0.25,
        "fee_rate": 0.05,
        "need_official_k": 0,  # 1: never act on our own price-to-beat estimate
        "sigma_floor": 1.5e-5,
        "twap_err0": 8.0,
        "twap_lag_s": -1,  # -1: by source (Chainlink 2 s, exchanges 3 s; twap-check 14 Dec)
        "max_book_age_ms": 2000,  # no new orders when the window's newest book message is older (0: off)
        # The fair price weighs in the book (logit pool, see fair.pool): weight of the book's mid,
        # falling linearly to 0 over the last mkt_w_fade_s seconds, where the model knows best.
        "mkt_w": 0.0,
        "mkt_w_fade_s": 60.0,
        "mkt_max_spread": 0.05,  # only a book this tight counts as a price
        "spot_lead": 0,  # 1: the model's current price is the exchanges' nowcast of Chainlink (fair.RefPrice.lead_price)
        "vol_model": 1,  # 2: the corrected volatility with fat tails (fair.TwapModel; use with spot_lead 1, twap_err0 1)
    }

    def __init__(self, **params) -> None:
        p = dict(self.defaults)
        for k, v in params.items():
            if k not in p:
                raise ValueError(f"{type(self).__name__}: unknown parameter {k!r} (known: {', '.join(p)})")
            p[k] = type(p[k])(v) if not isinstance(p[k], str) else str(v)
        self.p = p
        self.series = tuple(s.strip() for s in str(p["series"]).split(",") if s.strip())
        margs = dict(sigma_floor=p["sigma_floor"], twap_err0=p["twap_err0"],
                     lag_s=None if p["twap_lag_s"] < 0 else p["twap_lag_s"], lead=bool(p["spot_lead"]),
                     vol=int(p["vol_model"]))
        if _SHARED_MODELS is not None:
            key = tuple(sorted(margs.items()))
            if key not in _SHARED_MODELS:
                _SHARED_MODELS[key] = TwapModel(**margs)
            self.model = _SHARED_MODELS[key]
        else:
            self.model = TwapModel(**margs)
        self._active_cache: tuple[int | None, list] = (None, [])
        self.windows: dict[str, Window] = {}  # slug -> window
        self.by_asset: dict[str, Window] = {}
        self._nmarkets = -1
        self._active_assets: set[str] = set()
        self._active_key = None
        self.busy = False
        self.n_dec = 0
        self.pos: dict[str, float] = {}  # token -> shares (from our trades)
        self.cost: dict[str, float] = {}  # token -> pUSD paid (net of sales)
        self.fees: dict[str, float] = {}
        # order id -> (token, shares) matched, trade not seen yet (sales count negative, as in traded_early)
        self.inflight: dict[str, tuple[str, float]] = {}
        self.traded_early: dict[str, float] = {}  # order id -> shares whose trade message beat the order's answer
        self.orders: dict[str, dict] = {}  # resting order id -> {token, price, size, matched, window}
        self.run_id = ""
        # pUSD we can still spend: read once from the venue, then kept from our own trades and
        # settlements, and reset from the venue's answer whenever it rejects an order for balance
        self.cash: float | None = None

    # -------------------------------------------------------------- setup
    def params_hash(self) -> str:
        return hashlib.sha256(json.dumps(self.p, sort_keys=True).encode()).hexdigest()[:12]

    async def on_start(self, ctx) -> None:
        self.run_id = f"{ctx.bot_id}-{ctx.now_ms()}"
        ctx.log("bot_run", run_id=self.run_id, strategy=self.strategy, params=self.p, params_hash=self.params_hash(),
                code_version=code_version(), mode=getattr(ctx.venue.ex, "mode", "live"), deposit=getattr(ctx, "deposit", None))

    def on_market_event_sync(self, ctx, ev) -> bool:
        """What an event changes without waiting (runner protocol, see
        ``runner.py``): the model's prices, official window numbers,
        resolutions. True when a window is due for an evaluation; only then
        does the runner make a task for ``on_market_event``. Book changes of
        windows not followed, or evaluated less than ``eval_ms`` ago, end here."""
        t = type(ev)
        if t is BookSnapshot or t is LevelUpdate:
            if self._active_key is not None and ev.asset not in self._active_assets:
                return False
            w = self.by_asset.get(ev.asset)
            if w is not None and (self.busy or ctx.now_ms() - w.last_eval < self.p["eval_ms"]):
                return False
            self._refresh(ctx)
            return True
        if t is PriceTick:
            self._refresh(ctx)
            self.model.on_tick(ev)
            if self.busy:
                return False
            now = ctx.now_ms()
            return any(now - w.last_eval >= self.p["eval_ms"] for w in self.active(now))
        if t is WindowInfo:
            self._refresh(ctx)
            w = self.windows.get(ev.asset)
            if w is not None:
                self._apply_info(ctx, w, ev)
        elif t is MarketResolved:
            self._refresh(ctx)
            w = self.by_asset.get(ev.winning_asset) or self.by_asset.get(ev.asset)
            if w is not None and not w.ended:
                self._window_end(ctx, w, "Up" if ev.winning_asset == w.up else "Down")
        return False

    def _refresh(self, ctx) -> None:
        n = len(ctx.markets)
        if n != self._nmarkets:
            # Markets are only ever added: look at the new ones alone. Every bot walked over all markets since the
            # start each time a window opened, after four days a pause of a second for the whole program (26 Dec 2026).
            seen = self._nmarkets if 0 < self._nmarkets < n else 0
            self._nmarkets = n
            for mid, m in islice(ctx.markets.items(), seen, None):
                if m.get("slug") in self.windows:
                    continue
                w = window_from_market({**m, "market_id": mid})
                if w is None or w.series not in self.series:
                    continue
                self.windows[w.slug] = w
                self.by_asset[w.up] = w
                self.by_asset[w.down] = w
                info = ctx.windows.get(w.slug)
                if info is not None:
                    self._apply_info(ctx, w, info)
            self._active_key = None
        key = ctx.now_ms() // 5000
        if key != self._active_key:
            self._active_key = key
            now_s = ctx.now_ms() / 1000
            self._active_assets = {a for w in self.windows.values() if w.start_s - 5 <= now_s < w.end_s + 5
                                   for a in (w.up, w.down)}
            for slug in [s for s, w in self.windows.items() if w.end_s < now_s - 3600]:
                w = self.windows.pop(slug)
                self.by_asset.pop(w.up, None)
                self.by_asset.pop(w.down, None)

    def active(self, now_ms: int) -> list[Window]:
        sec = now_ms // 1000  # windows start and end on whole seconds: one scan per second
        if self._active_cache[0] != (sec, len(self.windows)):
            self._active_cache = ((sec, len(self.windows)),
                                  [w for w in self.windows.values() if w.start_s <= sec < w.end_s])
        return [w for w in self._active_cache[1] if not w.ended]

    # ------------------------------------------------------------- events
    async def on_market_event(self, ctx, ev) -> None:
        """The part that may wait (orders), after ``on_market_event_sync``
        returned True for this event: evaluate the windows due."""
        if type(ev) is PriceTick:
            for w in self.active(ctx.now_ms()):
                await self._evaluate(ctx, w)
            return
        w = self.by_asset.get(ev.asset)
        if w is not None and w.start_s * 1000 <= ctx.now_ms() < w.end_s * 1000 and not w.ended:
            await self._evaluate(ctx, w)

    def _apply_info(self, ctx, w: Window, info: WindowInfo) -> None:
        if info.price_to_beat and w.k_official is None:
            w.k_official = float(info.price_to_beat)
        if w.k_official is not None and not w.k_calibrated:
            cal = self.model.calibrate(w.start_s, w.k_official)
            if cal is not None:
                w.k_calibrated = True
                ctx.log("k_calib", window=w.slug, backfill=info.backfill, delay_ms=ctx.now_ms() - w.start_s * 1000,
                        **cal)
        if info.final_price and w.final_official is None:
            w.final_official = float(info.final_price)
        if w.final_official is not None and not w.final_logged:
            own = self.model.own_twap_at(w.end_s)
            if own is not None:
                w.final_logged = True
                ctx.log("final_calib", window=w.slug, own_twap=own, official=w.final_official,
                        gap=w.final_official - own, basis=self.model.basis, k_official=w.k_official,
                        official_winner=("Up" if w.k_official is not None and w.final_official >= w.k_official
                                         else "Down" if w.k_official is not None else None))

    def _window_end(self, ctx, w: Window, winner: str) -> None:
        w.ended = True
        w.winner = winner
        shares = {o: self.pos.get(w.token(o), 0.0) for o in ("Up", "Down")}
        cost = sum(self.cost.get(w.token(o), 0.0) for o in ("Up", "Down"))
        fees = sum(self.fees.get(w.token(o), 0.0) for o in ("Up", "Down"))
        payout = shares[winner]
        if self.cash is not None:
            self.cash += payout
        k_ours, k_src = self.model.k_for(w.start_s, w.k_official)
        ctx.log("window_end", window=w.slug, series=w.series, winner=winner, k_official=w.k_official,
                k_ours=k_ours, k_src=k_src, own_final_twap=self.model.own_twap_at(w.end_s), basis=self.model.basis,
                last_p_up=w.last_fair.p_up if w.last_fair else None, shares_up=shares["Up"],
                shares_down=shares["Down"], cost=cost, fees=fees, payout=payout, pnl=payout - cost - fees)

    async def on_user_event(self, ctx, msg: dict) -> None:
        if msg.get("event_type") == "trade":
            status = msg.get("status") or "MATCHED"
            if status not in ("MATCHED", "FAILED"):  # the same trade again, further on its way through the chain
                return
            tok = msg["asset_id"]
            size, price, fee = float(msg["size"]), float(msg["price"]), float(msg.get("fee") or 0)
            sign = 1.0 if msg["side"] == "BUY" else -1.0
            if status == "FAILED":  # the chain never took it: as if it had not been
                return self._undo(ctx, tok, sign * size, price, fee, msg)
            self.pos[tok] = self.pos.get(tok, 0.0) + sign * size
            self.cost[tok] = self.cost.get(tok, 0.0) + sign * size * price
            self.fees[tok] = self.fees.get(tok, 0.0) + fee
            if self.cash is not None:
                self.cash -= sign * size * price + fee
            oid = msg["order_id"]
            got = self.inflight.get(oid)
            if got is not None:  # the answer came first: these shares are in pos now
                left = got[1] - sign * size
                if abs(left) > 1e-9:
                    self.inflight[oid] = (got[0], left)
                else:
                    del self.inflight[oid]
            elif msg.get("trader_side") != "MAKER":  # a taker trade before its order's answer
                self.traded_early[oid] = self.traded_early.get(oid, 0.0) + sign * size
            w = self.by_asset.get(tok)
            if w is not None and msg.get("trader_side") == "MAKER":  # taker buys count at the answer
                w.spent_usd += sign * size * price
            elif w is not None and w.unknown and got is None and sign > 0:  # the order whose answer never came: it did buy
                w.spent_usd, w.buys, w.last_buy = w.spent_usd + size * price, w.buys + 1, ctx.now_ms()
            o = self.orders.get(msg["order_id"])
            if o is not None:
                o["matched"] += size
                if o["matched"] >= o["size"] - 1e-9:
                    self.orders.pop(msg["order_id"], None)
        elif msg.get("event_type") == "order" and msg.get("type") == "CANCELLATION":
            self.orders.pop(msg["id"], None)

    def _undo(self, ctx, tok: str, shares: float, price: float, fee: float, msg: dict) -> None:
        """A trade we had counted did not settle (``shares``: negative for a sale)."""
        self.pos[tok] = self.pos.get(tok, 0.0) - shares
        self.cost[tok] = self.cost.get(tok, 0.0) - shares * price
        self.fees[tok] = self.fees.get(tok, 0.0) - fee
        self.cash = None  # the venue knows better
        ctx.log("trade_failed", order_id=msg["order_id"], trade_id=msg.get("id"), token=tok, shares=shares, price=price)

    async def on_stop(self, ctx) -> None:
        if self.orders:
            await self._cancel_all(ctx)

    async def _cancel_all(self, ctx) -> None:
        try:
            await ctx.client.cancel_all()
        except Exception as e:
            ctx.log("order_link", decision_id=None, kind="cancel_all", answer_ts=ctx.now_ms(), status="rejected", error=str(e)[:200])

    # --------------------------------------------------------- evaluation
    def book_age_ms(self, ctx, w: Window) -> int | None:
        """How old the newest message of either token's book is (exchange clock)."""
        ts = max(ctx.book(w.up).ts, ctx.book(w.down).ts)
        return ctx.now_ms() - ts if ts else None

    def inventory(self, token: str) -> float:
        return self.pos.get(token, 0.0) + sum(s for t, s in self.inflight.values() if t == token)

    def fair_for(self, ctx, w: Window) -> tuple[Fair | None, str]:
        k, src = self.model.k_for(w.start_s, w.k_official)
        if src == "chainlink":
            w.k_seen = k
        elif src != "official" and w.k_seen is not None:
            k, src = w.k_seen, "chainlink"
        if k is None:
            return None, ""
        f = self.model.fair(ctx.now_ms(), w.start_s, w.end_s, k, src)
        return (self.pooled(ctx, w, f) if f is not None else None), src

    def book_mid_up(self, ctx, w: Window) -> float | None:
        """The book's price of Up: the Up mid, else one minus the Down mid, if tight enough."""
        for tok, flip in ((w.up, False), (w.down, True)):
            b = ctx.book(tok)
            bb, ba = b.best_bid, b.best_ask
            if bb is not None and ba is not None and (ba - bb) / 1e6 <= self.p["mkt_max_spread"] + 1e-9:
                m = (bb + ba) / 2e6
                return 1.0 - m if flip else m
        return None

    def pooled(self, ctx, w: Window, f: Fair) -> Fair:
        wt = self.p["mkt_w"]
        fade = self.p["mkt_w_fade_s"]
        if wt > 0 and fade > 0 and f.secs_left < fade:
            wt *= max(0.0, f.secs_left) / fade
        if wt <= 0:
            return f
        m = self.book_mid_up(ctx, w)
        if m is None:
            return f
        return replace(f, p_up=pool(f.p_up, m, wt), p_model=f.p_up, mid=m)

    def features(self, ctx, w: Window, f: Fair | None, k_src: str) -> dict:
        now = ctx.now_ms()
        spot, spot_src = self.model.ref.price(now)
        sig = self.model.sigmas()
        bu, bd = ctx.book(w.up), ctx.book(w.down)
        up_bids, up_asks = top_levels(bu.bids, 5, True), top_levels(bu.asks, 5, False)
        dn_bids, dn_asks = top_levels(bd.bids, 5, True), top_levels(bd.asks, 5, False)
        bid_d, ask_d = sum(s for _, s in up_bids), sum(s for _, s in up_asks)
        prim = self.model.ref.last.get(self.model.ref.primary)
        return {
            "window": w.slug, "series": w.series, "exch_ts": ctx.seen_ts, "recv_ts": ctx.seen_recv,
            "secs_left": w.end_s - now / 1000, "k": f.k if f else None, "k_src": k_src, "k_official": w.k_official,
            "own_k": self.model.own_twap_at(w.start_s), "basis": self.model.basis, "twap_err": self.model.twap_err,
            "spot": spot, "spot_src": spot_src, "spot_age_ms": (now - prim[0]) if prim else None,
            "spot_lead": self.model.ref.lead_price(now)[0] if self.model.ref.primary == "chainlink" else None,
            "cl_twap": self.model.chainlink_twap_at(now // 1000),
            "s10": sig["s10"], "s60": sig["s60"], "s300": sig["s300"], "sigma": sig["model"],
            "p_up": f.p_up if f else None, "p_model": (f.p_model if f.p_model is not None else f.p_up) if f else None,
            "mean": f.mean if f else None, "sd": f.sd if f else None,
            "up_bids": up_bids, "up_asks": up_asks, "down_bids": dn_bids, "down_asks": dn_asks,
            "up_mid": mid(up_bids, up_asks), "down_mid": mid(dn_bids, dn_asks),
            "imbalance_up": (bid_d - ask_d) / (bid_d + ask_d) if bid_d + ask_d > 0 else None,
            "pos_up": self.inventory(w.up), "pos_down": self.inventory(w.down),
            "open_orders": sum(1 for o in self.orders.values() if o["window"] == w.slug),
            "spent_usd": w.spent_usd, "book_age_ms": self.book_age_ms(ctx, w),
        }

    async def _evaluate(self, ctx, w: Window) -> None:
        now = ctx.now_ms()
        if self.busy or now - w.last_eval < self.p["eval_ms"]:
            return
        w.last_eval = now
        f, k_src = self.fair_for(ctx, w)
        w.last_fair = f or w.last_fair
        feats = None
        if self.p["features_ms"] > 0 and now - w.last_features >= self.p["features_ms"]:
            w.last_features = now
            feats = self.features(ctx, w, f, k_src)
            ctx.log("features", **feats)
        if why := self.closed(ctx, now):
            self.busy = True
            try:
                await self.on_closed(ctx, w, why)
            finally:
                self.busy = False
        if f is None or why and why not in STILL_OPEN:
            return
        if self.p["need_official_k"] and k_src != "official":
            self.hold(ctx, w, "no_official_k")
            return
        if self.p["max_host_lag_ms"] > 0:
            lag = ctx.host_lag_ms()
            if lag > self.p["max_host_lag_ms"]:
                self.hold(ctx, w, "server_lag", host_lag_ms=round(lag))
                return
        age = self.book_age_ms(ctx, w)
        if self.p["max_book_age_ms"] > 0 and age is not None and age > self.p["max_book_age_ms"]:
            # the feed is late or missing: prices have moved on, the book may not have
            self.busy = True
            try:
                await self.on_stale_book(ctx, w, age)
            finally:
                self.busy = False
            return
        self.busy = True
        try:
            await (self.get_out if why else self.act)(ctx, w, f, k_src)
        finally:
            self.busy = False

    def closed(self, ctx, now: int) -> str:
        """Why no bot should trade now, whatever its rule: the exchange stands still, has just begun again, is about to stop or
        doesn't keep up (``guard``), or every source of the coin's price has gone quiet."""
        return ctx.closed() or ("price_stale" if self.model.ref.price(now)[1].endswith("-stale") else "")

    async def on_closed(self, ctx, w: Window, why: str) -> None:
        """Nothing new, and nothing of ours stays in the book: what rests there is a gift to whoever trades first."""
        self.hold(ctx, w, why)
        ids = [oid for oid, o in self.orders.items() if o["window"] == w.slug]
        if ids and ctx.now_ms() - w.last_pull >= PULL_AGAIN_MS:
            w.last_pull = ctx.now_ms()
            await self.cancel(ctx, w, ids, self.decide(ctx, w, "cancel", why, order_ids=ids))

    async def get_out(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        """Before a stop, while orders still go through: sell what the bot's rule would sell. Most hold to the end."""

    async def on_stale_book(self, ctx, w: Window, age: int) -> None:
        """No new orders while the book is older than ``max_book_age_ms``
        (makers also pull what rests: see FairMaker)."""
        self.hold(ctx, w, "stale_book", book_age_ms=age)

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    # ----------------------------------------------------------- logging
    def hold(self, ctx, w: Window, reason: str, **fields) -> None:
        now = ctx.now_ms()
        if now - w.holds.get(reason, -10**15) < self.p["hold_log_ms"]:
            return
        w.holds[reason] = now
        ctx.log("decision", decision_id=None, window=w.slug, action="hold", reason=reason,
                p_up=w.last_fair.p_up if w.last_fair else None, **fields)

    def decide(self, ctx, w: Window, action: str, reason: str, **fields) -> str:
        self.n_dec += 1
        did = f"{ctx.bot_id}-{self.n_dec}"
        ctx.log("decision", decision_id=did, window=w.slug, action=action, reason=reason,
                p_up=w.last_fair.p_up if w.last_fair else None, book_age_ms=self.book_age_ms(ctx, w), **fields)
        return did

    # ------------------------------------------------------------- orders
    async def _cash(self, ctx) -> float | None:
        """What it has to spend, orders that rest not taken off; asked for once, then kept up with its own trades.
        None: the venue did not say."""
        if self.cash is None:
            try:
                bal = await ctx.client.get_balance_allowance(asset_type="COLLATERAL")
                self.cash = bal.balance / 1e6
            except Exception:
                pass
        return self.cash

    async def _can_pay(self, ctx, w: Window, usd: float, did: str) -> bool:
        """False (and a ``no_balance`` hold) when the order would only be rejected for balance:
        20 Dec 03-09 UTC the a1 bots, out of their bankroll, sent 12,000 orders the venue refused."""
        if await self._cash(ctx) is None:
            return True
        reserved = sum((o["size"] - o["matched"]) * o["price"] for o in self.orders.values())
        if usd > self.cash - reserved + 1e-9:
            if "no_balance" not in w.holds:  # once per window
                self.hold(ctx, w, "no_balance", cash=round(self.cash, 2), reserved=round(reserved, 2), usd=usd,
                          decision=did)
            return False
        return True

    def _balance_reject(self, err: str) -> None:
        m = re.search(r"balance: (\d+)", err)
        if m:
            self.cash = int(m.group(1)) / 1e6

    def _failed(self, ctx, w: Window, e: Exception, row: dict) -> bool:
        """An order that ended in an exception. False if nobody knows what became of it: what it traded, if anything, still
        reaches us as trades, the balance is asked for again and the window gets no second buy. After a refusal that has nothing
        to do with the order itself, or no answer at all, every bot waits (``guard.refused``)."""
        known = not_placed(e)
        ctx.log("order_link", **row, answer_ts=ctx.now_ms(), status="rejected" if known else "unknown", error=str(e)[:200])
        if not isinstance(e, BEFORE_SENDING):
            ctx.trouble(e)
        if known:
            self._balance_reject(str(e))
        else:
            w.unknown, self.cash = True, None
        return known

    def _may_buy(self, ctx, w: Window, did: str) -> bool:
        if w.unknown:
            self.hold(ctx, w, "order_unknown", decision=did)
        return not w.unknown

    async def buy_now(self, ctx, w: Window, token: str, usd: float, max_price: float, did: str,
                      order_type: str = "FAK"):
        """Market BUY of ``usd`` pUSD at prices up to ``max_price``."""
        if not self._may_buy(ctx, w, did) or not await self._can_pay(ctx, w, usd, did):
            return None
        t0 = ctx.now_ms()
        age = self.book_age_ms(ctx, w)
        amount, worst = f"{usd:.2f}", price_arg(max_price, ctx.tick(token))
        try:
            resp = await ctx.client.place_market_order(token_id=token, side="BUY", amount=amount, max_price=worst,
                                                       order_type=order_type)
        except Exception as e:
            self._failed(ctx, w, e, dict(decision_id=did, window=w.slug, kind=order_type, token=token, side="BUY",
                                         outcome=w.outcome(token), amount=amount, price=max_price, send_ts=t0, book_age_ms=age))
            return None
        if not resp.ok:
            self._balance_reject(resp.message or "")
        status = getattr(resp, "status", None) if resp.ok else "canceled"
        ctx.log("order_link", decision_id=did, window=w.slug, kind=order_type, token=token, side="BUY",
                outcome=w.outcome(token), amount=amount, price=max_price, send_ts=t0, answer_ts=ctx.now_ms(),
                status=status, book_age_ms=age,
                order_id=getattr(resp, "order_id", None), error=None if resp.ok else resp.message,
                shares=str(getattr(resp, "taking_amount", "")) if resp.ok else None)
        if resp.ok and status == "matched" and resp.taking_amount:
            # shares matched but not yet in pos: the ones whose trade message has not arrived
            left = float(resp.taking_amount) - self.traded_early.pop(resp.order_id, 0.0)
            if left > 1e-9:
                self.inflight[resp.order_id] = (token, left)
            w.spent_usd += float(resp.making_amount or 0)
            w.buys, w.last_buy = w.buys + 1, ctx.now_ms()
        return resp

    async def sell_now(self, ctx, w: Window, token: str, shares: float, min_price: float, did: str,
                       order_type: str = "FAK"):
        """Market SELL of ``shares`` we hold, at prices down to ``min_price``."""
        t0 = ctx.now_ms()
        age = self.book_age_ms(ctx, w)
        size = f"{math.floor(shares * 100 + 1e-6) / 100:.2f}"
        row = dict(decision_id=did, window=w.slug, kind=order_type, token=token, side="SELL", outcome=w.outcome(token),
                   size=size, price=min_price, send_ts=t0, book_age_ms=age)
        worst = price_arg(min_price, ctx.tick(token), up=True)
        try:
            resp = await ctx.client.place_market_order(token_id=token, side="SELL", shares=size, min_price=worst,
                                                       order_type=order_type)
        except Exception as e:
            self._failed(ctx, w, e, row)
            return None
        status = getattr(resp, "status", None) if resp.ok else "canceled"
        ctx.log("order_link", **row, answer_ts=ctx.now_ms(), status=status, order_id=getattr(resp, "order_id", None),
                error=None if resp.ok else resp.message, shares=str(getattr(resp, "making_amount", "")) if resp.ok else None)
        if resp.ok and status == "matched" and resp.making_amount:
            left = -float(resp.making_amount) - self.traded_early.pop(resp.order_id, 0.0)
            if left < -1e-9:
                self.inflight[resp.order_id] = (token, left)
        return resp

    async def bid(self, ctx, w: Window, token: str, price: float, size: float, did: str):
        """A post-only BUY limit order (GTC)."""
        if not self._may_buy(ctx, w, did) or not await self._can_pay(ctx, w, price * size, did):
            return None
        t0 = ctx.now_ms()
        age = self.book_age_ms(ctx, w)
        try:
            resp = await ctx.client.place_limit_order(token_id=token, side="BUY", price=f"{price:.2f}",
                                                      size=f"{size:.2f}", post_only=True)
        except Exception as e:
            if not self._failed(ctx, w, e, dict(decision_id=did, window=w.slug, kind="GTC-post", token=token, side="BUY",
                                                outcome=w.outcome(token), price=price, size=size, send_ts=t0, book_age_ms=age)):
                await self._cancel_all(ctx)  # it may rest in the book, and we don't know its number
            return None
        if not resp.ok:
            self._balance_reject(resp.message or "")
        status = getattr(resp, "status", None) if resp.ok else "canceled"
        ctx.log("order_link", decision_id=did, window=w.slug, kind="GTC-post", token=token, side="BUY",
                outcome=w.outcome(token), price=price, size=size, send_ts=t0, answer_ts=ctx.now_ms(), status=status,
                book_age_ms=age, order_id=getattr(resp, "order_id", None), error=None if resp.ok else resp.message)
        if resp.ok and status == "live":
            o = self.orders.setdefault(resp.order_id, {"token": token, "price": price, "size": size,
                                                        "matched": 0.0, "window": w.slug})
            if o["matched"] >= size - 1e-9:  # filled before the answer came back
                self.orders.pop(resp.order_id, None)
        return resp

    async def cancel(self, ctx, w: Window, ids: list[str], did: str | None):
        if not ids:
            return None
        t0 = ctx.now_ms()
        try:
            resp = await ctx.client.cancel_orders(order_ids=ids)
        except Exception as e:  # they may still rest there: they stay on our list, and are cancelled again
            ctx.log("order_link", decision_id=did, window=w.slug, kind="cancel", order_ids=ids, send_ts=t0,
                    answer_ts=ctx.now_ms(), status="rejected", error=str(e)[:200])
            return None
        for oid in ids:  # canceled, or no longer cancelable (filled or gone)
            self.orders.pop(oid, None)
        ctx.log("order_link", decision_id=did, window=w.slug, kind="cancel", order_ids=ids, send_ts=t0,
                answer_ts=ctx.now_ms(), status="done", canceled=list(resp.canceled),
                not_canceled=dict(resp.not_canceled))
        return resp


def price_arg(price: float, tick: float, up: bool = False) -> str:
    """The worst price of a market order as sent to the venue: on the market's own step, as the SDK demands. A buy's is
    floored, so it never pays more than ``price`` ('{:.2f}' turned a 0.999 cap into 1.00), a sell's goes ``up``."""
    top = round(1 / tick) - 1
    n = max(1, math.ceil(price / tick - 1e-6)) if up else min(top, math.floor(price / tick + 1e-6))
    return f"{n * tick:.4f}".rstrip("0").rstrip(".")


def mid(bids: list, asks: list) -> float | None:
    if not bids or not asks:
        return None
    return (bids[0][0] + asks[0][0]) / 2


__all__ = ["MIN_SHARES", "StrategyBot", "TICK", "Window", "kelly_fraction", "max_buy_price", "price_arg", "taker_fee",
           "window_from_market"]
