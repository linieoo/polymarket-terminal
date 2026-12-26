from base import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev").reindex(range(len(E))); z=np.load("panel.npz"); X=z["X"]; H=list(z["H"]); O=pd.read_pickle("obsday.pkl"); ob={(a,b):(c/10,d/10) for a,b,c,d,n in zip(O.st,O.d,O.mx,O.mn,O.n) if n>=16}
C=np.array([[ (a+b)/2 if a>-900 and b<900 else (b-1 if a<=-900 else a+1) for a,b,_ in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E]); F=(meta.unit=="F").values
def mm(q):
    """median-like centre of the market's distribution, degrees C"""
    return (q*C).sum(1)/q.sum(1)
if __name__!="__main__": raise SystemExit
res={}
for kind,j in (("high",0),("lowe",1)):
    for h in (-30,-24,-18,-12,-6,0,4,6):
        p=X[:,:,H.index(h)]; s=p.sum(1); ok=(meta.kind==kind).values&np.isfinite(s)&(s<(1.2 if kind=="high" else 1.6)); ev=np.where(ok)[0]; 
        # sharpen a little and use the mean
        q=p[ev]**1.1; m=(q*C[ev]).sum(1)/q.sum(1); m=np.where(F[ev],(m-32)/1.8,m); y=np.array([ob.get((meta.st[e],meta.date[e]),(np.nan,np.nan))[j] for e in ev]); g=np.isfinite(y)&np.isfinite(m); e=(y-m)[g]; res[kind,h]=(ev[g],m[g]); print(kind,h,"n",g.sum(),"market MAE %.3f rmse %.3f bias %.2f"%(np.abs(e).mean(),np.sqrt((e**2).mean()),e.mean()),"| C only %.3f, F only %.3f (in C)"%(np.abs(e[~F[ev][g]]).mean(),np.abs(e[F[ev][g]]).mean()))
pickle.dump(res,open("mktmean.pkl","wb"))
# the same station-days: our mixes
for l in (0,1):
    o=pd.read_pickle(f"emos_mx{l}.pkl"); d={(a,b):c for a,b,c in zip(o.st,o.d,o.mu)}; ev,m=res["high",-6]; a=np.array([d.get((meta.st[e],meta.date[e]),np.nan) for e in ev]); y=np.array([ob[meta.st[e],meta.date[e]][0] for e in ev]); g=np.isfinite(a); print("lead",l,"n",g.sum(),"our mix MAE %.3f, market at -6h %.3f, mean of both %.3f; corr of errors %.2f"%(np.abs(a-y)[g].mean(),np.abs(m-y)[g].mean(),np.abs((a+m)/2-y)[g].mean(),np.corrcoef((a-y)[g],(m-y)[g])[0,1]))
