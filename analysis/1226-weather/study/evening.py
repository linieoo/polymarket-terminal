from base import *
# lows: does the market forget that the calendar day also ends cold?
MODS,F=pickle.load(open("fc.pkl","rb")); meta=pd.read_pickle("meta.pkl").set_index("ev"); O=pd.read_pickle("obsday.pkl"); ob={(a,b):(c/10,d/10,e,f) for a,b,c,d,n,e,f in zip(O.st,O.d,O.mx,O.mn,O.n,O.hmx,O.hmn) if n>=16}; R=pd.read_pickle("mktmean.pkl")
def day(st,d,lead):
    f=F.get(st)
    if f is None: return None
    a,b=local_day(st,d); u0=int(dt.datetime.fromisoformat(f["t0"]).replace(tzinfo=dt.timezone.utc).timestamp())-f["off"]; i=(a-u0)//3600
    x=np.nanmean(f["A"][[1,2,3],lead,i:i+25],0) if 0<=i<f["n"]-25 else None
    return x
off={s:F[s]["off"] for s in list(F)[:3]}; print("time axis:",list(F.values())[0]["t0"],off)
for kind,j in (("lowe",1),("high",0)):
    for h,lead in ((-24,2),(-12,1),(0,1)):
        ev,m=R[kind,h]; rows=[]
        for e,mm in zip(ev,m):
            x=day(meta.st[e],meta.date[e],lead); o=ob.get((meta.st[e],meta.date[e]))
            if x is None or o is None or np.isnan(x).any(): continue
            if kind=="lowe": gap=x[:11].min()-x.min(); 
            else: gap=x.max()-x[10:18].max()
            rows.append((gap,o[j]-mm,o[2+(j==1)],meta.st[e],x.min() if kind=="lowe" else x.max(),o[j],mm))
        D=pd.DataFrame(rows,columns="gap err hour st fc obs mkt".split()); c=pd.cut(D.gap,[-.01,.01,.5,1.5,3,30])
        print(kind,h,"n",len(D),"|",{str(k):(len(g),"market error %+.2f (t %.1f)"%(g.err.mean(),g.err.mean()/g.err.std()*len(g)**.5),"MAE %.2f"%g.err.abs().mean()) for k,g in D.groupby(c,observed=True)})
