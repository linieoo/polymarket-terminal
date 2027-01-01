"""The first strategy bots of the plan (section 6, build step 8).

- ``TwapTaker`` (A1): buys whichever side the book sells cheaper than the
  TWAP model's probability by more than the taker fee plus ``edge_min``.
- ``LateTaker`` (A3): the same, only in the final ``only_last_s`` seconds
  and only on an exact price to beat.
- ``LeadTaker`` (A4): ``LateTaker`` pricing the open seconds of the final
  average from the exchanges' nowcast of Chainlink (``spot_lead``).
- ``FairMaker`` (B1 with B5 close-out): rests post-only bids on Up and Down
  around the model price, skewed by inventory; pulls them before the close
  and when the reference price jumps.
- ``BidJoiner`` (P1): ``PairMaker`` joining the best bid on both sides.
- ``PairTaker`` (C1) and ``PairMaker`` (C2): build Up + Down pairs for
  less than 1 over a window (see their docstrings).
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

import bisect
import functools
import math
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

from .base import FINE, MIN_SHARES, TICK, StrategyBot, Window, kelly_fraction, max_buy_price, min_sell_price, taker_fee
from .fair import Fair, leader_wrong, norm_cdf, norm_ppf
from ..config import rules_of
from ..events import BookSnapshot, LevelUpdate, PriceTick
from ..minutes import MinuteFeed

NEW_YORK = ZoneInfo("America/New_York")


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
                "whole_cents": 0,  # 1: the most it pays is a whole cent, as before 23 Dec 2026 (a1fav, which never changes)
                "cooldown_ms": 1500,
                # sizing: "kelly" (kelly_frac of bankroll on the model's q), "flat" (max_order_usd
                # every time) or "edge" (size_lo at edge_min rising to max_order_usd at
                # edge_min + size_edge_span: bigger where the edge after fees is bigger)
                # regime filter: trade only while the leader 60 s into a window went on to win in at
                # least regime_min of the last regime_n windows (17-18 Dec: a1fav made +$1,060 when
                # 12-window continuation >= 0.67, lost $740 below it); 0 = off
                # volatility gate: trade only while the 5-minute per-second volatility of the reference
                # price is at least this (0 = off). a1fav 17-19 Dec: buys at s300 >= 8e-5 made +6.6%,
                # >= 1e-4 +16% (t 2.2), all buys +1.2%
                "min_s300": 0.0,
                # quiet hours: no buys from skip_from_h to skip_to_h UTC (17-19 Dec: the model takers
                # lost at 07-10 UTC on both days, a1fav -$622 there vs +$1,434 the rest); equal = off
                "skip_from_h": 0,
                "skip_to_h": 0,
                "regime_n": 0,
                "regime_min": 0.67,
                # risk guards (19-20 Dec: the a1 bots bled their $1,000 in a calm market where the book
                # was better calibrated than the model). Day stop: no buys for the rest of the UTC day
                # once that day's settled P&L is below -max_day_loss_usd (0 = off).
                "max_day_loss_usd": 0.0,
                # breaker: the mean return per $1 (after fee) of the last cb_n settled buys, real or
                # shadow, below cb_min pauses real buys; paused, the bot logs shadow buys instead and
                # resumes once their mean is back at cb_min (0 = off)
                "cb_n": 0,
                "cb_min": 0.0,
                # calm mode: while s300 < calm_s300 the bot trades with its params overridden by calm,
                # "key=value,key=value" (a1fx: a1fav at s300 >= 1e-4, s1's late settings below; 17-20
                # Dec backtest +$642/+$8 before/after 19 Dec 09 UTC against a1fav's +$378/-$1,135); 0 = off
                "calm_s300": 0.0,
                "calm": "",
                # one buy side per window: holding one token, hold "one_side" for the other (since 17
                # Dec a1fav lost ~$1,000 in the 126 windows where it ended holding both sides)
                "one_side": 0,
                # hold "too_close_to_k" while |model mean - price to beat| < this many USD: 17-21 Dec
                # 80c+ buys with BTC under $15 past K won 73-85% (Chainlink vs exchange noise); 0 = off
                "min_k_dist_usd": 0.0,
                "size_mode": "kelly",
                "size_lo": 10.0,
                "size_edge_span": 0.05,
                # 14 Dec replays: away from the close the book is as good a forecaster as the model,
                # and buying wherever the model alone is above the ask bought its errors
                "mkt_w": 0.5}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.next_ms = 0
        self.early: dict[str, str] = {}  # window -> leader 60 s in
        self.cont: deque = deque(maxlen=max(1, int(self.p["regime_n"]) or 1))  # 1: that leader won
        self.cb_open: dict[str, list] = {}  # window -> [(outcome, price)] buys not settled yet
        self.cb_spent: dict[str, float] = {}  # window -> shadow pUSD (counts against max_window_usd)
        self.cb_rets: deque = deque(maxlen=max(1, int(self.p["cb_n"]) or 1))
        self.day: tuple[int, float] = (-1, 0.0)  # (UTC day, settled P&L that day)
        self.base_p = self.p
        self.calm_p = dict(self.p)
        for kv in filter(None, (x.strip() for x in self.p["calm"].split(","))):
            k, v = kv.split("=", 1)
            if k not in self.p or k.startswith("calm"):
                raise ValueError(f"{type(self).__name__}: calm: unknown parameter {k!r}")
            self.calm_p[k] = type(self.p[k])(v) if not isinstance(self.p[k], str) else v

    def _window_end(self, ctx, w: Window, winner: str) -> None:
        cost = sum(self.cost.get(w.token(o), 0.0) + self.fees.get(w.token(o), 0.0) for o in ("Up", "Down"))
        pnl = self.pos.get(w.token(winner), 0.0) - cost
        d = ctx.now_ms() // 86_400_000
        self.day = (d, (self.day[1] if self.day[0] == d else 0.0) + pnl)
        self.cb_spent.pop(w.slug, None)
        for outcome, px in self.cb_open.pop(w.slug, ()):
            self.cb_rets.append(((1.0 if outcome == winner else 0.0) - px - taker_fee(px, self.p["fee_rate"])) / px)
        super()._window_end(ctx, w, winner)
        lead = self.early.pop(w.slug, None)
        if lead is not None:
            self.cont.append(1 if lead == winner else 0)

    def _regime_ok(self, ctx, w: Window, f: Fair, now: int) -> bool:
        p = self.p
        if w.slug not in self.early and now / 1000 - w.start_s >= 60:
            spot = self.model.ref.price(now)[0]
            if spot is not None:
                self.early[w.slug] = "Up" if spot > f.k else "Down"
        if p["regime_n"] <= 0:
            return True
        if len(self.cont) < p["regime_n"]:
            self.hold(ctx, w, "regime_warmup", seen=len(self.cont))
            return False
        rate = sum(self.cont) / len(self.cont)
        if rate < p["regime_min"]:
            self.hold(ctx, w, "choppy_regime", continuation=rate)
            return False
        return True

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        if self.base_p["calm_s300"] > 0:
            s300 = self.model.sigmas()["s300"]
            self.p = self.calm_p if s300 is not None and s300 < self.base_p["calm_s300"] else self.base_p
        p = self.p
        now = ctx.now_ms()
        if not self._regime_ok(ctx, w, f, now):
            return
        if p["skip_from_h"] != p["skip_to_h"]:
            h = now // 3_600_000 % 24
            a, b = int(p["skip_from_h"]), int(p["skip_to_h"])
            if (a <= h < b) if a < b else (h >= a or h < b):
                return self.hold(ctx, w, "quiet_hours", hour=h)
        if p["min_s300"] > 0:
            s300 = self.model.sigmas()["s300"]
            if s300 is None or s300 < p["min_s300"]:
                return self.hold(ctx, w, "calm_market", s300=s300)
        if f.secs_left < p["stop_before_end_s"]:
            return self.hold(ctx, w, "too_close_to_end")
        if p["only_last_s"] > 0 and f.secs_left > p["only_last_s"]:
            return self.hold(ctx, w, "too_early")
        if p["need_exact_k"] and k_src not in ("official", "chainlink"):
            return self.hold(ctx, w, "k_not_exact", k_src=k_src)
        if p["min_k_dist_usd"] > 0 and abs(f.mean - f.k) < p["min_k_dist_usd"]:
            return self.hold(ctx, w, "too_close_to_k", k_dist_usd=round(f.mean - f.k, 2))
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
        if p["one_side"] and self.inventory(w.down if outcome == "Up" else w.up) > 0:
            return self.hold(ctx, w, "one_side", **info)
        limit = max_buy_price(q, p["edge_min"], p["fee_rate"], TICK if p["whole_cents"] else FINE)
        kelly = kelly_fraction(q, ask, taker_fee(ask, p["fee_rate"]))
        if p["size_mode"] == "flat":
            want = p["max_order_usd"]
        elif p["size_mode"] == "edge":
            x = min(1.0, max(0.0, (edge - p["edge_min"]) / p["size_edge_span"]))
            want = p["size_lo"] + x * (p["max_order_usd"] - p["size_lo"])
        else:
            want = p["kelly_frac"] * kelly * p["bankroll"]
        room = p["max_window_usd"] - w.spent_usd - self.cb_spent.get(w.slug, 0.0)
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
        if p["max_day_loss_usd"] > 0 and self.day[0] == now // 86_400_000 and self.day[1] < -p["max_day_loss_usd"]:
            return self.hold(ctx, w, "day_loss_limit", day_pnl=round(self.day[1], 2), **info)
        self.next_ms = now + p["cooldown_ms"]
        if p["cb_n"] > 0:
            self.cb_open.setdefault(w.slug, []).append((outcome, ask))
            if len(self.cb_rets) >= p["cb_n"]:
                mean = sum(self.cb_rets) / len(self.cb_rets)
                if mean < p["cb_min"]:
                    self.cb_spent[w.slug] = self.cb_spent.get(w.slug, 0.0) + usd
                    self.decide(ctx, w, "shadow_buy", "breaker", cb_mean=mean, usd=usd, limit=limit, **info)
                    return
        did = self.decide(ctx, w, "buy", "edge", kelly=kelly, want_usd=want, usd=usd, clipped_by=clip,
                          limit=limit, **info)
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


class LeadTaker(LateTaker):
    """A4: the late taker on the exchanges' nowcast of Chainlink. The
    official result averages Chainlink's per-second prices; Chainlink
    reaches us about 0.9 s after it observes a price, while Coinbase and
    Binance prints arrive within ~0.1 s. In the last minute the seconds of
    the average still open are priced from the exchanges (moved by their
    learned gap to Chainlink) instead of Chainlink's last tick.

    Test it only on hours recorded with live Chainlink timing (the server's,
    from 14 Dec 21:40 UTC): the Chainlink history files are stamped about a
    second late, which would hand this bot a lead it never has live."""

    strategy = "A4-lead-taker"
    defaults = {**LateTaker.defaults,
                "spot_lead": 1,
                "only_last_s": 60.0,
                "edge_min": 0.03}


@functools.lru_cache(maxsize=64)
def us_open(start_s: int) -> bool:
    """Do five minutes starting then fall into 9:30-10:00 New York time on a weekday?"""
    t = datetime.fromtimestamp(start_s, NEW_YORK)
    return t.weekday() < 5 and 9 * 60 + 30 <= t.hour * 60 + t.minute < 10 * 60


class LockTaker(StrategyBot):
    """L1: buy the leader only when the window is all but decided. Late in a
    window most of the final 60 s average is either fixed or close, so the
    model's distance to the price to beat in standard deviations (``z``) says
    how locked the result is. 17-18 Dec live paper (292 5m windows): with
    z >= 3.5 and 20-120 s left the leader won every time (90 windows, asks
    at .90-.99 with thousands of shares, +1.4% a buy after fees); z >= 3
    lost once in 151. One buy per window, flat size, exact price to beat,
    fresh Chainlink, and the exchanges' nowcast on the same side.
    ``robust_sigma`` 1 sizes the sd with the largest of the 10/60/300 s
    volatilities (calm-then-jump minutes made z look bigger than it was).

    With the corrected model (``vol_model`` 2, ``spot_lead`` 1, ``twap_err0``
    1) z is on its true scale and z >= 2 takes the place of 3.5: 17-21 Dec it
    bought in 519 windows and lost none (z >= 3.5 on the old model: 430
    windows, 4 lost); on every price real takers paid, 2 of 426.
    ``exit_z``: sell the position when the model has it losing by this many
    sds (-0.5: the leader has changed) for ``exit_for_ms`` without a break.
    Replayed over the buys of 17-21 Dec a losing trade then cost about 75 %
    instead of all of it; without the wait, one-second spikes sold winners.
    -99 = hold to the end.
    ``exit_bid``: sell at once when our side's best bid is down to this price
    (0 = off). The market knows before the model does, so a wrong buy is sold
    near 0.45 instead of near 0.05: on 463 recorded windows with the exact
    delay a wrong buy cost 55 % instead of 89 %, 3 of 253 right ones were sold
    too, and the average stayed the same (+2.0 % a buy). It has to be at once:
    after half a second of waiting most of the gain was gone.
    ``z_min_95`` / ``z_min_98``: what z has to be for asks above 0.95 / 0.98
    (0: the same as below them). The dearer the share, the less a win pays, so
    the surer it has to be: 1.5 / 1.75 / 2 earned about 1.5 times as much as
    z >= 2 everywhere on the same days (573 windows, 4 lost).
    ``z_for_ms``: the leader must have been that sure for this long without a
    break (0 = not asked). Most wrong buys come in the first seconds of a
    spike: with 3000 (10-240 s left) 3 of 506 windows were wrong instead of
    11 of 715, for 13 % less in total.
    ``value_edge`` > 0: the price also has to be this much, after the fee, under
    the chance that this leader wins (``leader_wrong``, measured on 25,000
    windows). Made for hourly windows, whose takers sell favourites too cheap:
    790 of them, 18 Nov - 20 Dec, z >= 0.5, one $50 buy at the first price a
    real taker paid: +5.3 % a buy (t 2.1-2.4), 11 % of the buys lost. On top of
    the z bands it helps in 5-minute windows as well: 27 Nov - 14 Dec, 1,718
    windows, bands alone (g8) +1.8 % a buy (t 3.9), with 0.015 +2.5 % (t 4.5).
    ``slow_fair`` 1 (hourly windows only): from four minutes before the end back
    to the start, the distance and the chance come from ``minutes.LeadFair``
    (volatility of the last 5 minutes to 30 days and the hour of the week)
    instead of the 5-minute model, which knows nothing beyond 90 minutes. With
    ``value_edge`` 0.02, prices .50-.98 and 7-50 minutes left, one buy a window
    at the first price a real taker paid (790 BTC windows, 18 Nov - 20 Dec):
    +5.1 % with Bitcoin's direction hedged out (t 4.0, every week positive),
    +2 to +4 % when the price is 3-30 s old. Ether +1-3 % (t 1), 4 h nothing.
    ``max_buys`` / ``rebuy_ms``: more than one buy in a window, at least this
    far apart, on whichever side is cheap then (1: one buy, the default; not
    together with an exit). In hourly windows a favourite 3c under the fair
    price paid the same however many had been bought before it: 1 Sep - 17 Nov
    (1,864 windows the rule was not made from) one buy a window made +4.7 % a
    buy with the direction hedged out (t 6.3), five buys 5 minutes apart +5.3 %
    (t 8.8) on 3.5 times as many buys; 18 Nov - 20 Dec +2.9 % and +3.0 %.

    ``sell_edge`` (default 9: never): sell all shares of a side as soon as its
    best bid, after the fee, is this much over the chance that it wins (0: as
    soon as the market pays our fair price). It gives up part of the gain for
    much smaller swings. Hourly windows, five buys as above, sold at the next
    price somebody got 2 s or more after the signal: 1 Sep - 17 Nov $159 a day
    with a standard deviation of $199, against $171 and $405 when held to the
    end; 18 Nov - 20 Dec $42 and $150 against $24 and $360.

    ``both_sides`` 1: buy whichever side is ``value_edge`` or more under its
    chance to win, also the one that is behind (z bands and the nowcast check
    don't count then). Only worth it when sold early and with a fresh price:
    asks of 0.30-0.90, 5c under fair, five buys, sold at fair, $50 each: with a
    Bitcoin price 1 s old $217 a day (standard deviation $189) in the older
    windows and $131 ($204) in the newer ones, 5 s old $60 and nothing.
    ``skip_us_open`` 1: no buys in windows that start in the first half hour of
    US stock trading (9:30-10:00 New York time, Monday to Friday), when BTC
    moves more than the minutes before suggest. Over 90 days of BTC seconds
    (25,900 windows) the leader at z >= 1.5 was wrong there 11.0 % of the time,
    4.6 % otherwise; at z >= 2 3.9 % and 1.8 %.
    ``sigma_floor`` 4e-5 (about 3 bp a minute) belongs to it as well: in the
    calmest fifth of those days z >= 2 was wrong twice as often as usual,
    with the floor it was not. 14-21 Dec was never that calm.

    ``bet_kelly`` > 0: a buy costs this part of its full Kelly stake (chance to
    win, price, fee) of all the bot owns, at most ``usd``, instead of ``usd``
    every time: more where the bargain is better, less after losses, so it never
    runs dry. The g rule with ``value_edge`` 0.03 on three separate stretches
    (44 days of real takers' prices from 1 Nov, our books of 17-21 and 21-26
    Dec 2026): +2.7, +6.6 and +4.0 % a buy (t 4.4, 2.9, 2.4), and at 0.15 two
    weeks of random days ended at $2,400-5,500, one in twenty below
    $1,300-4,300, with a deepest fall of 9-29 %; $250 a buy without the edge
    (g8b) fell by 30-42 % and was broke in 8 of 100.

    ``top_up`` > 0 (with ``bet_kelly`` and ``max_buys``): the bet follows the
    gap. Whenever the gap of the moment asks for a stake at least this many
    dollars larger than what the window already holds, the difference is bought,
    always on the side bought first. linie's idea, 30 Dec 2026: "maybe fair price
    gap could affect sizing of the position". In 2,600 hourly windows (1 Sep -
    20 Dec, real takers' prices 1 s old, direction hedged out) a gap of 2-3c
    earned 2-3 % of the money, 5-7c 4-6 %, 10c and more 6-12 %; a quarter of
    Kelly that tops up by $20 or more made +5.1 and +4.2 % (t 8.0 and 4.3),
    $250 at the first 2c gap +4.0 and +3.2 % (t 5.4 and 2.7). On our own books
    of 22-30 Dec it fell by $290 at most, the flat bet by $3,165.
    ``early_edge`` / ``early_secs``: with more than ``early_secs`` left the price
    has to be ``early_edge`` under the chance instead of ``value_edge``. Before
    the last 40 minutes thin gaps of an hourly window have paid nothing since
    mid-November (past trades), nor in 96 live buys of h3b; 5c and more did.

    ``min_order`` 1 (with ``bet_kelly``): a small account. Where its own bet is
    under the exchange's smallest order (5 shares, about $3.20) it sends that,
    as long as the cash is there. linie, 31 Dec 2026: "what if we take h9 with
    $20 start, but with all the winnings to go back to the bot". On past hours
    (1 Sep - 20 Dec, days drawn at random) two weeks of h9 from $20 went broke
    in 18 % and ended at $76 in the middle, from $50 in 1 % and at $122; at the
    pace h9 had on paper by then in 38 % ($37) and 4 % ($77)."""

    strategy = "L1-lock-taker"
    defaults = {**StrategyBot.defaults,
                "z_min": 3.5,
                "min_secs_left": 20.0,
                "max_secs_left": 120.0,
                "min_ask": 0.90,
                "max_ask": 0.99,
                "usd": 50.0,
                "bet_kelly": 0.0,
                "min_order": 0,
                "top_up": 0.0,
                "early_edge": 0.0,
                "early_secs": 0.0,
                "robust_sigma": 0,
                "need_nowcast": 1,
                "max_spot_age_ms": 3000,
                "min_k_dist_usd": 0.0,  # see TwapTaker
                "z_min_95": 0.0,
                "z_min_98": 0.0,
                "z_for_ms": 0,
                "value_edge": 0.0,
                "slow_fair": 0,
                "max_buys": 1,
                "rebuy_ms": 0,
                "sell_edge": 9.0,
                "both_sides": 0,
                "skip_us_open": 0,
                "exit_z": -99.0,
                "exit_for_ms": 0,
                "exit_bid": 0.0}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        if self.p["max_buys"] > 1 and (self.p["exit_z"] > -90 or self.p["exit_bid"] > 0):
            raise ValueError("LockTaker: max_buys above 1 is for bots that hold to the end (no exit_z, no exit_bid)")
        if self.p["both_sides"] and self.p["value_edge"] <= 0:
            raise ValueError("LockTaker: both_sides needs value_edge")
        if self.p["top_up"] > 0 and (self.p["bet_kelly"] <= 0 or self.p["max_buys"] < 2 or self.p["both_sides"] or self.p["sell_edge"] < 1):
            raise ValueError("LockTaker: top_up needs bet_kelly and max_buys, and is for bots that hold one side to the end")
        if self.p["min_order"] and (self.p["bet_kelly"] <= 0 or self.p["top_up"] > 0):
            raise ValueError("LockTaker: min_order goes with bet_kelly, without top_up")
        self.losing_since: dict[str, int] = {}  # token -> when our side's z last fell below exit_z
        self.minutes = MinuteFeed.of("btc") if self.p["slow_fair"] else None

    def _dearest(self, z: float, w: Window, secs_left: float, win: float | None = None) -> float:
        """The highest price this z (or this chance to win) is sure enough for."""
        p = self.p
        z95 = p["z_min_95"] or p["z_min"]
        top = p["max_ask"] if z >= (p["z_min_98"] or z95) else min(p["max_ask"], 0.98 if z >= z95 else 0.95)
        if p["value_edge"] > 0:
            rate = float(rules_of(w.slug).fee.rate)
            win = 1.0 - leader_wrong(z, secs_left) if win is None else win
            edge = p["early_edge"] if p["early_edge"] > 0 and secs_left > p["early_secs"] else p["value_edge"]
            top = min(top, max_buy_price(win, edge, rate) or 0.0)
        return top

    def _lasting_z(self, w: Window, now: int, f: Fair, z: float) -> float | None:
        """The lowest z of the present leader over the last ``z_for_ms`` (negative if it was behind);
        None until the window has been watched that long without a gap."""
        span, sign, q = self.p["z_for_ms"], 1.0 if f.mean > f.k else -1.0, w.recent
        if q and now - q[-1][0] > 1000:
            q.clear()
        q.append((now, sign * z))
        while len(q) > 1 and q[1][0] <= now - span:
            q.popleft()
        return min(sign * v for _, v in q) if q[0][0] <= now - span else None

    def _z(self, f: Fair, k_src: str) -> float:
        sd = f.sd
        if self.p["robust_sigma"]:
            sig = self.model.sigmas()
            got = [v for v in (sig["s10"], sig["s60"], sig["s300"]) if v is not None]
            if got and sig["model"]:
                e2 = self.model.twap_err ** 2 * (2 if k_src == "own" else 1)
                ratio = max(got) / sig["model"]
                sd = math.sqrt(max(f.sd * f.sd - e2, 0.0) * max(ratio, 1.0) ** 2 + e2)
        return abs(f.mean - f.k) / sd if sd > 0 else float("inf")

    def _leader(self, w: Window, f: Fair, k_src: str, now: int) -> tuple[float | None, float | None]:
        """(the leader's lead in standard deviations, its chance to win if the minute history says it);
        (None, None) while that history is needed and missing."""
        if self.minutes is None or f.secs_left <= 240 or f.k <= 0:
            return self._z(f, k_src), None
        return self.minutes.fair.chance(now / 1000, w.end_s, f.mean, f.k) or (None, None)

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now, exact = ctx.now_ms(), k_src in ("official", "chainlink")
        if w.spent_usd > 0 and p["sell_edge"] < 1 and await self._sell_dear(ctx, w, f, k_src, now):
            return
        if w.spent_usd > 0 and (max(w.buys, 1) >= p["max_buys"] or now - w.last_buy < p["rebuy_ms"]):
            return await self._hold_or_exit(ctx, w, f, k_src)
        z, win = self._leader(w, f, k_src, now)
        if z is None:
            return self.hold(ctx, w, "no_minute_history")
        low = z
        if p["z_for_ms"] and exact:
            low = self._lasting_z(w, now, f, z)
        if not p["min_secs_left"] <= f.secs_left <= p["max_secs_left"]:
            return self.hold(ctx, w, "outside_slice")
        if not exact:
            return self.hold(ctx, w, "k_not_exact", k_src=k_src)
        if p["skip_us_open"] and us_open(w.end_s - 300):  # the last five minutes of a longer window
            return self.hold(ctx, w, "us_open")
        age = self._spot_age(now)
        if age is None or age > p["max_spot_age_ms"]:
            return self.hold(ctx, w, "spot_stale", spot_age_ms=age)
        outcome = "Up" if f.mean > f.k else "Down"
        info = {"outcome": outcome, "z": z, "mean": f.mean, "k": f.k, "sd": f.sd, "k_src": k_src, "spot_age_ms": age}
        if win is not None:
            info["win"] = win
        if p["both_sides"]:
            return await self._buy_cheap(ctx, w, f, 1.0 - leader_wrong(z, f.secs_left) if win is None else win, info)
        if z < p["z_min"]:
            return self.hold(ctx, w, "not_locked", **info)
        if p["z_for_ms"]:
            info["z_low"] = low
            if low is None or low < p["z_min"]:
                return self.hold(ctx, w, "not_locked_long_enough", **info)
        if abs(f.mean - f.k) < p["min_k_dist_usd"]:
            return self.hold(ctx, w, "too_close_to_k", **info)
        if p["need_nowcast"]:
            lead, _ = self.model.ref.lead_price(now)
            if lead is None or (lead > f.k) != (outcome == "Up"):
                return self.hold(ctx, w, "nowcast_disagrees", lead=lead, **info)
        tok = w.token(outcome)
        ask_u = ctx.book(tok).best_ask
        if ask_u is None:
            return self.hold(ctx, w, "no_ask", **info)
        ask = ask_u / 1e6
        if not p["min_ask"] <= ask <= p["max_ask"]:
            return self.hold(ctx, w, "ask_out_of_range", ask=ask, **info)
        limit = self._dearest(low, w, f.secs_left, win)
        if ask > limit:
            return self.hold(ctx, w, "too_dear_for_z", ask=ask, limit=limit, **info)
        usd = await self._stake(ctx, w, 1.0 - leader_wrong(low, f.secs_left) if win is None else win, ask, limit)
        if p["top_up"] > 0 and w.spent_usd > 0:
            if self.inventory(w.token("Down" if outcome == "Up" else "Up")) > 0:
                return self.hold(ctx, w, "holds_other_side", ask=ask, **info)
            usd = round(usd - w.spent_usd, 2)
            if usd < p["top_up"]:
                return self.hold(ctx, w, "already_bought", ask=ask, usd=usd, spent_usd=w.spent_usd, **info)
        if usd < MIN_SHARES * ask:
            return self.hold(ctx, w, "below_min_size", ask=ask, usd=usd, **info)
        did = self.decide(ctx, w, "buy", "locked", ask=ask, usd=usd, limit=limit, **info)
        await self.buy_now(ctx, w, tok, usd, limit, did)

    async def get_out(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        if w.spent_usd > 0 and not (self.p["sell_edge"] < 1 and await self._sell_dear(ctx, w, f, k_src, ctx.now_ms())):
            await self._hold_or_exit(ctx, w, f, k_src)

    async def _stake(self, ctx, w: Window, win: float, ask: float, limit: float) -> float:
        """The dollars of a buy at ``ask`` with this chance to win (``bet_kelly``)."""
        p = self.p
        if p["bet_kelly"] <= 0:
            return p["usd"]
        cash, rate = await self._cash(ctx) or 0.0, float(rules_of(w.slug).fee.rate)
        owns = cash + sum(x.spent_usd for x in self.windows.values() if not x.ended)
        usd = min(p["usd"], math.floor(100 * p["bet_kelly"] * kelly_fraction(win, ask, taker_fee(ask, rate)) * owns) / 100)
        least = math.ceil(100 * MIN_SHARES * limit - 1e-6) / 100  # still 5 shares when it pays its highest price
        if p["min_order"] and usd < least:
            return least if least + MIN_SHARES * taker_fee(limit, rate) <= cash else 0.0
        return usd

    def _spot_age(self, now: int) -> int | None:
        prim = self.model.ref.last.get(self.model.ref.primary)
        return now - prim[0] if prim else None

    async def _buy_cheap(self, ctx, w: Window, f: Fair, win: float, info: dict) -> None:
        """Buy the side, ahead or behind, that costs ``value_edge`` less than its chance to win (the better bargain of two)."""
        p, best, seen = self.p, None, {}
        rate = float(rules_of(w.slug).fee.rate)
        leader = info["outcome"]
        for outcome, worth in ((leader, win), ("Down" if leader == "Up" else "Up", 1.0 - win)):
            ask_u = ctx.book(w.token(outcome)).best_ask
            if ask_u is None:
                continue
            ask = seen[f"ask_{outcome.lower()}"] = ask_u / 1e6
            limit = min(p["max_ask"], max_buy_price(worth, p["value_edge"], rate) or 0.0)
            if p["min_ask"] <= ask <= limit and (best is None or worth - ask > best[0]):
                best = (worth - ask, outcome, ask, limit, worth)
        if best is None:
            return self.hold(ctx, w, "too_dear" if seen else "no_ask", **{**info, "win": win}, **seen)
        _, outcome, ask, limit, worth = best
        usd = await self._stake(ctx, w, worth, ask, limit)
        if usd < MIN_SHARES * ask:
            return self.hold(ctx, w, "below_min_size", ask=ask, usd=usd, **{**info, "outcome": outcome, "win": worth})
        did = self.decide(ctx, w, "buy", "cheap", ask=ask, usd=usd, limit=limit, leader=leader,
                          **{**info, "outcome": outcome, "win": worth})
        await self.buy_now(ctx, w, w.token(outcome), usd, limit, did)

    async def _sell_dear(self, ctx, w: Window, f: Fair, k_src: str, now: int) -> bool:
        """Sell a side we hold once the market pays ``sell_edge`` more for it than it is worth."""
        p, age = self.p, self._spot_age(now)
        if k_src not in ("official", "chainlink") or f.sd <= 0 or f.secs_left < 60 or age is None or age > p["max_spot_age_ms"]:
            return False
        z, win = self._leader(w, f, k_src, now)
        if z is None:
            return False
        win = 1.0 - leader_wrong(z, f.secs_left) if win is None else win
        up = win if f.mean > f.k else 1.0 - win
        rate = float(rules_of(w.slug).fee.rate)
        for outcome, worth in (("Up", up), ("Down", 1.0 - up)):
            tok = w.token(outcome)
            shares, bid_u = self.inventory(tok), ctx.book(tok).best_bid
            limit = min_sell_price(worth, p["sell_edge"], rate)
            if shares < MIN_SHARES or bid_u is None or limit is None or bid_u / 1e6 < limit:
                continue
            did = self.decide(ctx, w, "sell", "dear", outcome=outcome, z=z, win=worth, bid=bid_u / 1e6, limit=limit,
                              shares=shares, mean=f.mean, k=f.k, sd=f.sd, k_src=k_src)
            await self.sell_now(ctx, w, tok, shares, limit, did)  # what the bids don't take is tried again next time
            return True
        return False

    async def _hold_or_exit(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        if (p["exit_z"] <= -90 and p["exit_bid"] <= 0) or f.sd <= 0 or f.secs_left < 2:
            return self.hold(ctx, w, "already_bought")
        for outcome, sign in (("Up", 1.0), ("Down", -1.0)):
            tok = w.token(outcome)
            shares = self.inventory(tok)
            if shares < MIN_SHARES:  # the venue's smallest order
                continue
            z = sign * (f.mean - f.k) / f.sd
            bid_u = ctx.book(tok).best_bid
            why = "price_stop" if bid_u is not None and bid_u / 1e6 <= p["exit_bid"] else self._leader_changed(ctx, tok, z, k_src)
            if why not in ("price_stop", "leader_changed"):
                return self.hold(ctx, w, why, z=z)
            if bid_u is None:
                return self.hold(ctx, w, "no_bid", z=z)
            bid = bid_u / 1e6
            did = self.decide(ctx, w, "sell", why, outcome=outcome, z=z, bid=bid, shares=shares,
                              mean=f.mean, k=f.k, sd=f.sd, k_src=k_src)
            await self.sell_now(ctx, w, tok, shares, max(0.001, 0.7 * bid), did)  # a miss is tried again next time
            return
        self.hold(ctx, w, "already_bought")

    def _leader_changed(self, ctx, tok: str, z: float, k_src: str) -> str:
        """"leader_changed" once the model has had our side losing for long enough, else the reason to hold."""
        p, now = self.p, ctx.now_ms()
        if p["exit_z"] <= -90 or k_src not in ("official", "chainlink"):
            return "already_bought"
        age = self._spot_age(now)
        if age is None or age > p["max_spot_age_ms"]:
            return "already_bought"
        if z >= p["exit_z"]:
            self.losing_since.pop(tok, None)
            return "already_bought"
        return "maybe_losing" if now - self.losing_since.setdefault(tok, now) < p["exit_for_ms"] else "leader_changed"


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
                "min_book_spread": 0.0,  # quote only while the book's spread is at least this wide (B2)
                # 1: once filled on one side of a window, stop bidding the other (m1 live 17-18 Dec:
                # windows with both sides filled lost $900, one-sided ones made $950)
                "one_side": 0,
                "min_price": 0.03,
                "max_price": 0.97}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.pause_until = 0
        self.last_quote_ms: dict[str, int] = {}

    def _quotes(self, w: Window) -> dict[str, tuple[str, dict]]:
        return {o["token"]: (oid, o) for oid, o in self.orders.items() if o["window"] == w.slug}

    def adjust_targets(self, w: Window, target: dict[str, float]) -> dict[str, float]:
        """Last say on the bid prices (subclasses)."""
        return target

    def _spread_without_us(self, ctx, w: Window, tok: str) -> float:
        """The token's spread without our own quotes (live, our bid on this
        token is in its bids and our bid on the other token, mirrored, in its
        asks; on paper neither is, and this is the plain spread)."""
        book = ctx.book(tok)
        other = w.down if tok == w.up else w.up
        mine_bid = {}
        mine_ask = {}
        for o in self.orders.values():
            if o["window"] != w.slug:
                continue
            left_u = int(round((o["size"] - o.get("matched", 0.0)) * 1e6))
            if o["token"] == tok:
                pu = int(round(o["price"] * 1e6))
                mine_bid[pu] = mine_bid.get(pu, 0) + left_u
            elif o["token"] == other:
                pu = 1_000_000 - int(round(o["price"] * 1e6))
                mine_ask[pu] = mine_ask.get(pu, 0) + left_u
        bids = [pu for pu, su in book.bids.items() if su > mine_bid.get(pu, 0)]
        asks = [pu for pu, su in book.asks.items() if su > mine_ask.get(pu, 0)]
        if not bids or not asks:
            return 1.0
        return (min(asks) - max(bids)) / 1e6

    async def _pull(self, ctx, w: Window, reason: str, **fields) -> None:
        ids = [oid for oid, _ in self._quotes(w).values()]
        if ids:
            did = self.decide(ctx, w, "cancel", reason, order_ids=ids, **fields)
            await self.cancel(ctx, w, ids, did)
        else:
            self.hold(ctx, w, reason, **fields)

    async def on_stale_book(self, ctx, w: Window, age: int) -> None:
        """Quotes resting on a book we no longer see are free options for
        whoever does (the feed ran ~4 s late for minutes on 15 Dec): pull
        them when the whole feed is late. A market that is only quiet while
        the others keep coming has not changed: those quotes stay."""
        feed_age = ctx.now_ms() - ctx.seen_ts if ctx.seen_ts else None
        if feed_age is not None and feed_age > self.p["max_book_age_ms"]:
            await self._pull(ctx, w, "feed_late", feed_age_ms=feed_age)  # decide() logs book_age_ms
        else:
            self.hold(ctx, w, "stale_book", book_age_ms=age)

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
        target = self.adjust_targets(w, target)
        quotes = self._quotes(w)
        for outcome in ("Up", "Down"):
            tok = w.token(outcome)
            ask_u = ctx.book(tok).best_ask
            px = _floor_tick(target[outcome])
            if ask_u is not None:
                px = min(px, round(ask_u / 1e6 - TICK, 2))
            px = round(px, 2)
            why = None
            bid_u = ctx.book(tok).best_bid
            if ask_u is None or bid_u is None:
                why = "no_book"
            elif p["min_book_spread"] > 0 and self._spread_without_us(ctx, w, tok) < p["min_book_spread"] - 1e-9:
                why = "book_tight"
            elif (outcome == "Up" and inv >= p["max_inventory"]) or (outcome == "Down" and inv <= -p["max_inventory"]):
                why = "max_inventory"
            elif p["one_side"] and self.inventory(w.down if outcome == "Up" else w.up) > 0:
                why = "one_side"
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


class WideMaker(FairMaker):
    """B2: ``FairMaker`` that quotes only while the book is wide (spread of at
    least ``min_book_spread``). In tight books the makers ahead of us are
    faster and better informed (B1 was picked off on 14 Dec, 1 s mark-out
    -0.017); a wide book is where a quote near fair value adds liquidity that
    is missing, and fills there may be less adversely selected."""
    strategy = "B2-wide-maker"
    defaults = {**FairMaker.defaults, "min_book_spread": 0.04, "half_spread": 0.015}


class UnderdogTaker(StrategyBot):
    """D1: buys the underdog side, a few minutes before the close, when its
    ask is in ``min_price``-``max_price`` and the book is tight. No model: the
    bet is that the crowd's price leans too far towards the favourite there
    (polysim-marketcal, 13-15 Dec, 465 windows: favourites at 0.5-0.9 lost
    2-7c per share at 4 min (5m) and 1.5-10 min (15m) before the end; about
    1.5-2 standard errors, so this bot exists to test it out of sample)."""
    strategy = "D1-underdog-taker"
    defaults = {**StrategyBot.defaults,
                "min_price": 0.25,
                "max_price": 0.48,
                "max_spread": 0.02,
                "from_left_s_5m": 270.0,  # entry time: this many seconds before the end ...
                "until_left_s_5m": 150.0,  # ... down to this many
                "from_left_s_15m": 600.0,
                "until_left_s_15m": 120.0,
                "usd": 10.0,  # one buy per window
                "tries": 3,  # FAK attempts per window (an unfilled one leaves nothing)
                "retry_ms": 2000,
                "mkt_w": 0.0}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.tried: dict[str, tuple[int, int]] = {}  # window -> (attempts, next allowed ms)

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        secs = f.secs_left
        lo, hi = (p["until_left_s_15m"], p["from_left_s_15m"]) if w.series == "15m" else \
            (p["until_left_s_5m"], p["from_left_s_5m"])
        if not lo <= secs <= hi:
            return self.hold(ctx, w, "outside_entry_time")
        if w.spent_usd > 0 or self.inventory(w.up) or self.inventory(w.down):
            return self.hold(ctx, w, "already_in")
        up = ctx.book(w.up)
        if up.best_bid is None or up.best_ask is None:
            return self.hold(ctx, w, "no_book")
        bid, ask = up.best_bid / 1e6, up.best_ask / 1e6
        if ask - bid > p["max_spread"] + 1e-9:
            return self.hold(ctx, w, "wide_book", spread=round(ask - bid, 4))
        outcome = "Up" if bid + ask < 1.0 else "Down"
        tok = w.token(outcome)
        dask_u = ctx.book(tok).best_ask
        if dask_u is None:
            return self.hold(ctx, w, "no_ask")
        price = dask_u / 1e6
        info = {"outcome": outcome, "ask": price, "up_mid": round((bid + ask) / 2, 4), "p_model": f.p_up}
        if not p["min_price"] <= price <= p["max_price"]:
            return self.hold(ctx, w, "price_out_of_range", **info)
        n, next_ms = self.tried.get(w.slug, (0, 0))
        if n >= p["tries"]:
            return self.hold(ctx, w, "tries_used", **info)
        if ctx.now_ms() < next_ms:
            return self.hold(ctx, w, "retry_wait", **info)
        self.tried[w.slug] = (n + 1, ctx.now_ms() + int(p["retry_ms"]))
        usd = max(p["usd"], MIN_SHARES * price)
        usd = math.ceil(usd * 100) / 100
        did = self.decide(ctx, w, "buy", "underdog", usd=usd, limit=price, attempt=n + 1, **info)
        await self.buy_now(ctx, w, tok, usd, price, did)


class MomentumTaker(StrategyBot):
    """E1: follows a fast BTC move on Binance into the 5m book before it is
    priced (rules shared by linie's friend, 15 Dec: "Replica" and "V3").

    ``mode`` "replica": big entry (window second ``big_from_s``-``big_to_s``,
    a move of ``big_move_usd`` over ``big_lookback_ms``): up to ``big_shares``
    at most ``big_max_price``, once per window; small entry (``small_from_s``-
    ``small_to_s``, ``small_move_usd`` over ``small_lookback_ms``): $``small_usd``
    up to ``small_max_price``, at most ``small_tries`` per window,
    ``small_pause_ms`` apart. ``mode`` "v3": the move is ``v3_move_bp`` basis
    points over ``v3_lookback_ms``; early entry (15-150 s) like the big one,
    late entry (155-255 s) $5 when the ask is 0.23-0.75, limit min(0.75, ask +
    0.02), two tries 20 s apart. ``late`` 1 adds the last-minute buy (from
    240 s: $30 move in 5 s, BTC within $20 of the window's start price on the
    wrong side, ask 0.01-0.05, $``late_usd`` with limit 0.05). ``filter`` 1
    takes an entry only if the model's probability of that side (Chainlink
    TWAP, no book blending) beats the price plus fee by ``filter_edge``.
    Execution is ours: FAK at the limit after the order latency."""
    strategy = "E1-momentum-taker"
    defaults = {**StrategyBot.defaults,
                "mode": "replica",
                "src": "binance",
                "big_from_s": 10.0, "big_to_s": 271.0, "big_move_usd": 12.0, "big_lookback_ms": 6000,
                "big_shares": 50.0, "big_max_price": 0.46,
                "small_from_s": 150.0, "small_to_s": 285.0, "small_move_usd": 20.0, "small_lookback_ms": 1000,
                "small_usd": 5.0, "small_max_price": 0.90, "small_tries": 9, "small_pause_ms": 12000,
                "v3_move_bp": 2.0, "v3_lookback_ms": 3000,
                "late": 0, "late_from_s": 240.0, "late_move_usd": 30.0, "late_lookback_ms": 5000,
                "late_start_slack_usd": 20.0, "late_usd": 5.0, "late_max_price": 0.05,
                "filter": 0, "filter_edge": 0.03,
                "max_src_age_ms": 500,
                "eval_ms": 50, "max_book_age_ms": 500, "mkt_w": 0.0}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.hist: deque = deque()  # (ts, price) of the source, last ``keep_ms``
        self.keep_ms = 400_000
        self.done: dict[tuple[str, str], list[int]] = {}  # (window, entry) -> accepted attempt times

    def on_market_event_sync(self, ctx, ev) -> bool:
        if type(ev) is PriceTick and ev.source == self.p["src"]:
            try:
                px = float(ev.price)
            except ValueError:
                px = 0.0
            if px > 0:
                self.hist.append((ev.ts, px))
                while self.hist and self.hist[0][0] < ev.ts - self.keep_ms:
                    self.hist.popleft()
        return super().on_market_event_sync(ctx, ev)

    def _px_at(self, t: int) -> float | None:
        """Last source price at or before ``t``."""
        h = self.hist
        if not h or h[0][0] > t:
            return None
        i = bisect.bisect_right(h, (t, float("inf"))) - 1
        return h[i][1] if i >= 0 else None

    def _tried(self, w: Window, entry: str) -> list[int]:
        return self.done.setdefault((w.slug, entry), [])

    async def _buy(self, ctx, w: Window, f: Fair, entry: str, side: int, usd: float, limit: float,
                   ask_range: tuple[float, float] | None = None, **info) -> bool:
        outcome = "Up" if side > 0 else "Down"
        tok = w.token(outcome)
        ask_u = ctx.book(tok).best_ask
        if ask_u is None:
            self.hold(ctx, w, "no_ask", entry=entry)
            return False
        ask = ask_u / 1e6
        if ask_range and not ask_range[0] <= ask <= ask_range[1]:
            self.hold(ctx, w, "ask_out_of_range", entry=entry, ask=ask)
            return False
        if ask > limit + 1e-9:
            self.hold(ctx, w, "ask_above_limit", entry=entry, ask=ask, limit=limit)
            return False
        if self.p["filter"]:
            q = f.p_up if side > 0 else 1.0 - f.p_up
            if q - ask - taker_fee(ask, self.p["fee_rate"]) < self.p["filter_edge"]:
                self.hold(ctx, w, "filter", entry=entry, ask=ask, q=q)
                return False
        usd = math.ceil(max(usd, MIN_SHARES * ask) * 100) / 100
        self._tried(w, entry).append(ctx.now_ms())
        did = self.decide(ctx, w, "buy", entry, outcome=outcome, ask=ask, limit=limit, usd=usd,
                          p_model=f.p_up, **info)
        await self.buy_now(ctx, w, tok, usd, limit, did)
        return True

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now = ctx.now_ms()
        if not self.hist or now - self.hist[-1][0] > p["max_src_age_ms"]:
            return self.hold(ctx, w, "source_stale")
        sec = now / 1000 - w.start_s
        last = self.hist[-1][1]

        def move(lookback_ms):
            old = self._px_at(now - int(lookback_ms))
            return None if old is None else last - old

        if p["late"] and sec >= p["late_from_s"] and not self._tried(w, "late"):
            mv = move(p["late_lookback_ms"])
            start = self._px_at(w.start_s * 1000)
            if mv is not None and start is not None and abs(mv) >= p["late_move_usd"]:
                side = 1 if mv > 0 else -1
                if (last - start) * side >= -p["late_start_slack_usd"]:
                    if await self._buy(ctx, w, f, "late", side, p["late_usd"], p["late_max_price"],
                                       ask_range=(0.01, p["late_max_price"]), move=mv):
                        return
        if p["mode"] == "v3":
            old = self._px_at(now - int(p["v3_lookback_ms"]))
            if old is None:
                return self.hold(ctx, w, "no_history")
            bp = (last - old) / old * 1e4
            if abs(bp) < p["v3_move_bp"]:
                return self.hold(ctx, w, "no_signal")
            side = 1 if bp > 0 else -1
            if 15 <= sec < 150 and not self._tried(w, "early"):
                await self._buy(ctx, w, f, "early", side, p["big_shares"] * p["big_max_price"], p["big_max_price"],
                                move_bp=bp)
            elif 155 <= sec <= 255:
                tries = self._tried(w, "v3late")
                if len(tries) < 2 and (not tries or now - tries[-1] >= 20_000):
                    ask_u = ctx.book(w.token("Up" if side > 0 else "Down")).best_ask
                    if ask_u is not None:
                        await self._buy(ctx, w, f, "v3late", side, 5.0, min(0.75, ask_u / 1e6 + 0.02),
                                        ask_range=(0.23, 0.75), move_bp=bp)
            return
        # replica
        if p["big_from_s"] <= sec <= p["big_to_s"] and not self._tried(w, "big"):
            mv = move(p["big_lookback_ms"])
            if mv is not None and abs(mv) >= p["big_move_usd"]:
                if await self._buy(ctx, w, f, "big", 1 if mv > 0 else -1, p["big_shares"] * p["big_max_price"],
                                   p["big_max_price"], move=mv):
                    return
        if p["small_from_s"] <= sec <= p["small_to_s"]:
            tries = self._tried(w, "small")
            if len(tries) < p["small_tries"] and (not tries or now - tries[-1] >= p["small_pause_ms"]):
                mv = move(p["small_lookback_ms"])
                if mv is not None and abs(mv) >= p["small_move_usd"]:
                    await self._buy(ctx, w, f, "small", 1 if mv > 0 else -1, p["small_usd"], p["small_max_price"],
                                    move=mv)
                    return
        self.hold(ctx, w, "no_signal")


class SpotMoveTaker(MomentumTaker):
    """F: buys the side that BTC's move since the window opened (on
    ``src``, Binance by default) points to, inside an entry slice of the
    window, at most ``tries`` FAK attempts ``retry_ms`` apart, $``usd`` each,
    held to settlement. Built from public write-ups of 5m/15m bots (15 Dec):

    - late momentum (dev.to "176 trades"): 15m minutes 8-12, move > 0.20%,
      ask at most 0.72; ``f1`` and its 5m analogue ``f1s``.
    - late snipe: 15m minute 13+, move > 0.10%, buy at 0.93-0.97 (``f2``,
      5m analogue ``f2s``).
    - post-shakeout (crypticorn): 15m after minute 5, the direction has held
      ``hold_ms``, the move is not chased past ``max_move_bp``, a tight book,
      a mispriced ask (``f3``).
    - last seconds (Archetapp gist): 5m T-15..T-5 s, small move, the
      Polymarket favourite agrees (``need_leader``), ask up to 0.95 (``f4``).

    ``max_range_bp`` > 0 skips windows where the source's high-low range over
    the last ``range_ms`` exceeds it (the write-ups' choppy-market filter)."""
    strategy = "F-spot-move-taker"
    defaults = {**MomentumTaker.defaults,
                "series": "15m",
                "from_s_5m": 160.0, "to_s_5m": 240.0,  # entry slice, seconds since the window opened
                "from_s_15m": 480.0, "to_s_15m": 720.0,
                "min_move_bp": 20.0,  # move since the open, basis points
                "max_move_bp": 0.0,  # > 0: skip moves already larger (don't chase)
                "hold_ms": 0,  # > 0: the move had the same sign and min size this long ago too
                "min_ask": 0.05, "max_ask": 0.72,
                "max_spread": 0.0,  # > 0: skip books wider than this
                "need_leader": 0,  # 1: the Polymarket favourite (mid > 0.5) is the same side
                "max_range_bp": 0.0, "range_ms": 3_600_000,
                "usd": 20.0, "tries": 3, "retry_ms": 3000,
                # "open": the source's move since the window opened (as the write-ups do); "k": the model's
                # Chainlink-scale spot against the official price to beat, which is what settles the window
                "ref": "open",
                "eval_ms": 250}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.keep_ms = max(1_000_000, int(self.p["range_ms"]) + 60_000 if self.p["max_range_bp"] else 0)
        self.ranges: dict[str, float | None] = {}

    def _slice(self, w: Window) -> tuple[float, float]:
        p = self.p
        return (p["from_s_15m"], p["to_s_15m"]) if w.series == "15m" else (p["from_s_5m"], p["to_s_5m"])

    def on_market_event_sync(self, ctx, ev) -> bool:
        """As the base, but a window is evaluated only inside its entry slice
        (the bot does nothing elsewhere): keeps 12+ paper bots light at rollovers."""
        t = type(ev)
        if (t is LevelUpdate or t is BookSnapshot) and self.windows:
            now_s = ctx.now_ms() / 1000
            w = self.by_asset.get(ev.asset)
            if w is None:
                return False
            lo, hi = self._slice(w)
            if not lo <= now_s - w.start_s <= hi:
                return False
        if not super().on_market_event_sync(ctx, ev):
            return False
        now_s = ctx.now_ms() / 1000
        for w in self.active(ctx.now_ms()):
            lo, hi = self._slice(w)
            if lo <= now_s - w.start_s <= hi:
                return True
        return False

    def _move_bp(self, w: Window, t: int) -> float | None:
        if self.p["ref"] == "k":
            k, _ = self.model.k_for(w.start_s, w.k_official)
            spot, _ = self.model.ref.price(t)
            if k is None or spot is None or w.k_official is None:
                return None
            if self.hist and t < self.hist[-1][0]:  # an earlier moment: take back the source's move since
                then = self._px_at(t)
                if then is None:
                    return None
                spot -= self.hist[-1][1] - then
            return (spot - k) / k * 1e4
        open_px = self._px_at(w.start_s * 1000)
        px = self._px_at(t)
        if open_px is None or px is None:
            return None
        return (px - open_px) / open_px * 1e4

    def _range_bp(self, w: Window, now: int) -> float | None:
        """High-low range of the source over ``range_ms``, worked out once per window (it scans the history)."""
        if w.slug in self.ranges:
            return self.ranges[w.slug]
        t0 = now - int(self.p["range_ms"])
        rng = None
        if self.hist and self.hist[0][0] <= t0:
            xs = [x for t, x in self.hist if t >= t0]
            rng = (max(xs) - min(xs)) / xs[-1] * 1e4 if xs else None
        self.ranges = {k: v for k, v in self.ranges.items() if k.rsplit("-", 1)[-1] >= str(w.start_s - 3600)}
        self.ranges[w.slug] = rng
        return rng

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now = ctx.now_ms()
        if not self.hist or now - self.hist[-1][0] > p["max_src_age_ms"]:
            return self.hold(ctx, w, "source_stale")
        sec = now / 1000 - w.start_s
        lo, hi = self._slice(w)
        if not lo <= sec <= hi:
            return self.hold(ctx, w, "outside_entry_time")
        tries = self._tried(w, "move")
        if len(tries) >= p["tries"] or (self.inventory(w.up) + self.inventory(w.down)) > 0:
            return self.hold(ctx, w, "already_in")
        if tries and now - tries[-1] < p["retry_ms"]:
            return self.hold(ctx, w, "retry_wait")
        mv = self._move_bp(w, now)
        if mv is None:
            return self.hold(ctx, w, "no_history")
        info = {"move_bp": round(mv, 2), "sec": round(sec, 1)}
        if abs(mv) < p["min_move_bp"]:
            return self.hold(ctx, w, "no_signal", **info)
        if p["max_move_bp"] and abs(mv) > p["max_move_bp"]:
            return self.hold(ctx, w, "move_too_big", **info)
        side = 1 if mv > 0 else -1
        if p["hold_ms"]:
            for back in (p["hold_ms"] / 2, p["hold_ms"]):
                old = self._move_bp(w, now - int(back))
                if old is None or old * side < p["min_move_bp"]:
                    return self.hold(ctx, w, "not_held", **info)
        if p["max_range_bp"]:
            rng = self._range_bp(w, now)
            if rng is None or rng > p["max_range_bp"]:
                return self.hold(ctx, w, "choppy", range_bp=rng, **info)
        # The Up book's mid, or the Down book's mirrored: near the close one of them is often one-sided
        up_mid = spread = None
        for tok, flip in ((w.up, False), (w.down, True)):
            b = ctx.book(tok)
            if b.best_bid is not None and b.best_ask is not None:
                m = (b.best_bid + b.best_ask) / 2e6
                up_mid, spread = (1.0 - m if flip else m), (b.best_ask - b.best_bid) / 1e6
                break
        if up_mid is None and (p["need_leader"] or p["max_spread"]):
            return self.hold(ctx, w, "no_book", **info)
        if p["max_spread"] and spread > p["max_spread"] + 1e-9:
            return self.hold(ctx, w, "wide_book", spread=round(spread, 4), **info)
        if p["need_leader"] and (up_mid - 0.5) * side <= 0:
            return self.hold(ctx, w, "leader_disagrees", up_mid=round(up_mid, 4), **info)
        await self._buy(ctx, w, f, "move", side, p["usd"], p["max_ask"], ask_range=(p["min_ask"], p["max_ask"]),
                        **info)


class DumpHedgeTaker(StrategyBot):
    """G1: dump-and-hedge on 15m windows (public write-ups, 15 Dec). In the
    first ``open_until_s`` seconds, when one side's ask falls by at least
    ``drop_frac`` of its value within ``drop_ms``, buy that side ($``leg_usd``,
    FAK at the ask). Then buy as many shares of the other side once the first
    leg's average cost plus the other ask plus its fee is at most
    ``sum_target`` (a locked profit per pair), until ``hedge_until_left_s``
    before the end; an unhedged first leg is held to settlement."""
    strategy = "G1-dump-hedge"
    defaults = {**StrategyBot.defaults,
                "series": "15m",
                "open_until_s": 480.0,
                "drop_frac": 0.15, "drop_ms": 20_000,
                "min_ask": 0.10, "max_ask": 0.60,
                "leg_usd": 20.0,
                "sum_target": 0.95,
                "hedge_until_left_s": 30.0,
                "cooldown_ms": 1500,
                "eval_ms": 250}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.asks: dict[str, deque] = {}  # token -> (ts, ask) of recent evaluations
        self.next_ms = 0

    def on_market_event_sync(self, ctx, ev) -> bool:
        """As the base, but only while a dump can open (the first
        ``open_until_s``) or a first leg waits for its hedge."""
        if not super().on_market_event_sync(ctx, ev):
            return False
        now_s = ctx.now_ms() / 1000
        for w in self.active(ctx.now_ms()):
            if now_s - w.start_s <= self.p["open_until_s"] + 1:
                return True
            if abs(self.inventory(w.up) - self.inventory(w.down)) >= MIN_SHARES \
                    and w.end_s - now_s >= self.p["hedge_until_left_s"]:
                return True
        return False

    def _drop(self, tok: str, now: int, ask: float) -> float:
        h = self.asks.setdefault(tok, deque())
        h.append((now, ask))
        while h and h[0][0] < now - self.p["drop_ms"]:
            h.popleft()
        top = max(a for _, a in h)
        return (top - ask) / top if top > 0 else 0.0

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now = ctx.now_ms()
        ask = {}
        for o in ("Up", "Down"):
            a = ctx.book(w.token(o)).best_ask
            ask[o] = a / 1e6 if a is not None else None
        drops = {o: self._drop(w.token(o), now, ask[o]) for o in ("Up", "Down") if ask[o] is not None}
        if now < self.next_ms:
            return self.hold(ctx, w, "cooldown")
        held = {o: self.inventory(w.token(o)) for o in ("Up", "Down")}
        info = {"ask_up": ask["Up"], "ask_down": ask["Down"], "held_up": held["Up"], "held_down": held["Down"]}
        heavy = "Up" if held["Up"] >= held["Down"] else "Down"
        light = "Down" if heavy == "Up" else "Up"
        unpaired = held[heavy] - held[light]
        if unpaired >= MIN_SHARES:
            if f.secs_left < p["hedge_until_left_s"]:
                return self.hold(ctx, w, "too_late_to_hedge", **info)
            a, avg = ask[light], _avg_cost(self, w.token(heavy))
            if a is None or avg is None:
                return self.hold(ctx, w, "no_ask", **info)
            pair = avg + a + taker_fee(a, p["fee_rate"])
            info |= {"outcome": light, "avg_other": avg, "pair_cost": pair}
            if pair > p["sum_target"]:
                return self.hold(ctx, w, "pair_too_dear", **info)
            limit = max_buy_price(p["sum_target"] - avg, 0.0, p["fee_rate"])
            usd = math.floor(unpaired * a * 100) / 100
            if limit is None or usd < MIN_SHARES * a:
                return self.hold(ctx, w, "hedge_too_small", **info)
            did = self.decide(ctx, w, "buy", "hedge", usd=usd, limit=limit, **info)
            self.next_ms = now + p["cooldown_ms"]
            return await self.buy_now(ctx, w, w.token(light), usd, limit, did)
        if held["Up"] > 0 or held["Down"] > 0:
            return self.hold(ctx, w, "hedged", **info)
        if now / 1000 - w.start_s > p["open_until_s"]:
            return self.hold(ctx, w, "outside_entry_time", **info)
        cands = [(drops[o], o) for o in drops if drops[o] >= p["drop_frac"]
                 and p["min_ask"] <= ask[o] <= p["max_ask"]]
        if not cands:
            return self.hold(ctx, w, "no_dump", **info)
        d, o = max(cands)
        info |= {"outcome": o, "drop": round(d, 3)}
        usd = math.ceil(max(p["leg_usd"], MIN_SHARES * ask[o]) * 100) / 100
        did = self.decide(ctx, w, "buy", "dump", usd=usd, limit=ask[o], **info)
        self.next_ms = now + p["cooldown_ms"]
        await self.buy_now(ctx, w, w.token(o), usd, ask[o], did)


class ChainArb(StrategyBot):
    strategy = "C3-chain-arb"
    defaults = {**StrategyBot.defaults,
                "series": "5m,15m",
                "lock": 1,  # buy the locked pair in the third 5m window
                "lock_edge_min": 0.01,  # 1 + band_w * p_band - (ask_a + ask_b + fees), per pair
                # The pair pays 1 outside the band between K5 and K15 and 2 inside it (both
                # legs win). band_w 0: buy only riskless pairs (cost < 1); band_w > 0 also counts
                # the model's chance of the band, so a pair may cost a bit over 1, never losing
                # more than max_pair_loss per pair.
                "band_w": 0.0,
                "max_pair_loss": 1.0,
                "leg_slip": 0.02,  # the second leg may push the pair this far over $1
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
            k5v, k15v = w5.k_official, w15.k_official
            dk, margin, k_src = k5v - k15v, p["k_margin_usd"], "official"
        else:
            # Gamma publishes the official price to beat minutes into a window: use our own
            # TWAPs (same basis, so it cancels) with a wider margin
            k5, s5 = self.model.k_for(w5.start_s, w5.k_official)
            k15, s15 = self.model.k_for(w15.start_s, w15.k_official)
            if k5 is None or k15 is None:
                self.hold(ctx, w15, "lock_no_k")
                return False
            k5v, k15v = k5, k15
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
        p_band = 0.0
        if p["band_w"] > 0:
            f5 = w5.last_fair
            if f5 is not None and f5.sd > 0:
                lo, hi = sorted((k5v, k15v))
                p_band = max(0.0, norm_cdf((hi - f5.mean) / f5.sd) - norm_cdf((lo - f5.mean) / f5.sd))
        edge = 1.0 + p["band_w"] * p_band - cost
        info = {"dk": dk, "k_src": k_src, "leg_a": f"{a[0].series} {a[1]}", "leg_b": f"{b[0].series} {b[1]}", "ask_a": pa,
                "ask_b": pb, "pair_cost": cost, "p_band": p_band, "edge": edge}
        if cost - 1.0 > p["max_pair_loss"]:
            self.hold(ctx, w15, "lock_loss_too_big", **info)
            return False
        if edge < p["lock_edge_min"]:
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
        # The cheap leg first: it is the one that tends to vanish (stale or taken by
        # someone faster). If it fills and the dear leg then misses, the naked leg costs
        # cents, not 80c a share (19 Dec: every c3 loss was a dear first leg alone).
        (w1, t1, p1), (w2, t2, p2) = sorted(((a[0], ta, pa), (b[0], tb, pb)), key=lambda x: x[2])
        r1 = await self.buy_now(ctx, w1, t1, n * p1, p1, did, order_type="FOK")
        if r1 is None or not r1.ok or getattr(r1, "status", "") != "matched":
            return True
        got = float(r1.taking_amount or 0)
        paid1 = float(r1.making_amount or 0) / got if got > 0 else p1
        self.pairs_usd[w15.slug] = self.pairs_usd.get(w15.slug, 0.0) + got * cost
        # the second leg may cost up to leg_slip over $1 for the pair, rather than leave
        # the first one naked; two tries (the book moves in the taker delay)
        cap = self._leg_cap(paid1, p2)
        left, tries = got, 0
        while left >= 0.01 and tries < 2:
            tries += 1
            ask = ctx.book(t2).best_ask
            px = ask / 1e6 if ask is not None else p2
            if px > cap + 1e-9:
                break
            r2 = await self.buy_now(ctx, w2, t2, max(left, MIN_SHARES) * px, cap, did, order_type="FAK")
            if r2 is not None and r2.ok and getattr(r2, "status", "") == "matched":
                left -= float(r2.taking_amount or 0)
        if left >= 0.01:
            self.decide(ctx, w15, "leg_risk", "second_leg_missed", shares=got, missing=left, cap=cap,
                        first=f"{w1.series} {w1.outcome(t1)}", **info)
        return True

    def _leg_cap(self, paid1: float, quoted: float) -> float:
        """Highest price for the second leg at which the pair still costs at most
        1 + leg_slip with both fees (never below the quoted ask)."""
        rate = self.p["fee_rate"]
        budget = 1.0 + self.p["leg_slip"] - paid1 - taker_fee(paid1, rate)
        cap = quoted
        px = round(quoted + TICK, 2)
        while px <= 0.99 + 1e-9 and px + taker_fee(px, rate) <= budget + 1e-9:
            cap = px
            px = round(px + TICK, 2)
        return cap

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


def _avg_cost(bot: StrategyBot, token: str) -> float | None:
    """Average price paid per share held of ``token``, fees included."""
    n = bot.pos.get(token, 0.0)
    if n <= 1e-9:
        return None
    return (bot.cost.get(token, 0.0) + bot.fees.get(token, 0.0)) / n


class PairTaker(StrategyBot):
    """C1: own Up and Down for less than 1 together; one of them pays 1.

    On NEX the two books mirror each other, so at any moment ask(Up) +
    ask(Down) = 1 + the spread: the pair cannot be bought below 1 at once. It
    is built over time instead: buy the side that is cheap (at most
    ``first_max``), then the other side once its ask plus the first side's
    average cost (fees included) is at most ``pair_max``. Until then the
    position is a bet on the first side; a window that runs away leaves it
    one-sided (``unpaired`` in the report's window_end rows). It pays only if
    the book swings back more often than fair odds say."""

    strategy = "C1-pair-taker"
    defaults = {**StrategyBot.defaults,
                "first_max": 0.45,  # open a pair with a side asked at most this
                "pair_max": 0.97,  # complete it while both legs together cost at most this per pair
                "first_need_fair": 0,  # 1: open only where the fair price is at least ask + fee
                "leg_usd": 10.0,  # first leg size
                "max_unpaired": 25.0,  # shares of one side without the other
                "max_window_usd": 100.0,
                "first_until_s": 60.0,  # no new first legs in the last seconds
                "stop_before_end_s": 2.0,
                "cooldown_ms": 1500}

    def __init__(self, **params) -> None:
        super().__init__(**params)
        self.next_ms = 0

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        p = self.p
        now = ctx.now_ms()
        if f.secs_left < p["stop_before_end_s"]:
            return self.hold(ctx, w, "too_close_to_end")
        if now < self.next_ms:
            return self.hold(ctx, w, "cooldown")
        ask = {}
        for o in ("Up", "Down"):
            a = ctx.book(w.token(o)).best_ask
            ask[o] = a / 1e6 if a is not None else None
        held = {o: self.inventory(w.token(o)) for o in ("Up", "Down")}
        heavy = "Up" if held["Up"] > held["Down"] else "Down"
        light = "Down" if heavy == "Up" else "Up"
        unpaired = held[heavy] - held[light]
        info = {"held_up": held["Up"], "held_down": held["Down"], "ask_up": ask["Up"], "ask_down": ask["Down"],
                "k_src": k_src}
        room = p["max_window_usd"] - w.spent_usd
        if unpaired >= MIN_SHARES:  # complete the pair
            a = ask[light]
            avg = _avg_cost(self, w.token(heavy))
            if a is None or avg is None:
                return self.hold(ctx, w, "no_ask", **info)
            cap = p["pair_max"] - avg  # the most the light side may cost, fee included
            pair = avg + a + taker_fee(a, p["fee_rate"])
            info |= {"outcome": light, "avg_other": avg, "pair_cost": pair}
            if pair > p["pair_max"]:
                return self.hold(ctx, w, "pair_too_dear", **info)
            limit = max_buy_price(cap, 0.0, p["fee_rate"])
            usd = min(unpaired * a, room)
            if limit is None or usd < MIN_SHARES * a:
                return self.hold(ctx, w, "window_cap_reached", **info)
            usd = math.floor(usd * 100) / 100
            did = self.decide(ctx, w, "buy", "complete_pair", usd=usd, limit=limit, **info)
            self.next_ms = now + p["cooldown_ms"]
            return await self.buy_now(ctx, w, w.token(light), usd, limit, did)
        if f.secs_left < p["first_until_s"]:
            return self.hold(ctx, w, "too_late_to_open", **info)
        cands = [(ask[o], o) for o in ("Up", "Down") if ask[o] is not None and ask[o] <= p["first_max"]]
        if not cands:
            return self.hold(ctx, w, "nothing_cheap", **info)
        a, o = min(cands)
        q = f.p_up if o == "Up" else 1.0 - f.p_up
        info |= {"outcome": o, "q": q}
        if p["first_need_fair"] and q < a + taker_fee(a, p["fee_rate"]):
            return self.hold(ctx, w, "cheap_for_a_reason", **info)
        usd = min(p["leg_usd"], room, (p["max_unpaired"] - unpaired) * a)
        if usd < MIN_SHARES * a:
            return self.hold(ctx, w, "window_cap_reached", **info)
        usd = math.floor(usd * 100) / 100
        did = self.decide(ctx, w, "buy", "open_pair", usd=usd, limit=a, **info)
        self.next_ms = now + p["cooldown_ms"]
        await self.buy_now(ctx, w, w.token(o), usd, a, did)


class PairMaker(FairMaker):
    """C2: ``FairMaker`` that bids for pairs: the two bids together stay at
    most 1 - ``pair_margin``, and once one side is held the other side's bid
    stays below 1 - ``pair_margin`` - its average cost, so a fill completes a
    pair at a profit (makers pay no fee). ``max_inventory`` caps the
    unpaired shares of one side."""

    strategy = "C2-pair-maker"
    defaults = {**FairMaker.defaults,
                "pair_margin": 0.02,
                "max_inventory": 30.0}

    def adjust_targets(self, w: Window, target: dict[str, float]) -> dict[str, float]:
        m = self.p["pair_margin"]
        t = dict(target)
        over = t["Up"] + t["Down"] - (1.0 - m)
        if over > 0:
            t["Up"] -= over / 2
            t["Down"] -= over / 2
        held = {o: self.pos.get(w.token(o), 0.0) for o in ("Up", "Down")}
        for heavy, light in (("Up", "Down"), ("Down", "Up")):
            if held[heavy] - held[light] >= MIN_SHARES:
                avg = _avg_cost(self, w.token(heavy))
                if avg is not None:
                    t[light] = min(t[light], 1.0 - m - avg)
        return t



class BidJoiner(PairMaker):
    """P1, modelled on a top BTC maker wallet (0xf1f2b3c6..., 17 Dec): rest
    bids on both Up and Down at the book's best bid from the window's open,
    so a taker lifting one side fills our bid on the other (the exchange
    mints the pair). Joined at the best bid the pair costs 1 - spread; the
    ``PairMaker`` limits keep the pair at most 1 - ``pair_margin`` and the
    light side below 1 - margin - the heavy side's average cost, and
    ``max_inventory`` stops the heavy side. The model is only used for the
    pulls (spot jumps, close)."""

    strategy = "P1-bid-joiner"
    defaults = {**PairMaker.defaults,
                "pair_margin": 0.01,
                "max_inventory": 30.0,
                "size": 10.0,
                "improve": 0.0,  # bid this much above the best bid (0 = join), never at or over the ask
                "pull_before_end_s": 60.0,
                "max_window_usd": 120.0,
                "skew_per_share": 0.0,
                "half_spread": 0.0}

    async def act(self, ctx, w: Window, f: Fair, k_src: str) -> None:
        self._ctx = ctx
        await super().act(ctx, w, f, k_src)

    def adjust_targets(self, w: Window, target: dict[str, float]) -> dict[str, float]:
        t = dict(target)
        for o in ("Up", "Down"):
            b = self._ctx.book(w.token(o)).best_bid
            if b is not None:
                t[o] = b / 1e6 + self.p["improve"]
        return super().adjust_targets(w, t)
