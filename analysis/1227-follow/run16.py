import sys; sys.path.insert(0,"/home/user/lead")
from run14 import *
F=pd.read_pickle("/home/user/spec/F.pkl"); F["end"]=F.ev.map(done); F["k2"]=F.k^1
kk=F.k.to_numpy(); L=np.searchsorted(kt,kk,"left"); H=np.searchsorted(kt,kk,"right"); L2=np.searchsorted(kt,kk^1,"left"); H2=np.searchsorted(kt,kk^1,"right"); t0=F.ts_f.to_numpy("float64"); en=F.end.to_numpy()
def at(hours):
    """price at which this side could be sold (what sellers got) and bought at the first trade after so many hours; the final result once the question is over"""
    b=np.full(len(F),np.nan); a=b.copy()
    for i in range(len(F)):
        t=t0[i]+3600*hours
        if t>=en[i]: b[i]=a[i]=F.won.iat[i]; continue
        j=L2[i]+np.searchsorted(tt[L2[i]:H2[i]],t,"left"); b[i]=1-tc[j] if j<H2[i] else F.won.iat[i]
        j=L[i]+np.searchsorted(tt[L[i]:H[i]],t,"left"); a[i]=tc[j] if j<H[i] else F.won.iat[i]
    return b,a
if __name__=="__main__":
    print("we paid",round(F.c_f.mean(),3),"end value",round(F.won.mean(),3)); short=(F.end-F.ts_f)/DAY; 
    for name,m in (("all",short>-1),("over in 0.5-3 days",(short>.5)&(short<=3)),("over in 3-7 days",(short>3)&(short<=7)),("over in 7-30 days",(short>7)&(short<=30)),("over in 30+ days",short>30)):
        G=F[m]; print("--",name,len(G),"paid",round(G.c_f.mean(),3),"end",round(G.won.mean(),3))
        for h in (.1,1,3,6,12,24,48,96,168,336):
            b,a=at(h); b,a=b[m.to_numpy()],a[m.to_numpy()]; live=(G.end-G.ts_f>3600*h).mean(); st=G.stake/G.c_f; print(f"   after {h:5.1f} h ({100*live:3.0f}% still open): sellers got {b.mean():.3f}, buyers paid {a.mean():.3f}, middle {(a.mean()+b.mean())/2:.3f} | result if sold then {100*(st*(b-G.c_f-2*G.fee_f)).sum()/G.stake.sum():+5.1f}%")
