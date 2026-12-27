import numpy as np
from scipy.optimize import minimize
L=lambda x:np.log(np.maximum(x,1e-4))
def soft(X,x): a=sum(c*z for c,z in zip(x,X)); a=a-a.max(1,keepdims=True); p=np.exp(a); return p/p.sum(1,keepdims=True)
def fit3(X,w):
    """weights of the log chances; Newton on the multinomial likelihood with a light pull to (0.2, 1, 0)"""
    Z=np.stack(X,2).astype(float); r=np.arange(len(w)); x0=np.array([.2,1.,0.])[:len(X)]; x=x0.copy(); lam=30.*np.eye(len(x))
    for _ in range(25):
        a=Z@x; a-=a.max(1,keepdims=True); p=np.exp(a); p/=p.sum(1,keepdims=True); m=(p[:,:,None]*Z).sum(1); g=(Z[r,w]-m).sum(0)-lam@(x-x0); H=np.einsum("ij,ijk,ijl->kl",p,Z,Z)-m.T@m+lam; d=np.linalg.solve(H,g); x=x+d
        if np.abs(d).max()<1e-4: break
    return x
