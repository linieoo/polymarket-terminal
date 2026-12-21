import sys; sys.path.insert(0,"/home/user/audit/work")
import pandas as pd, numpy as np, json
pd.set_option("display.width",300); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",400)
O=pd.read_pickle("/tmp/O.pkl"); F=pd.read_pickle("/tmp/F.pkl"); off=pd.read_pickle("/home/user/audit/work/off.pkl")
K5={int(s.rsplit("-",1)[1]):k for s,k in off.k.items() if "-5m-" in s and k==k}
K15={int(s.rsplit("-",1)[1]):k for s,k in off.k.items() if "-15m-" in s and k==k}
fin={int(s.rsplit("-",1)[1])+(300 if "-5m-" in s else 900):v for s,v in off.final.items() if v==v}
def P(t): return fin.get(t,K5.get(t,K15.get(t)))   # price that settles windows ending at t
o=O[O.bot.str.startswith("c3")].copy(); f=F[F.bot.str.startswith("c3")].copy()
for k in ("ts","price","shares","fee"): f[k]=f[k].astype(float)
f["ntl"]=f.price*f.shares; fo=f.groupby(["bot","run","order_id"]).agg(sh=("shares","sum"),ntl=("ntl","sum"),fee=("fee","sum"))
rows=[]
for (b,r,did),x in o.groupby(["bot","run","did"],sort=False):
    d=x[x.action=="buy_pair"]
    if not len(d): continue
    d=d.iloc[0]; j=json.loads(d.fields.replace(";",",")) if d.fields else {}
    s=int(d.window.rsplit("-",1)[1]); e=s+900; w5=e-300
    k5,k15,fi=K5.get(w5),K15.get(s),P(e)
    legs=[("a",j["leg_a"],j["ask_a"]),("b",j["leg_b"],j["ask_b"])]; legs.sort(key=lambda v:v[2]); res=[]
    for i,(kind,y) in enumerate((("FOK",x[x.kind=="FOK"]),("FAK",x[x.kind=="FAK"]))):
        sh=ntl=fee=0
        for oid in y.order_id:
            if (b,r,oid) in fo.index: q=fo.loc[(b,r,oid)]; sh+=q.sh; ntl+=q.ntl; fee+=q.fee
        nm=legs[i][1]; k=k5 if nm.startswith("5m") else k15; w=np.nan if (k is None or fi is None) else float((fi>=k)==nm.endswith("Up")); res.append((nm,sh,ntl,fee,w))
    (n1,s1,c1,f1,w1),(n2,s2,c2,f2,w2)=res
    rows.append(dict(bot=b,run=r,t=float(d.ts)/1000,win=s,dk=j["dk"],cost_q=j["pair_cost"],pb=j["p_band"],edge=j["edge"],want=j["shares"],age=d.book_age_ms,n1=n1,s1=s1,p1=c1/s1 if s1 else np.nan,w1=w1,n2=n2,s2=s2,p2=c2/s2 if s2 else np.nan,w2=w2,cost=c1+c2+f1+f2,pay=s1*w1+s2*w2,left=e-float(d.ts)/1000))
R=pd.DataFrame(rows); R["pnl"]=R.pay-R.cost; R["pairs"]=np.minimum(R.s1,R.s2); R["naked"]=R.s1-R.s2
R["pair_pnl"]=np.where(R.pairs>0,R.pairs*(R.w1+R.w2)-R.pairs*(R.p1+R.p2+.05*R.p1*(1-R.p1)+.05*R.p2*(1-R.p2).fillna(0)),0)
R.to_pickle("/tmp/c3P.pkl")
x=R[R.s1>0]; print(x[["bot","run","win","left","dk","cost_q","pb","age","want","n1","s1","p1","w1","n2","s2","p2","w2","pairs","naked","pnl","pair_pnl"]].round(3).to_string())
for b,y in R.groupby("bot"): print(b,"tries",len(y),"first leg filled",(y.s1>0).sum(),"pairs",round(y.pairs.sum()),"naked",round(y.naked.clip(lower=0).sum()),"pnl",round(y.pnl.sum(),1),"from pairs",round(y.pair_pnl.sum(),1),"naked",round((y.pnl-y.pair_pnl).sum(),1),"band hits",int(((y.w1+y.w2==2)&(y.pairs>0)).sum()),"of",int((y.pairs>0).sum()), "expected band", round(y.pb[y.pairs>0].sum(),2))
