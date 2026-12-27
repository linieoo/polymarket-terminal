"""replay of candidate bots with the real code, 18-26 December"""
from replay import *
num=json.load(open("out/temps.json")); u=lambda *a:int(dt.datetime(*a,tzinfo=dt.timezone.utc).timestamp()); mk=temps.TempBot.make
B=[mk("w1",kinds="low",from_h=-36,to_h=-24,edge_min=.05,usd=20),mk("w1y",kinds="low",sides="yes",from_h=-36,to_h=-24,edge_min=.05,usd=20),mk("w1b",kinds="low",from_h=-48,to_h=-24,edge_min=.05,usd=20),mk("w1c",kinds="low",from_h=-36,to_h=-12,edge_min=.05,usd=20),mk("hx",kinds="high",from_h=-36,to_h=-24,edge_min=.05,usd=20)]
t0=time.time(); p,w,out=play(B,u(2026,12,17,18),u(2026,12,26,20),step=1800,numbers=num,errors=None,keep="/tmp/rep1"); print(round(time.time()-t0),"s")
F=[json.loads(l) for l in open(out/"telemetry.jsonl")]; print({k:sum(x.get("type")==k or x.get("kind")==k or x.get("event")==k for x in F) for k in ("fill","settle","buy","sell")}, {tuple(sorted(x))[:3] for x in F[:5]}); print(F[5])
for b in p.bots.values(): print(b.bot_id,"cash",round(b.cash,1),"held",len(b.held),"cost of held",round(sum(x.cost for x in b.held.values()),1))
