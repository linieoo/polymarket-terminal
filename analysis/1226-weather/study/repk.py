"""result of every bot of a replay by day and side, sales included.  repk.py FOLDER"""
import sys,json; sys.argv,F=["x"],sys.argv[1]
from base import *
meta=pd.read_pickle("meta.pkl").set_index("ev"); S={}
for i,l in enumerate(Z("wx-events.jsonl.zst").splitlines()):
    if b"december" not in l[:500]: continue
    e=json.loads(l)
    for j,m in enumerate(e["markets"]):
        if "clobTokenIds" not in m: continue
        ids=m["clobTokenIds"]; ids=json.loads(ids) if isinstance(ids,str) else ids; S[str(ids[0])]=(i,j,1); S[str(ids[1])]=(i,j,0)
R=[json.loads(l) for l in open(F+"/telemetry.jsonl")]; pos={}
for x in R:
    if x.get("type")!="fill" or x["asset"] not in S: continue
    ev,mk,yes=S[x["asset"]]; w=meta.w.get(ev,np.nan)
    if not (w>=0): continue
    p,n=x["price_u"]/1e6,x["size_u"]/1e6; k=(x["bot_id"],x["asset"]); a=pos.setdefault(k,dict(bot=x["bot_id"],ev=ev,mk=mk,yes=yes,d=meta.date[ev],usd=0.,n=0.,left=0.,cash=0.,h=x.get("local_h"),won=(w==mk)==(yes==1)))
    if x["side"]=="BUY": a["usd"]+=p*n; a["n"]+=n; a["left"]+=n; a["cash"]-=p*n+float(x["fee"])
    else: a["left"]-=n; a["cash"]+=p*n-float(x["fee"])
A=pd.DataFrame(pos.values()); A["pnl"]=A.cash+A.left*A.won
for b,g in A.groupby("bot",sort=False):
    z=g.groupby("d").pnl.sum(); se=np.sqrt((z**2).sum()); print(f"{b:4s} {len(g):4d} bets {len(g)/len(z):4.1f} a day | paid {g.usd.sum()/g.n.sum():.2f} | ${g.pnl.sum():+6.0f} on ${g.usd.sum():6.0f} = {g.pnl.sum()/g.usd.sum():+.0%} (t {z.sum()/se:+.1f}) | came in {(g.pnl>0).mean():.0%}, win ${g.pnl[g.pnl>0].mean():.0f}, loss ${g.pnl[g.pnl<=0].mean():.0f} | Yes {len(g[g.yes==1])}: ${g.pnl[g.yes==1].sum():+.0f}, No {len(g[g.yes==0])}: ${g.pnl[g.yes==0].sum():+.0f} | by day "+" ".join(f"{v:+.0f}" for v in z))
