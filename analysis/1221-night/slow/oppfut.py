"""The hardest past-trade test (against the last trader, spreads of the live books, at once or 2 s late) with SHARE of the futures' lead in our price; since 18 November, tables from pastfut.py"""
import calm2, oppreal as r, json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
CO=("btc","eth","sol")
def go(a):
    n,l,be,k,c=a; o=json.loads("{%s,%s}"%(r.R,r.S[n])); o.update(only=k,opp=r.SP[k][c],late=l,lag="f",fut=be); D,put,nb,_,_=calm2.one((c,o)); return D,put,nb
if __name__=="__main__":
    J=[(n,l,be,k,c) for n in r.S for l in (0,1) for be in (0.,.5,1.) for k in r.SP for c in CO]
    with ProcessPoolExecutor(4) as ex: Z=dict(zip(J,ex.map(go,J,chunksize=8)))
    for n in r.S:
        for l in (0,1):
            o=[]
            for be in (0.,.5,1.):
                D=sum(Z[n,l,be,k,c][0] for k in r.SP for c in CO)["2026-11-18":]; put=sum(Z[n,l,be,k,c][1] for k in r.SP for c in CO); o.append(f"{D.mean():+6.1f} ({D.std():3.0f}) = {100*D.sum()/put:+5.1f}%")
            print(n,"late " if l else "first"," | ".join(o),flush=True)
