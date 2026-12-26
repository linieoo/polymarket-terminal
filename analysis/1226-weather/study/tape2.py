from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
T=pd.read_pickle("tape.pkl"); T["usd"]=np.minimum(T.cost,50); T["ret"]=T.pnl/T.c*T.usd
def tab(x,by):
    g=x.groupby(by,observed=True).agg(n=("c","size"),ev=("ev","nunique"),c=("c","mean"),pm=("pm","mean"),won=("won","mean"),net_c=("pnl",lambda v:100*v.mean()),usd=("usd","sum"),ret=("ret","sum")); g["roi%"]=100*g.ret/g.usd; return g.round(3)
b=[-1,-.3,-.2,-.12,-.07,-.03,0,.03,.07,.12,.2,.3,1]
for kd in ("high","lowe"):
    for a,z in ((-29,-12),(-12,-5),(-5,0),(0,6),(6,9),(9,11),(11,13),(13,15),(15,23)):
        x=T[(T.kind==kd)&(T.h>=a)&(T.h<z)]; 
        if len(x)<500: continue
        print("\n",kd,"hours",a,"to",z); print(tab(x,pd.cut(x.g,b))[["n","ev","c","pm","won","net_c","roi%"]].T.to_string())
