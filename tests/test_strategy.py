"""Strategy bots on synthetic hours: fair-value model, the three bots, the report.

The 15-minute window starts at S (14:00 UTC); its third 5-minute window
runs from S+600 to S+900. BTC trades at 46,850 from S+400 and jumps to
46,950 at S+700 (ticks every 250 ms, wobbling by 50 cents so volatility is
defined). The official price to beat of the 5m window equals our own TWAP
(no Chainlink gap); the 15m one is 46,800.
"""

import asyncio
import math
import json
from datetime import datetime, timezone

import pytest

from polysim.config import SimSettings
from polysim.engine import SimExchange
from polysim.events import PriceTick, WindowInfo
from polysim.latency import LatencyModel
from polysim.official import backfill_lines
from polysim.prices import GammaPoller, gamma_compact, parse_price
from polysim.runner import replay_bots
from polysim.strategy import ChainArb, FairMaker, TwapTaker
from polysim.strategy.base import kelly_fraction, max_buy_price, taker_fee
from polysim.strategy.fair import SecondTape, TwapModel, norm_cdf, norm_ppf, t5_cdf
from polysim.strategy.report import build
from polysim.telemetry import JsonlSink

S = 1797256800
W5 = S + 600


def market(slug, cid, up, down):
    return {"ctl": "market", "slug": slug, "market": {"slug": slug, "conditionId": cid,
                                                      "clobTokenIds": json.dumps([up, down]),
                                                      "outcomes": "[\"Up\", \"Down\"]"}}


def frame(recv_ms, msg):
    return {"recv_ns": recv_ms * 1_000_000, "conn": 1, "raw": json.dumps(msg)}


def book(ts, asset, cid, bids=(), asks=()):
    return {"event_type": "book", "asset_id": asset, "market": cid, "timestamp": str(ts),
            "bids": [{"price": p, "size": s} for p, s in bids], "asks": [{"price": p, "size": s} for p, s in asks]}


def change(ts, asset, cid, price, size, side):
    return {"event_type": "price_change", "market": cid, "timestamp": str(ts),
            "price_changes": [{"asset_id": asset, "price": price, "size": size, "side": side, "hash": "h"}]}


def resolved(ts, cid, winner):
    return {"event_type": "market_resolved", "market": cid, "winning_asset_id": winner, "timestamp": str(ts)}


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def price_lines(t0_s, t1_s, price=46850.0, jump_s=S + 700, jump=100.0):
    out = []
    for i, t in enumerate(range(t0_s * 1000, t1_s * 1000, 250)):
        p = price + (0.5 if i % 2 else 0.0) + (jump if t >= jump_s * 1000 else 0.0)
        out.append({"recv_ns": (t + 30) * 1_000_000, "src": "coinbase",
                    "raw": json.dumps({"type": "ticker", "price": f"{p:.2f}", "time": iso(t), "last_size": "0.01"})})
    return out


def gamma_line(recv_s, slug, k=None, final=None):
    return {"recv_ns": int(recv_s * 1e9), "src": "gamma",
            "raw": json.dumps({"slug": slug, "priceToBeat": k, "finalPrice": final, "closed": final is not None})}


def write(path, lines):
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return path


def keepalive(t0_s, t1_s, assets):
    """Far-away level changes every 100 ms on each market so orders get decided."""
    out = []
    for t in range(t0_s * 1000, t1_s * 1000, 100):
        for a, cid in assets:
            out.append(frame(t + 40, change(t, a, cid, "0.01", str(1000 + (t // 100) % 7), "BUY")))
    return out


def run(paths, prices, bots, **kw):
    sink_path = kw.pop("sink_path", None)
    sink = JsonlSink(sink_path) if sink_path else None
    from polysim.telemetry import MemorySink
    ex = SimExchange(SimSettings(), LatencyModel(fixed_ms=50), sink or MemorySink(), mode="replay")
    asyncio.run(replay_bots(paths, bots, ex=ex, price_paths=prices, **kw))
    if sink:
        sink.close()
    return ex


def recs(ex_or_path, t):
    if hasattr(ex_or_path, "sink") and hasattr(ex_or_path.sink, "of_type"):
        return ex_or_path.sink.of_type(t)
    return [r for r in map(json.loads, open(ex_or_path)) if r.get("type") == t]


# ---------------------------------------------------------------- model
def test_second_tape_carries_prices_forward_and_averages_closed_seconds():
    tape = SecondTape()
    tape.update(10_000, 100.0)
    tape.update(10_600, 101.0)  # still second 10
    tape.update(13_200, 104.0)  # seconds 11 and 12 were quiet
    assert [tape.value(s) for s in (10, 11, 12, 13)] == [101.0, 101.0, 101.0, 104.0]
    assert tape.twap(10, 13) == pytest.approx(101.0)
    assert tape.twap(10, 14) is None  # second 13 is still open


def test_normal_helpers():
    assert norm_cdf(0) == pytest.approx(0.5)
    for p in (0.001, 0.03, 0.3, 0.5, 0.8, 0.99):
        assert norm_cdf(norm_ppf(p)) == pytest.approx(p, abs=1e-8)


def test_corrected_volatility_reads_minutes_not_smoothed_seconds():
    assert t5_cdf(0) == 0.5 and t5_cdf(-1.3) == pytest.approx(1 - t5_cdf(1.3))
    assert t5_cdf(2.0) == pytest.approx(0.97534, abs=1e-5) and t5_cdf(4.0) < norm_cdf(4.0)  # fat tails
    m1, m2 = TwapModel(vol=1), TwapModel(vol=2)
    # a smoothed price: each step goes the same way for 20 s, so one-second returns look small next to the minutes'
    x, px = 45_000.0, []
    for i in range(6000):
        x *= math.exp(5e-5 if (i // 20) % 2 else -5e-5)
        px.append(x)
    for m in (m1, m2):
        for i, v in enumerate(px):
            m.tape.update((1_000_000 + i) * 1000, v)
    lx = [math.log(v) for v in px[:-1]]  # closed seconds
    rv = lambda step, n: sum((lx[-i] - lx[-i - step]) ** 2 for i in range(1, n + 1)) / n / step
    want = math.exp((-3.22 + 0.24 * math.log(rv(1, 60)) + 0.30 * math.log(rv(10, 300)) + 0.26 * math.log(rv(10, 5400))) / 2)
    assert m2.sigmas()["model"] == pytest.approx(want, rel=1e-9)
    assert m2.sigmas()["model"] > 1.5 * m1.sigmas()["model"]
    # after a restart the missing part of each span counts as the usual level: no false calm
    fresh = TwapModel(vol=2)
    for i in range(60):
        fresh.tape.update((1_000_000 + i) * 1000, 45_000.0)
    assert 3e-5 < fresh.sigmas()["model"] < 1.2e-4


def test_final_minute_uses_the_part_of_the_average_already_fixed():
    m = TwapModel(twap_err0=0.0, twap_err_floor=0.0, lag_s=0)
    end = 1000
    # 100 until 970 s, then 110: 30 s of the final minute fixed at 100
    for t in range(800_000, 970_000, 250):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="coinbase", price="100" if t % 500 else "100.01"))
    for t in range(970_000, 970_600, 250):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="coinbase", price="110"))
    f = m.fair(970_500, 700, end, k=104.0, k_src="official", spot=110.0)
    assert f.mean == pytest.approx((30 * 100.005 + 30 * 110) / 60, abs=0.01)
    assert f.p_up > 0.99  # mean 105 > 104 and only 30 s of a tiny volatility left
    f2 = m.fair(970_500, 700, end, k=106.0, k_src="official", spot=110.0)
    assert f2.p_up < 0.01  # spot is above K, but the average cannot get there


def test_official_twap_lags_our_samples_by_source():
    m = TwapModel()  # exchanges: the TWAP at t averages the samples of seconds t-63 .. t-4
    for t in range(0, 200_000, 1000):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="coinbase", price=str(1000 + t // 1000)))
    assert m.lag_s == 3 and m.own_twap_at(100) == pytest.approx(1000 + (37 + 96) / 2)
    m.on_tick(PriceTick(asset="btcusd", ts=200_000, source="chainlink", price="1200"))
    assert m.lag_s == 2  # Chainlink spot: seconds t-62 .. t-3
    assert TwapModel(lag_s=1).lag_s == 1


def test_calibration_learns_the_gap_to_chainlink():
    m = TwapModel()
    for t in range(0, 200_000, 250):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="coinbase", price="50000"))
    c = m.calibrate(100, 50012.0)
    assert c["gap"] == pytest.approx(12.0) and m.basis == pytest.approx(12.0)
    k, src = m.k_for(100, 50012.0)
    assert (k, src) == (pytest.approx(50000.0), "official")
    m.calibrate(150, 50002.0)  # a noisy window: basis moves 20 % of the way, error grows
    assert m.basis == pytest.approx(10.0) and m.twap_err > 8.0


def test_binance_fills_in_with_the_learned_gap_when_coinbase_goes_quiet():
    m = TwapModel()
    for t in range(0, 10_000, 250):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="coinbase", price="100.0"))
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="binance", price="99.0"))
    for t in range(10_000, 20_000, 250):
        m.on_tick(PriceTick(asset="btcusd", ts=t, source="binance", price="101.0"))
    p, src = m.ref.price(19_900)
    assert src == "binance" and p == pytest.approx(102.0, abs=0.01)
    assert m.tape.value(19) == pytest.approx(102.0, abs=0.01)


def test_sizing_helpers():
    assert taker_fee(0.5) == pytest.approx(0.0125)
    assert kelly_fraction(0.7, 0.6, taker_fee(0.6)) == pytest.approx((0.7 - 0.6 - 0.012) / 0.4)
    assert kelly_fraction(0.5, 0.6, 0.0) == 0.0
    for step, best, dearer in ((0.01, 0.65, 0.66), (0.001, 0.658, 0.659)):
        assert max_buy_price(0.7, 0.03, step=step) == best
        assert 0.7 - dearer - taker_fee(dearer) < 0.03 <= 0.7 - best - taker_fee(best)


