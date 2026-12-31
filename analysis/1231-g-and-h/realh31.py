"""The hourly bots' real code (LockTaker.act) with the settings of the example file, look by look on our recorded books (hb-1h.pkl, a look every 10 s, five best offers, every offer once a window).
Checks that the bet follows the gap as planned: never both sides, never more than the Kelly stake, additions of $20 and more.   python realh.py h3b,h9,h10,h11"""
import asyncio, collections, math, shlex, sys, time
import multiprocessing as mp
import numpy as np, pandas as pd
from types import SimpleNamespace
sys.path.insert(0, "/home/user/polymarket-terminal/src")
from polysim import minutes
from polysim.runner import LocalBook
from polysim.replaycli import make_bot
from polysim.strategy.base import Window
from polysim.strategy.fair import Fair
line = next(x for x in open("/home/user/polymarket-terminal/deploy/vps/paper.env.example") if x.startswith("PAPER_ARGS=")).split("=", 1)[1]; w_ = shlex.split(line); SET, T = collections.defaultdict(dict), {}
for i, x in enumerate(w_):
    if x == "--param": b, r = w_[i + 1].split(".", 1); SET[b].update([r.split("=", 1)])
    if x == "--bot": T[w_[i + 1].rsplit("=", 1)[-1]] = w_[i + 1].rsplit("=", 1)[0]
