"""The first strategy bots of the plan (section 6, build step 8).

- ``TwapTaker`` (A1): buys whichever side the book sells cheaper than the
  TWAP model's probability by more than the taker fee plus ``edge_min``.
- ``LateTaker`` (A3): the same, only in the final ``only_last_s`` seconds
  and only on an exact price to beat.
- ``FairMaker`` (B1 with B5 close-out): rests post-only bids on Up and Down
  around the model price, skewed by inventory; pulls them before the close
  and when the reference price jumps.
- ``ChainArb`` (C3): the 15-minute window ends on the same TWAP as its
  third 5-minute window and starts on the same TWAP as its first. In the
  third 5-minute window, when the two prices to beat differ (official
  numbers, or our own TWAPs with a margin before those are out), one pair of
  tokens (15m Up + 5m Down if K5 >= K15, else 5m Up + 15m Down) pays at
  least 1 in every outcome, so buying it below 1 after fees locks a profit.
  It also prices the 15m market from the 5m book (``rv``) and buys the 15m
  side that is cheap against that.

All sizes are in shares or pUSD of the demo balance; every action and every
reason not to act is logged (see ``base.py``). Parameters can be set from
the command line: ``polysim-replay ... --bot polysim.strategy.bots:TwapTaker=a1
--param a1.edge_min=0.03``.
"""

from __future__ import annotations

import math

from .base import MIN_SHARES, TICK, StrategyBot, Window, kelly_fraction, max_buy_price, taker_fee
from .fair import Fair, norm_cdf, norm_ppf


def _floor_tick(p: float) -> float:
    return math.floor(p / TICK + 1e-9) * TICK


class TwapTaker(StrategyBot):
    strategy = "A1-twap-taker"
    defaults = {**StrategyBot.defaults,
                "edge_min": 0.03,  # model probability minus price minus fee, per share
                "max_order_usd": 25.0,
                "max_window_usd": 60.0,
                "min_price": 0.03,
                "max_price": 0.97,
                "stop_before_end_s": 2.0,
                "only_last_s": 0.0,  # > 0: trade only this many seconds before the close
                "need_exact_k": 0,  # 1: only with the official or Chainlink price to beat
                "cooldown_ms": 1500,
                # 14 Dec replays: away from the close the book is as good a forecaster as the model,
                # and buying wherever the model alone is above the ask bought its errors
                "mkt_w": 0.5}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.next_ms = 0

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now = ctx.now_ms()
        if f.secs_left < p["stop_before_end_s"]:
            return self.hold(ctx, w, "too_close_to_end")
        if p["only_last_s"] > 0 and f.secs_left > p["only_last_s"]:
            return self.hold(ctx, w, "too_early")
        if p["need_exact_k"] and k_src not in ("official", "chainlink"):
            return self.hold(ctx, w, "k_not_exact", k_src=k_src)
        best = None
        for outcome in ("Up", "Down"):
            q = f.p_up if outcome == "Up" else 1.0 - f.p_up
            tok = w.token(outcome)
            ask_u = ctx.book(tok).best_ask
            if ask_u is None:
                continue
            ask = ask_u / 1e6
            edge = q - ask - taker_fee(ask, p["fee_rate"])
            if best is None or edge > best[0]:
                best = (edge, outcome, tok, q, ask)
        if best is None:
            return self.hold(ctx, w, "no_ask")
        edge, outcome, tok, q, ask = best
        info = {"outcome": outcome, "q": q, "ask": ask, "edge_before_fee": q - ask, "edge_after_fee": edge,
                "k_src": k_src}
        if edge < p["edge_min"]:
            return self.hold(ctx, w, "edge_below_min", **info)
        if not p["min_price"] <= ask <= p["max_price"]:
            return self.hold(ctx, w, "price_out_of_range", **info)
        if now < self.next_ms:
            return self.hold(ctx, w, "cooldown", **info)
        limit = max_buy_price(q, p["edge_min"], p["fee_rate"])
        kelly = kelly_fraction(q, ask, taker_fee(ask, p["fee_rate"]))
        want = p["kelly_frac"] * kelly * p["bankroll"]
        room = p["max_window_usd"] - w.spent_usd
        if room < MIN_SHARES * ask:
            return self.hold(ctx, w, "window_cap_reached", spent_usd=w.spent_usd, **info)
        usd, clip = want, "kelly"
        for cap, name in ((p["max_order_usd"], "max_order"), (room, "max_window")):
            if cap < usd:
                usd, clip = cap, name
        if usd < MIN_SHARES * ask:
            if want >= 0.5 * MIN_SHARES * ask:  # round a near-miss up to the 5-share minimum
                usd, clip = MIN_SHARES * ask, "min_size_up"
            else:
                return self.hold(ctx, w, "below_min_size", kelly=kelly, want_usd=want, **info)
        usd = math.floor(usd * 100) / 100
        did = self.decide(ctx, w, "buy", "edge", kelly=kelly, want_usd=want, usd=usd, clipped_by=clip,
                          limit=limit, **info)
        self.next_ms = now + p["cooldown_ms"]
        await self.buy_now(ctx, w, tok, usd, limit, did)


