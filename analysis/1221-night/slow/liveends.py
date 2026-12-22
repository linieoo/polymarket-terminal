"""All slow bots since HHMM: plain, and without the coins' direction with leftovers at the real result / at the middle of the book.  liveends.py HHMM"""
import subprocess,sys,re
R={}
for h in ("result","middle"):
    o=subprocess.run([sys.executable,"livefree.py",sys.argv[1],"all",h],capture_output=True,text=True).stdout
    for l in o.splitlines():
        m=re.match(r"(v\w+)\s+(\d+) buys in\s+(\d+) markets \$\s*(\d+) \| raw\s+([-+\d.]+) \| direction-free\s+([-+\d.]+) =\s+([-+\d.]+)% \(t ([-+\d.]+)\)",l)
        if m: R.setdefault(m[1],{})[h]=m.groups()[1:]
for b,x in sorted(R.items(),key=lambda z:(int(re.sub(r"\D","",z[0])),z[0])):
    r,m=x["result"],x.get("middle"); print(f"{b:5s} {r[0]:>4s} buys {r[1]:>3s} markets ${int(r[2]):5d} | plain {float(r[3]):+7.1f} | no direction: result {float(r[4]):+7.1f} = {float(r[5]):+5.1f}% (t {r[6]}), middle {float(m[4]):+7.1f} = {float(m[5]):+5.1f}% (t {m[6]})")
