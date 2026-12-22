import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): from hourcheck import *
import pickle; AA=[]
for lag in (0,1,2,3,5): A=hist.join(G,W,Y,lag); A["T"]=A["T"].astype(int); AA.append(A)
pickle.dump(AA,open("hc.pkl","wb"))
def ev(l0,l1,q0,q1,m,mx=.15):
    P=pd.concat([hist.pick(A[(A.edge>=m)&(A.edge<mx)&(A.q>=q0)&(A.q<=q1)&(A.left>=l0)&(A.left<=l1)&(A["size"]*A.q>=5)],0) for A in AA]); P["hs"]=(P.ret-.91*(P.ret-P.hret))/P.q; w=P.groupby("market").agg(hs=("hs","mean"),n=("hs","size"),T=("T","first")); m0=np.average(w.hs,weights=w.n); t=m0/(np.sqrt((w.n**2*(w.hs-m0)**2).sum())/w.n.sum()); a=w["T"]<w["T"].median(); return f"{len(P)/5:4.0f} buys {100*m0:+.1f}% (t {t:+.1f}) halves {100*np.average(w.hs[a],weights=w.n[a]):+.1f}/{100*np.average(w.hs[~a],weights=w.n[~a]):+.1f} -> {len(P)/5/33*50*m0:+.1f} $/day at $50"
for l1 in (50,45,40,35,30,20): print(f"7-{l1} min, 2c:",ev(7,l1,.5,.98,.02),"| 3c:",ev(7,l1,.5,.98,.03),"| .6+ 2c:",ev(7,l1,.6,.98,.02),"| 1c",ev(7,l1,.5,.98,.01))
for l0 in (4,10): print(f"{l0}-40 min, 2c:",ev(l0,40,.5,.98,.02))
print("underdogs 7-40 2c .1-.5",ev(7,40,.1,.5,.02),"| 5c",ev(7,40,.1,.5,.05))
