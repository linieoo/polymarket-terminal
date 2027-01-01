"""Last night's stop (31 Dec 11:28-11:43 PM New York) replayed: a simple bot that wants to buy every 5 s."""
import asyncio, sys, time, collections, json
from decimal import Decimal
from polysim.api import RequestRejectedError
from polysim.config import SimSettings
from polysim.engine import SimExchange
from polysim.events import WindowInfo
from polysim.guard import QUIET_MS, Guard
from polysim.latency import LatencyModel
from polysim.runner import replay_bots
from polysim.telemetry import MemorySink

guarded, halts = sys.argv[2] == "1", sys.argv[3] == "1"

class Eager:
    def __init__(self, look):
        self.look, self.last, self.said, self.log, self.busy, self.toks = look, 0, None, [], False, {}
    async def on_market_event(self, ctx, ev):
        now = ctx.now_ms()
        why = ctx.closed()
        if why != self.said:
            self.log.append((now, why)); self.said = why
        if now - self.last < 5000 or self.busy or (self.look and why):
            return
        b = ctx.book(ev.asset) if getattr(ev, "asset", None) else None
        if b is None or b.best_ask is None or not 300_000 < b.best_ask < 700_000:
            return
        self.last, self.busy = now, True
        try:
            r = await ctx.client.place_market_order(token_id=ev.asset, side="BUY", amount="5", max_price="0.90")
            self.log.append((now, "answer", r.status if r.ok else "refused: " + (r.message or "")[:40]))
        except RequestRejectedError as e:
            self.log.append((now, "answer", f"{e.status} {str(e)[:40]}"))
            ctx.trouble(e)
        finally:
            self.busy = False

t0 = time.time()
bot = Eager(guarded)
ex = SimExchange(SimSettings(isolated_bots=True, halt_ms=QUIET_MS if halts else 0), LatencyModel(fixed_ms=40), MemorySink(), mode="replay")
g = Guard() if guarded else None
asyncio.run(replay_bots([sys.argv[1]], {"b": bot}, ex=ex, deposit=Decimal("100000"), guard=g, raise_errors=False))
hm = lambda ms: time.strftime("%H:%M:%S", time.gmtime(ms / 1000))
A, B = 1798777705000, 1798778581000
print("guard", guarded, "halts", halts, f"{time.time() - t0:.0f} s")
c = collections.Counter()
for x in bot.log:
    if x[1] == "answer":
        where = "before" if x[0] < A else "stop" if x[0] < B else "after"
        c[where, x[2]] += 1
    else:
        print("  ", hm(x[0]), x[1] or "open")
print(dict(c)); print("halts", [(hm(h["start"]), hm(h["end"]), h["ms"] // 1000) for h in ex.sink.of_type("halt")][:20])
if g: print("guard stops", [(hm(a), hm(b)) for a, b in g.stops])