def test_gamma_poller_and_backfill_lines():
    ev = {"slug": "btc-updown-5m-100", "closed": True, "startTime": "x", "endDate": "y",
          "eventMetadata": {"priceToBeat": 46877.1, "finalPrice": 46820.6},
          "markets": [{"outcomePrices": "[\"0\", \"1\"]", "closedTime": "2026-12-14 14:05:26.168949+00",
                       "resolutionStatus": "resolved"}]}
    c = gamma_compact(ev)
    (w,) = parse_price("gamma", json.dumps(c), recv_ns=5_000_000_000)
    assert isinstance(w, WindowInfo) and w.asset == "btc-updown-5m-100" and float(w.price_to_beat) == 46877.1
    assert float(w.final_price) == 46820.6 and w.ts == 5000
    lines = backfill_lines(c, 1797256800, 300, 20, 30)
    assert [r["recv_ns"] // 10**9 for r in lines] == [1797256820, 1797257126]
    first = json.loads(lines[0]["raw"])
    assert first["finalPrice"] is None and first["backfill"]

    calls = []

    def fetch(slug):
        calls.append(slug)
        return {"slug": slug, "eventMetadata": {"priceToBeat": 1.0}, "markets": [{}]}

    gp = GammaPoller(["5m"], fetch=fetch)
    out = gp.poll_once(S + 30)
    assert f"btc-updown-5m-{S}" in calls and out
    calls.clear()
    gp.poll_once(S + 32)  # the running window has its K now; ended ones still lack a final price
    assert f"btc-updown-5m-{S}" not in calls and f"btc-updown-5m-{S - 300}" in calls


def test_gamma_poller_asks_once_for_the_price_to_beat_of_an_hourly_window():
    calls = []

    def fetch(slug):
        calls.append(slug)
        return {"slug": slug, "eventMetadata": {"priceToBeat": 1.0}, "markets": [{}]}

    hour_s = S // 3600 * 3600
    gp = GammaPoller(["1h"], fetch=fetch)
    gp.poll_once(hour_s + 30)
    assert f"btc-updown-1h-{hour_s}" in calls
    calls.clear()
    gp.poll_once(hour_s + 3300)  # still known 55 minutes in: neither forgotten nor sent again
    assert f"btc-updown-1h-{hour_s}" not in calls and f"btc-updown-1h-{hour_s}" in gp.seen
    gp.poll_once(hour_s + 3600 + 1801)
    assert f"btc-updown-1h-{hour_s}" not in gp.seen


# ----------------------------------------------------------------- bots
@pytest.fixture
def hour(tmp_path):
    """The third 5m window (Up asks 0.60) and its 15m window (Up asks 0.40)."""
    frames = [market(f"btc-updown-5m-{W5}", "0x05", "U5", "D5"),
              market(f"btc-updown-15m-{S}", "0x15", "U15", "D15")]
    t0 = W5 + 200
    frames.append(frame(t0 * 1000, book(t0 * 1000 - 40, "U5", "0x05", bids=[("0.55", "200")],
                                        asks=[("0.60", "200")])))
    frames.append(frame(t0 * 1000, book(t0 * 1000 - 40, "D5", "0x05", bids=[("0.40", "200")],
                                        asks=[("0.45", "200")])))
    frames.append(frame(t0 * 1000, book(t0 * 1000 - 40, "U15", "0x15", bids=[("0.35", "200")],
                                        asks=[("0.40", "200")])))
    frames.append(frame(t0 * 1000, book(t0 * 1000 - 40, "D15", "0x15", bids=[("0.58", "200")],
                                        asks=[("0.62", "200")])))
    frames += keepalive(t0, S + 900, [("U5", "0x05"), ("U15", "0x15")])
    frames.append(frame((S + 930) * 1000, resolved((S + 929) * 1000, "0x05", "U5")))
    frames.append(frame((S + 930) * 1000, resolved((S + 929) * 1000, "0x15", "U15")))
    frames.append(frame((S + 931) * 1000, change((S + 931) * 1000, "U5", "0x05", "0.01", "5", "BUY")))
    mpath = write(tmp_path / "market-20261214-14.jsonl", sorted(frames, key=lambda r: r.get("recv_ns", 0)))
    prices = price_lines(S + 400, S + 935)
    ppath = write(tmp_path / "prices-20261214-14.jsonl", prices)
    gam = sorted([gamma_line(S + 20, f"btc-updown-15m-{S}", k=46800.0),
                  gamma_line(W5 + 20, f"btc-updown-5m-{W5}", k=46850.5),
                  gamma_line(S + 926, f"btc-updown-5m-{W5}", k=46850.5, final=46899.0),
                  gamma_line(S + 927, f"btc-updown-15m-{S}", k=46800.0, final=46899.0)],
                 key=lambda r: r["recv_ns"])
    gpath = write(tmp_path / "official-20261214.jsonl", gam)
    return [mpath], [ppath, gpath]


def test_twap_taker_buys_the_side_the_model_prices_above_the_ask(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"a1": TwapTaker(series="5m", max_order_usd=25, max_window_usd=60)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    buys = [r for r in rows if r["type"] == "decision" and r["action"] == "buy"]
    assert buys and buys[0]["outcome"] == "Up" and buys[0]["k_src"] == "official"
    assert buys[0]["q"] > 0.9 and buys[0]["edge_after_fee"] == pytest.approx(buys[0]["q"] - 0.6 - 0.012)
    assert buys[0]["clipped_by"] == "max_order" and buys[0]["usd"] == 25.0
    links = [r for r in rows if r["type"] == "order_link"]
    assert links[0]["decision_id"] == buys[0]["decision_id"] and links[0]["status"] == "matched"
    spent = sum(float(r["amount"]) for r in links if r["status"] == "matched")
    assert spent <= 60.0 + 1e-9  # window cap
    fills = [r for r in rows if r["type"] == "fill" and r["bot_id"] == "a1"]
    assert fills and all(r["price_u"] == 600_000 for r in fills)
    (end,) = [r for r in rows if r["type"] == "window_end"]
    assert end["winner"] == "Up" and end["payout"] == pytest.approx(end["shares_up"])
    assert end["pnl"] == pytest.approx(end["shares_up"] * 0.4 - end["fees"], abs=0.02)
    feats = [r for r in rows if r["type"] == "features" and r["up_asks"]]
    assert feats and feats[0]["up_asks"][0] == [0.6, 200.0] and feats[0]["k_official"] == 46850.5
    (cal,) = [r for r in rows if r["type"] == "k_calib"]
    assert cal["gap"] == pytest.approx(0.0, abs=0.01) and cal["delay_ms"] == pytest.approx(20_000, abs=50)
    rep = build([str(out)])["bots"]["a1"]
    assert rep["pnl"]["resolved_settlements"] == 1 and rep["pnl"]["pnl_resolved"] == pytest.approx(end["pnl"], abs=0.01)
    assert rep["pnl"]["entry_edge_vs_model"] > 0 and rep["forecast"]
    (bucket,) = rep["pnl_by_secs_left"].values()
    assert bucket["fills"] == len(fills) and bucket["pnl"] == pytest.approx(end["pnl"], abs=0.02)
    assert rep["price_to_beat"]["final_gap_official_minus_ours"]["n"] == 1


def test_fair_maker_rests_post_only_bids_around_fair_and_pulls_them_before_the_close(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    # a 15m-only maker: K 46,800 official, spot 46,900 -> P(Up) high but not certain 200+ s out
    run(paths, prices, {"b1": FairMaker(series="15m", half_spread=0.02)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    quotes = [r for r in rows if r["type"] == "decision" and r["action"] in ("quote", "requote")]
    assert quotes
    up = [q for q in quotes if q["outcome"] == "Up"]
    assert up and all(q["price"] <= 0.39 + 1e-9 for q in up)  # never at or through the 0.40 ask
    links = [r for r in rows if r["type"] == "order_link" and r["kind"] == "GTC-post"]
    assert links and {r["status"] for r in links} <= {"live", "rejected", "canceled"}
    pulls = [r for r in rows if r["type"] == "decision" and r["reason"] == "close_out" and r["action"] == "cancel"]
    assert pulls and all(r["ts"] >= (S + 880) * 1000 for r in pulls)
    live_at_end = [r for r in rows if r["type"] == "order_done" and r.get("bot_id") == "b1"
                   and r.get("status") == "invalid"]
    assert not live_at_end  # nothing left resting into the resolution


def test_chain_arb_buys_the_locked_pair_in_the_last_5m_window(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"c3": ChainArb(rv=0)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    pairs = [r for r in rows if r["type"] == "decision" and r["action"] == "buy_pair"]
    assert pairs
    p = pairs[0]
    # K5 46,850 > K15 46,800: 15m Up (0.40) + 5m Down (0.45) pays at least 1 whatever happens
    assert p["leg_a"] == "15m Up" and p["leg_b"] == "5m Down" and p["dk"] == pytest.approx(50.5)
    assert p["pair_cost"] == pytest.approx(0.85 + taker_fee(0.40) + taker_fee(0.45))
    fills = [r for r in rows if r["type"] == "fill" and r["bot_id"] == "c3"]
    assert {r["asset"] for r in fills} == {"U15", "D5"}
    sh = {a: sum(r["size_u"] for r in fills if r["asset"] == a) / 1e6 for a in ("U15", "D5")}
    assert sh["U15"] == pytest.approx(sh["D5"], abs=0.02)
    # final 46,899 >= both K: 15m Up pays, 5m Down does not; still a profit
    ends = {r["window"]: r for r in rows if r["type"] == "window_end"}
    assert sum(e["pnl"] for e in ends.values()) > 0


def test_chain_arb_prices_the_15m_market_from_the_5m_book(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"c3": ChainArb(lock=0, rv=1, rv_max_spread=0.06)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    rv = [r for r in rows if r["type"] == "decision" and r.get("p15_chain") is not None]
    assert rv
    r = rv[0]
    # 5m mid 0.575 over K5 = 46,850.25 -> carried to K15 = 46,800 the 15m Up is worth far more than 0.40
    assert r["p5_mid"] == pytest.approx(0.575) and r["p15_chain"] > 0.8
    assert any(x["action"] == "buy" and x["outcome"] == "Up" for x in rv)


def test_bot_params_from_the_command_line(tmp_path):
    from polysim.replaycli import load_bot
    bid, bot = load_bot("polysim.strategy.bots:TwapTaker=a1", ["a1.edge_min=0.05", "b.edge_min=0.9"])
    assert bid == "a1" and bot.p["edge_min"] == 0.05
    with pytest.raises(ValueError):
        load_bot("polysim.strategy.bots:TwapTaker=a1", ["a1.nope=1"])


def test_twap_check_finds_the_source_that_tracks_the_official_price(tmp_path):
    from polysim.twapcheck import check
    lines = []
    for t in range(S * 1000, (S + 3700) * 1000, 250):
        k = t // 1000
        lines.append({"recv_ns": t * 1_000_000, "src": "coinbase",
                      "raw": json.dumps({"type": "ticker", "price": f"{46000 + k % 97:.2f}", "time": iso(t)})})
        noise = 3.0 if (k // 300) % 2 else -3.0  # binance strays by +-3 every other window
        lines.append({"recv_ns": t * 1_000_000 + 1, "src": "binance",
                      "raw": json.dumps({"e": "aggTrade", "T": t, "p": f"{46000 + k % 97 - 20 + noise:.2f}", "q": "1"})})
    p = write(tmp_path / "prices-20261214-14.jsonl", lines)
    gam = []
    for start in range(S + 300, S + 3300, 300):
        own = sum(46000 + s % 97 for s in range(start - 60, start)) / 60
        gam.append(gamma_line(start + 30, f"btc-updown-5m-{start}", k=own + 1.5))
    g = write(tmp_path / "official-20261214.jsonl", gam)
    out = check([str(p), str(g)])
    cb = out["by_source"]["coinbase"]["[t-60,t)"]
    assert cb["n"] == 10 and cb["mean_gap"] == pytest.approx(1.5) and cb["sd"] == pytest.approx(0.0, abs=1e-6)
    assert out["by_source"]["binance"]["[t-60,t)"]["sd"] > 2.5
    assert out["closest"]["source"] == "coinbase" and out["closest"]["variant"] == "[t-60,t)"


def test_report_keeps_replay_files_apart_and_settles_on_the_official_result(tmp_path):
    w1, w2 = f"btc-updown-5m-{S}", f"btc-updown-5m-{S + 3600}"
    a = [{"type": "bot_run", "bot_id": "a1", "strategy": "x"},
         {"type": "order_link", "bot_id": "a1", "order_id": "0xpaper00000001", "window": w1, "outcome": "Up",
          "kind": "FAK", "status": "matched"},
         {"type": "fill", "bot_id": "a1", "order_id": "0xpaper00000001", "asset": "U1", "side": "BUY",
          "liquidity": "taker", "price_u": 500_000, "size_u": 10_000_000, "fee": "0", "ts": S * 1000 + 5},
         # the replay ended before the market_resolved message; the official final price says Up
         {"type": "final_calib", "bot_id": "a1", "window": w1, "official_winner": "Up", "gap": 0.0}]
    b = [{"type": "order_link", "bot_id": "a1", "order_id": "0xpaper00000001", "window": w2, "outcome": "Down",
          "kind": "FAK", "status": "matched"},
         {"type": "fill", "bot_id": "a1", "order_id": "0xpaper00000001", "asset": "D2", "side": "BUY",
          "liquidity": "taker", "price_u": 400_000, "size_u": 10_000_000, "fee": "0", "ts": (S + 3600) * 1000 + 5},
         {"type": "settlement", "bot_id": "a1", "asset": "D2", "payout": "0", "winner": False},
         {"type": "window_end", "bot_id": "a1", "window": w2, "winner": "Up"}]
    pa, pb = write(tmp_path / "a.jsonl", a), write(tmp_path / "b.jsonl", b)
    rep = build([str(pa), str(pb)])["bots"]["a1"]["pnl"]
    assert rep["resolved_settlements"] == 2 and rep["settled_on_official_result"] == 1
    assert rep["pnl_resolved"] == pytest.approx(10 * 0.5 - 10 * 0.4)
    cw = rep["clean_per_window"]
    assert cw["n"] == rep["clean_settlements"]
    if cw["n"] >= 2:
        assert cw["se"] == pytest.approx(cw["sd"] / cw["n"] ** 0.5, abs=0.01)


def test_late_taker_waits_for_the_final_seconds(hour, tmp_path):
    from polysim.strategy import LateTaker
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"a3": LateTaker(only_last_s=60)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    buys = [r for r in rows if r["type"] == "decision" and r["action"] == "buy"]
    assert buys and all(r["ts"] >= (S + 840) * 1000 for r in buys)
    assert any(r["reason"] == "too_early" for r in rows if r["type"] == "decision")


def test_maker_stops_bidding_once_a_window_cost_its_cap(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    bot = FairMaker(series="15m", max_window_usd=0.0)
    run(paths, prices, {"b1": bot}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    assert not [r for r in rows if r["type"] == "decision" and r["action"] in ("quote", "requote")]
    assert any(r.get("reason") == "window_cap_reached" for r in rows if r["type"] == "decision")


def test_bots_hold_on_a_stale_book_and_log_its_age(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"a1": TwapTaker(series="5m", max_book_age_ms=1)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    assert not [r for r in rows if r["type"] == "decision" and r["action"] == "buy"]
    stale = [r for r in rows if r["type"] == "decision" and r["reason"] == "stale_book"]
    assert stale and all(r["book_age_ms"] > 1 for r in stale)
    out2 = tmp_path / "run2.jsonl"
    run(paths, prices, {"a1": TwapTaker(series="5m")}, sink_path=out2)
    rows = [json.loads(x) for x in open(out2)]
    links = [r for r in rows if r["type"] == "order_link"]
    assert links and all(0 <= r["book_age_ms"] <= 2000 for r in links)
    assert all("book_age_ms" in r for r in rows if r["type"] == "decision" and r["action"] == "buy")


def test_report_splits_pnl_by_book_age_and_sets_gap_windows_apart(tmp_path):
    w1, w2 = f"btc-updown-5m-{S}", f"btc-updown-5m-{S + 300}"
    rows = [{"type": "bot_run", "bot_id": "a3", "strategy": "x"},
            # w2 lost 5 s of its recording (a disconnect)
            {"type": "feed_gap", "asset": "U2", "slug": w2, "start": (S + 400) * 1000, "end": (S + 405) * 1000,
             "ms": 5000, "kind": "disconnect"},
            {"type": "feed_gap", "asset": "U1", "slug": w1, "start": (S + 10) * 1000, "end": (S + 10) * 1000 + 80,
             "ms": 80, "kind": "seq"}]
    for i, (w, tok, age, price) in enumerate(((w1, "U1", 300, 0.60), (w2, "U2", 7000, 0.10)), 1):
        oid = f"0xpaper{i:08x}"
        t = (int(w.rsplit("-", 1)[1]) + 200) * 1000
        rows += [{"type": "features", "bot_id": "a3", "window": w, "ts": t - 100, "p_up": 0.7, "secs_left": 100.1,
                  "up_mid": 0.6},
                 {"type": "order_link", "bot_id": "a3", "order_id": oid, "window": w, "outcome": "Up", "kind": "FAK",
                  "status": "matched", "book_age_ms": age},
                 {"type": "fill", "bot_id": "a3", "order_id": oid, "asset": tok, "side": "BUY",
                  "liquidity": "taker", "price_u": int(price * 1e6), "size_u": 10_000_000, "fee": "0", "ts": t},
                 {"type": "window_end", "bot_id": "a3", "window": w, "winner": "Up"}]
    p = write(tmp_path / "r.jsonl", rows)
    rep = build([str(p)])
    assert rep["feed_gaps"]["count"] == 2 and rep["feed_gaps"]["windows_missing_1000ms_or_more"] == 1
    bot = rep["bots"]["a3"]
    assert bot["pnl"]["pnl_resolved"] == pytest.approx(4.0 + 9.0)
    assert bot["pnl"]["clean_settlements"] == 1 and bot["pnl"]["pnl_resolved_clean"] == pytest.approx(4.0)
    assert bot["pnl"]["pnl_resolved_in_gap_windows"] == pytest.approx(9.0)
    ages = bot["pnl_by_book_age"]
    assert list(ages) == ["<1s", ">=5s"]
    assert ages["<1s"]["pnl"] == pytest.approx(4.0) and ages[">=5s"]["pnl"] == pytest.approx(9.0)


def test_price_relay_hands_the_recorders_records_to_a_paper_run(tmp_path):
    from polysim.prices import PriceRecorder, listen_relay

    got = []

    async def go():
        tr = await listen_relay("127.0.0.1:47931", got.append)
        pr = PriceRecorder(tmp_path / "prices", ["coinbase"], write_files=False, relay="127.0.0.1:47931")
        cb = {"type": "ticker", "product_id": "BTC-USD", "price": "101234.56", "time": "2026-12-14T22:00:01.500000Z",
              "last_size": "0.01"}
        pr._out("coinbase", json.dumps(cb), 1_797_285_601_520_000_000)
        pr._relay_n += 2  # two datagrams the socket dropped
        pr._out("coinbase", json.dumps(cb | {"price": "101235.00"}), 1_797_285_601_620_000_000)
        for _ in range(50):
            if len(got) == 2:
                break
            await asyncio.sleep(0.01)
        rl = tr.get_protocol()
        tr.close()
        return rl

    rl = asyncio.run(go())
    t = got[0]
    assert (t.source, t.price, t.recv_ns) == ("coinbase", "101234.56", 1_797_285_601_520_000_000)
    assert len(got) == 2 and rl.n == 2 and rl.lost == 2 and rl.rcvbuf > 0


def test_pooled_fair_weighs_in_the_book_away_from_the_close(hour, tmp_path):
    from polysim.strategy.fair import pool
    assert pool(0.9, 0.6, 0.0) == pytest.approx(0.9) and pool(0.9, 0.6, 1.0) == pytest.approx(0.6)
    assert 0.6 < pool(0.9, 0.6, 0.5) < 0.9 and pool(0.5, 0.5, 0.3) == pytest.approx(0.5)
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"a1": TwapTaker(series="5m", mkt_w=0.5, mkt_w_fade_s=60)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    feats = [r for r in rows if r["type"] == "features" and r["p_up"] is not None]
    far = [r for r in feats if r["secs_left"] > 60 and r["up_bids"] and r["up_asks"]
           and r["up_asks"][0][0] - r["up_bids"][0][0] <= 0.05]
    assert far, "need rows with a tight book before the last minute"
    for r in far:
        mid = (r["up_bids"][0][0] + r["up_asks"][0][0]) / 2
        assert r["p_up"] == pytest.approx(pool(r["p_model"], mid, 0.5), abs=1e-9)
    late = [r for r in feats if r["secs_left"] <= 0.5]
    assert all(r["p_up"] == pytest.approx(r["p_model"], abs=1e-3) for r in late)
    # mkt_w=0: p_up is the model
    out2 = tmp_path / "run2.jsonl"
    run(paths, prices, {"a1": TwapTaker(series="5m", mkt_w=0)}, sink_path=out2)
    assert all(r["p_up"] == r["p_model"] for r in map(json.loads, open(out2))
               if r["type"] == "features" and r["p_up"] is not None)


def test_markouts_use_one_sided_books_and_the_payout_after_the_close(tmp_path):
    w = f"btc-updown-5m-{S}"
    t = (S + 250) * 1000  # 50 s before the close
    oid = "0xpaper00000001"
    feat = {"type": "features", "bot_id": "a3", "window": w, "p_up": 0.9}
    rows = [{"type": "bot_run", "bot_id": "a3", "strategy": "x"},
            feat | {"ts": t - 100, "secs_left": 50.1, "up_bids": [[0.89, 10]], "up_asks": [[0.91, 10]]},
            feat | {"ts": t + 1000, "secs_left": 49, "up_bids": [[0.95, 10]], "up_asks": [[0.97, 10]]},
            # the winner's asks are gone: only bids left
            feat | {"ts": t + 5000, "secs_left": 45, "up_bids": [[0.99, 10]], "up_asks": []},
            feat | {"ts": t + 30000, "secs_left": 20, "up_bids": [[0.99, 10]], "up_asks": []},
            {"type": "order_link", "bot_id": "a3", "order_id": oid, "window": w, "outcome": "Up", "kind": "FAK",
             "status": "matched", "book_age_ms": 100},
            {"type": "fill", "bot_id": "a3", "order_id": oid, "asset": "U1", "side": "BUY", "liquidity": "taker",
             "price_u": 900_000, "size_u": 10_000_000, "fee": "0", "ts": t},
            {"type": "window_end", "bot_id": "a3", "window": w, "winner": "Up"}]
    p = write(tmp_path / "r.jsonl", rows)
    bot = build([str(p)])["bots"]["a3"]
    mk = bot["markout_per_share"]
    assert mk["1s"] == pytest.approx(0.06) and mk["5s"] == pytest.approx(0.09)
    assert mk["30s"] == pytest.approx(0.09) and mk["60s"] == pytest.approx(0.1)  # 60 s is past the close: payout 1
    assert bot["markouts_one_sided_book"] == 2 and bot["markouts_at_payout"] == 1 and bot["markouts_skipped"] == 0


def test_calib_scores_model_mid_and_pool_on_held_out_windows(tmp_path):
    import random
    from polysim.strategy.calib import analyse, book_mid, fit_pool
    assert book_mid({"up_bids": [[0.4, 1]], "up_asks": [[0.42, 1]]}, 0.05) == pytest.approx(0.41)
    assert book_mid({"up_bids": [[0.4, 1]], "up_asks": [[0.6, 1]], "down_bids": [[0.58, 1]],
                     "down_asks": [[0.6, 1]]}, 0.05) == pytest.approx(0.41)
    assert book_mid({"up_bids": [[0.4, 1]], "up_asks": []}, 0.05) is None
    rnd = random.Random(7)
    rows = []
    # truth = the mid; the model is overconfident (its logit is 3x the truth's)
    for i in range(160):
        w = f"btc-updown-5m-{S + 300 * i}"
        truth = rnd.uniform(0.15, 0.85)
        lt = math.log(truth / (1 - truth))
        p_model = 1 / (1 + math.exp(-3 * lt))
        m = round(truth, 2)
        y = "Up" if rnd.random() < truth else "Down"
        for k in range(5):
            rows.append({"type": "features", "bot_id": "a1", "window": w, "ts": (S + 300 * i + 100 + k) * 1000,
                         "secs_left": 200 - k, "p_up": p_model, "up_bids": [[m - 0.01, 5]], "up_asks": [[m + 0.01, 5]]})
        rows.append({"type": "window_end", "bot_id": "a1", "window": w, "winner": y})
    p = write(tmp_path / "f.jsonl", rows)
    rep = analyse([str(p)])
    b = rep["buckets"]["120-300s"]
    assert b["windows"] == 160 and b["windows_with_mid"] == 160 and b["rows"] == 800
    assert b["brier_by_mid_weight"]["1.0"] < b["brier_by_mid_weight"]["0.0"]
    f = b["fit"]
    assert f["mid_weight"] >= 0.6 and f["test_brier_fit"] < f["test_brier_model"]
    w, c = fit_pool([("w", 1.0, 0.7, 0.7, 1.0), ("w", 1.0, 0.7, 0.7, 0.0), ("v", 1.0, 0.7, 0.7, 1.0)] * 3)
    assert c == pytest.approx(math.log(2) - math.log(0.7 / 0.3), abs=1e-3)  # 2 of 3 won at 0.7


def test_lead_price_is_the_exchanges_moved_by_their_gap_to_chainlink_at_the_same_time():
    from polysim.strategy.fair import RefPrice
    ref = RefPrice()
    events = []  # (arrival, tick): coinbase trends $1/s and arrives in 50 ms; Chainlink = coinbase + 5, 900 ms late
    for t in range(0, 60_000, 100):
        events.append((t + 50, PriceTick(asset="btcusd", ts=t, source="coinbase", price=f"{100 + t / 1000:.3f}")))
        if t % 1000 == 0:
            events.append((t + 900, PriceTick(asset="btcusd", ts=t, source="chainlink", price=f"{105 + t / 1000:.3f}")))
    for _, tick in sorted(events, key=lambda e: e[0]):
        ref.on_tick(tick)
    assert ref.lead_gap["coinbase"] == pytest.approx(5.0, abs=1e-6)
    assert ref.gap[("chainlink", "coinbase")] < 4.5  # the arrival-time gap carries the trend x the delay
    lead, src = ref.lead_price(60_000)
    assert src == "lead" and lead == pytest.approx(105 + 59.9, abs=1e-6)
    spot, _ = ref.price(60_000)
    assert spot == pytest.approx(105 + 59.0)  # Chainlink's last tick, a second old


def test_pair_taker_opens_on_the_cheap_side_and_completes_when_the_other_dips(tmp_path):
    from polysim.strategy import PairTaker
    frames = [market(f"btc-updown-5m-{W5}", "0x05", "U5", "D5")]
    t0, t1 = W5 + 30, W5 + 120
    for t, (ub, ua, db, da) in ((t0, ("0.38", "0.40", "0.60", "0.62")), (t1, ("0.50", "0.52", "0.48", "0.50"))):
        frames.append(frame(t * 1000, book(t * 1000 - 40, "U5", "0x05", bids=[(ub, "200")], asks=[(ua, "200")])))
        frames.append(frame(t * 1000, book(t * 1000 - 40, "D5", "0x05", bids=[(db, "200")], asks=[(da, "200")])))
    frames += keepalive(t0, W5 + 300, [("U5", "0x05")])
    frames.append(frame((W5 + 330) * 1000, resolved((W5 + 329) * 1000, "0x05", "U5")))
    frames.append(frame((W5 + 331) * 1000, change((W5 + 331) * 1000, "U5", "0x05", "0.01", "5", "BUY")))
    mpath = write(tmp_path / "market-20261214-14.jsonl", sorted(frames, key=lambda r: r.get("recv_ns", 0)))
    ppath = write(tmp_path / "prices-20261214-14.jsonl", price_lines(S + 400, S + 935))
    gpath = write(tmp_path / "official-20261214.jsonl",
                  [gamma_line(W5 + 20, f"btc-updown-5m-{W5}", k=46850.5),
                   gamma_line(W5 + 326, f"btc-updown-5m-{W5}", k=46850.5, final=46899.0)])
    out = tmp_path / "run.jsonl"
    run([mpath], [ppath, gpath], {"c1": PairTaker(series="5m", leg_usd=10, max_unpaired=25)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    buys = [r for r in rows if r["type"] == "decision" and r["action"] == "buy"]
    assert [b["reason"] for b in buys][:2] == ["open_pair", "complete_pair"]
    assert buys[0]["outcome"] == "Up" and buys[0]["ts"] < t1 * 1000 <= buys[1]["ts"] and buys[1]["outcome"] == "Down"
    assert buys[1]["pair_cost"] == pytest.approx(0.40 + taker_fee(0.40) + 0.50 + taker_fee(0.50), abs=1e-3)
    (end,) = [r for r in rows if r["type"] == "window_end"]
    assert abs(end["shares_up"] - end["shares_down"]) < 5 and end["shares_down"] > 0
    assert end["pnl"] == pytest.approx(min(end["shares_up"], end["shares_down"]) * (1 - buys[1]["pair_cost"]), abs=0.3)


def test_pair_maker_keeps_both_bids_under_one_and_prices_the_other_side_off_its_holding():
    from polysim.strategy import PairMaker
    from polysim.strategy.base import Window
    m = PairMaker(pair_margin=0.02)
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    t = m.adjust_targets(w, {"Up": 0.52, "Down": 0.50})
    assert t["Up"] + t["Down"] == pytest.approx(0.98) and t["Up"] - t["Down"] == pytest.approx(0.02)
    m.pos["U"], m.cost["U"], m.fees["U"] = 10.0, 6.0, 0.0  # 10 Up at 0.60
    t = m.adjust_targets(w, {"Up": 0.48, "Down": 0.45})
    assert t["Down"] == pytest.approx(0.38) and t["Up"] == pytest.approx(0.48)


def test_bid_joiner_joins_the_best_bid_on_both_sides_within_the_pair_limits():
    from types import SimpleNamespace

    from polysim.strategy import BidJoiner
    from polysim.strategy.base import Window
    m = BidJoiner()
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    books = {"U": SimpleNamespace(best_bid=540_000), "D": SimpleNamespace(best_bid=440_000)}
    m._ctx = SimpleNamespace(book=lambda tok: books[tok])
    t = m.adjust_targets(w, {"Up": 0.2, "Down": 0.2})  # the model's targets are ignored
    assert t == {"Up": pytest.approx(0.54), "Down": pytest.approx(0.44)}
    books["D"] = SimpleNamespace(best_bid=460_000)  # a 0-spread pair: kept under 1 - margin
    t = m.adjust_targets(w, {"Up": 0.2, "Down": 0.2})
    assert t["Up"] + t["Down"] == pytest.approx(0.99)
    m.pos["U"], m.cost["U"], m.fees["U"] = 10.0, 5.8, 0.0  # 10 Up at 0.58
    t = m.adjust_targets(w, {"Up": 0.2, "Down": 0.2})
    assert t["Down"] == pytest.approx(0.41)


def test_calib_lead_check_scores_the_nowcast_against_the_next_chainlink_price():
    from polysim.strategy.calib import lead_check
    # Chainlink trails the exchanges by one row: the nowcast is the next Chainlink price
    rs = [{"ts": 1000 * i, "spot_src": "chainlink", "spot": 100.0 + i, "spot_lead": 101.0 + i} for i in range(10)]
    out = lead_check({"w": rs})
    assert out["1s"] == {"rows": 9, "mae_chainlink_now": 1.0, "mae_lead_now": 0.0}
    assert out["2s"]["mae_chainlink_now"] == 2.0 and out["2s"]["mae_lead_now"] == 1.0


def test_wide_maker_measures_the_spread_without_its_own_quotes():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import WideMaker
    from polysim.strategy.base import Window
    m = WideMaker()
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    up = LocalBook()
    up.bids = {450_000: 200_000_000}
    up.asks = {500_000: 50_000_000}
    ctx = SimpleNamespace(book=lambda tok: up)
    assert m._spread_without_us(ctx, w, "U") == pytest.approx(0.05)
    # live: our 10 Up at 0.48 and our 10 Down at 0.51 (an Up ask at 0.49) show in the Up book
    up.bids[480_000] = 10_000_000
    up.asks[490_000] = 10_000_000
    m.orders = {"o1": {"token": "U", "price": 0.48, "size": 10.0, "matched": 0.0, "window": w.slug},
                "o2": {"token": "D", "price": 0.51, "size": 10.0, "matched": 0.0, "window": w.slug}}
    assert m._spread_without_us(ctx, w, "U") == pytest.approx(0.05)
    up.bids[480_000] = 15_000_000  # someone joined our level: that is a real bid (our ask at 0.49 still isn't)
    assert m._spread_without_us(ctx, w, "U") == pytest.approx(0.02)


def test_fair_maker_pulls_its_quotes_when_the_whole_feed_is_late_not_when_one_market_is_quiet():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import FairMaker
    from polysim.strategy.base import Window
    m = FairMaker()
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    logs, cancels = [], []

    async def cancel_orders(order_ids):
        cancels.append(list(order_ids))
        return SimpleNamespace(canceled=list(order_ids), not_canceled={})

    book = LocalBook()
    book.ts = 100_000
    ctx = SimpleNamespace(bot_id="b1", now_ms=lambda: 104_000, seen_ts=103_900, book=lambda tok: book,
                          log=lambda row_type, **f: logs.append((row_type, f)),
                          client=SimpleNamespace(cancel_orders=cancel_orders))
    m.orders = {"o1": {"token": "U", "price": 0.48, "size": 10.0, "matched": 0.0, "window": w.slug}}
    asyncio.run(m.on_stale_book(ctx, w, 4000))  # only this market is quiet: the quote stays
    assert cancels == [] and logs[-1][1]["reason"] == "stale_book"
    ctx.seen_ts = 100_000  # nothing newer from any market: the feed is 4 s late
    asyncio.run(m.on_stale_book(ctx, w, 4000))
    assert cancels == [["o1"]] and m.orders == {}
    assert any(f.get("reason") == "feed_late" and f.get("feed_age_ms") == 4000 for _, f in logs)


def test_underdog_taker_buys_the_cheaper_side_in_its_entry_time_once():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import UnderdogTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    b = UnderdogTaker()
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    up, down = LocalBook(), LocalBook()
    up.bids, up.asks = {640_000: 100_000_000}, {650_000: 100_000_000}
    down.bids, down.asks = {350_000: 100_000_000}, {360_000: 100_000_000}
    now = [(W5 + 60) * 1000]
    logs, buys = [], []
    ctx = SimpleNamespace(bot_id="d1", now_ms=lambda: now[0], book=lambda tok: up if tok == "U" else down,
                          log=lambda table, **f: logs.append((table, f)))

    async def buy_now(ctx, w, token, usd, max_price, did, order_type="FAK"):
        buys.append((token, usd, max_price))
    b.buy_now = buy_now
    f = SimpleNamespace(secs_left=240.0, p_up=0.6)
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys == [("D", 10.0, 0.36)]
    asyncio.run(b.act(ctx, w, f, "official"))  # unfilled FAK: waits before trying again
    assert len(buys) == 1 and logs[-1][1]["reason"] == "retry_wait"
    asyncio.run(b.act(ctx, w, SimpleNamespace(secs_left=100.0, p_up=0.6), "official"))
    assert logs[-1][1]["reason"] == "outside_entry_time"


def _fake_ctx(now, up, down, logs, bot_id="f"):
    from types import SimpleNamespace
    return SimpleNamespace(bot_id=bot_id, now_ms=lambda: now[0], book=lambda tok: up if tok == "U" else down,
                           log=lambda table, **f: logs.append((table, f)))


def test_spot_move_taker_follows_the_move_since_the_open_in_its_slice():
    from types import SimpleNamespace

    from polysim.events import PriceTick
    from polysim.runner import LocalBook
    from polysim.strategy import SpotMoveTaker
    from polysim.strategy.base import Window
    b = SpotMoveTaker(series="15m", need_leader=1)
    st = W5 - W5 % 900
    w = Window(slug=f"btc-updown-15m-{st}", series="15m", start_s=st, end_s=st + 900, market_id="0x15", up="U", down="D")
    up, down = LocalBook(), LocalBook()
    up.bids, up.asks = {640_000: 100_000_000}, {650_000: 100_000_000}
    down.bids, down.asks = {350_000: 100_000_000}, {360_000: 100_000_000}
    now = [(st + 500) * 1000]
    logs, buys = [], []
    ctx = _fake_ctx(now, up, down, logs)

    async def buy_now(ctx, w, token, usd, max_price, did, order_type="FAK"):
        buys.append((token, usd, max_price))
    b.buy_now = buy_now
    tick = lambda t, px: b.hist.append((t, px))
    tick(st * 1000 - 500, 100_000.0)
    tick(now[0] - 100, 100_150.0)  # +15 bp: below the 20 bp bar
    f = SimpleNamespace(secs_left=400.0, p_up=0.6)
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys == [] and logs[-1][1]["reason"] == "no_signal"
    tick(now[0] - 50, 100_250.0)  # +25 bp, Up is the favourite: buy Up up to 0.72
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys == [("U", 20.0, 0.72)]
    b2 = SpotMoveTaker(series="15m", need_leader=1)
    b2.buy_now = buy_now
    b2.hist.extend([(st * 1000 - 500, 100_000.0), (now[0] - 50, 99_700.0)])  # down 30 bp, but Up leads
    asyncio.run(b2.act(ctx, w, f, "official"))
    assert len(buys) == 1 and logs[-1][1]["reason"] == "leader_disagrees"
    now[0] = (st + 800) * 1000
    b2.hist.append((now[0] - 10, 99_700.0))
    asyncio.run(b2.act(ctx, w, f, "official"))
    assert logs[-1][1]["reason"] == "outside_entry_time"


def test_dump_hedge_buys_the_dumped_side_then_hedges_under_the_target():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import DumpHedgeTaker
    from polysim.strategy.base import Window
    b = DumpHedgeTaker()
    st = W5 - W5 % 900
    w = Window(slug=f"btc-updown-15m-{st}", series="15m", start_s=st, end_s=st + 900, market_id="0x15", up="U", down="D")
    up, down = LocalBook(), LocalBook()
    up.bids, up.asks = {490_000: 100_000_000}, {500_000: 100_000_000}
    down.bids, down.asks = {500_000: 100_000_000}, {510_000: 100_000_000}
    now = [(st + 60) * 1000]
    logs, buys = [], []
    ctx = _fake_ctx(now, up, down, logs)

    async def buy_now(ctx, w, token, usd, max_price, did, order_type="FAK"):
        buys.append((token, usd, max_price))
    b.buy_now = buy_now
    f = SimpleNamespace(secs_left=840.0, p_up=0.5)
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys == [] and logs[-1][1]["reason"] == "no_dump"
    now[0] += 10_000  # Up dumps 0.50 -> 0.35 in 10 s
    up.bids, up.asks = {340_000: 100_000_000}, {350_000: 100_000_000}
    down.bids, down.asks = {650_000: 100_000_000}, {660_000: 100_000_000}
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys == [("U", 20.0, 0.35)]
    b.pos["U"], b.cost["U"], b.fees["U"] = 57.0, 19.95, 0.0  # filled 57 @ 0.35
    now[0] += 2000
    asyncio.run(b.act(ctx, w, f, "official"))  # 0.35 + 0.66 + fee > 0.95
    assert len(buys) == 1 and logs[-1][1]["reason"] == "pair_too_dear"
    down.bids, down.asks = {570_000: 100_000_000}, {580_000: 100_000_000}
    now[0] += 2000
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys[-1][0] == "D" and abs(buys[-1][1] - 33.06) < 0.02


def test_shared_models_take_each_tick_and_window_start_once():
    from polysim.events import PriceTick
    from polysim.strategy import TwapTaker
    from polysim.strategy.base import share_models
    share_models()
    try:
        a, b, c = TwapTaker(), TwapTaker(edge_min=0.05), TwapTaker(spot_lead=1)
    finally:
        share_models(False)
    assert a.model is b.model and a.model is not c.model
    t = PriceTick(asset="btcusd", source="binance", ts=W5 * 1000, price="100000.0")
    a.model.on_tick(t)
    a.model.on_tick(PriceTick(asset="btcusd", source="binance", ts=W5 * 1000, price="100000.0"))  # the same tick via another bot
    assert len(a.model.ref.recent.get("binance") or [None]) <= 1
    assert TwapTaker().model is not a.model


def test_spot_move_taker_k_reference_and_one_sided_books():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import SpotMoveTaker
    from polysim.strategy.base import Window
    b = SpotMoveTaker(series="5m", ref="k", min_move_bp=10, from_s_5m=200, to_s_5m=290, need_leader=1,
                      min_ask=0.35, max_ask=0.95)
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    w.k_official = 100_000.0
    up, down = LocalBook(), LocalBook()
    up.asks = {900_000: 100_000_000}  # Up one-sided near the close
    down.bids, down.asks = {90_000: 100_000_000}, {110_000: 100_000_000}
    now = [(W5 + 250) * 1000]
    logs, buys = [], []
    ctx = _fake_ctx(now, up, down, logs)

    async def buy_now(ctx, w, token, usd, max_price, did, order_type="FAK"):
        buys.append((token, usd, max_price))
    b.buy_now = buy_now
    b.model.basis = 0.0
    b.model.ref.price = lambda t: (100_200.0, "binance")  # +20 bp over the price to beat
    b.hist.extend([(W5 * 1000 - 500, 99_000.0), (now[0] - 50, 100_200.0)])  # Binance "open" would say +121 bp
    f = SimpleNamespace(secs_left=50.0, p_up=0.9)
    asyncio.run(b.act(ctx, w, f, "official"))
    assert buys == [("U", 20.0, 0.95)]
    assert any(r.get("move_bp") == 20.0 for _, r in logs)


def test_twap_taker_sizes_flat_or_by_edge(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"ff": TwapTaker(series="5m", size_mode="flat", max_order_usd=20, max_window_usd=60),
                        "fe": TwapTaker(series="5m", size_mode="edge", size_lo=10, max_order_usd=30,
                                        size_edge_span=0.05, max_window_usd=60)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    buys = {b: [r for r in rows if r["type"] == "decision" and r["action"] == "buy" and r["bot_id"] == b]
            for b in ("ff", "fe")}
    assert buys["ff"][0]["want_usd"] == 20 and buys["ff"][0]["usd"] == 20.0
    e = buys["fe"][0]["edge_after_fee"]  # far above edge_min + span here -> the top size
    assert e > 0.08 and buys["fe"][0]["want_usd"] == pytest.approx(30.0)


def test_one_side_maker_stops_bidding_the_other_side_once_filled():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import FairMaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    m = FairMaker(one_side=1, pull_move_usd=1e9)
    m.model = SimpleNamespace(ref=SimpleNamespace(price=lambda now: (None, None)),
                              tape=SimpleNamespace(value=lambda s: None))
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    up, down = LocalBook(), LocalBook()
    up.bids, up.asks = {540_000: 100_000_000}, {560_000: 100_000_000}
    down.bids, down.asks = {440_000: 100_000_000}, {460_000: 100_000_000}
    now = (W5 + 60) * 1000
    logs = []
    ctx = SimpleNamespace(bot_id="m", now_ms=lambda: now, seen_ts=now, book=lambda tok: up if tok == "U" else down,
                          log=lambda row_type, **f: logs.append((row_type, f)))
    m.inventory = lambda tok: 20.0 if tok == "U" else 0.0  # holds Up
    m.last_quote_ms = {"U": now, "D": now}  # nothing would be sent this tick anyway
    asyncio.run(m.act(ctx, w, Fair(p_up=0.55, mean=0, sd=1, k=0, secs_left=240), "official"))
    reasons = {f.get("outcome"): f.get("reason") for _, f in logs}
    assert reasons["Down"] == "one_side" and reasons["Up"] == "requote_wait"


def test_lock_taker_buys_the_leader_once_only_when_locked():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from decimal import Decimal

    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    now = [(W5 + 240) * 1000]
    lead = [100_050.0]
    sig = {"s10": 1e-5, "s60": 1e-5, "s300": 1e-5, "model": 1e-5}
    b = LockTaker(usd=50)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now[0] - 500, 100_040.0)},
                                                  lead_price=lambda t: (lead[0], "x")),
                              sigmas=lambda: sig, twap_err=1.0)
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    up, down = LocalBook(), LocalBook()
    up.bids, up.asks = {970_000: 100e6}, {980_000: 5000e6}
    down.bids, down.asks = {20_000: 5000e6}, {30_000: 100e6}
    logs, sent = [], []

    async def place_market_order(**kw):
        sent.append(kw)
        return SimpleNamespace(ok=True, status="matched", taking_amount=Decimal("51"), making_amount=Decimal("50"),
                               order_id="o1", message="")

    ctx = SimpleNamespace(bot_id="l1", now_ms=lambda: now[0], seen_ts=now[0], seen_recv=now[0],
                          book=lambda tok: up if tok == "U" else down, tick=lambda tok: 0.01,
                          log=lambda row_type, **f: logs.append((row_type, f)),
                          client=SimpleNamespace(place_market_order=place_market_order))
    reason = lambda: [f for t, f in logs if t == "decision"][-1]["reason"]
    asyncio.run(b.act(ctx, w, Fair(p_up=0.9, mean=100_040.0, sd=20.0, k=100_000.0, secs_left=60), "official"))
    assert reason() == "not_locked"  # z = 2
    lead[0] = 99_990.0  # the exchanges already say Down
    asyncio.run(b.act(ctx, w, Fair(p_up=0.99, mean=100_040.0, sd=10.0, k=100_000.0, secs_left=60), "official"))
    assert reason() == "nowcast_disagrees" and not sent
    lead[0] = 100_050.0
    asyncio.run(b.act(ctx, w, Fair(p_up=0.99, mean=100_040.0, sd=10.0, k=100_000.0, secs_left=60), "own"))
    assert reason() == "k_not_exact"
    b.p["min_k_dist_usd"] = 50.0  # locked by z, but only $40 past the price to beat
    asyncio.run(b.act(ctx, w, Fair(p_up=0.99, mean=100_040.0, sd=10.0, k=100_000.0, secs_left=60), "official"))
    assert reason() == "too_close_to_k" and not sent
    b.p["min_k_dist_usd"] = 0.0
    asyncio.run(b.act(ctx, w, Fair(p_up=0.99, mean=100_040.0, sd=10.0, k=100_000.0, secs_left=60), "official"))
    assert reason() == "locked" and sent[0]["token_id"] == "U" and sent[0]["amount"] == "50.00"
    assert sent[0]["max_price"] == "0.99"
    asyncio.run(b.act(ctx, w, Fair(p_up=0.99, mean=100_040.0, sd=10.0, k=100_000.0, secs_left=50), "official"))
    assert reason() == "already_bought" and len(sent) == 1
    sig["s10"] = 4e-5  # a jumpy last 10 s: the robust sd is ~4x wider, z ~1
    r = LockTaker(robust_sigma=1)
    r.model = b.model
    assert r._z(Fair(p_up=0.99, mean=100_040.0, sd=10.0, k=100_000.0, secs_left=60), "official") < 1.1


def test_lock_taker_sells_once_the_leader_has_changed():
    from decimal import Decimal
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    now = [(W5 + 240) * 1000]
    b = LockTaker(exit_z=-0.5)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now[0] - 500, 1.0)}))
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    b.by_asset = {"U": w, "D": w}
    w.spent_usd, b.pos["U"] = 50.0, 51.005
    up = LocalBook()
    up.bids, up.asks = {400_000: 100e6}, {420_000: 100e6}
    logs, sent, sell = [], [], ["31.00"]

    async def place_market_order(**kw):
        sent.append(kw)
        return SimpleNamespace(ok=True, status="matched", making_amount=Decimal(sell[0]), taking_amount=Decimal("1"),
                               order_id=f"o{len(sent)}", message="")

    ctx = SimpleNamespace(bot_id="g1", now_ms=lambda: now[0], book=lambda tok: up if tok == "U" else LocalBook(),
                          tick=lambda tok: 0.01, log=lambda row_type, **f: logs.append((row_type, f)),
                          client=SimpleNamespace(place_market_order=place_market_order))
    act = lambda mean, left=50: asyncio.run(b.act(ctx, w, Fair(p_up=0.5, mean=mean, sd=10.0, k=100.0, secs_left=left), "official"))
    act(96.0)  # z = -0.4: behind, but not by enough
    assert not sent
    act(94.0)  # z = -0.6
    assert sent == [{"token_id": "U", "side": "SELL", "shares": "51.00", "min_price": "0.28", "order_type": "FAK"}]
    assert b.inventory("U") == pytest.approx(20.005)  # 31 went before their trade message came
    asyncio.run(b.on_user_event(ctx, {"event_type": "trade", "asset_id": "U", "order_id": "o1", "side": "SELL",
                                      "size": "31.00", "price": "0.4", "fee": "0.3", "trader_side": "TAKER"}))
    assert b.inventory("U") == pytest.approx(20.005) and not b.inflight
    sell[0] = "20.00"
    act(94.0)  # the rest
    assert sent[1]["shares"] == "20.00" and b.inventory("U") == pytest.approx(0.005)
    act(94.0)
    assert len(sent) == 2 and w.spent_usd == 50.0  # nothing left to sell, and the window is not entered again


def test_lock_taker_pays_more_only_when_surer_and_waits_before_it_sells():
    from decimal import Decimal
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    now = [(W5 + 240) * 1000]
    b = LockTaker(z_min=1.5, z_min_95=1.75, z_min_98=2.0, min_ask=0.80, max_ask=0.99, exit_z=-0.5, exit_for_ms=3000,
                  hold_log_ms=0)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now[0], 115.0)},
                                                  lead_price=lambda t: (115.0, "x")))
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    b.by_asset = {"U": w, "D": w}
    up = LocalBook()
    logs, sent, step = [], [], [0.01]

    async def place_market_order(**kw):
        sent.append(kw)
        return SimpleNamespace(ok=True, status="matched", making_amount=Decimal("50"), taking_amount=Decimal("53"),
                               order_id=f"o{len(sent)}", message="")

    ctx = SimpleNamespace(bot_id="g5", now_ms=lambda: now[0], seen_ts=now[0], seen_recv=now[0],
                          book=lambda tok: up if tok == "U" else LocalBook(), tick=lambda tok: step[0],
                          log=lambda row_type, **f: logs.append((row_type, f)),
                          client=SimpleNamespace(place_market_order=place_market_order))

    def act(z, ask=None):
        if ask:
            up.bids, up.asks = {int(ask * 1e6) - 10_000: 500e6}, {int(ask * 1e6): 500e6}
        ctx.seen_ts = ctx.seen_recv = now[0]
        b.model.ref.last["chainlink"] = (now[0], 115.0)
        asyncio.run(b.act(ctx, w, Fair(p_up=0.9, mean=100.0 + 10 * z, sd=10.0, k=100.0, secs_left=60), "official"))
        return [f for t, f in logs if t == "decision"][-1]["reason"]

    assert act(1.4, 0.90) == "not_locked"
    assert act(1.6, 0.96) == "too_dear_for_z" and act(1.9, 0.985) == "too_dear_for_z" and not sent
    for z, limit in ((1.6, "0.95"), (1.8, "0.98"), (2.0, "0.99")):  # the order never pays more than its z allows
        w.spent_usd, b.pos = 0.0, {}
        assert act(z, 0.94) == "locked" and sent[-1]["max_price"] == limit
    # value_edge: any price that is this much under the measured chance (z 1, 60 s left: 92.0 %), z bands or not
    b.p.update(value_edge=0.01, min_ask=0.5, z_min=0.5)
    w.spent_usd, b.pos, sent[:] = 0.0, {}, []
    assert act(1.0, 0.92) == "too_dear_for_z" and not sent
    assert act(1.0, 0.75) == "locked" and sent[-1]["max_price"] == "0.9"
    w.spent_usd, b.pos, step[0] = 0.0, {}, 0.001  # prices between whole cents, once the market has gone over 90c
    assert act(1.0, 0.908) == "too_dear_for_z" and act(1.0, 0.904) == "locked" and sent[-1]["max_price"] == "0.906"
    b.p.update(value_edge=0.0, min_ask=0.8, z_min=1.5)
    w.spent_usd, b.pos, sent[:] = 50.0, {"U": 53.0}, []
    assert act(-0.6) == "maybe_losing"
    now[0] += 2000
    assert act(-0.6) == "maybe_losing" and not sent
    now[0] += 500
    assert act(-0.2) == "already_bought"  # it was a spike: the wait starts again
    now[0] += 1000
    assert act(-0.6) == "maybe_losing" and not sent
    now[0] += 3000
    act(-0.6)
    assert [o["side"] for o in sent] == ["SELL"]
    # exit_bid: the market's price is enough, whatever the model says and at once
    b.p["exit_bid"], b.pos, sent[:] = 0.5, {"U": 53.0}, []
    b.model.ref.last["chainlink"] = (0, 115.0)
    assert act(2.0, 0.52) == "already_bought" and not sent  # bid 0.51
    now[0] += 60_000
    assert act(2.0, 0.51) == "price_stop"  # bid 0.50
    assert [(o["side"], o["min_price"]) for o in sent] == [("SELL", "0.35")]


def test_lock_taker_waits_until_the_certainty_has_lasted():
    from types import SimpleNamespace

    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    now = [(W5 + 50) * 1000]
    b = LockTaker(z_min=1.5, z_min_95=1.75, z_min_98=2.0, min_ask=0.80, max_secs_left=240, z_for_ms=3000, hold_log_ms=0)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={}, lead_price=lambda t: (lead[0], "x")))
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    lead, logs, sent, book = [115.0], [], [], LocalBook()
    book.bids, book.asks = {930_000: 500e6}, {940_000: 500e6}

    async def buy(ctx, w, tok, usd, limit, did):
        sent.append((tok, limit))

    b.buy_now = buy
    ctx = SimpleNamespace(bot_id="g7", now_ms=lambda: now[0], seen_ts=0, seen_recv=0, book=lambda tok: book,
                          log=lambda row_type, **f: logs.append(f["reason"]))

    def act(z, step=500, n=1):
        for _ in range(n):
            now[0] += step
            b.model.ref.last["chainlink"] = (now[0], 100.0)
            f = Fair(p_up=0.9, mean=100.0 + 10 * z, sd=10.0, k=100.0, secs_left=W5 + 300 - now[0] / 1000)
            asyncio.run(b.act(ctx, w, f, "official"))
        return logs[-1]

    assert act(2.5, n=19) == "outside_slice"  # it already watches before its first second (240 s left)
    assert act(2.5, step=600) == "locked" and sent == [("U", 0.99)]
    sent.clear()
    assert act(1.4) == "not_locked"
    assert act(2.5, n=6) == "not_locked_long_enough" and not sent  # 2.5 s since it was below 1.5
    assert act(1.8) == "locked" and sent == [("U", 0.98)]  # the lowest z of the last 3 s sets the price
    sent.clear()
    lead[0] = 85.0
    assert act(-2.5, n=6) == "not_locked_long_enough" and not sent  # the other side has to earn it anew
    assert act(-2.5) == "locked" and sent == [("D", 0.99)]
    sent.clear()
    assert act(-2.5, step=1500) == "not_locked_long_enough" and not sent  # not watched for more than a second
    b.p["skip_us_open"] = 1
    w.end_s = 1797863700 + 300  # the window of 21 Dec 14:35 UTC, five minutes after the US open
    assert act(-2.5, n=7) == "us_open" and not sent


