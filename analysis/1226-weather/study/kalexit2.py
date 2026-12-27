"""fresh moves on the recorded offers: hold to the end, or sell at the bid some time later?  kalexit2.py a c half edge [stations out]"""
import sys; A_=sys.argv; a1,c1,hl,e0=map(float,A_[1:5]); OUT=A_[5] if len(A_)>5 else "KLGA,KORD,KDAL"
sys.argv=["x","high","1",str(a1),str(c1),str(hl),OUT]; exec(open("kalpnl.py").read().split('if __name__=="__main__":')[0])
F=fair(1,a1,c1); ix={(e,t):i for i,(e,t) in enumerate(zip(X.ev.values,X.t.values))}; L=bets(F,e0,-14,13)
def show(L,nm):
    u=20*L.e/L.c; print(f"{nm:18s} hold: {100*L.e.mean():+5.1f}c  $ {u.sum():+6.0f}  sd of a bet ${u.std():.0f} | "+" | ".join(f"{n} min: {100*x.mean():+.1f}c $ {(20*x/L.c[x.index]).sum():+.0f} up {(x>0).mean():.0%} sd ${(20*x/L.c[x.index]).std():.0f}" for n in (15,30,60,120,240,480) for x in [L[f"x{n}"].dropna()]))
L=L.reset_index(drop=True)
for n in (15,30,60,120,240,480):
    v=[]
    for r in L.itertuples():
        i=ix.get((r.ev,r.t+60*n)); 
        if i is None: v.append(r.e); continue
        s=b[i,r.mk] if r.side=="Yes" else 1-a[i,r.mk]; v.append(s-fee(s)-r.c-fee(r.c) if np.isfinite(s) and s>.01 else r.e)
    L[f"x{n}"]=v
print("a c half edge",a1,c1,hl,e0,len(L),"bets"); show(L,"both"); show(L[L.side=="Yes"],"Yes"); show(L[L.side=="No"],"No")
