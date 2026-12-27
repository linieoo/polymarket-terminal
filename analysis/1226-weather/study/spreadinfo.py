"""does our chance say anything beyond the book, by how wide the range's own bid and offer are apart?  DAYFILE=.. spreadinfo.py kind h0 h1"""
import io,contextlib,sys,os
kind_,H0,H1=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); sys.argv=["x",kind_]
with contextlib.redirect_stdout(io.StringIO()): exec(open("lowpool.py").read().split("for h0,h1 in")[0])
from scipy.optimize import minimize as mz
g=((D.h>=H0)&(D.h<H1)).values; I,J=np.where(np.repeat(g[:,None],11,1)); B,A,PO=b[I,J],a[I,J],PM[I,J]; Y=(W[I]==J).astype(float); lo=lambda p:np.log(np.clip(p,.003,.997)/(1-np.clip(p,.003,.997))); sp=A-B
def lr(X,y):
    f=mz(lambda w:np.logaddexp(0,-(2*y-1)*(X@w)).mean()+1e-4*(w**2).sum(),np.zeros(X.shape[1]),method="BFGS"); p=1/(1+np.exp(-X@f.x)); H=(X*(p*(1-p))[:,None]).T@X; se=np.sqrt(np.diag(np.linalg.inv(H))); return f.x,se
n_ev=lambda m:len(np.unique(D.ev.values[I[m]]))
for s0,s1 in ((0,.03),(.03,.06),(.06,.12),(.12,.25),(.25,.5),(.5,1.01)):
    m=(sp>=s0)&(sp<s1)&(A>.03)&(B<.97)&((A+B)/2>.02)
    if m.sum()<200: continue
    mid=(A+B)/2; X=np.column_stack([np.ones(m.sum()),lo(mid[m]),lo(PO[m])]); w,se=lr(X,Y[m]); k=np.sqrt(m.sum()/max(n_ev(m)*3,1)); print(f"{kind_} spread {s0:.2f}-{s1:.2f}: {m.sum():5d} looks, {n_ev(m):3d} markets | middle {mid[m].mean():.3f} ours {PO[m].mean():.3f} came in {Y[m].mean():.3f} | weight of the middle {w[1]:.2f}, of ours {w[2]:.2f} (t about {w[2]/se[2]/k:.1f})")
    x=PO[m]-mid[m]; q=np.digitize(x,[-.1,-.04,.04,.1]); print("      ours less middle <-10c, -10..-4, -4..4, 4..10, >10c: "+" | ".join(f"n {int((q==i).sum())} mid {mid[m][q==i].mean():.2f} ours {PO[m][q==i].mean():.2f} came {Y[m][q==i].mean():.2f}" for i in range(5) if (q==i).sum()>15))
