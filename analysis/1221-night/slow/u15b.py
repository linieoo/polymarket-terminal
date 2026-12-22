import sys; sys.argv=["u15.py",".05"]; exec(open("u15.py").read().split("for m in (.04,.06):")[0])
print("--- does the market come to our price? change of the middle over h seconds on (our price - middle), all seconds, .1-.9")
for h in (5,30,60,300):
    x=[];y=[];s_=[]
    for s,yes,t,ask,bid,fv,dl,ed,run,left,S,win in R:
        if not yes: continue
        mid=(ask+bid)/2; k=np.searchsorted(t,t+h); ok=(k<len(t)); i=np.nonzero(ok)[0]; k=k[ok]; g=(mid[i]>.1)&(mid[i]<.9)&(t[k]-t[i]<=h+3)&(left[i]>1.5+h/60); i=i[g][::5]; k=k[g][::5]
        hd=np.array([dl[a]*np.log(S[b]/S[a]) for a,b in zip(i,k)]); x+=list(fv[i]-mid[i]); y+=list(mid[k]-mid[i]-hd); s_+=[s]*len(i)
    x=np.array(x); y=np.array(y); s_=np.array(s_); b=(x*y).sum()/(x*x).sum(); e=y-b*x; q=pd.DataFrame({"s":s_,"u":x*e}).groupby("s").u.sum(); print(h,"s: slope",round(b,3),"se",round(np.sqrt((q**2).sum())/(x*x).sum(),3),"n",len(x))
P=trades(.04,1,1,q0=.5,q1=.95); q=P.dropna(subset=["ask"]).copy(); q["d"]=pd.to_datetime(q.s,unit="s").dt.date; b=np.polyfit(q.hd,q.pnl,1)[0]; print("favourites 4c, cheap 1+ s, 1 s later:",len(q),"raw",c(q.pnl,q.s),"free",c(q.pnl-b*q.hd,q.s),"held",c(q.held,q.s),"b",round(b,2))
print(q.assign(free=q.pnl-b*q.hd).groupby("d")[["pnl","free","held"]].agg(["mean","size"]).round(3).to_string())
for lo,hi in ((.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,.96)):
    z=q[(q.ask>=lo)&(q.ask<hi)]; print(lo,hi,len(z),"free",c(z.pnl-b*z.hd,z.s) if len(z)>9 else "")
P=trades(.04,1,1,q0=.1,q1=.5); q=P.dropna(subset=["ask"]); print("underdogs:",len(q),"raw",c(q.pnl,q.s),"held",c(q.held,q.s))
