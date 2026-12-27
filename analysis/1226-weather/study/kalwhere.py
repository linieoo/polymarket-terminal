"""where the money of the Kalshi rule comes from: price, airport, hour, how long the gap has been there.  kalwhere.py kind side(1|0) edge [w] [stations out] [h0,h1]"""
import sys; A_=sys.argv; KIND,SIDE,E0=A_[1],int(A_[2]),float(A_[3]); W_=A_[4] if len(A_)>4 else ".5"; OUT_=A_[5] if len(A_)>5 else "KLGA,KORD"; HR=[float(x) for x in (A_[6] if len(A_)>6 else "-14,13").split(",")]
sys.argv=["x",KIND,W_,OUT_]; exec(open("kaltape2.py").read().split('if __name__=="__main__":')[0].replace('sys.argv=["x"]',"sys.argv=['x']"))
G=T[(T.h>=HR[0])&(T.h<HR[1])&(T.g>=E0)&(T.bet==SIDE)].drop_duplicates(["ev","mk"]).copy(); G["st"]=G.ev.map(meta.st); print(KIND,"Yes" if SIDE else "No","edge",E0,"w",W_); line(G,"all")
print("by price paid"); [line(x,str(k)) for k,x in G.groupby(pd.cut(G.c,[.02,.06,.12,.2,.3,.45,.65,.97]),observed=True)]
print("by gap"); [line(x,str(k)) for k,x in G.groupby(pd.cut(G.g,[0,.04,.055,.075,.1,.15,.6]),observed=True)]
print("by hour"); [line(x,str(k)) for k,x in G.groupby(pd.cut(G.h,[-14.1,-11,-8,-5,-2,1,4,7,10,13]),observed=True)]
print("by airport"); [line(x,k) for k,x in G.groupby("st")]