def test_us_open_is_new_york_time_on_weekdays():
    from datetime import datetime, timezone

    from polysim.strategy.bots import us_open
    at = lambda *a: us_open(int(datetime(*a, tzinfo=timezone.utc).timestamp()))
    assert not at(2026, 12, 21, 14, 25) and at(2026, 12, 21, 14, 30) and at(2026, 12, 21, 14, 55)  # a Monday in winter
    assert not at(2026, 12, 21, 15, 0) and not at(2026, 12, 20, 14, 30)  # over, and a Sunday
    assert at(2026, 7, 1, 13, 30) and not at(2026, 7, 1, 14, 30)  # summer time: an hour earlier in UTC


def test_a_sold_position_settles_at_what_it_fetched(hour, tmp_path):
    from polysim.dashboard import Tracker
    from polysim.strategy import LockTaker
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"g": LockTaker(z_min=-1, min_ask=0.5, max_ask=0.7, max_secs_left=300, min_secs_left=0, usd=20,
                                       max_spot_age_ms=10**9, exit_z=99, need_nowcast=0)}, sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    fills = [r for r in rows if r["type"] == "fill"]
    assert [r["side"] for r in fills] == ["BUY", "SELL"]
    bought, sold = fills
    assert bought["price_u"] == 600_000 and sold["price_u"] == 550_000 and bought["size_u"] - sold["size_u"] < 10_000
    want = (sold["price_u"] * sold["size_u"] - bought["price_u"] * bought["size_u"]) / 1e12 - float(bought["fee"]) - float(sold["fee"])
    dust = (bought["size_u"] - sold["size_u"]) / 1e6  # Up won: the unsold fraction of a cent pays
    (end,) = [r for r in rows if r["type"] == "window_end"]
    assert end["pnl"] == pytest.approx(want + dust, abs=1e-6)
    t = Tracker()
    for r in rows:
        t.row(r)
    t.flush_single()
    assert sum(x for _, x in t.windows["g"]) == pytest.approx(end["pnl"], abs=1e-6)


