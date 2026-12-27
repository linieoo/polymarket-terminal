import sys; sys.path.insert(0,"/home/user/lead")
from run3 import *
e=EV.set_index("ev")
def prep():
    G=S[(S.n>=5)&(S.tp>1)&(S.P>100)].copy(); G["size"]=G.groupby("w").usd.transform("median"); out=[]
    r=follow(G,T,5); x=S[["ev","mk","side","ts","w","usd","bought","n","tp","tr","P","U","done"]].drop_duplicates(["ev","mk","side","ts","w"]); r=r.merge(x,on=["ev","mk","side","ts","w"],how="left"); r["cat"]=r.ev.map(e.cat); r["left"]=(r.ev.map(e.done)-r.ts)/3600; r["roi"]=r.P/r.U
    # price just before (last trade of that side in the market, any direction converted to this side)
    t=T[T.ev.isin(r.ev.unique())][["ev","mk","side","ts","c"]]; t=pd.concat([t,t.assign(side=1-t.side,c=1-t.c)]).astype({"side":"int8"}); t["ts"]=t.ts.astype("float64"); t=t.sort_values("ts"); r["b4"]=r.ts-1.; r=r.sort_values("b4"); y=pd.merge_asof(r[["b4","ev","mk","side"]],t,left_on="b4",right_on="ts",by=["ev","mk","side"],direction="backward"); r["prev"]=y.c.to_numpy(); r["prevage"]=(r.b4.to_numpy()-y.ts.to_numpy())/3600
    return r
def tab(r,key,name):
    g=r.groupby(key,observed=True); q=r.groupby([key,"ev"],observed=True).pn.sum().groupby(level=0,observed=True).agg(["mean","std","count"]); h=r.ts>r.ts.median(); a=lambda d:100*d.groupby(key,observed=True).pn.sum()/d.groupby(key,observed=True).stake.sum()
    d=pd.DataFrame(dict(n=g.size(),questions=q["count"],they=100*g.own.sum()/g.stake.sum(),we=100*g.pn.sum()/g.stake.sum(),usd=g.pn.sum(),t=q["mean"]/q["std"]*q["count"]**.5,half1=a(r[~h]),half2=a(r[h]))); print("==",name); print(d.round(1).to_string())
if __name__=="__main__":
    r=prep(); r.to_pickle("/home/user/spec/r5.pkl"); print(len(r)); r=r[r.n>=10]
    tab(r,pd.cut(r.n,[9,15,20,35,60,100,1000]),"questions before"); tab(r,pd.cut(r.tp,[1,1.5,2,2.5,3,4,20]),"t of dollars"); tab(r,pd.cut(r.tr,[-9,0,1,2,3,4,20]),"t of returns"); tab(r,pd.cut(r.roi,[0,.03,.06,.1,.2,.4,9]),"earned on their money so far")
    g=r[(r.tp>2)&(r.n>=15)]; print("from here on t>2 and 15 questions:",len(g))
    tab(g,"bought","bought (1) or sold the other side (0)"); tab(g,pd.cut(g.usd,[0,50,100,200,500,1500,1e6]),"their trade $"); tab(g,pd.cut(g.c_f,[0,.1,.2,.35,.5,.65,.8,.9,.96]),"our price"); tab(g,pd.cut(g.left,[-1e5,1,6,24,48,96,168,400,1e6]),"hours left"); tab(g,"side","side 0 = Yes/first"); tab(g,pd.cut(g.c_f-g.c,[-1,-.05,-.01,.0,.01,.03,.06,.12,1]),"our price above theirs"); tab(g,pd.cut(g.c-g.prev,[-1,-.1,-.03,-.005,.005,.03,.1,1]),"their price above the last trade before"); tab(g,"cat","kind")
