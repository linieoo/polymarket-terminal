import sys,time; sys.path.insert(0,"/home/user/lead")
from run11 import *
from run10 import fit
def fit0(X,y,off,w,ridge):
    """like fit but every term is shrunk (no free intercept)"""
    M=X.to_numpy(float); sc=M.std(0); sc[sc==0]=1; M=M/sc; b=np.zeros(M.shape[1])
    for _ in range(25):
        p=1/(1+np.exp(-(off+M@b))); g=M.T@(w*(y-p))-ridge*b; H=(M*(w*p*(1-p))[:,None]).T@M+ridge*np.eye(len(b)); s=np.linalg.solve(H,g); b+=s
        if abs(s).max()<1e-6: break
    return b/sc
x=pd.read_pickle("/home/user/spec/x.pkl"); cut=1789732800.; cat=x.ev.map(e.cat); x["cat"]=cat
def go(tr,te,cols,ridge=50.,show=(.0,.01,.02,.03,.04,.05,.07),label=""):
    h=thin(tr); X=feats2(h)[cols]; w=1/np.sqrt(h.groupby("ev").k.transform("size").to_numpy()); b=pd.Series(fit0(X,h.won.to_numpy(float),lg(h.c.clip(.02,.98)).to_numpy(),w,ridge),X.columns); print("==",label,len(h),b.round(3).to_dict())
    te=te.copy(); te["edge"]=1/(1+np.exp(-(lg(te.c.clip(.02,.98)).to_numpy()+feats2(te)[cols].to_numpy()@b.to_numpy())))-te.c-te.fee
    for ed in show: tellr(f"edge from {100*ed:.0f}c",rule(te,ed))
    return te
if __name__=="__main__":
    NC=["sn0","on0","sn1","on1","sn2","on2"]; DC=["sd0","od0","sd1","od1","sd2","od2"]
    E,L=x[(x.ts<cut)&(x.ev.map(done)<cut)],x[x.ts>=cut]
    for lab,c in (("numbers only",NC),("numbers and prices",NC+DC)):
        go(E,L,c,label=lab+": learned early, tested late"); go(L,x[x.ts<cut],c,label=lab+": learned late, tested early")