def test_chain_arb_band_counts_the_chance_both_legs_win_and_caps_the_loss(hour, tmp_path):
    paths, prices = hour
    out = tmp_path / "run.jsonl"
    run(paths, prices, {"c3b": ChainArb(rv=0, band_w=1.0), "c3x": ChainArb(rv=0, band_w=1.0, max_pair_loss=-0.5)},
        sink_path=out)
    rows = [json.loads(x) for x in open(out)]
    (p, *_) = [r for r in rows if r["type"] == "decision" and r["action"] == "buy_pair" and r["bot_id"] == "c3b"]
    assert 0.0 < p["p_band"] < 1.0  # the final can land between K15 46,800 and K5 46,850
    assert p["edge"] == pytest.approx(1.0 + p["p_band"] - p["pair_cost"])
    held = [r for r in rows if r["type"] == "decision" and r["bot_id"] == "c3x"]
    assert not [r for r in held if r["action"] == "buy_pair"]
    assert any(r.get("reason") == "lock_loss_too_big" for r in held)


def test_twap_taker_regime_filter_sits_out_choppy_stretches():
    from types import SimpleNamespace

    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    b = TwapTaker(regime_n=4, regime_min=0.75)
    spot = [101.0]
    b.model = SimpleNamespace(ref=SimpleNamespace(price=lambda now: (spot[0], "x")), own_twap_at=lambda t: None,
                              k_for=lambda s, k: (100.0, "official"), basis=0.0)
    logs = []
    ctx = SimpleNamespace(log=lambda row_type, **f: logs.append((row_type, f)), now_ms=lambda: 0)
    f = Fair(p_up=0.6, mean=101.0, sd=1.0, k=100.0, secs_left=200)

    def window(i, winner):
        w = Window(slug=f"w{i}", series="5m", start_s=i * 300, end_s=i * 300 + 300, market_id="m", up="U", down="D")
        ok = b._regime_ok(ctx, w, f, (i * 300 + 61) * 1000)  # leader 60 s in: Up
        b._window_end(ctx, w, winner)
        return ok

    assert [window(i, "Up") for i in range(4)] == [False] * 4  # warming up
    assert window(4, "Up") is True  # 4 of 4 leaders held
    assert window(5, "Down") is True  # the decision uses the windows before it: 4/4
    assert window(6, "Down") is True  # 3 of the last 4 held
    assert window(7, "Up") is False  # 2 of the last 4 held
    assert any(r[1].get("reason") == "choppy_regime" for r in logs)


