"""the rest of the day from the corrected curves: weights of the models, how long an error lasts, what is left to go wrong"""
from curve import *
R=pd.read_pickle("ctab.pkl"); q=np.load("ctab.npz"); X,P=q["X"],q["P"]; O=np.load("curves.npz")["O"]
US=np.array([s[0]=="K" for s in st]); G8=[i for i,m in enumerate(SHORT) if m!="nbm"]
j=R.j0.values[:,None]+np.arange(25)[None]; Y=np.where(j<NT,O[R.si.values[:,None],np.minimum(j,NT-1)],np.nan); ends=np.array([(local_day(st[s],d)[1]-1-T00)//3600 for s,d in zip(R.si,R.d)]); Y=np.where(j<=ends[:,None],Y,np.nan)       # true values at the day's full hours
jt=((R.tau.values-T00)//3600); lead=j-jt[:,None]       # hours from tau to every value
past=np.where((lead<=0)&np.isfinite(Y),1,0)
def weights(sel,lo,hi,ridge=.15,mods=G8):
    """least squares weights of the corrected models for hours lo..hi after tau, drawn towards equal ones, adding up to one"""
    g=sel[:,None]&(lead>lo)&(lead<=hi)&np.isfinite(Y)&np.isfinite(X[:,mods]).all(1); y=Y[g]; x=np.stack([X[:,m][g] for m in mods],1); c=x.mean(1); Z=x-c[:,None]; n=len(y)
    if n<2000: return np.full(len(mods),1/len(mods)),n
    S=Z.T@Z/n; lam=ridge*np.trace(S)/len(mods)*np.eye(len(mods)); t=Z.T@(y-c)/n+lam@np.full(len(mods),1/len(mods)); from scipy.optimize import nnls; L=np.linalg.cholesky(S+lam); w,_=nnls(np.vstack([L.T,1e2*np.ones(len(mods))]),np.concatenate([np.linalg.solve(L,t),[1e2]])); return w,n
if __name__=="__main__":
    allr=np.ones(len(R),bool)
    for lo,hi in ((-1,6),(6,12),(12,24),(24,36),(36,60)):
        w,n=weights(allr,lo,hi); print(f"{lo+1}..{hi} h ahead, n {n}:",dict(zip([SHORT[m] for m in G8],w.round(2))))
        g=(lead>lo)&(lead<=hi)&np.isfinite(Y)&np.isfinite(X[:,G8]).all(1); print("    mean abs error: ",{SHORT[m]:round(float(np.abs(Y[g]-X[:,m][g]).mean()),2) for m in G8},"equal",round(float(np.abs(Y[g]-X[:,G8].mean(1)[g]).mean()),2),"weights",round(float(np.abs(Y[g]-np.tensordot(X[:,G8],w,(1,0))[g]).mean()),2))
    # how long does today's error last?
    g=np.isfinite(X[:,G8,:]).all(2); w8=np.full(len(G8),1/len(G8)); c=np.nanmean(X[:,G8],1); e0,e3=(np.nanmean(P[:,G8,k],1) for k in (0,1)); up=(R.a.values[:,None]//3600*0+T00+j*3600-R.tl.values[:,None])/3600.
    print("size of the present error",round(float(np.nanmean(np.abs(e0))),2))
    for lo,hi in ((0,1),(1,2),(2,3),(3,4),(4,6),(6,8),(8,10),(10,13),(13,17),(17,22),(22,26),(26,36),(36,48)):
        g=(up>lo)&(up<=hi)&np.isfinite(Y)&np.isfinite(c)&np.isfinite(e0)[:,None]&np.isfinite(e3)[:,None]; r,k=np.where(g); y=(Y-c)[r,k]; Z=np.stack([e0[r],e3[r]],1); b,*_=np.linalg.lstsq(Z,y,rcond=None); print(f"  {lo:2d}-{hi} h later: {b[0]:+.2f} x now {b[1]:+.2f} x mean of 3 h | error {np.abs(y).mean():.2f} -> {np.abs(y-Z@b).mean():.2f} (n {len(r)})")
