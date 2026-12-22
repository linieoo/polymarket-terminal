"""Table of calmfee.pkl: $/day before and since 21 Nov, with the fee charged in the old tests (1 %) and the real one (7 % before)."""
import pickle, numpy as np, pandas as pd
Z=pickle.load(open('/home/user/audit/slow/calmfee.pkl','rb')); print(len(Z),'parts of 20'); C=pd.Timestamp('2026-11-21')
ks=sorted({k for _,k in Z})
for n in ('v17','v19','v22','v25','v28'):
    for t in ('first','late','against','hardest'):
        L=[]
        for r0 in (.01,.07):
            D=sum(z[n,t,r0][0] for z in Z.values()); a=D[D.index<C]; b=D[D.index>=C]; m1=sum(z[n,t,r0][2] for z in Z.values()); m=sum(z[n,t,r0][3] for z in Z.values()); L.append((D,a,b,m1,m))
        (D0,a0,b0,m1,m),(D,a,b,_,mm)=L; e=lambda x:1.96*x.std()/len(x)**.5
        print(f"{n} {t:8s} | old: {D0.mean():+5.0f}/day of 95 | fee 7% until 20 Nov: {a.mean():+5.0f} (was {a0.mean():+5.0f}) ±{e(a):3.0f}, {100*a.sum()/max(mm-m1,1):+.1f}% | since 21 Nov ({len(b)} days): {b.mean():+5.0f} ±{e(b):3.0f}, t {b.mean()/b.std()*len(b)**.5:4.1f}, {100*b.sum()/m1:+.1f}% of ${m1/len(b):.0f}/day, days up {(b>0).mean():.0%}, worst {b.min():.0f} | " + ' '.join(f"{k[:9]} {sum(z[n,t,.01][0][C:].mean() for q,z in Z.items() if q[1]==k):+.0f}" for k in ks))