class LateTaker(TwapTaker):
    """A3: the final-minute TWAP lock. Most of the final average is already
    fixed late in a window, so the model is far surer than the book there
    (14 Dec replays: Brier 0.07 against the mid's 0.26 at 10-30 s left).
    Buys the side the book sells below the model, only in the last
    ``only_last_s`` seconds and only on an exact price to beat."""

    strategy = "A3-late-taker"
    defaults = {**TwapTaker.defaults,
                "only_last_s": 90.0,
                "need_exact_k": 1,
                "edge_min": 0.02,
                "max_price": 0.99,
                "max_order_usd": 30.0,
                "max_window_usd": 100.0,
                "cooldown_ms": 1000}


class FairMaker(StrategyBot):
    strategy = "B1-fair-maker"
    defaults = {**StrategyBot.defaults,
                "half_spread": 0.02,  # quote this far below the model price on each side
                "skew_per_share": 0.0005,  # move both quotes against our net Up inventory
                "size": 10.0,  # shares per quote
                "max_inventory": 60.0,  # net Up minus Down shares where we stop adding to that side
                "requote_ticks": 1,
                "requote_ms": 500,
                "pull_before_end_s": 20.0,  # B5: no quotes in the last seconds
                "pull_move_usd": 25.0,  # B5: pull when the reference moved this much in 2 s
                "pull_pause_ms": 3000,
                "max_window_usd": 250.0,  # stop bidding in a window once fills cost this much
                "mkt_w": 0.5,  # quote around the model pooled with the book (see TwapTaker)
                "min_price": 0.03,
                "max_price": 0.97}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.pause_until = 0
        self.last_quote_ms: dict[str, int] = {}

    def _quotes(self, w: Window) -> dict[str, tuple[str, dict]]:
        return {o["token"]: (oid, o) for oid, o in self.orders.items() if o["window"] == w.slug}

    async def _pull(self, ctx, w: Window, reason: str) -> None:
        ids = [oid for oid, _ in self._quotes(w).values()]
        if ids:
            did = self.decide(ctx, w, "cancel", reason, order_ids=ids)
            await self.cancel(ctx, w, ids, did)
        else:
            self.hold(ctx, w, reason)

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now = ctx.now_ms()
        if f.secs_left < p["pull_before_end_s"]:
            return await self._pull(ctx, w, "close_out")
        spot, _ = self.model.ref.price(now)
        then = self.model.tape.value(now // 1000 - 2)
        if spot is not None and then is not None and abs(spot - then) >= p["pull_move_usd"]:
            self.pause_until = now + p["pull_pause_ms"]
            return await self._pull(ctx, w, "spot_jump")
        if now < self.pause_until:
            return await self._pull(ctx, w, "paused")
        if w.spent_usd >= p["max_window_usd"]:  # cash stays locked until settlement
            return await self._pull(ctx, w, "window_cap_reached")
        inv = self.inventory(w.up) - self.inventory(w.down)
        fair = {"Up": f.p_up, "Down": 1.0 - f.p_up}
        skew = p["skew_per_share"] * inv
        target = {"Up": fair["Up"] - p["half_spread"] - skew, "Down": fair["Down"] - p["half_spread"] + skew}
        quotes = self._quotes(w)
        for outcome in ("Up", "Down"):
            tok = w.token(outcome)
            ask_u = ctx.book(tok).best_ask
            px = _floor_tick(target[outcome])
            if ask_u is not None:
                px = min(px, round(ask_u / 1e6 - TICK, 2))
            px = round(px, 2)
            why = None
            if ask_u is None or ctx.book(tok).best_bid is None:
                why = "no_book"
            elif (outcome == "Up" and inv >= p["max_inventory"]) or (outcome == "Down" and inv <= -p["max_inventory"]):
                why = "max_inventory"
            elif not p["min_price"] <= px <= p["max_price"]:
                why = "price_out_of_range"
            cur = quotes.get(tok)
            info = {"outcome": outcome, "fair": fair[outcome], "target": target[outcome], "price": px, "inv": inv,
                    "k_src": k_src}
            if why:
                if cur:
                    did = self.decide(ctx, w, "cancel", why, order_ids=[cur[0]], **info)
                    await self.cancel(ctx, w, [cur[0]], did)
                else:
                    self.hold(ctx, w, why, **info)
                continue
            if cur and abs(cur[1]["price"] - px) < p["requote_ticks"] * TICK - 1e-9:
                self.hold(ctx, w, "quote_ok", **info)
                continue
            if now - self.last_quote_ms.get(tok, -10**15) < p["requote_ms"]:
                self.hold(ctx, w, "requote_wait", **info)
                continue
            self.last_quote_ms[tok] = now
            if cur:
                did = self.decide(ctx, w, "requote", "fair_moved", old_price=cur[1]["price"], order_ids=[cur[0]],
                                  **info)
                resp = await self.cancel(ctx, w, [cur[0]], did)
                if resp is None or cur[0] not in resp.canceled:
                    continue
            else:
                did = self.decide(ctx, w, "quote", "new_quote", **info)
            await self.bid(ctx, w, tok, px, p["size"], did)


class ChainArb(StrategyBot):
    strategy = "C3-chain-arb"
    defaults = {**StrategyBot.defaults,
                "series": "5m,15m",
                "lock": 1,  # buy the locked pair in the third 5m window
                "lock_edge_min": 0.01,  # 1 - (ask_a + ask_b + fees), per pair
                "k_margin_usd": 0.0,  # min |K5 - K15| when both are official numbers
                "k_margin_own_usd": 15.0,  # ... when either is our own TWAP (gap to Chainlink sd ~3 USD)
                "max_pair_usd": 50.0,
                "max_window_pairs_usd": 150.0,
                "rv": 1,  # buy the 15m side that is cheap against the 5m book
                "rv_edge_min": 0.04,
                "rv_max_spread": 0.04,  # only read the 5m book when its spread is at most this
                "max_order_usd": 20.0,
                "max_window_usd": 60.0,
                "cooldown_ms": 2000,
                "stop_before_end_s": 2.0}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.next_ms = 0
        self.pairs_usd: dict[str, float] = {}

    def _sub_window(self, w15: Window, now_s: float) -> Window | None:
        for w in self.windows.values():
            if w.series == "5m" and w15.start_s <= w.start_s and w.end_s <= w15.end_s and \
                    w.start_s <= now_s < w.end_s:
                return w
        return None

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        if w.series != "15m":
            return
        now = ctx.now_ms()
        if f.secs_left < self.p["stop_before_end_s"]:
            return self.hold(ctx, w, "too_close_to_end")
        w5 = self._sub_window(w, now / 1000)
        if w5 is None:
            return self.hold(ctx, w, "no_5m_window")
        f5, k5_src = self.fair_for(ctx, w5)
        if f5 is None:
            return self.hold(ctx, w, "no_5m_fair")
        if self.p["lock"] and w5.end_s == w.end_s and await self._lock(ctx, w, w5):
            return
        if self.p["rv"]:
            await self._rv(ctx, w, f, w5, f5, k_src, k5_src)

    async def _lock(self, ctx, w15: Window, w5: Window) -> bool:
        p = self.p
        if w15.k_official is not None and w5.k_official is not None:
            dk, margin, k_src = w5.k_official - w15.k_official, p["k_margin_usd"], "official"
        else:
            # Gamma publishes the official price to beat minutes into a window: use our own
            # TWAPs (same basis, so it cancels) with a wider margin
            k5, s5 = self.model.k_for(w5.start_s, w5.k_official)
            k15, s15 = self.model.k_for(w15.start_s, w15.k_official)
            if k5 is None or k15 is None:
                self.hold(ctx, w15, "lock_no_k")
                return False
            dk, margin, k_src = k5 - k15, p["k_margin_own_usd"], f"{s5}/{s15}"
        if abs(dk) < margin:
            self.hold(ctx, w15, "lock_k_too_close", dk=dk, k_src=k_src)
            return False
        a, b = ((w15, "Up"), (w5, "Down")) if dk >= 0 else ((w5, "Up"), (w15, "Down"))
        ta, tb = a[0].token(a[1]), b[0].token(b[1])
        ba, bb = ctx.book(ta), ctx.book(tb)
        if ba.best_ask is None or bb.best_ask is None:
            self.hold(ctx, w15, "lock_no_ask")
            return False
        pa, pb = ba.best_ask / 1e6, bb.best_ask / 1e6
        cost = pa + pb + taker_fee(pa, p["fee_rate"]) + taker_fee(pb, p["fee_rate"])
        info = {"dk": dk, "k_src": k_src, "leg_a": f"{a[0].series} {a[1]}", "leg_b": f"{b[0].series} {b[1]}", "ask_a": pa,
                "ask_b": pb, "pair_cost": cost, "edge": 1.0 - cost}
        if 1.0 - cost < p["lock_edge_min"]:
            self.hold(ctx, w15, "lock_edge_below_min", **info)
            return False
        if ctx.now_ms() < self.next_ms:
            self.hold(ctx, w15, "cooldown", **info)
            return False
        depth = min(ba.asks[ba.best_ask], bb.asks[bb.best_ask]) / 1e6
        room = p["max_window_pairs_usd"] - self.pairs_usd.get(w15.slug, 0.0)
        n = min(depth, p["max_pair_usd"] / cost, room / cost)
        if n < MIN_SHARES:
            self.hold(ctx, w15, "lock_below_min_size", depth=depth, **info)
            return False
        n = math.floor(n * 100) / 100
        did = self.decide(ctx, w15, "buy_pair", "locked_pair", shares=n, **info)
        self.next_ms = ctx.now_ms() + p["cooldown_ms"]
        ra = await self.buy_now(ctx, a[0], ta, n * pa, pa, did, order_type="FOK")
        if ra is None or not ra.ok or getattr(ra, "status", "") != "matched":
            return True
        got = float(ra.taking_amount or 0)
        self.pairs_usd[w15.slug] = self.pairs_usd.get(w15.slug, 0.0) + got * cost
        rb = await self.buy_now(ctx, b[0], tb, max(got * pb, MIN_SHARES * pb), pb, did, order_type="FAK")
        if rb is None or not rb.ok or getattr(rb, "status", "") != "matched":
            self.decide(ctx, w15, "leg_risk", "second_leg_missed", shares=got, **info)
        return True

    async def _rv(self, ctx, w15: Window, f15: Fair, w5: Window, f5: Fair, k_src: str, k5_src: str) -> None:
        p = self.p
        b5 = ctx.book(w5.up)
        if b5.best_bid is None or b5.best_ask is None:
            return self.hold(ctx, w15, "rv_no_5m_book")
        bid5, ask5 = b5.best_bid / 1e6, b5.best_ask / 1e6
        if ask5 - bid5 > p["rv_max_spread"] + 1e-9:
            return self.hold(ctx, w15, "rv_5m_spread_wide", spread5=ask5 - bid5)
        p5 = min(max((bid5 + ask5) / 2, 0.005), 0.995)
        # the 5m market's view of where its final TWAP lands against K5 ...
        m5 = norm_ppf(p5) * f5.sd
        # ... carried to the 15m end: K5 - K15 + that, plus the moves after the 5m end
        sig = self.model.sigmas()["model"] or 0.0
        spot = self.model.ref.price(ctx.now_ms())[0] or f15.mean
        rest = max(0.0, w15.end_s - w5.end_s)
        sd = math.sqrt(f5.sd ** 2 + (sig * spot) ** 2 * rest)
        p15 = norm_cdf((f5.k - f15.k + m5) / sd) if sd > 0 else 0.5
        best = None
        for outcome in ("Up", "Down"):
            q = p15 if outcome == "Up" else 1.0 - p15
            tok = w15.token(outcome)
            a = ctx.book(tok).best_ask
            if a is None:
                continue
            ask = a / 1e6
            edge = q - ask - taker_fee(ask, p["fee_rate"])
            if best is None or edge > best[0]:
                best = (edge, outcome, tok, q, ask)
        if best is None:
            return self.hold(ctx, w15, "rv_no_15m_ask")
        edge, outcome, tok, q, ask = best
        info = {"outcome": outcome, "p15_chain": p15, "p15_model": f15.p_up, "p5_mid": p5, "q": q, "ask": ask,
                "edge_after_fee": edge, "k_src": k_src, "k5_src": k5_src}
        if edge < p["rv_edge_min"]:
            return self.hold(ctx, w15, "rv_edge_below_min", **info)
        if ctx.now_ms() < self.next_ms:
            return self.hold(ctx, w15, "cooldown", **info)
        kelly = kelly_fraction(q, ask, taker_fee(ask, p["fee_rate"]))
        room = p["max_window_usd"] - w15.spent_usd
        if room < MIN_SHARES * ask:
            return self.hold(ctx, w15, "window_cap_reached", spent_usd=w15.spent_usd, **info)
        usd = min(p["kelly_frac"] * kelly * p["bankroll"], p["max_order_usd"], room)
        if usd < MIN_SHARES * ask:
            return self.hold(ctx, w15, "below_min_size", kelly=kelly, **info)
        usd = math.floor(usd * 100) / 100
        limit = max_buy_price(q, p["rv_edge_min"], p["fee_rate"])
        did = self.decide(ctx, w15, "buy", "rv_edge", kelly=kelly, usd=usd, limit=limit, **info)
        self.next_ms = ctx.now_ms() + p["cooldown_ms"]
        await self.buy_now(ctx, w15, tok, usd, limit, did)


__all__ = ["ChainArb", "FairMaker", "LateTaker", "TwapTaker"]
