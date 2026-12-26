from fresh import *
O=pd.read_pickle("obsday.pkl"); ob={(a,b):(c/10,d/10,n) for a,b,c,d,n in zip(O.st,O.d,O.mx,O.mn,O.n)}
for k in ("mx","mn"):
    for h in (-30,-24,-12,0,6):
        X=[];y=[];s=[]
        for d in [dt.date(2026,12,18)+dt.timedelta(days=i) for i in range(9)]:
            for st in TZ:
                if (st,d) not in ob or ob[st,d][2]<16: continue
                a,b=local_day(st,d); f=fresh(st,d,k,a+h*3600)
                if f is None: continue
                X.append(f); y.append(ob[st,d][0 if k=="mx" else 1]); s.append(st)
        X=np.array(X); y=np.array(y); e=y[:,None]-X; m=X@W0[k]
        print(k,h,len(y),"MAE by model",np.abs(e).mean(0).round(2),"bias",e.mean(0).round(2),"| mix MAE %.3f bias %.2f rmse %.2f"%(np.abs(y-m).mean(),(y-m).mean(),np.sqrt(((y-m)**2).mean())))
        if h==-12:
            r=pd.Series(y-m).groupby(pd.Series(s)).agg(["mean","std","count"]); print(r.sort_values("mean").round(2).T.to_string())
