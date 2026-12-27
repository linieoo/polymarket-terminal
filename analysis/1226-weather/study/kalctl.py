"""controls for the Kalshi test on real trades: the same rule with Polymarket's own middle price up to an hour old, and with Kalshi's opinion of the day before (nonsense), Kalshi one and two hours late"""
import sys; sys.argv=["x","high","day_kal2.pkl","0","KORD,KLGA"]
exec(open("kaltape.py").read().split("def line(")[0].replace("sys.argv=[\"x\"]","sys.argv=['x']"))
q=mids(D.ev.values,D.tau.values.astype("int64")); s=q.sum(1); QM=np.where((np.isfinite(s)&(s>.8)&(s<1.4))[:,None],q/s[:,None],np.nan)
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996))); sg=lambda x:1/(1+np.exp(-x))
def test(P,nm,wp):
    """P: chances n x 11 at the row's hour; wp: weight of the traded price itself"""
    py=P[T.row.values,T.mk.values]; p=np.where(T.bet==1,py,1-py); p=sg(wp*lo(T.c)+(1-wp)*lo(p)); g=p-T.c-fee(T.c); out=[]
    for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13)):
        for side in (1,0):
            x=T[(T.h>=h0)&(T.h<h1)&(T.bet==side)&(g>=.05)&np.isfinite(p)].drop_duplicates(["ev","mk","bet"]); 
            if len(x)<25: out.append("      -      "); continue
            q_=x.groupby("date").e.sum(); se=np.sqrt((q_**2).sum())/len(x); out.append(f"{100*x.e.mean():+5.1f}c({x.e.mean()/se:+.1f},{len(x):4d})")
    print(f"{nm:44s} "+" ".join(out))
print("edge 5c+; columns: Yes, No for hours -14..-6, -6..0, 0..5, 5..9, 9..13"); 
for wp in (0.,.5):
    test(PM,f"Kalshi, own price x{wp}",wp); test(QM,f"Polymarket an hour ago, own price x{wp}",wp)
    # Kalshi late: chances of the row 1, 2, 4 hours before (with the reports' extreme of now)
    for lag in (1,2,4):
        k=[key.get((e,h-lag),-1) for e,h in zip(D.ev.values,D.h.values)]; k=np.array(k); X=D.copy(); X["mu"]=np.where(k>=0,D.mu.values[k],np.nan); X["sd"]=np.where(k>=0,D.sd.values[k],np.nan); test(chances(X),f"Kalshi {lag} h late, own price x{wp}",wp)
