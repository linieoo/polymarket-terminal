"""where the No bets on highs earn: price, region, week, how the forecast stands to the range.  gwhere.py FILE side h0 h1 edge"""
from gcomp import *
T=pd.read_pickle(ARG[1]); nm=ARG[2]; h0,h1,e=int(ARG[3]),int(ARG[4]),float(ARG[5]); k=ARG[6] if len(ARG)>6 else "high"; g=T[(T.kind==k)&(T.bet==int(nm=="Yes"))&(T.h>=h0)&(T.h<h1)&(T.g>=e)].drop_duplicates(["t","ev","mk"]).copy(); st_=meta.st.reindex(g.ev).values; g["st"]=st_; s0=g.st.astype(str).str[0]; g["reg"]=np.select([g.st.isin(["KATL","KAUS","KDEN","KHOU","KLAX","KMIA","KSEA","KSFO","KLGA","KORD","KDAL"]),s0=="E",s0=="L",s0.isin(["Z","R"]),s0.isin(["V","O","W"])],["US","N Europe","S Europe/TR/IL","China/Japan/Korea","S/SE Asia"],"other"); g["week"]=pd.to_datetime(g.date).dt.to_period("W").astype(str).str[5:10]
def tab(col,vals=None):
    print(f"{col:26s}| {'tape old':>16s} | {'assumed old':>16s} | {'tape new':>16s} | {'books new':>16s}")
    for v in (vals or sorted(g[col].unique())):
        x=g[g[col]==v]; L=[cell(x[(x.t=="tape")&(x.date<CUT)]),cell(x[x.t=="assumed"]),cell(x[(x.t=="tape")&(x.date>=CUT)]),cell(x[x.t=="books"])]
        if any(y.strip() for y in L): print(f"{str(v):26s}| "+" | ".join(L))
g["price"]=pd.cut(g.c,[0,.1,.2,.35,.5,.65,.8,.9,1]).astype(str); tab("price"); tab("reg"); tab("week")
