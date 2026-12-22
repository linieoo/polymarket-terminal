"""Shares held to the end: what they paid against our fair price at the tape's last look. If our price is right the difference is zero on average. endbias.py"""
import gzip,json,collections,numpy as np,pandas as pd,tape
from tape import kind,end_of
R=[json.loads(l) for l in gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt")]; tape.vols(); M=tape.load()
yes={}; win={}
for r in R:
    if r["type"]=="fill": yes[r["slug"]]=r["market_info"]["yes"]
for r in R:
    if r["type"]=="settlement" and r["slug"] in yes: win[r["slug"]]=float(r["winner"]==(r["asset"]==yes[r["slug"]]))
out=[]
for r in R:
    if r["type"]!="settlement" or r["slug"] not in M: continue
    k=r["slug"]; A=M[k]; T=end_of(k); y=r["asset"]==yes[k]; f=A[-1,2] if y else 1-A[-1,2]; w=float(r["winner"]); n=float(r["payout"])/1 if w else None
    # shares: from the bot's own fills
    out.append((r["bot_id"],kind(k)[0],kind(k)[1],k,T,y,f,w,T-A[-1,0]))
D=pd.DataFrame(out,columns=["bot","coin","kind","slug","T","yes","fair","win","before"])
pos=collections.Counter()
for r in R:
    if r["type"]=="fill": pos[r["bot_id"],r["slug"],r["asset"]==yes[r["slug"]]]+=r["size_u"]/1e6*(1 if r["side"]=="BUY" else -1)
D["n"]=[pos[b,s,y] for b,s,y in zip(D.bot,D.slug,D.yes)]; D["err"]=D.n*(D.win-D.fair)
print(D.groupby("kind").agg(n=("err","size"),shares=("n","sum"),fair=("fair","mean"),win=("win","mean"),err=("err","sum"),before=("before","median")).round(3))
for b,g in D.groupby("bot"): print(b,len(g),"held, fair at the last look",round((g.n*g.fair).sum(),1),"paid",round((g.n*g.win).sum(),1),"difference",round(g.err.sum(),1))
u=D.sort_values("n",ascending=False).drop_duplicates(["slug","yes"]); print("\none a market and side:",len(u),"fair",u.fair.mean().round(3),"won",u.win.mean().round(3),"t",round((u.win-u.fair).mean()/((u.fair*(1-u.fair)).sum()**.5/len(u)),2))
for kd,g in u.groupby("kind"): print("  ",kd,len(g),"fair",g.fair.mean().round(3),"won",g.win.mean().round(3),"t",round((g.win-g.fair).sum()/((g.fair*(1-g.fair)).sum()**.5),2),"median seconds before the end",g.before.median())
print(u[u.kind.isin(["15m","5m"])].assign(slug=u.slug.str[-22:])[["slug","yes","n","fair","win","before"]].sort_values("fair").to_string())
print("\nagainst the middle of the book at the last look")
mid={}
for r in D.itertuples():
    A=M[r.slug]; b,a=A[-1,3],A[-1,5]; m=(b+a)/2 if b>0 and a>0 else (b if b>0 else a); mid[r.slug,r.yes]=m if r.yes else 1-m
D["mid"]=[mid[s,y] for s,y in zip(D.slug,D.yes)]; D["errm"]=D.n*(D.win-D.mid)
print(D.groupby("bot")[["err","errm"]].sum().round(1).T.to_string())
u=D.sort_values("n",ascending=False).drop_duplicates(["slug","yes"])
for kd,g in u.groupby("kind"): print("  ",kd,len(g),"fair",g.fair.mean().round(3),"middle",g.mid.mean().round(3),"won",g.win.mean().round(3))
print(u[(u.fair>.02)&(u.fair<.98)].assign(slug=u.slug.str[-26:])[["slug","n","fair","mid","win"]].sort_values("fair").to_string())