A = pd.read_pickle("/home/user/r31/out/hb-1h.pkl").dropna(subset=["win"]).sort_values(["start", "ts"]); A["h1"] = A.groupby("start").h.shift(-1).fillna(A.h); H = A.groupby("start").h.last(); fee = lambda p: .01 * p * (1 - p)
def run(bot):
    cur = [None]; minutes.MinuteFeed.of = classmethod(lambda cls, coin: SimpleNamespace(fair=SimpleNamespace(chance=lambda *a: (cur[0].z, cur[0].win))))
    b = make_bot(T[bot], SET[bot]); ref = SimpleNamespace(primary="chainlink", last={}, lead_price=lambda n: (cur[0].spot_lead if cur[0].spot_lead == cur[0].spot_lead else cur[0].mean, "x")); b.model = SimpleNamespace(ref=ref); b.cash = 1000.; b.bot_id = bot
    books = {"U": LocalBook(), "D": LocalBook()}; now = [0]; why = collections.Counter(); out, st, bad = [], {}, []
    async def buy_now(ctx, w, tok, usd, limit, did):
        r = cur[0]; got = pay = 0.
        for i in range(1, 6):
            p, s = (getattr(r, f"a{i}p"), getattr(r, f"a{i}s")) if tok == "U" else (1 - getattr(r, f"b{i}p"), getattr(r, f"b{i}s"))
            if not p == p or p > limit + 1e-9: break
            k = tok, round(p, 4); x = min(max(0., s - st["taken"].get(k, 0.)), (usd - pay) / p)
            if x > 0: st["taken"][k] = st["taken"].get(k, 0.) + x; got += x; pay += x * p
            if pay >= usd - .01: break
        if got < 1: why["nothing left"] += 1; return
        ask = r.a1p if tok == "U" else 1 - r.b1p; f = r.win - ask - fee(ask); most = min(b.p["usd"], b.p["bet_kelly"] * st["owns"] * max(f, 0) / (1 - ask - fee(ask))) if b.p["bet_kelly"] else b.p["usd"]
        if w.spent_usd + pay > most + .02: bad.append(f"more than its stake: {w.spent_usd + pay:.0f} of {most:.0f}")
        if any(t != tok for t, *_ in st["buys"]): bad.append("both sides")
        if st["buys"] and usd < b.p.get("top_up", 0): bad.append(f"small addition ${usd}")
        if f < (b.p.get("early_edge") if b.p.get("early_edge") and r.secs_left > b.p["early_secs"] else b.p["value_edge"]) - 1e-6: bad.append(f"gap of {f:.4f} with {r.secs_left:.0f} s left")
        b.cash -= pay + got * 0 + pay * .01 * (1 - ask); b.pos[tok] = b.pos.get(tok, 0.) + got; w.spent_usd += pay; w.buys += 1; w.last_buy = now[0]; st["buys"].append((tok, r.left, f, pay, got, r.h, r.h1))
    b.buy_now = buy_now; ctx = SimpleNamespace(bot_id=bot, now_ms=lambda: now[0], log=lambda n, **f: why.update([f.get("reason")]), book=lambda tok: books[tok], tick=lambda tok: .01)
    for s0, g in A.groupby("start", sort=True):
        w = Window(slug=f"btc-updown-1h-{s0 // 1000}", series="1h", start_s=s0 // 1000, end_s=s0 // 1000 + 3600, market_id="0x1", up="U", down="D"); b.windows = {"w": w}; b.pos.clear(); st.update(taken={}, buys=[], owns=b.cash)
        for r in g.itertuples():
            if not r.a1p == r.a1p or not r.b1p == r.b1p or not b.p["min_secs_left"] - 5 <= r.secs_left <= b.p["max_secs_left"] + 5: continue
            cur[0] = r; now[0] = r.ts; ref.last["chainlink"] = (r.ts - r.spot_age_ms if r.spot_age_ms == r.spot_age_ms else r.ts, r.spot); u = lambda p: int(round(p * 1e6))
            books["U"].bids, books["U"].asks = {u(r.b1p): 1e9}, {u(r.a1p): 1e9}; books["D"].bids, books["D"].asks = {u(1 - r.a1p): 1e9}, {u(1 - r.b1p): 1e9}
            asyncio.run(b.act(ctx, w, Fair(p_up=r.p_up, mean=r.mean, sd=r.sd, k=r.k, secs_left=r.secs_left), "official"))
        won = "U" if g.res.iloc[0] else "D"; pay = sum(x[3] * (1 + .01 * .3) for x in st["buys"]); sh = sum(x[4] for x in st["buys"])
        if st["buys"]:
            tok = st["buys"][0][0]; b.cash += sh * (tok == won); raw = sh * (tok == won) - pay; hp = sum(-x[4] * (1 if tok == "U" else -1) * (H[s0] - x[5]) for x in st["buys"]); h2 = sum(-x[4] * (1 if tok == "U" else -1) * (H[s0] - x[6]) for x in st["buys"]); out.append((s0, tok, st["buys"][0][1], st["buys"][0][2], len(st["buys"]), pay, raw, raw + hp, raw + h2))
    R = pd.DataFrame(out, columns="start side left gap n usd raw hedged strict".split()); R["bot"] = bot; R.to_pickle(f"/home/user/r31/out/real-{bot}.pkl"); o = [bot]
    for n, a, z in (("all", 0, 9e9), ("before the peak", 0, 1798520400), ("since the peak", 1798520400, 9e9), ("since 30 Dec 7 AM", 1798632000, 9e9)):
        q = R[(R.start // 1000 >= a) & (R.start // 1000 < z)] if R.start.max() > 1e11 else R[(R.start >= a) & (R.start < z)]; e = q.raw.cumsum()
        o.append(f"   {n}: {len(q)} windows, ${q.usd.sum():.0f} staked, {q.raw.sum():+.0f} ({100 * q.raw.sum() / q.usd.sum():+.1f}%), deepest fall {(e.cummax() - e).max():.0f}; without Bitcoin's move {q.hedged.sum():+.0f}, strict {q.strict.sum():+.0f}")
    return "\n".join(o) + f"\n   broken rules: {len(bad)}"
if __name__ == "__main__":
    t0 = time.time(); mp.set_start_method("fork", force=True)
    with mp.Pool(4) as pool:
        for r in pool.imap(run, sys.argv[1].split(",")): print(r, flush=True)
    print(round(time.time() - t0), "s")
