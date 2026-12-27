import sys; sys.path.insert(0,"/home/user/lead")
from run14 import *
def second(Sg,wait=300,window=86400,delta=.03,gap=60,lo=.03,hi=.95,stake=20.,most=200.):
    """like fills(), but the first qualifying trade only tells us that there was such an offer: we buy with the next one at least GAP seconds later"""
    s=Sg.sort_values("ts"); ks=s.k.to_numpy(); L=np.searchsorted(kt,ks,"left"); H=np.searchsorted(kt,ks,"right"); at,ac,aw=s.ts.to_numpy("float64"),s.c.to_numpy(),s.w.to_numpy(); R=[]
    for i in range(len(s)):
        a=L[i]+np.searchsorted(tt[L[i]:H[i]],at[i]+wait,"left"); b=L[i]+np.searchsorted(tt[L[i]:H[i]],at[i]+window,"left")
        if a>=b: continue
        z=a+np.flatnonzero((tc[a:b]<=ac[i]+delta+1e-6)&(tw[a:b]!=aw[i])&(tc[a:b]>=lo)&(tc[a:b]<=hi))
        if len(z)<2: continue
        y=z[tt[z]>=tt[z[0]]+gap]
        if not len(y): continue
        st=min(stake,most*tc[y[0]]); R.append((i,tt[y[0]],tc[y[0]],tf[y[0]],st))
    r=s.iloc[[x[0] for x in R]].drop(columns=["c_f","fee_f","ts_f","stake","pn"]).copy(); r["ts_f"],r["c_f"],r["fee_f"],r["stake"]=[np.array([x[j] for x in R]) for j in (1,2,3,4)]; r["pn"]=r.stake*(r.won-r.c_f-r.fee_f)/r.c_f; r=counts(r,Sg); r=r[r.opp==0]; return r.sort_values("ts_f").drop_duplicates("k")
def sold(F,hours,target=9.):
    """sell at the first price sellers got after HOURS (or earlier once it is TARGET above our price); the question's end counts if it comes first"""
    en=F.ev.map(done).to_numpy(); kk=F.k.to_numpy(); L2=np.searchsorted(kt,kk^1,"left"); H2=np.searchsorted(kt,kk^1,"right"); t0=F.ts_f.to_numpy("float64"); pay=F.c_f.to_numpy(); won=F.won.to_numpy(); out=won.astype(float).copy(); when=en.copy(); fe=np.zeros(len(F)); rate=(F.fee_f/(F.c_f*(1-F.c_f))).to_numpy()
    for i in range(len(F)):
        a=L2[i]+np.searchsorted(tt[L2[i]:H2[i]],t0[i]+60,"left")
        if a>=H2[i]: continue
        bid=1-tc[a:H2[i]]; ok=np.flatnonzero((tt[a:H2[i]]>=t0[i]+3600*hours)|(bid>=pay[i]+target))
        if len(ok) and tt[a+ok[0]]<en[i]: out[i]=bid[ok[0]]; when[i]=tt[a+ok[0]]; fe[i]=rate[i]*out[i]*(1-out[i])
    r=F.copy(); r["pn"]=r.stake*(out-r.c_f-r.fee_f-fe)/r.c_f; r["when"]=when; return r
def one2(name,r):
    q=r.groupby("ev").pn.sum(); w=r.groupby(r.ts_f//(7*DAY)).pn.sum(); d=(r.ts_f.max()-r.ts_f.min())/DAY; cut=1789732800.; p=lambda x:100*x.pn.sum()/x.stake.sum(); a=np.r_[r.ts_f,r.when]; b=np.r_[r.stake,-r.stake]; o=np.argsort(a); a,b=a[o],np.cumsum(b[o]); bound=(b[:-1]*np.diff(a)).sum()/(a[-1]-a[0])
    print(f"  {name:30s} {len(r):5d} buys {p(r):+5.1f}% (early {p(r[r.ts_f<=cut]):+5.1f} late {p(r[r.ts_f>cut]):+5.1f}) ${r.pn.sum()/d:+6.1f} a day, t {q.mean()/q.std()*len(q)**.5:+.1f}/{w.mean()/w.std()*len(w)**.5:+.1f}, weeks up {(w>0).sum()}/{len(w)}, up {100*(r.pn>0).mean():.0f}%, held {((r.when-r.ts_f)/DAY).median():.1f} d, bound ${bound:.0f} (most {b.max():.0f}) = {100*r.pn.sum()/d/bound:.2f}% a day")
if __name__=="__main__":
    Sg=A0[(A0.skill>1.75)&(A0.ON>=10)&(A0.bought==1)]
    print("the next offer after the first one"); 
    for g in (10,60,300,1800): one(f"{g} s after the first",second(Sg,300,86400,.03,g))
    F=pd.read_pickle("/home/user/spec/F.pkl"); print("selling"); one2("hold",F.assign(when=F.ev.map(done)))
    for h in (1,3,6,12,24,48,96): one2(f"sold after {h} h",sold(F,h))
    for h,tg in ((24,.05),(48,.05),(96,.05),(9999,.05),(48,.1),(9999,.1),(9999,.2)): one2(f"after {h} h or {100*tg:.0f}c up",sold(F,h,tg))
