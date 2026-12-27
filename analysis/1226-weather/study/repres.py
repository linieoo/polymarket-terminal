"""result of every fill of a replay at the official winner.  repres.py FOLDER"""
import sys; from base import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); slug={}
for i,l in enumerate(Z("wx-events.jsonl.zst").splitlines()):
    e=json.loads(l)
    for j,m in enumerate(e["markets"]): slug[m["slug"]]=(i,j)
F=[json.loads(l) for l in open(sys.argv[1]+"/telemetry.jsonl")]; F=[x for x in F if x.get("type")=="fill"]
print({k:F[0][k] for k in list(F[0])[:40]})
rows=[]
for x in F:
    k=slug.get(x.get("market_slug") or x.get("slug") or x.get("market")); 
    if k is None: continue
    w=meta.w.get(k[0],np.nan); rows.append((x["bot_id"],k[0],k[1],x,w))
print(len(F),len(rows))
import re
A=pd.DataFrame([dict(bot=b,ev=ev,mk=mk,w=w,st=meta.st.get(ev),d=meta.date.get(ev),c=x["price_u"]/1e6,n=x["size_u"]/1e6,fair=x["fair"],h=x["local_h"],yes="yes" if x["fair"]>x["price_u"]/1e6 and x["asset"] in YES else "?",asset=x["asset"]) for b,ev,mk,x,w in rows]) if False else None
S={}
for i,l in enumerate(Z("wx-events.jsonl.zst").splitlines()):
    e=json.loads(l)
    for j,m in enumerate(e["markets"]):
        if "clobTokenIds" not in m: continue
        ids=m["clobTokenIds"]; ids=json.loads(ids) if isinstance(ids,str) else ids; S[str(ids[0])]=1; S[str(ids[1])]=0
A=pd.DataFrame([dict(bot=b,ev=ev,mk=mk,w=w,st=meta.st.get(ev),d=meta.date.get(ev),c=x["price_u"]/1e6,n=x["size_u"]/1e6,fair=x["fair"],h=x["local_h"],yes=S[x["asset"]]) for b,ev,mk,x,w in rows]); A=A[A.w.notna()&(A.w>=0)]; A["won"]=(A.mk==A.w)==(A.yes==1); A["e"]=A.won-A.c-.01*A.c*(1-A.c); A["usd"]=A.n*A.c; A["pnl"]=A.n*A.e
for b,g in A.groupby("bot"):
    print(b,len(g),"fills settled: paid %.2f said %.2f won %.2f | %+.1fc a share, %+.1f%% a bet, $%.0f on $%.0f"%(g.c.mean(),g.fair.mean(),g.won.mean(),100*g.e.mean(),100*(g.e/g.c).mean(),g.pnl.sum(),g.usd.sum()),"| Yes",len(g[g.yes==1]),"%+.1fc"%(100*g[g.yes==1].e.mean()),"No %+.1fc"%(100*g[g.yes==0].e.mean()),"| by day",g.groupby("d").pnl.sum().round(0).astype(int).tolist())
A.to_pickle(sys.argv[1]+"/fills.pkl")