def test_twap_taker_volatility_gate_holds_in_calm_markets():
    from types import SimpleNamespace

    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    b = TwapTaker(min_s300=8e-5)
    sig = {"s10": 1e-5, "s60": 1e-5, "s300": 5e-5, "model": 1e-5}
    b.model = SimpleNamespace(ref=SimpleNamespace(price=lambda now: (101.0, "x")), sigmas=lambda: sig)
    logs = []
    ctx = SimpleNamespace(log=lambda row_type, **f: logs.append((row_type, f)), now_ms=lambda: 30_000,
                          book=lambda tok: SimpleNamespace(best_ask=None))
    w = Window(slug="w", series="5m", start_s=0, end_s=300, market_id="m", up="U", down="D")
    asyncio.run(b.act(ctx, w, Fair(p_up=0.9, mean=101.0, sd=1.0, k=100.0, secs_left=270), "official"))
    assert logs[-1][1]["reason"] == "calm_market"
    sig["s300"] = 9e-5
    asyncio.run(b.act(ctx, w, Fair(p_up=0.9, mean=101.0, sd=1.0, k=100.0, secs_left=270), "official"))
    assert logs[-1][1]["reason"] == "no_ask"  # past the gate


def test_twap_taker_holds_in_its_quiet_hours(hour, tmp_path):
    paths, prices = hour  # the hour is 14 UTC
    for skip, buys_expected in (((14, 15), False), ((22, 15), False), ((22, 3), True)):
        out = tmp_path / f"run{skip[0]}.jsonl"
        bot = TwapTaker(series="5m", max_order_usd=25, max_window_usd=60, skip_from_h=skip[0], skip_to_h=skip[1])
        run(paths, prices, {"a1": bot}, sink_path=out)
        rows = [json.loads(x) for x in open(out)]
        assert any(r["type"] == "decision" and r["action"] == "buy" for r in rows) == buys_expected


