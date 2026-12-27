import sys; sys.path.insert(0,"/home/user/lead")
from run14 import *
x=EV.set_index("ev"); print("closed time missing:",int(x.closed.isna().sum()),"of",len(x),"| closed before the last trade:",int((x.closed<T.groupby("ev").ts.max()-3600).sum()),"| end after 26 Dec:",int((x.end>pd.Timestamp("2026-12-26").timestamp()).sum()))
now=pd.Timestamp("2026-12-26").timestamp(); Sg=A0[(A0.skill>1.75)&(A0.ON>=10)&(A0.bought==1)]; F=fills(Sg,300,86400); one("base",F)
late=F.ev.map(x.end)>now; one("only questions due before 26 Dec",F[~late]); one("questions due later, closed early",F[late])
early=(F.ev.map(x.closed)<F.ev.map(x.end)-2*DAY); one("closed 2+ days before their date",F[early&~late]); one("closed around or after their date",F[~early&~late])
one("without offers 10c+ cheaper",F[F.c_f>F.c-.1]); one("without offers 5c+ cheaper",F[F.c_f>F.c-.05])
g=F.groupby("w").pn.agg(["sum","count"]).sort_values("sum",ascending=False); print("wallets behind it",len(g),"| up",int((g["sum"]>0).sum()),"| best five made",g["sum"].head(5).round().tolist(),"worst five",g["sum"].tail(5).round().tolist()); one("without the five best wallets",F[~F.w.isin(g.index[:5])]); one("without the 20 best",F[~F.w.isin(g.index[:20])])
q=F.groupby("ev").pn.sum().sort_values(); one("without the 20 best questions",F[~F.ev.isin(q.index[-20:])])
F["m"]=pd.to_datetime(F.ts_f,unit="s").dt.strftime("%Y-%m"); print(F.groupby("m").agg(n=("pn","size"),st=("stake","sum"),pn=("pn","sum")).assign(pct=lambda d:100*d.pn/d.st).round(1).T.to_string())
F["left"]=(F.ev.map(x.end)-F.ts_f)/DAY
for a,b in ((-99,0),(0,1),(1,3),(3,7),(7,14),(14,30),(30,90),(90,999)): one(f"due in {a} to {b} days",F[(F.left>a)&(F.left<=b)&~late])
F.to_pickle("/home/user/spec/F.pkl")
