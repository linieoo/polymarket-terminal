"""the newest-run mix without its station fix (mu) + what the day-old history says about the station and the kind of day (base, e12, fix); fitted on earlier days only (weekly), few numbers"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from mixfix import *
D["mos"]=D.base+D.fix; D["now"]=D.M
D=D[D.fix.notna()&D.mu.notna()].copy(); D["di"]=[(d-dt.date(2026,11,23)).days for d in D.d]
def feats(g): return np.column_stack([np.ones(len(g)),g.mos-g.mu,g.base-g.mu,g.sh])
def walk(g,ridge=20.):
    """D - mu explained by [1, learned day-old - mu, day-old - mu, own station fix]; ridge pulls to a sensible start"""
    out=np.full(len(g),np.nan); A=feats(g); y=(g.D-g.mu).values; di=g.di.values; x0=np.array([0,.5,0,0.]); xs=[]
    for a in range(5,35,5):
        tr=di<a-1; te=(di>=a)&(di<a+5) if a>5 else di<a+5
        if a==5: x=x0
        else:
            Q=A[tr]; r=np.clip(y[tr]-Q@x0,-5,5); x=x0+np.linalg.solve(Q.T@Q+ridge*np.eye(4),Q.T@r)
        out[te]=(g.mu.values+A@x)[te]; xs.append(x)
    return out,x
if __name__=="__main__":
    parts=[]
    for kd in ("lowe","high"):
        for h in sorted(D.h.unique()):
            g=D[(D.kind==kd)&(D.h==h)].copy(); 
            if len(g)<300: continue
            p,x=walk(g); f=np.fmax if kd=="high" else np.fmin; g["new"]=f(p,g.M); g["raw"]=p; parts.append(g); q=g[g.ok&(g.di>=5)]; z=g[g.di>=5]; b,t=ols((q.D-q.mk).values,(q.us-q.mk).values,(q.new-q.mk).values)
            print(kd,h,len(z),"| old mix %.3f learned day-old %.3f together %.3f"%tuple(np.abs(z[c]-z.D).mean() for c in ("us","mos","new")),"| with a price",len(q),"old %.3f new %.3f market %.3f"%tuple(np.abs(q[c]-q.D).mean() for c in ("us","new","mk")),"| next to the market: old x %.2f (t %.1f) new x %.2f (t %.1f) -> %.3f"%(b[0],t[0],b[1],t[1],np.abs(q.mk+b[0]*(q.us-q.mk)+b[1]*(q.new-q.mk)-q.D).mean()),"| last fit",x.round(2))
    pd.concat(parts).to_pickle("stack.pkl")
