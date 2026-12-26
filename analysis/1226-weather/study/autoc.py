from base import *
# do the market's mistakes at a station repeat from day to day?
meta=pd.read_pickle("meta.pkl").set_index("ev"); O=pd.read_pickle("obsday.pkl"); ob={(a,b):(c/10,d/10) for a,b,c,d,n in zip(O.st,O.d,O.mx,O.mn,O.n) if n>=16}; R=pd.read_pickle("mktmean.pkl")
for kind,j in (("high",0),("lowe",1)):
    for h in (-24,-12,0):
        ev,m=R[kind,h]; D=pd.DataFrame(dict(st=[meta.st[e] for e in ev],d=[meta.date[e] for e in ev],m=m,ev=ev)); D["y"]=[ob[s,d][j] for s,d in zip(D.st,D.d)]; D["e"]=D.y-D.m; D=D.drop_duplicates(["st","d"]); K={(s,d):e for s,d,e in zip(D.st,D.d,D.e)}
        day=dt.timedelta(days=1)
        lag=2 if h<0 else 1      # what is known at that time: at -24 h yesterday's day is not over, so the errors of two days before and earlier
        for L in (lag,lag+1,lag+2): D[f"e{L}"]=[K.get((s,d-L*day),np.nan) for s,d in zip(D.st,D.d)]
        D["avg"]=[np.nanmean([K.get((s,d-L*day),np.nan) for L in range(lag,lag+7)]+[0]) if any((s,d-L*day) in K for L in range(lag,lag+7)) else np.nan for s,d in zip(D.st,D.d)]
        D["avg15"]=[np.nanmean([K.get((s,d-L*day),np.nan) for L in range(lag,lag+15)]+[0,0]) if any((s,d-L*day) in K for L in range(lag,lag+15)) else np.nan for s,d in zip(D.st,D.d)]
        out=[]
        for c in (f"e{lag}",f"e{lag+1}",f"e{lag+2}","avg","avg15"):
            g=D[c].notna()&(D[c]!=0); x=D[c][g]-D[c][g].mean()*0; y=D.e[g]; b=(x*y).sum()/(x*x).sum(); se=np.sqrt(((y-b*x)**2).sum()/len(x)/(x*x).sum()); out.append(f"{c}: {b:+.2f} (t {b/se:.1f})")
        print(kind,h,"n",len(D),"| mistake repeats by",", ".join(out),"| MAE %.3f -> with avg15 corrected %.3f"%(D.e.abs().mean(),(D.e-(D.avg15.fillna(0)*.5)).abs().mean()))
    b=D.groupby("st").e.agg(["mean","std","size"]); b["t"]=b["mean"]/b["std"]*np.sqrt(b["size"]); print("  stations with a lasting bias at midnight:",[f"{s} {r['mean']:+.2f} (t {r.t:.1f})" for s,r in b[abs(b.t)>2.2].iterrows()])
