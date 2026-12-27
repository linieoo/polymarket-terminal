"""the first hours of a market (two days ahead), pooled chances on real offers: by day, side, edge, a later fill.  early.py kind h0 h1"""
import sys,io,contextlib
kind_,H0,H1=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); sys.argv=["x",kind_]
with contextlib.redirect_stdout(io.StringIO()): exec(open("lowmoney.py").read().split('if __name__')[0])
h0,h1=H0,H1; b5,a5,_=sim2.quotes(D.ev.values,(D.tau.values+660).astype("int64")); b5=np.nan_to_num(b5); a5=np.where(np.isfinite(a5),a5,1.)
def bets5(p,e,sides=(1,0),lo=.02,hi=.96,cap=.02):
    g0=((D.h>=h0)&(D.h<h1)).values; L=[]
    for yes in sides:
        c=a if yes else 1-b; c5=a5 if yes else 1-b5; pr=p if yes else 1-p; g=(pr-c-fee(c)>=e)&(c>lo)&(c<hi)&g0[:,None]&(c5<=c+cap); i,j=np.where(g); L.append(pd.DataFrame(dict(ev=D.ev.values[i],mk=j,yes=yes,h=D.h.values[i],c=c5[g],p=pr[g],won=(W[i]==j)==bool(yes),d=d[i],st=D.st.values[i])))
    L=pd.concat(L).sort_values("h",kind="stable").drop_duplicates(["ev","mk","yes"]); L["e"]=L.won-L.c-fee(L.c); L["r"]=L.e/L.c; return L
for k in ("bid+ask/4+ours","apart","ours alone"):
    for e in (.03,.05,.08,.12): print(f"{kind_} {h0}..{h1} {k:15s} {e:.2f} | {say(bets(P[k],e,h0,h1))} | ten minutes later {say(bets5(P[k],e))} | Yes {say(bets(P[k],e,h0,h1,(1,)))} | No {say(bets(P[k],e,h0,h1,(0,)))}")
L=bets5(P["bid+ask/4+ours"],.05); print(L.groupby("d").agg(n=("e","size"),c=("c","mean"),won=("won","mean"),cents=("e","sum")).round(2).T.to_string()); S=L.groupby("st").agg(n=("e","size"),cents=("e","sum")); print(S.sort_values("cents").round(2).T.to_string()); print(L.groupby(pd.cut(L.h,[-37,-34,-31,-28,-24])).agg(n=("e","size"),c=("c","mean"),won=("won","mean"),e=("e","mean")).round(3).T.to_string()); print(L.groupby(pd.cut(L.c,[0,.1,.2,.4,.6,.8,1])).agg(n=("e","size"),c=("c","mean"),p=("p","mean"),won=("won","mean"),e=("e","mean")).round(3).T.to_string())
