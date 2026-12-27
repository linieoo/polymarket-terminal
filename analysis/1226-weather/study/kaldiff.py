"""fills of the replay with the bots' real code against the study's bets on the same recorded offers.  kaldiff.py FOLDER"""
import sys; F=sys.argv[1]; sys.argv=["x","high",".5","KLGA,KORD"]
from kalmoney import *
A=pd.read_pickle(F+"/fills.pkl"); A["side"]=np.where(A.yes==1,"Yes","No"); A=A[["ev","mk","side","st","d","c","n","fair","h","e"]].rename(columns=dict(c="c1",fair="p1",h="h1",e="e1"))
L=table(0); L=L[(L.h>=-14)&(L.h<13)&(L.g>=.04)].drop_duplicates(["ev","mk","side"])[["ev","mk","side","st","d","h","c","p","e"]]
M=A.merge(L,on=["ev","mk","side"],how="outer",indicator=True,suffixes=("","_s"))
for k,g in M.groupby("_merge",observed=True): print(k,len(g),"replay %.1fc"%(100*g.e1.mean()) if g.e1.notna().any() else "","study %.1fc"%(100*g.e.mean()) if g.e.notna().any() else "")
b=M[M._merge=="both"]; print("both: price replay %.3f study %.3f, said %.3f %.3f, hour later in replay: median %.2f, share more than .1 h later %.2f"%(b.c1.mean(),b.c.mean(),b.p1.mean(),b.p.mean(),(b.h1-b.h).median(),((b.h1-b.h)>.1).mean()))
x=M[M._merge=="right_only"]; print("only study:\n",x.assign(st=x.st_s,d=x.d_s)[["st","d","side","mk","h","c","p","e"]].sort_values(["d","st"]).to_string(index=False)[:3800])
y=M[M._merge=="left_only"]; print("only replay:\n",y[["st","d","side","mk","h1","c1","p1","e1"]].sort_values(["d","st"]).to_string(index=False)[:2500])
