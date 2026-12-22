import pickle,numpy as np,sys; sys.path.insert(0,"/tmp/gm"); from grd2 import E,H,FL
P=[pickle.load(open(f"/tmp/gm/g2_{a}.pkl","rb")) for a in range(4)]; XX,XY,YY,N=[sum(p[i] for p in P) for i in range(4)]
b=np.linalg.solve(XX+1e-9*np.eye(len(XX)),XY); print("N",N,"R2",dict(zip(H+["final"],((b*XY).sum(0)/YY).round(3)))); k=len(E)-1
print("age ms      ",*[f"{E[i]:>4d}-{E[i+1]:<4d}" for i in range(k)])
for h,nm in enumerate(H+["final"]): print(f"{nm!s:>6} Bin   ",*[f"{x:9.2f}" for x in b[:k,h]]); print("       Coin  ",*[f"{x:9.2f}" for x in b[k:2*k,h]]); print("       imb/flow/oldmid/model",*[f"{x:.2f}" for x in b[2*k:,h]])
np.save("/tmp/gm/beta2.npy",b)
