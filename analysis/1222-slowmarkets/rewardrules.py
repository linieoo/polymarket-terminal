"""Compare rules on the same tape: every rule is given to seven typical reward bots, one line a rule.   PYTHONPATH=<repo>/src:. rewardrules.py DIR "words=0" "words=0 look_s=15" ...   [--bots r1,r2] [--jobs 4]

net a day (pay | trading at the middle) of each bot, then the sums; `atbid`: what is held at what somebody would pay now."""
import argparse
import concurrent.futures
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MANY = "v_min=0.055 markets=150 most=1 out=0.1 sell_min=0 reserve=300"
BASE = {"r1": "usd=25 back=0.4 markets=36", "r2": "usd=50 back=0.2 markets=18", "r3": "usd=50 back=0.4 markets=18", "r6": "usd=25 back=0.2 markets=36 volume_max=500", "r9": "usd=25 back=0.2 markets=36 cover=50",
        "r10": f"usd=100 back=0.4 pay_min=2 {MANY}", "r11": f"usd=25 back=0.3 pay_min=1 {MANY}"}

ap = argparse.ArgumentParser()
ap.add_argument("tape")
ap.add_argument("rules", nargs="+")
ap.add_argument("--bots", default=",".join(BASE))
ap.add_argument("--jobs", type=int, default=4)
a = ap.parse_args()
bots = a.bots.split(",")


def run(rule):
    with tempfile.TemporaryDirectory() as out:
        args = [f"{b}.{kv}" for b in bots for kv in {**dict(x.split("=") for x in BASE[b].split()), **dict(x.split("=") for x in rule.split())}.items() for kv in ["=".join(kv)]]
        r = subprocess.run([sys.executable, str(Path(__file__).with_name("rewardreplay.py")), a.tape, out + "/x", *args], capture_output=True, text=True)
    lines = r.stdout.splitlines()
    head = next((i for i, x in enumerate(lines) if x.split()[:1] == ["bot"]), None)
    if head is None:
        return rule, None, r.stderr[-400:]
    keys = lines[head].split()
    return rule, [dict(zip(keys, x.split())) for x in lines[head + 1:] if re.match(r"\s*r\d", x)], lines[0]


width = max(map(len, a.rules)) + 1
with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
    for k, (rule, rows, note) in enumerate(pool.map(run, a.rules)):
        if k == 0:
            print(note)
            print(" " * width + "| " + " ".join(f"{b:>16s}" for b in bots) + " | pay  trading  atbid  net | fills")
        if rows is None:
            print(f"{rule:{width}s}| failed: {note}")
            continue
        s = lambda key: sum(float(r[key]) for r in rows)
        print(f"{rule:{width}s}| " + " ".join(f"{float(r['net']):5.0f} ({float(r['pay']):3.0f}|{float(r['trading']):4.0f})" for r in rows) + f" | {s('pay'):5.0f} {s('trading'):6.0f} {s('atbid'):6.0f} {s('net'):6.0f} | {s('fills'):.0f}", flush=True)
