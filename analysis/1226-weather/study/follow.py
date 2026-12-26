from base import *
from sim2 import quotes
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T["cost"]=(T.c*T["size"]).astype(float); T["edge"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float)
def skill(T,a,b,cmin=.03,cmax=.97):
    """what each wallet's bets earned per share against their price, a wallet-day counted once: t value over days"""
    x=T[(T.date>=a)&(T.date<=b)&(T.c>cmin)&(T.c<cmax)&(T.cost>=2)]; k=x.groupby(["wallet","ev","mk","bet"]).agg(c=("c","mean"),won=("won","first"),cost=("cost","sum"),date=("date","first"),h=("h","mean")).reset_index(); k["r"]=(k.won-k.c)*np.minimum(k.cost,100)/k.c; k["u"]=np.minimum(k.cost,100)
    d=k.groupby(["wallet","date"]).agg(r=("r","sum"),u=("u","sum"),n=("r","size")).reset_index(); g=d.groupby("wallet"); s=pd.DataFrame(dict(days=g.size(),n=g.n.sum(),r=g.r.sum(),u=g.u.sum(),t=g.r.mean()/g.r.std()*np.sqrt(g.size()))); s["roi"]=100*s.r/s.u; return s
def follow(good,a,b,delay,book=True,over=.02,cmin=.05,cmax=.9):
    x=T[(T.wallet.isin(good))&(T.date>=a)&(T.date<=b)&(T.c>cmin)&(T.c<cmax)&(T.cost>=2)].sort_values("ts"); x=x.drop_duplicates(["ev","mk","bet"])          # the first of them who wants this side
    bd,ak,ok=quotes(x.ev.values,x.ts.values+delay); r=np.arange(len(x)); m=x.mk.values; y=x.bet.values==1; c=np.where(y,ak[r,m],1-bd[r,m]); x=x.assign(px=c,ok=ok[r,m]); x=x[x.ok&(x.px>.02)&(x.px<.97)]; x["pnl"]=x.won-x.px-.01*x.px*(1-x.px); z=x[x.px<=x.c+over]; return x,z
if __name__=="__main__":
    a0,a1=dt.date(2026,10,31),dt.date(2026,12,17); S=skill(T,a0,a1); print(len(S),"wallets"); 
    # does skill last? first half -> second half
    A=skill(T,a0,dt.date(2026,11,24)); C=skill(T,dt.date(2026,11,25),a1); J=A.join(C,lsuffix="1",rsuffix="2",how="inner"); J=J[(J.days1>=8)&(J.days2>=5)]; print("wallets in both halves:",len(J)); 
    for lo,hi in ((-99,-2),(-2,-1),(-1,0),(0,1),(1,2),(2,3),(3,99)):
        q=J[(J.t1>lo)&(J.t1<=hi)]; print(f"t in the first half {lo}..{hi}: {len(q)} wallets, second half: return {100*q.r2.sum()/q.u2.sum():+.1f}%, median t {q.t2.median():+.2f}, share up {(q.r2>0).mean():.2f}")
    for tmin,roi in ((2,3),(2.5,4),(3,4),(3,8),(4,4)):
        good=set(S[(S.days>=10)&(S.t>=tmin)&(S.roi>=roi)].index)
        for delay in (60,300):
            x,z=follow(good,dt.date(2026,12,18),dt.date(2026,12,26),delay); f=lambda q:f"n {len(q)} paid {q.px.mean():.2f} {100*q.pnl.mean():+.1f}c (se {100*q.pnl.std()/max(1,len(q))**.5:.1f}) = {100*(q.pnl/q.px).mean():+.1f}% each"; h=z[z.kind=="high"]; l=z[z.kind=="lowe"]
            print(f"t>={tmin} roi>={roi}: {len(good)} wallets, {delay}s later | any price: {f(x)} | up to 2c above theirs: {f(z)} | high {f(h)} | low {f(l)} | their own price {100*(z.won-z.c).mean():+.1f}c, days up {(z.groupby('date').pnl.sum()>0).sum()}/9")
