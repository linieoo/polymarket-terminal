from base import *
X=pd.read_pickle("intrap.pkl"); L=[]
a0={}
for s,d in X[["st","d"]].drop_duplicates().itertuples(index=False): a0[s,d]=local_day(s,d)[0]
X["a"]=[a0[s,d] for s,d in zip(X.st,X.d)]; X["tau"]=X.a+X.h*3600
for k,m in (("high","M"),("lowe","m")):
    x=X[X["mu_"+k].notna()]; M=x[m].where(x[m].abs()<90); L.append(pd.DataFrame(dict(st=x.st,d=x.d,h=x.h,tau=x.tau,a=x.a,kind=k,mu=x["mu_"+k],sd=x["sg_"+k],sh=0.,fa=1.,M=M,y=x.yx if k=="high" else x.yn,D=x.dx if k=="high" else x.dn)))
D=pd.concat(L,ignore_index=True); D.to_pickle("dayold.pkl"); print(len(D),D.d.min(),D.d.max())
