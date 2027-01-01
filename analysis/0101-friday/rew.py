import pandas as pd,numpy as np,gzip,json,collections
S=1798758350000+60000; C=1798813765000; T0=S+600000
ev,rw,fl=[],[],[]
for l in gzip.open("clean/rows-rewards.jsonl.gz","rt"):
    try:d=json.loads(l)
    except ValueError: continue
    t=d.get("type")
    if d.get("ts",0)<1798690000000: continue
    if t=="open_value": ev.append((d["bot_id"],d["ts"],d["value"]+d["cash"]+(d.get("not_booked") or 0),d.get("pays_a_day",0)))
    elif t=="reward": rw.append((d["bot_id"],d["ts"],d["usd"]))
    elif t=="fill": fl.append((d["bot_id"],d["ts"],d["size_u"]/1e6,d["price_u"]/1e6))
E=pd.DataFrame(ev,columns="b ts own pays".split());W=pd.DataFrame(rw,columns="b ts usd".split());F=pd.DataFrame(fl,columns="b ts sh px".split())
end=E.ts.max(); hrs=((C-T0)+(end-1798828907000))/3.6e6; print("hours of work at the bid:",round(hrs,1))
out=[]
for b,g in E.groupby("b"):
    a=g[g.ts>=T0]; 
    if len(a)<5: continue
    w=W[(W.b==b)&(W.ts>=T0)].usd.sum(); f=F[(F.b==b)&(F.ts>=T0)]; d=a.own.iloc[-1]-a.own.iloc[0]
    out.append((b,a.own.iloc[0],a.own.iloc[-1],d/hrs*24,w/hrs*24,(d-w)/hrs*24,len(f)/hrs*24,f.sh.sum()/hrs*24,100*w/max(1,f.sh.sum()),100*(d-w)/max(1,f.sh.sum())))
D=pd.DataFrame(out,columns="bot start now net_day pay_day trading_day fills_day shares_day pay_c_sh trade_c_sh".split()).sort_values("net_day",ascending=False); print(D.round(1).to_string(index=False))
