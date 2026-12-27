"""our nine-model mix of the newest runs (day.pkl) + the learned correction for the kind of day (mospred.pkl, from day-old runs): error against the market's.  mixfix.py -> day_fix.pkl"""
import io,contextlib,sys
with contextlib.redirect_stdout(io.StringIO()): from acc import *
P=pd.read_pickle("mospred.pkl"); st_=[str(s) for s in np.load("runs.npz")["st"]]; P["st"]=np.array(st_)[P.si.values]; P["kind"]=np.where(P.low==1,"lowe","high"); fx=P.set_index(["st","d","kind"])
D=D[["st","d","kind","h","us","mk","ok","D","e1","e2","mu","sh","M","ev"]].copy(); k=pd.MultiIndex.from_arrays([D.st,D.d,D.kind]); D["fix"]=fx.fix.reindex(k).values; D["e12"]=fx.e12.reindex(k).values; D["base"]=fx.fx.reindex(k).values
def ols(y,*c):
    A=np.column_stack(c); b=np.linalg.lstsq(A,y,rcond=None)[0]; r=y-A@b; return b,b/np.sqrt(np.diag(np.linalg.inv(A.T@A))*r.var())
if __name__=="__main__":
    for kd in ("lowe","high"):
        for h in (-24,-12,-6,0,3,6):
            g=D[(D.kind==kd)&(D.h==h)&D.fix.notna()&D.us.notna()]; e=(g.D-g.us).values; b,t=ols(e,g.fix.values); b2,t2=ols(e,g.e12.values); q=g[g.ok]; em=(q.D-q.mk).values; eo=(q.D-q.us).values; b3,t3=ols(eo,(q.mk-q.us).values,q.fix.values)
            print(kd,h,len(g),"days: plain %.3f"%np.abs(e).mean(),"| + fix x .5 %.3f, x .8 %.3f"%tuple(np.abs(e-k*g.fix).mean() for k in (.5,.8)),"best x %.2f (t %.1f)"%(b[0],t[0]),"| own recent errors x %.2f (t %.1f) %.3f"%(b2[0],t2[0],np.abs(e-b2[0]*g.e12).mean()),"|| with a price",len(q),"plain %.3f, +.7 fix %.3f, market %.3f"%(np.abs(eo).mean(),np.abs(eo-.7*q.fix).mean(),np.abs(em).mean()),"| next to the market: fix x %.2f (t %.1f), market %.2f"%(b3[1],t3[1],b3[0]))
