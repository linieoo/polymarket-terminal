"""for every station, day and decision hour: the extremes each model's newest run at that time gives (NaN when the run does not cover the day)"""
from base import *
from runs import AVAIL, SHORT
z=np.load("runs.npz"); A,rt,st=z["A"],z["t"],[str(s) for s in z["st"]]; O=pd.read_pickle("obsday.pkl"); O=O[O.n>=16]; ob={(a,b):(c/10,d/10) for a,b,c,d in zip(O.st,O.d,O.mx,O.mn)}
HS=(-36,-30,-24,-18,-12,-6,0)
def table(hours=HS,extra=0.):
    rows=[]; days=[dt.date(2026,10,1)+dt.timedelta(days=i) for i in range(88)]
    for si,s in enumerate(st):
        for d in days:
            if (s,d) not in ob: continue
            a,b=local_day(s,d)
            for h in hours:
                tau=a+h*3600; mx=np.full(len(SHORT),np.nan); mn=mx.copy(); age=mx.copy()
                for m in range(len(SHORT)):
                    i=np.searchsorted(rt,tau-(AVAIL[m]+extra)*3600,side="right")-1
                    while i>=0 and tau-rt[i]<48*3600:
                        j0,j1=(a-rt[i])//3600,(b-rt[i])//3600; x=A[i,m,si,max(j0,0):j1+1]
                        if j1<84 and len(x)>12 and np.isfinite(x).all(): mx[m]=x.max(); mn[m]=x.min(); age[m]=(tau-rt[i])/3600; break
                        i-=1
                rows.append((s,d,h,*ob[s,d],*mx,*mn,*age))
    return pd.DataFrame(rows,columns=["st","d","h","mx","mn"]+[f"mx_{m}" for m in SHORT]+[f"mn_{m}" for m in SHORT]+[f"age_{m}" for m in SHORT])
if __name__=="__main__":
    D=table(); D.to_pickle("daymix.pkl"); print(len(D)); print(D.groupby("h")[[f"age_{m}" for m in SHORT]].median().round(1).to_string()); print("share there:",D[[f"mx_{m}" for m in SHORT]].notna().mean().round(2).to_dict())