def test_chain_arb_buys_the_cheap_leg_first_and_lets_the_dear_one_slip_to_complete_the_pair():
    import asyncio
    from types import SimpleNamespace

    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    c = ChainArb(rv=0, leg_slip=0.02)
    w15 = Window(slug="w15", series="15m", start_s=0, end_s=900, market_id="m15", up="U15", down="D15")
    w5 = Window(slug="w5", series="5m", start_s=600, end_s=900, market_id="m5", up="U5", down="D5")
    w15.k_official, w5.k_official = 100.0, 150.0  # K5 > K15: 15m Up + 5m Down
    asks = {"U15": 0.80, "D5": 0.15}

    def book(tok):
        px = int(asks[tok] * 1e6)
        return SimpleNamespace(best_ask=px, asks={px: 100 * 10**6})

    sent = []

    async def buy_now(ctx, w, token, usd, max_price, did, order_type="FAK"):
        sent.append((token, round(usd, 2), max_price, order_type))
        if token == "U15" and len(sent) == 2:  # the dear leg's ask moved up 1c in the delay
            asks["U15"] = 0.81
            return SimpleNamespace(ok=True, status="unmatched", taking_amount=0, making_amount=0)
        shares = usd / asks[token]
        return SimpleNamespace(ok=True, status="matched", taking_amount=shares, making_amount=usd)

    c.buy_now = buy_now
    logs = []
    ctx = SimpleNamespace(book=book, now_ms=lambda: 700_000, bot_id="c3",
                          log=lambda row_type, **f: logs.append((row_type, f)))
    c.book_age_ms = lambda ctx, w: 0
    assert asyncio.run(c._lock(ctx, w15, w5))
    assert [s[0] for s in sent] == ["D5", "U15", "U15"]  # cheap leg first, then two tries at the dear one
    assert sent[0][3] == "FOK" and sent[1][2] > 0.80  # the second leg may pay a bit more ...
    cap = sent[1][2]
    assert cap + taker_fee(cap) + 0.15 + taker_fee(0.15) <= 1.02 + 1e-9  # ... up to $1.02 a pair
    assert not [f for t, f in logs if f.get("reason") == "second_leg_missed"]


def test_bots_hold_instead_of_sending_orders_they_cannot_pay_for():
    import asyncio
    from types import SimpleNamespace

    from polysim.strategy.base import Window
    bot = TwapTaker()
    w = Window(slug="w", series="5m", start_s=0, end_s=300, market_id="m", up="U", down="D")
    logs, sent = [], []

    async def place_market_order(**kw):
        sent.append(kw)

    async def get_balance_allowance(**kw):
        return SimpleNamespace(balance=10_000_000)  # $10

    ctx = SimpleNamespace(now_ms=lambda: 1000, bot_id="a1", log=lambda t, **f: logs.append((t, f)), tick=lambda tok: 0.01,
                          client=SimpleNamespace(place_market_order=place_market_order,
                                                 get_balance_allowance=get_balance_allowance),
                          book=lambda tok: SimpleNamespace(ts=1000))
    for _ in range(3):
        assert asyncio.run(bot.buy_now(ctx, w, "U", 25.0, 0.8, "d1")) is None
    assert not sent and bot.cash == 10.0
    assert [f["reason"] for t, f in logs if t == "decision"] == ["no_balance"]  # logged once per window
    bot._balance_reject("not enough balance / allowance: the balance is not enough -> balance: 5938449, "
                        "required amount: 25000000")
    assert bot.cash == 5.938449


