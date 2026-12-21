import csv,glob,sys,time,statistics as st
R=[]
for f in sorted(glob.glob(sys.argv[1])):
    R+=list(csv.DictReader(open(f)))
fl=lambda x:float(x) if x not in ("",None,"None") else None
SAFE={"s1","s2","s3","l1","l1b","l2","l3","a1fx","a1fxm","a1x"}
S=[r for r in R if r["bot"] in SAFE and fl(r["ask"]) and fl(r["ask"])>=0.80]
for r in S:
    for k in ("ask","secs_left","s10","s60","s300","dist","z","spot_lead","cl_gap","opp_ask","own_depth","opp_bid","imb","move30","margin_end"): r[k]=fl(r[k])
    r["won"]=int(r["won"]); r["flips"]=int(r["lead_flips"])
L=[r for r in S if not r["won"]]
print("safe buys",len(S),"losses",len(L),"loss rate %.1f%%"%(100*len(L)/len(S)))
print("\nlosses: time bot side ask secs z dist$ s300 s10/s300 move30 cl_gap margin_end flips")
for r in sorted(L,key=lambda r:int(r["ts"])):
    rat=r["s10"]/r["s300"] if r["s10"] and r["s300"] else None
    print(time.strftime("%m-%d %H:%M:%S",time.gmtime(int(r["ts"])/1000)),r["bot"],r["outcome"],r["ask"],r["secs_left"],r["z"],r["dist"],r["s300"] and "%.1e"%r["s300"],rat and round(rat,2),r["move30"],r["cl_gap"],r["margin_end"],r["flips"])
def cmp(name,f):
    w=[f(r) for r in S if r["won"] and f(r) is not None]; l=[f(r) for r in L if f(r) is not None]
    if w and l: print(f"{name:12s} wins med {st.median(w):9.3g} p10 {sorted(w)[len(w)//10]:9.3g} | losses med {st.median(l):9.3g} p10 {sorted(l)[len(l)//10]:9.3g}  n {len(w)}/{len(l)}")
print("\nfeature: wins vs losses")
for k in ("ask","secs_left","z","dist","s300","move30","cl_gap","own_depth","opp_bid","imb","flips"): cmp(k,lambda r,k=k:r[k])
cmp("s10/s300",lambda r:r["s10"]/r["s300"] if r["s10"] and r["s300"] else None)
cmp("s60/s300",lambda r:r["s60"]/r["s300"] if r["s60"] and r["s300"] else None)
