import pickle,numpy as np,sys; sys.path.insert(0,"/tmp/gm"); from grd import E,H
P=[pickle.load(open(f"/tmp/gm/grd_{a}.pkl","rb")) for a in range(4)]; XX,XY,YY,N=[sum(p[i] for p in P) for i in range(4)]
b=np.linalg.solve(XX+1e-9*np.eye(len(XX)),XY); r2=(b*XY).sum(0)/YY; print("N",N,"R2 by horizon",dict(zip(H,r2.round(4))))
k=len(E)-1; print("age ms    ",*[f"{E[i]:>4d}-{E[i+1]:<4d}" for i in range(k)])
for h in range(len(H)): print(f"h {H[h]:4d} Bin ",*[f"{x:9.2f}" for x in b[:k,h]]); print(f"       Coin ",*[f"{x:9.2f}" for x in b[k:2*k,h]],f"| imbalance {b[-1,h]:.3f}c per unit")
np.save("/tmp/gm/beta.npy",b)
