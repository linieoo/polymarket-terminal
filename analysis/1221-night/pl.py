"""Live paper results per bot from the pushed rows (realised, markets settled): pl.py [run ...]"""
import gzip,json,glob,sys,collections,os
D="/home/user/audit/d/live"; runs=sys.argv[1:] or [os.path.basename(f)[5:-9] for f in sorted(glob.glob(D+"/live-2026*.jsonl.gz")) if "health" not in f]
tot=collections.defaultdict(lambda:[0.,0.,0,0,0]); per=collections.defaultdict(lambda:collections.defaultdict(float))
for run in runs:
    fills=collections.defaultdict(lambda:[0.,0.,0,0.]); st={}; t0=None
    for l in gzip.open(f"{D}/live-{run}.jsonl.gz","rt"):
        r=json.loads(l); t0=t0 or r["ts"]; t1=r["ts"]
        if r["type"]=="fill":
            k=(r["bot_id"],r["asset"]); f=fills[k]; usd=r["price_u"]*r["size_u"]/1e12; s=1 if r["side"]=="BUY" else -1; f[0]-=s*usd; f[1]+=s*r["size_u"]/1e6; f[2]+=1; fee=float(r.get("fee_u",0) or 0)/1e6 or float(r.get("fee",0) or 0); f[3]+=fee
        elif r["type"]=="settlement": st[(r["bot_id"],r["asset"])]=(r["winner"],float(r["payout"]))
    print(run,"hours",round((t1-t0)/3.6e6,2))
    for (b,a),f in fills.items():
        if (b,a) not in st: tot[b][4]+=1; continue
        w,p=st[(b,a)]; pnl=f[0]+p-f[3]; tot[b][0]+=pnl; tot[b][1]+=-f[0]; tot[b][2]+=1; tot[b][3]+=pnl<0; per[b][run]+=pnl
for b,v in sorted(tot.items(),key=lambda x:-x[1][0]): print(f"{b:6s} {v[0]:+8.2f} on ${v[1]:7.0f} net, {v[2]} positions, {v[3]} lost, open {v[4]}  "+" ".join(f"{r[9:]}:{x:+.0f}" for r,x in per[b].items()))