def test_twap_taker_breaker_shadows_buys_and_day_stop_holds(hour, tmp_path):
    paths, prices = hour
    def rows(name, **kw):
        out = tmp_path / f"{name}.jsonl"
        bot = TwapTaker(series="5m", max_order_usd=25, max_window_usd=60, **kw)
        run(paths, prices, {"a1": bot}, sink_path=out)
        return bot, [json.loads(x) for x in open(out)]
    _, base = rows("base")
    buys = [r for r in base if r["type"] == "decision" and r["action"] == "buy"]
    assert buys
    # never below the threshold: the breaker changes nothing
    _, same = rows("cb_off", cb_n=1, cb_min=-10.0)
    assert len([r for r in same if r["type"] == "decision" and r["action"] == "buy"]) == len(buys)
    # the last settled buys lost: paused, every buy is a shadow buy, and its window still counts
    out = tmp_path / "cb_on.jsonl"
    bot = TwapTaker(series="5m", max_order_usd=25, max_window_usd=60, cb_n=2, cb_min=0.0)
    bot.cb_rets.extend([-1.0, -1.0])
    run(paths, prices, {"a1": bot}, sink_path=out)
    cb = [json.loads(x) for x in open(out)]
    assert not [r for r in cb if r["type"] == "decision" and r["action"] == "buy"]
    assert [r for r in cb if r["type"] == "decision" and r["action"] == "shadow_buy"]
    assert not bot.cb_open  # the shadow buys settled into the record
    # day stop: a day already $1,000 down buys nothing
    out = tmp_path / "day.jsonl"
    bot = TwapTaker(series="5m", max_order_usd=25, max_window_usd=60, max_day_loss_usd=200)
    bot.day = (buys[0]["ts"] // 86_400_000, -1000.0)
    run(paths, prices, {"a1": bot}, sink_path=out)
    day = [json.loads(x) for x in open(out)]
    assert not [r for r in day if r["type"] == "decision" and r["action"] == "buy"]
    assert any(r.get("reason") == "day_loss_limit" for r in day)


def test_twap_taker_switches_to_its_calm_settings_below_calm_s300():
    import asyncio
    from types import SimpleNamespace
    bot = TwapTaker(min_price=0.5, max_price=0.8, calm_s300=1e-4,
                    calm="only_last_s=150,min_price=0.80,max_price=0.95,need_exact_k=1,size_mode=flat,"
                         "max_order_usd=20,max_window_usd=20")
    assert bot.calm_p["only_last_s"] == 150.0 and bot.calm_p["size_mode"] == "flat"
    assert bot.base_p["only_last_s"] == 0.0
    seen = []  # the params in force when act reaches its first check
    for s300 in (5e-5, 2e-4, None):
        bot.model.sigmas = lambda s=s300: {"s300": s}
        bot._regime_ok = lambda *a: (seen.append(bot.p["max_price"]), False)[1]
        asyncio.run(bot.act(SimpleNamespace(now_ms=lambda: 0), None, None, "official"))
    assert seen == [0.95, 0.8, 0.8]  # calm, busy, unknown volatility (normal settings)
    with pytest.raises(ValueError):
        TwapTaker(calm="nope=1")


def test_limit_prices_go_to_the_markets_own_step_never_past_the_limit():
    from polysim.strategy.base import min_sell_price, price_arg
    assert price_arg(0.999, 0.001) == "0.999"  # was "1.00": refused by the venue
    assert price_arg(0.999, 0.01) == "0.99"
    assert price_arg(0.875, 0.01) == "0.87"  # floored to the step, not rounded to 0.88
    assert price_arg(0.8799999, 0.01) == "0.87" and price_arg(0.88, 0.01) == "0.88"
    assert price_arg(0.934, 0.001) == "0.934" and price_arg(0.934, 0.01) == "0.93"
    assert price_arg(0.004, 0.01) == "0"  # refused, rather than a buy at 1c
    assert price_arg(0.371, 0.01, up=True) == "0.38" and price_arg(0.93, 0.01, up=True) == "0.93"
    assert price_arg(0.931, 0.001, up=True) == "0.931" and price_arg(0.0007, 0.01, up=True) == "0.01"
    for i in range(3000):  # whole-cent markets get the same limit from the fine grid as from the whole cents
        q, edge, rate = 0.03 + 0.96 * (i * 0.6180339887 % 1), (i % 7) / 100, (0.01, 0.05)[i % 2]
        a, b = max_buy_price(q, edge, rate), max_buy_price(q, edge, rate, 0.01)
        assert price_arg(a or 0.0, 0.01) == price_arg(b or 0.0, 0.01), (q, edge, rate)
        a, b = min_sell_price(q, edge, rate), min_sell_price(q, edge, rate, 0.01)
        assert b is None or price_arg(a, 0.01, up=True) == price_arg(b, 0.01, up=True), (q, edge, rate)


def test_twap_taker_whole_cents_keeps_the_limit_it_always_had():
    """a1fav never changes: with the finer steps of 23 Dec 2026 its limit stays a whole cent."""
    from types import SimpleNamespace

    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    w = Window(slug=f"btc-updown-5m-{W5}", series="5m", start_s=W5, end_s=W5 + 300, market_id="0x05", up="U", down="D")
    limits = {}
    for whole in (0, 1):
        bot = TwapTaker(whole_cents=whole, mkt_w=0.0)
        did = []

        async def buy_now(ctx, w, tok, usd, limit, d, **kw):
            did.append(limit)

        bot.buy_now = buy_now
        book = SimpleNamespace(best_bid=630_000, best_ask=640_000, bids={630_000: 10**9}, asks={640_000: 10**9}, ts=0, recv_ts=0)
        ctx = SimpleNamespace(bot_id="a1fav", now_ms=lambda: (W5 + 100) * 1000, book=lambda tok: book,
                              log=lambda *a, **f: None)
        asyncio.run(bot.act(ctx, w, Fair(p_up=0.7, mean=1.0, sd=1.0, k=1.0, secs_left=200), "official"))
        limits[whole] = did
    assert limits == {0: [0.658], 1: [0.65]}


def test_twap_taker_one_side_never_buys_both_sides_of_a_window(hour, tmp_path):
    paths, prices = hour
    def buys(name, **kw):
        out = tmp_path / f"{name}.jsonl"
        run(paths, prices, {"a1": TwapTaker(series="5m", max_order_usd=25, max_window_usd=60, **kw)}, sink_path=out)
        rs = [json.loads(x) for x in open(out)]
        sides = {}
        for r in rs:
            if r["type"] == "decision" and r["action"] == "buy":
                sides.setdefault(r["window"], set()).add(r["outcome"])
        return sides, rs
    one, rs = buys("one", one_side=1)
    assert one and all(len(s) == 1 for s in one.values())
    base, _ = buys("base")
    if any(len(s) > 1 for s in base.values()):  # the fixture flips somewhere: the option held it
        assert any(r.get("reason") == "one_side" for r in rs)


def test_twap_taker_min_k_dist_holds_buys_near_the_price_to_beat(hour, tmp_path):
    paths, prices = hour
    def rows(name, **kw):
        out = tmp_path / f"{name}.jsonl"
        run(paths, prices, {"a1": TwapTaker(series="5m", max_order_usd=25, max_window_usd=60, **kw)}, sink_path=out)
        return [json.loads(x) for x in open(out)]
    base = [r for r in rows("base") if r["type"] == "decision" and r["action"] == "buy"]
    assert base
    far = rows("far", min_k_dist_usd=1e9)
    assert not [r for r in far if r["type"] == "decision" and r["action"] == "buy"]
    assert any(r.get("reason") == "too_close_to_k" for r in far)
    assert TwapTaker(calm_s300=1e-4, calm="min_k_dist_usd=15").calm_p["min_k_dist_usd"] == 15.0


def test_bots_hold_while_our_own_server_is_behind_the_feed():
    import asyncio
    from types import SimpleNamespace
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    bot = TwapTaker(features_ms=0, max_book_age_ms=0)
    bot.fair_for = lambda ctx, w: (Fair(p_up=0.6, mean=100.0, sd=1.0, k=99.0, secs_left=100), "official")
    acted, logs, lag = [], [], [2500.0]
    async def act(ctx, w, f, k_src):
        acted.append(1)
    bot.act = act
    bot.book_age_ms = lambda ctx, w: None
    ctx = SimpleNamespace(now_ms=lambda: 10**9, host_lag_ms=lambda: lag[0], closed=lambda: "",
                          log=lambda t, **f: logs.append((t, f)))
    w = Window(slug="btc-updown-5m-1", series="5m", start_s=0, end_s=300, market_id="0x1", up="U", down="D")
    asyncio.run(bot._evaluate(ctx, w))
    assert not acted and logs[-1][1]["reason"] == "server_lag" and logs[-1][1]["host_lag_ms"] == 2500
    lag[0], w.last_eval = 20.0, -10**12
    asyncio.run(bot._evaluate(ctx, w))
    assert acted == [1]


def test_the_safe_bot_trades_an_hourly_window_with_its_own_price_to_beat(tmp_path):
    from polysim.strategy import LockTaker

    h, end = S // 3600 * 3600, S // 3600 * 3600 + 3600
    slug, t0 = f"btc-updown-1h-{h}", end - 90
    frames = [market(slug, "0x1h", "UH", "DH"),
              frame(t0 * 1000, book(t0 * 1000 - 40, "UH", "0x1h", bids=[("0.90", "200")], asks=[("0.93", "200")])),
              frame(t0 * 1000, book(t0 * 1000 - 40, "DH", "0x1h", bids=[("0.07", "200")], asks=[("0.10", "200")]))]
    frames += keepalive(t0, end - 2, [("UH", "0x1h")])
    frames.append(frame((end + 30) * 1000, resolved((end + 29) * 1000, "0x1h", "UH")))
    mpath = write(tmp_path / "market-20261214-14.jsonl", sorted(frames, key=lambda r: r.get("recv_ns", 0)))
    ppath = write(tmp_path / "prices-20261214-14.jsonl", price_lines(end - 500, end + 5, jump_s=end))
    gam = [gamma_line(h + 20, slug, k=46500.0)]
    gpath = write(tmp_path / "official-20261214.jsonl", gam)
    run([mpath], [ppath, gpath], {"h": LockTaker(series="1h", z_min=1.5, usd=20, sigma_floor=4e-5, vol_model=2,
                                                 max_spot_age_ms=60000, need_nowcast=0)}, sink_path=tmp_path / "t.jsonl")
    fills = recs(tmp_path / "t.jsonl", "fill")
    assert len(fills) == 1 and fills[0]["asset"] == "UH" and fills[0]["price_u"] == 930_000
    assert float(fills[0]["fee"]) == pytest.approx(0.01 * 0.93 * 0.07 * fills[0]["size_u"] / 1e6, abs=2e-5)  # 5m pays 0.05
    assert recs(tmp_path / "t.jsonl", "window_end")[0]["series"] == "1h"
    # more than one buy: spaced by rebuy_ms, up to max_buys, all paid out at the end
    run([mpath], [ppath, gpath], {"h": LockTaker(series="1h", z_min=1.5, usd=20, sigma_floor=4e-5, vol_model=2, max_buys=2,
                                                 rebuy_ms=20_000, max_spot_age_ms=60000, need_nowcast=0)},
        sink_path=tmp_path / "t2.jsonl")
    fills = recs(tmp_path / "t2.jsonl", "fill")
    assert len(fills) == 2 and fills[1]["ts"] - fills[0]["ts"] >= 20_000
    with pytest.raises(ValueError):
        LockTaker(max_buys=2, exit_z=-0.5)
    # sell_edge: sold at the bid as soon as it pays enough, nothing left for the end
    run([mpath], [ppath, gpath], {"h": LockTaker(series="1h", z_min=1.5, usd=20, sigma_floor=4e-5, vol_model=2, sell_edge=-0.2,
                                                 max_spot_age_ms=60000, need_nowcast=0)}, sink_path=tmp_path / "t3.jsonl")
    fills = recs(tmp_path / "t3.jsonl", "fill")
    assert [f["side"] for f in fills] == ["BUY", "SELL"] and fills[1]["price_u"] == 900_000
    assert fills[1]["size_u"] == pytest.approx(fills[0]["size_u"], abs=10_000)  # whole cents of a share


def test_lock_taker_buys_hourly_favourites_against_the_minute_history(monkeypatch):
    from types import SimpleNamespace

    from polysim import minutes
    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    far = [(0.8, 0.80)]
    asked = []
    feed = SimpleNamespace(fair=SimpleNamespace(chance=lambda *a: asked.append(a) or far[0]))
    monkeypatch.setattr(minutes.MinuteFeed, "of", classmethod(lambda cls, coin: feed))
    h = W5 // 3600 * 3600
    now = (h + 1800) * 1000
    b = LockTaker(series="1h", slow_fair=1, z_min=0, value_edge=0.02, min_ask=0.5, max_ask=0.98, min_secs_left=420,
                  max_secs_left=3000, hold_log_ms=0)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now, 100.2)},
                                                  lead_price=lambda t: (100.2, "x")))
    w = Window(slug=f"btc-updown-1h-{h}", series="1h", start_s=h, end_s=h + 3600, market_id="0x01", up="U", down="D")
    up, logs, sent = LocalBook(), [], []

    async def buy_now(ctx, w, tok, usd, limit, did):
        sent.append((tok, usd, limit))

    b.buy_now = buy_now
    ctx = SimpleNamespace(bot_id="h3", now_ms=lambda: now, seen_ts=now, seen_recv=now, log=lambda t, **f: logs.append((t, f)),
                          book=lambda tok: up if tok == "U" else LocalBook())

    def act(ask, left=1800.0, mean=100.2):
        up.bids, up.asks = {int(ask * 1e6) - 10_000: 500e6}, {int(ask * 1e6): 500e6}
        asyncio.run(b.act(ctx, w, Fair(p_up=0.5, mean=mean, sd=9.0, k=100.0, secs_left=left), "official"))
        return [f for t, f in logs if t == "decision"][-1]["reason"]

    assert act(0.78) == "too_dear_for_z" and not sent  # 80 % less 2c and the fee (0.17c) is 77c
    assert act(0.75) == "locked" and sent == [("U", 50.0, 0.778)]
    assert asked[-1] == (now / 1000, h + 3600, 100.2, 100.0)
    assert act(0.75, left=300.0) == "outside_slice"
    # with sell_edge the shares go as soon as the bid, less the fee, pays the fair price
    sold = []

    async def sell_now(ctx, w, tok, shares, limit, did):
        sold.append((tok, shares, limit))

    b.sell_now, b.pos["U"], w.spent_usd, w.buys, w.last_buy = sell_now, 66.0, 50.0, 1, now
    assert act(0.85) == "already_bought" and not sold  # the default holds to the end
    b.p["sell_edge"] = 0.0
    assert act(0.81) == "already_bought" and not sold  # a bid of 80c pays 79.8c
    assert act(0.82) == "dear" and sold == [("U", 66.0, 0.802)]
    far[0] = (0.8, 0.90)
    assert act(0.85) == "already_bought" and len(sold) == 1  # worth more by now
    far[0] = None
    assert act(0.85) == "already_bought" and len(sold) == 1
    w.spent_usd = 0.0
    assert act(0.75) == "no_minute_history" and len(sent) == 1


