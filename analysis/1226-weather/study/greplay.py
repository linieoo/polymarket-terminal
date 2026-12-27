"""what a replay earned: greplay.py FOLDER"""
import json, sys, pandas as pd, numpy as np, datetime as dt
D=sys.argv[1]; R=[json.loads(l) for l in open(D+"/telemetry.jsonl")]; F=pd.DataFrame([r for r in R if r["type"]=="fill"]); S=pd.DataFrame([r for r in R if r["type"]=="settlement"]); print(collections.Counter(r["type"] for r in R) if "collections" in globals() else len(R)); 
if "-v" in sys.argv: print(F.iloc[0].to_dict()); print(S.iloc[0].to_dict() if len(S) else "")
F["sh"]=F.size_u/1e6; F["usd"]=F.price_u*F.size_u/1e12; F["fee"]=F.fee.astype(float)
pay=S.groupby(["bot_id","asset"]).payout.apply(lambda x:x.astype(float).sum()) if len(S) else pd.Series(dtype=float)
Z=F[F.side=="SELL"] if "side" in F else F[:0]; back=(Z.usd-Z.fee).groupby([Z.bot_id,Z.asset]).sum(); F=F[F.side!="SELL"]
for b,g in F.groupby("bot_id"):
    g=g.assign(cost=g.usd+g.fee); a=g.groupby("asset").agg(cost=("cost","sum"),sh=("sh","sum"),ts=("ts","min"),h=("local_h","first")); a["pay"]=[pay.get((b,i),0 if (b,i) in back.index else np.nan)+back.get((b,i),0) for i in a.index]; x=a[a.pay.notna()]; pnl=x.pay-x.cost; d=pnl.groupby(pd.to_datetime(x.ts,unit="ms").dt.date).sum(); print(f"{b:4s} {len(a):4d} bets ({len(a)-len(x)} open), ${x.cost.sum():.0f} in at {x.cost.sum()/x.sh.sum():.2f}, won {100*(x.pay>0).mean():.0f}%, {100*pnl.sum()/x.sh.sum():+.1f}c a share, {100*pnl.sum()/x.cost.sum():+.1f}% = ${pnl.sum():+.0f} (days up {(d>0).sum()}/{len(d)}: {' '.join(f'{v:+.0f}' for v in d)}) a win ${pnl[pnl>0].mean():.0f}, a loss ${-pnl[pnl<=0].mean():.0f}")
