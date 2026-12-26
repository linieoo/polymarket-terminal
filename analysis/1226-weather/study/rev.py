from base import *
from scipy.optimize import minimize
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
T=pd.read_pickle("tape.pkl"); T["wallet"]=T.wallet.astype(str); lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)))
for w in sys.argv[1:]:
    x=T[T.wallet==w]; 
    if len(x)<60: print(w,len(x)); continue
    X=np.column_stack([np.ones(len(x)),lg(x.c.values),lg(x.pm.values)]); y=x.won.values.astype(float); nl=lambda b:np.logaddexp(0,-(2*y-1)*(X@b)).mean(); a=minimize(nl,[0,1,0]).x; base=minimize(lambda b:nl([b[0],b[1],0]),[0,1]).x
    print(w,"n",len(x),"paid %.2f, our chance %.2f, won %.2f"%(x.c.mean(),x.pm.mean(),x.won.mean()),"| fit: const %.2f price %.2f ours %.2f, gain in log lik %.1f"%(*a,len(x)*(nl([base[0],base[1],0])-nl(a))),"| our edge >0: n %d %.1fc, <0: n %d %.1fc"%((x.g>0).sum(),100*x.pnl[x.g>0].mean(),(x.g<=0).sum(),100*x.pnl[x.g<=0].mean()))
