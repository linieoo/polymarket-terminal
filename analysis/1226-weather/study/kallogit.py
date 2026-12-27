"""does the gap to Kalshi foresee the end of real trades beyond their price?  won ~ logit(price) + gamma x (logit Kalshi - logit price), trades of one range and hour count as one, errors by day.
kallogit.py kind [stations out] [table kaltape2 (minute) or hourly]"""
import sys; A_=sys.argv; KIND=A_[1]; OUT=A_[2] if len(A_)>2 else "-"; TAB=A_[3] if len(A_)>3 else "hourly"
if TAB=="hourly":
    sys.argv=["x",KIND,"day_kal2.pkl","0",OUT]; exec(open("kaltape.py").read().split("def line(")[0].replace('sys.argv=["x"]',"sys.argv=['x']")); T["k"]=T.p
else:
    sys.argv=["x",KIND,".5",OUT]; exec(open("kaltape2.py").read().split("def line(")[0].replace('sys.argv=["x"]',"sys.argv=['x']"))
import numpy as np,pandas as pd
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996)))
T=T[T.k.notna()].copy(); T["y"]=np.where(T.bet==1,T.won,1-T.won); T["pc"]=np.where(T.bet==1,T.c,1-T.c); T["pk"]=np.where(T.bet==1,T.k,1-T.k); T["hh"]=np.floor(T.h)
G=T.groupby(["ev","mk","hh"]).agg(y=("y","first"),pc=("pc","mean"),pk=("pk","mean"),h=("h","mean"),date=("date","first")).reset_index()
def logit(y,F,cl):
    b=np.zeros(F.shape[1])
    for _ in range(30): p=1/(1+np.exp(-F@b)); H=F.T@(F*(p*(1-p))[:,None]); st=np.linalg.solve(H,F.T@(y-p)); b+=st
    p=1/(1+np.exp(-F@b)); s=F*(y-p)[:,None]; S=np.zeros_like(H)
    for c in np.unique(cl): z=s[cl==c].sum(0); S+=np.outer(z,z)
    V=np.linalg.inv(H)@S@np.linalg.inv(H); return b,np.sqrt(np.diag(V))
print(KIND,TAB,"without",OUT,G.ev.nunique(),"markets")
P_=pd.to_datetime(G.date)
for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17),(-14,13)):
    line=f"hours {h0:3d}..{h1:3d}: "
    for nm,m in (("all days",P_>="2026-10-01"),("to 9 Nov",P_<"2026-11-10"),("10-27 Nov",(P_>="2026-11-10")&(P_<"2026-11-28")),("28 Nov-16 Dec",(P_>="2026-11-28")&(P_<"2026-12-17")),("since",P_>="2026-12-17")):
        g=G[(G.h>=h0)&(G.h<h1)&m&(G.pc>.02)&(G.pc<.98)]
        if len(g)<150: line+=f"| {nm}: -"; continue
        F=np.column_stack([np.ones(len(g)),lo(g.pc.values),lo(g.pk.values)-lo(g.pc.values)]); b,se=logit(g.y.values,F,pd.factorize(g.date)[0]); line+=f"| {nm}: price {b[1]:.2f} gap {b[2]:+.2f} (t {b[2]/se[2]:+.1f}) "
    print(line)
