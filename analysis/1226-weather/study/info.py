from sim2 import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); CC=np.array([[ (a+b)/2 if a>-900 and b<900 else (b-1 if a<=-900 else a+1) for a,b,_ in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E])
ev=[e for e in meta.index if meta.date[e]>=dt.date(2026,12,18) and meta.kind[e]=="high"]; t0=1797528000; grid=np.arange(t0,1798315000,600)
M={}
for e in ev:
    b,a,ok=quotes(np.full(len(grid),e),grid); mid=(a+b)/2; s=mid.sum(1); g=ok.all(1)&(s>.9)&(s<1.25); q=mid**1.1; m=(q*CC[e]).sum(1)/q.sum(1); m=np.where(g,m,np.nan)/(1.8 if meta.unit[e]=="F" else 1); M[e]=m
D=pd.DataFrame(M,index=grid); d=D.diff().abs(); h=np.array([(grid-meta.t0[e])/3600 for e in D.columns]).T
for a,b in ((-40,-12),(-12,0),(0,6),(6,14)):
    x=d.where((h>=a)&(h<b)); tod=(grid%86400)//600; y=x.groupby(tod).mean().mean(axis=1); n=x.groupby(tod).count().sum(axis=1); y=y*100; print(f"\nhours {a}..{b}: mean move of the market's mean in 10 min, hundredths of a degree C; all {np.nanmean(x.values)*100:.2f}"); 
    print(" ".join(f"{int(t)//6:02d}:{int(t)%6}0={v:.1f}" for t,v in y.nlargest(16).sort_index().items())); hh=pd.Series(y.values).groupby(y.index//6).mean(); print("by hour:",{int(k):round(v,1) for k,v in hh.items()})
