"""The both-sides version with an early sale: ages of the Bitcoin price 0-5 s, slower sale, edges, price limits"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from multi import OLD,NEW,buys
from hexit4 import ev; import vexit
B=dict(gap=300,nmax=5,l0=4,l1=50)
if __name__=="__main__":
    for nm,k in {"dog .15-.5 5c":dict(q0=.15,q1=.499,m=.05),"dog .15-.5 7c":dict(q0=.15,q1=.499,m=.07),"dog .3-.5 5c":dict(q0=.3,q1=.499,m=.05),"dog .05-.3 5c":dict(q0=.05,q1=.3,m=.05),"both .15-.98 5c":dict(q0=.15,q1=.98,m=.05),"both .3-.9 5c":dict(q0=.3,q1=.9,m=.05)}.items():
        for ages,nx in (((1,),2),((3,),2),((4,),2),((3,),10)):
            print(f"{nm:18s} price {[0,1,2,3,5][ages[0]]} s old, sale {nx:2d} s later  OLD",ev([vexit.sell(OLD[i],buys(OLD[i],**{**B,**k}),0.,nxt=nx,minl=1.) for i in ages]),"| NEW",ev([vexit.sell(NEW[i],buys(NEW[i],**{**B,**k}),0.,nxt=nx,minl=1.) for i in ages]),flush=True)
