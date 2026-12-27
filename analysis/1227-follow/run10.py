import sys; sys.path.insert(0,"/home/user/lead")
from run7 import *
A=pd.read_pickle("/home/user/spec/A.pkl"); A=A[A.c_f.notna()&A.c_f.between(.03,.95)&(A.ON>=5)].sort_values("ts_f").copy(); cut=A.ts.quantile(.5); lg=lambda p:np.log(p/(1-p))
A["left"]=(A.ev.map(done)-A.ts_f)/DAY; A["skill"]=(A.tp.clip(-2,4).fillna(0)+A.to.clip(-2,4).fillna(0)+A.tf.clip(-2,4).fillna(0))/3
def feats(d,cats=True):
    X={"one":1.,"lp":lg(d.c_f),"skill":d.skill,"skill2":(d.skill-1.5).clip(lower=0),"gap":(lg(d.c.clip(.02,.98))-lg(d.c_f)).clip(-1,1.5),"gapskill":(lg(d.c.clip(.02,.98))-lg(d.c_f)).clip(-1,1.5)*d.skill.clip(lower=0),"n":np.log(d.ON),"skilln":d.skill*np.log(d.ON),"usd":np.log(d.usd.clip(20,2000)),"side":d.side*1.}
    X=pd.DataFrame(X,index=d.index)
    if cats:
        for k in ("economy","elections","films","mentions","politics","rankings","tv","tweets","world"): X[k]=(d.cat==k)*1.
    return X
def fit(X,y,off,w,ridge=20.):
    b=np.zeros(X.shape[1]); M=X.to_numpy(); sc=M.std(0); sc[sc==0]=1; M=M/sc
    for _ in range(25):
        p=1/(1+np.exp(-(off+M@b))); g=M.T@(w*(y-p))-ridge*b*(np.arange(len(b))>0); H=(M*(w*p*(1-p))[:,None]).T@M+ridge*np.diag((np.arange(len(b))>0)*1.)+1e-6*np.eye(len(b)); s=np.linalg.solve(H,g); b+=s
        if abs(s).max()<1e-6: break
    return b/sc
wq=lambda d:1/np.sqrt(d.groupby("ev").pn.transform("size").to_numpy())
def test(tr,te,cats,cols=None):
    X,Y=feats(tr,cats),feats(te,cats)
    if cols: X,Y=X[cols],Y[cols]
    b=fit(X,tr.won.to_numpy(float),lg(tr.c_f).to_numpy(),wq(tr)); p=1/(1+np.exp(-(lg(te.c_f).to_numpy()+Y.to_numpy()@b))); return pd.Series(b,X.columns),p
def show(te,p,name):
    d=te.assign(edge=p-te.c_f-te.fee_f); print("--",name); r=[]
    for lo,hi in ((-1,-.02),(-.02,0),(0,.01),(.01,.02),(.02,.03),(.03,.04),(.04,.06),(.06,.09),(.09,1)):
        x=d[(d.edge>lo)&(d.edge<=hi)]; q=x.groupby("ev").pn.sum(); r.append((lo,hi,len(x),len(q),100*x.edge.mean(),100*(x.won-x.c_f-x.fee_f).mean(),100*x.pn.sum()/x.stake.sum(),q.mean()/q.std()*len(q)**.5))
    print(pd.DataFrame(r,columns="from to n questions predicted_c real_c pct t".split()).round(2).to_string())
if __name__=="__main__":
    E,L=A[A.ts<=cut],A[A.ts>cut]; print(len(E),len(L),pd.to_datetime(cut,unit="s")); E2=E[E.ev.map(done)<cut]; print("known by then",len(E2))
    b,p=test(E2,L,True); print(b.round(3).to_dict()); show(L,p,"learned on the first half (finished by the cut), late half")
    b,p=test(E2,L,False); print(b.round(3).to_dict()); show(L,p,"without kinds")
    b,p=test(L,E,False); show(E,p,"the other way round, without kinds")