def test_lock_taker_bets_by_the_bargain_and_what_it_owns(monkeypatch):
    from types import SimpleNamespace

    from polysim import minutes
    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    monkeypatch.setattr(minutes.MinuteFeed, "of", classmethod(lambda cls, coin: SimpleNamespace(fair=SimpleNamespace(
        chance=lambda *a: (0.8, 0.80)))))
    h = W5 // 3600 * 3600
    now = (h + 1800) * 1000
    b = LockTaker(series="1h", slow_fair=1, z_min=0, value_edge=0.05, min_ask=0.5, max_ask=0.98, min_secs_left=240,
                  max_secs_left=3000, usd=250, bet_kelly=0.25, hold_log_ms=0)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now, 100.2)},
                                                  lead_price=lambda t: (100.2, "x")))
    window = lambda k: Window(slug=f"btc-updown-1h-{h + k}", series="1h", start_s=h, end_s=h + 3600, market_id="0x01", up="U", down="D")
    w, before = window(0), window(1)
    b.windows, up, logs, sent, asked = {"w": w, "before": before}, LocalBook(), [], [], []
    up.bids, up.asks = {690_000: 500e6}, {700_000: 500e6}

    async def buy_now(ctx, w, tok, usd, limit, did):
        sent.append(usd)

    async def get_balance_allowance(asset_type):
        asked.append(asset_type)
        return SimpleNamespace(balance=1_000_000_000)

    b.buy_now = buy_now
    ctx = SimpleNamespace(bot_id="h9", now_ms=lambda: now, log=lambda t, **f: logs.append((t, f)), book=lambda tok: up,
                          client=SimpleNamespace(get_balance_allowance=get_balance_allowance))
    act = lambda: asyncio.run(b.act(ctx, w, Fair(p_up=0.5, mean=100.2, sd=9.0, k=100.0, secs_left=1800), "official"))
    act()  # worth 80c for 70c and .21c fee: 9.79c on the 30c it can win, a quarter of that part of $1,000
    assert sent == [81.58] and asked == ["COLLATERAL"]
    b.cash, before.spent_usd = 300.0, 200.0  # what is still in a window counts as its own
    act()
    assert sent[-1] == 40.79 and len(asked) == 1
    before.ended = True
    act()
    assert sent[-1] == 24.47
    b.cash = 1e6
    act()
    assert sent[-1] == 250.0  # the most
    b.cash = 40.0
    act()  # $3.26 is less than the exchange's five shares
    assert len(sent) == 4 and logs[-1][1]["reason"] == "below_min_size"
    # h12, a rehearsal from $20: the smallest order instead, five shares even at the highest price it pays
    b.p["min_order"] = 1
    act()
    limit = sent[-1] / 5
    assert len(sent) == 5 and 0.70 < limit < 0.76 and sent[-1] >= 5 * limit
    b.cash = 3.5
    act()  # not enough left for one
    assert len(sent) == 5 and logs[-1][1]["reason"] == "below_min_size"
    b.cash = 300.0
    act()
    assert sent[-1] == 24.47  # from here on its own bet is large enough
    with pytest.raises(ValueError):
        LockTaker(min_order=1)


def test_lock_takers_bet_can_follow_the_gap(monkeypatch):
    from types import SimpleNamespace

    from polysim import minutes
    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    far = [0.80]
    monkeypatch.setattr(minutes.MinuteFeed, "of", classmethod(lambda cls, coin: SimpleNamespace(fair=SimpleNamespace(
        chance=lambda *a: (0.8, far[0])))))
    h = W5 // 3600 * 3600
    t = [(h + 1800) * 1000]
    rule = dict(series="1h", slow_fair=1, z_min=0, value_edge=0.02, min_ask=0.5, max_ask=0.98, min_secs_left=240, max_secs_left=3000,
                usd=250, bet_kelly=0.25, max_buys=50, rebuy_ms=10_000, top_up=20, hold_log_ms=0)
    b = LockTaker(**rule, early_edge=0.05, early_secs=2400)
    ref = SimpleNamespace(primary="chainlink", last={"chainlink": (t[0], 100.2)}, lead_price=lambda n: (mean[0], "x"))
    b.model, mean = SimpleNamespace(ref=ref), [100.2]
    w = Window(slug=f"btc-updown-1h-{h}", series="1h", start_s=h, end_s=h + 3600, market_id="0x01", up="U", down="D")
    b.windows, b.cash, book, logs, sent = {"w": w}, 1000.0, LocalBook(), [], []

    async def buy_now(ctx, w, tok, usd, limit, did):  # filled at once
        sent.append((tok, usd, limit))
        b.pos[tok] = b.pos.get(tok, 0.0) + usd / 0.7
        b.cash -= usd
        w.spent_usd, w.buys, w.last_buy = w.spent_usd + usd, w.buys + 1, t[0]

    b.buy_now = buy_now
    ctx = SimpleNamespace(bot_id="h11", now_ms=lambda: t[0], log=lambda n, **f: logs.append(f), book=lambda tok: book)

    def act(win, ask, left=1800.0, up=True, later=10):
        t[0] += later * 1000
        ref.last["chainlink"] = (t[0], 100.0)
        far[0], mean[0] = win, 100.2 if up else 99.8
        book.bids, book.asks = {int(ask * 1e6) - 10_000: 500e6}, {int(round(ask * 1e6)): 500e6}
        asyncio.run(b.act(ctx, w, Fair(p_up=0.5, mean=mean[0], sd=9.0, k=100.0, secs_left=left), "official"))
        return logs[-1]["reason"]

    assert act(0.74, 0.70, left=2700.0) == "too_dear_for_z" and not sent  # 3.8c are too thin with 45 minutes left
    assert act(0.76, 0.70, left=2700.0) == "locked" and sent == [("U", 48.25, 0.707)]  # 5.8c on the 30c it can win, a quarter of that
    assert act(0.80, 0.70, later=5) == "already_bought"  # too soon
    assert act(0.76, 0.70) == "already_bought"  # the same gap: it has what fits
    assert act(0.78, 0.70) == "already_bought"  # $16.65 more isn't worth an order
    assert act(0.80, 0.70) == "locked" and sent[-1] == ("U", 33.33, 0.778)  # $81.58 fit now
    assert act(0.76, 0.70) == "already_bought" and len(sent) == 2  # nothing is sold when the gap closes
    assert act(0.80, 0.70, up=False) == "holds_other_side"
    assert w.spent_usd == pytest.approx(81.58)
    for bad in (dict(bet_kelly=0), dict(max_buys=1), dict(both_sides=1), dict(sell_edge=0)):
        with pytest.raises(ValueError):
            LockTaker(**{**rule, **bad})


def test_lock_taker_buys_either_side_when_it_is_cheap(monkeypatch):
    from types import SimpleNamespace

    from polysim import minutes
    from polysim.runner import LocalBook
    from polysim.strategy import LockTaker
    from polysim.strategy.base import Window
    from polysim.strategy.fair import Fair
    feed = SimpleNamespace(fair=SimpleNamespace(chance=lambda *a: (0.5, 0.65)))
    monkeypatch.setattr(minutes.MinuteFeed, "of", classmethod(lambda cls, coin: feed))
    h = W5 // 3600 * 3600
    now = (h + 1800) * 1000
    b = LockTaker(series="1h", slow_fair=1, z_min=0, value_edge=0.05, both_sides=1, min_ask=0.3, max_ask=0.9, min_secs_left=240,
                  max_secs_left=3000, hold_log_ms=0)
    b.model = SimpleNamespace(ref=SimpleNamespace(primary="chainlink", last={"chainlink": (now, 100.2)}))
    w = Window(slug=f"btc-updown-1h-{h}", series="1h", start_s=h, end_s=h + 3600, market_id="0x01", up="U", down="D")
    books, logs, sent = {"U": LocalBook(), "D": LocalBook()}, [], []

    async def buy_now(ctx, w, tok, usd, limit, did):
        sent.append((tok, limit))

    b.buy_now = buy_now
    ctx = SimpleNamespace(bot_id="h8", now_ms=lambda: now, seen_ts=now, seen_recv=now, log=lambda t, **f: logs.append((t, f)),
                          book=books.get)

    def act(up_ask, down_ask):
        books["U"].asks, books["D"].asks = {int(up_ask * 1e6): 500e6}, {int(down_ask * 1e6): 500e6}
        asyncio.run(b.act(ctx, w, Fair(p_up=0.5, mean=100.2, sd=9.0, k=100.0, secs_left=1800.0), "official"))
        return [f for t, f in logs if t == "decision"][-1]

    assert act(0.62, 0.39)["reason"] == "too_dear" and not sent
    r = act(0.58, 0.43)
    assert r["reason"] == "cheap" and r["outcome"] == "Up" and r["win"] == 0.65 and sent == [("U", 0.597)]
    r = act(0.72, 0.29)  # the side behind is worth 35c, but under min_ask
    assert r["reason"] == "too_dear"
    b.p["min_ask"] = 0.2
    r = act(0.72, 0.29)
    assert r["outcome"] == "Down" and r["win"] == pytest.approx(0.35) and sent[-1] == ("D", 0.297)
    with pytest.raises(ValueError):
        LockTaker(both_sides=1)


def test_leader_chance_from_a_month_of_minutes():
    from polysim.minutes import LeadFair
    f, t0 = LeadFair("btc"), 1797872400 - 43300 * 60
    assert f.chance(t0, t0 + 1800, 101.0, 100.0) is None
    for i in range(43300):
        f.add(t0 + i * 60, 45000.0 * (1.0004 if i % 2 else 1.0))  # 4 bp a minute
    f.refresh()
    now = t0 + 43300 * 60
    z, p = f.chance(now, now + 1800, 45090.0, 45000.0)  # 20 bp ahead, half an hour left
    z2, p2 = f.chance(now, now + 600, 45090.0, 45000.0)
    assert 0.5 < z < z2 and 0.7 < p < p2 < 1  # the same lead is worth more later
    assert f.chance(now, now + 1800, 45000.0, 45090.0) == pytest.approx((z, p))  # whichever side leads
    assert f.chance(now, now + 1800, 45000.0, 45000.0) == (0.0, 0.5)
    assert f.chance(now + 600, now + 1800, 45090.0, 45000.0) is None  # the newest minute is too old
    assert f.chance(now - 90 * 60, now, 45090.0, 45000.0) is None  # a replay's clock


def test_measured_chance_that_a_leader_loses():
    from polysim.strategy.fair import leader_wrong
    assert leader_wrong(2.0, 60) == pytest.approx(0.00995, abs=2e-5) and leader_wrong(-1.0, 240) == pytest.approx(0.1095, abs=1e-4)
    for left in (5, 30, 60, 120, 240, 900):
        chances = [leader_wrong(z, left) for z in (0.3, 0.5, 1, 1.5, 2, 3, 5, 9)]
        assert chances == sorted(chances, reverse=True) and 0 < chances[-1] and chances[0] < 0.5


def test_a_bot_looks_at_each_market_once_however_long_the_run(monkeypatch):
    """Every bot walked over all markets since the start each time a window opened: after four days a pause of a
    second for the whole program (26 Dec 2026)."""
    from polysim.strategy import base

    looked = []
    real = base.window_from_market
    monkeypatch.setattr(base, "window_from_market", lambda m: looked.append(m["slug"]) or real(m))
    now = [1_798_000_200]

    class Ctx:
        markets, windows = {}, {}
        now_ms = staticmethod(lambda: now[0] * 1000)
        log = staticmethod(lambda *a, **k: None)

    def add(start):
        slug = f"btc-updown-5m-{start}"
        Ctx.markets[f"c{start}"] = {"slug": slug, "tokens": [f"u{start}", f"d{start}"], "outcomes": ["Up", "Down"]}
        return slug

    bot = TwapTaker(series="5m", features_ms=0)
    first = [add(now[0] - 300 * k) for k in range(3)]
    bot._refresh(Ctx)
    assert looked == first and set(bot.windows) == set(first)
    for k in range(1, 40):  # over three hours: old windows leave, each new one is looked at once
        now[0] += 300
        add(now[0])
        bot._refresh(Ctx)
        assert f"btc-updown-5m-{now[0]}" in bot.windows and f"u{now[0]}" in bot.by_asset
    assert len(looked) == len(set(looked)) == 42
    assert all(w.end_s >= now[0] - 3600 for w in bot.windows.values()) and 12 <= len(bot.windows) <= 14
    assert bot._active_assets == {f"{side}{now[0] - 300 * k}" for side in "ud" for k in (0, 1)}
