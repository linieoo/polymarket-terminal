"""Kalshi's minute prices: loader, fit of mean and spread at any moment, and Polymarket's chances from them (normal or whole-degree table)."""
import io,contextlib,sys,gzip,json,glob,re
_a=sys.argv; sys.argv=["x"]
with contextlib.redirect_stdout(io.StringIO()): from dayeval import *
sys.argv=_a
from scipy.stats import norm
DIR="/home/user/wx/raw/kalmin/"; SRC="/home/user/wx/raw/kalshi/"
CITY={"AUS":"KAUS","TAUS":"KAUS","DEN":"KDEN","TDEN":"KDEN","LAX":"KLAX","TLAX":"KLAX","MIA":"KMIA","TMIA":"KMIA","TATL":"KATL","TDAL":"KDAL","THOU":"KHOU","TSEA":"KSEA","TSFO":"KSFO","NY":"KLGA","TNYC":"KLGA","CHI":"KORD"}
MU=np.arange(-25,115,.2); SD=np.array([.3,.42,.55,.7,.9,1.15,1.45,1.8,2.3,2.9,3.7,4.7,6.,8.]); GM=np.repeat(MU,len(SD)); GS=np.tile(SD,len(MU))
key={(k,s,d):i for i,k,s,d in zip(meta.index,meta.kind,meta.st,meta.date)}
def edges(m):
    e=[]
    for x in m:
        k=x["k"] or ""; e.append((-np.inf,x["hi"]-.5) if k.startswith("less") else (x["lo"]+.5,np.inf) if k.startswith("greater") else (x["lo"]-.5,x["hi"]+.5))
    return np.array(e,float)
class Ev: pass
def load_min(parts=("new",)):
    out=[]
    for part in parts:
        for f in sorted(glob.glob(DIR+f"min-{part}-*.jsonl.gz")):
            ser=f.split(f"min-{part}-")[1][:-9]; x=re.match(r"KX(HIGH|LOW)(.+)",ser); st=CITY[x[2]]; kind="high" if x[1]=="HIGH" else "lowe"; H={}
            for l in gzip.open(SRC+f"events-{ser}.jsonl.gz","rt"): r=json.loads(l); H[r["e"]]=r
            for l in gzip.open(f,"rt"):
                r=json.loads(l); d=dt.date.fromisoformat(r["d"]); m={y["t"]:y for y in H[r["e"]]["m"]}; o=Ev(); o.st,o.kind,o.d,o.ser=st,kind,d,ser; o.ev=key.get((kind,st,d),-1); o.edge=edges([m[t] for t in r["m"]]); v=next((y["val"] for y in m.values() if y["val"] not in (None,"")),None); o.val=float(v) if v else np.nan
                n=len(r["m"]); q=r["q"]; T=[]; S=[]; cur=np.full((n,2),np.nan); V=[]
                for a,j,b,k,vol in q:
                    cur[j]=[np.nan if b is None else b/100,np.nan if k is None else k/100]; t=r["t0"]+60*a
                    if T and T[-1]==t: S[-1]=cur.copy(); V[-1]+=vol
                    else: T.append(t); S.append(cur.copy()); V.append(vol)
                o.t=np.array(T,"int64"); o.q=np.array(S) if S else np.zeros((0,n,2)); o.vol=np.array(V); out.append(o)
    return out
def fit_many(o,Q):
    """Q: looks x ranges x (bid, ask) -> mean, spread, sum of middles (deg F)"""
    b=np.nan_to_num(Q[:,:,0]); a=np.where(np.isfinite(Q[:,:,1]),Q[:,:,1],1.); m=np.where(a-b>.3,b+.02,(a+b)/2); s=m.sum(1); m=m/np.maximum(s,1e-9)[:,None]
    P=norm.cdf((o.edge[:,1][None]-GM[:,None])/GS[:,None])-norm.cdf((o.edge[:,0][None]-GM[:,None])/GS[:,None]); L=np.log(np.maximum(P,1e-4)).astype("f4"); mu=np.empty(len(m)); sd=np.empty(len(m))
    for i in range(0,len(m),400):
        X=m[i:i+400].astype("f4")@L.T; near=(X>=X.max(1,keepdims=True)-.003).astype("f4"); n=near.sum(1); mu[i:i+400]=near@GM.astype("f4")/n; sd[i:i+400]=near@GS.astype("f4")/n  # many are equally good once one range has it all: their middle
    bad=(s<.6)|(s>1.7); mu[bad]=np.nan; return mu,sd,s
def at(o,ts,lag=20):
    """state at every ts: index of the last change that was public lag seconds before, -1 none"""
    return np.searchsorted(o.t,np.asarray(ts)-lag,side="right")-1
CEN=lambda e:np.where(np.isinf(e[:,0]),e[:,1]-1,np.where(np.isinf(e[:,1]),e[:,0]+1,(e[:,0]+e[:,1])/2))
def fit_prior(o,Q,about,h,N=50.,wide=2.,zero=.25):
    """like fit_many, but leaning weakly (as much as 1/N of the prices' own weight) on a mean the other market believes in (deg F) and on the usual spread of the hour; a range without a bid
    counts a quarter of its offer (an offer of 1c on something impossible is no half cent of chance)"""
    b=np.nan_to_num(Q[:,:,0]); a=np.where(np.isfinite(Q[:,:,1]),Q[:,:,1],1.); m=np.where(a-b>.3,b+.02,np.where((b<.005)&(a<.06),a*zero,(a+b)/2)); s=m.sum(1); m=m/np.maximum(s,1e-9)[:,None]
    P=norm.cdf((o.edge[:,1][None]-GM[:,None])/GS[:,None])-norm.cdf((o.edge[:,0][None]-GM[:,None])/GS[:,None]); L=np.log(np.maximum(P,1e-4)).astype("f4"); mu=np.empty(len(m)); sd=np.empty(len(m)); s0=np.interp(h,[0,6,10,13,16],[1.9,1.7,1.3,.8,.5])
    for i in range(0,len(m),400):
        ab=np.where(np.isfinite(about[i:i+400]),about[i:i+400],0.); wt=np.isfinite(about[i:i+400])
        X=m[i:i+400].astype("f4")@L.T-(.5/N*(wt[:,None]*((GM[None]-ab[:,None])/wide)**2+(np.log(GS[None]/s0[i:i+400,None])/.5)**2)).astype("f4"); near=(X>=X.max(1,keepdims=True)-.003).astype("f4"); n=near.sum(1); mu[i:i+400]=near@GM.astype("f4")/n; sd[i:i+400]=near@GS.astype("f4")/n
    bad=(s<.6)|(s>1.7); mu[bad]=np.nan; return mu,sd,s
