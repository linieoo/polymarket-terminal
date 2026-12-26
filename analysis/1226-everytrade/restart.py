"""Restarts our paper services at a quiet moment, on the server in ~/polymarket-terminal (needs PYTHONPATH=src for the check of open trades).

restart.py 14:05:05 --empty h3b,h6,h2 polysim-paper polysim-slow polysim-far polysim-dashboard
waits for that time (UTC), then until these fast bots hold nothing (four minutes at most, the hour's result must be booked), then restarts one service after the other."""
import argparse
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

from polysim.carry import rows

ap = argparse.ArgumentParser()
ap.add_argument("at")
ap.add_argument("services", nargs="+")
ap.add_argument("--empty", default="")
ap.add_argument("--gap", type=float, default=15.0, help="seconds between two services")
a = ap.parse_args()
say = lambda *x: print(time.strftime("%H:%M:%S", time.gmtime()), *x, flush=True)


def held() -> dict[str, int]:
    run = max(p for p in Path("data/paper").iterdir() if (p / "telemetry.jsonl").exists() and p.name[:8].isdigit())
    has = defaultdict(float)
    for r in rows(run):
        if r["type"] == "fill":
            has[r["bot_id"], r["asset"]] += (1 if r["side"] == "BUY" else -1) * r["size_u"] / 1e6
        elif r["type"] == "settlement":
            has.pop((r["bot_id"], r["asset"]), None)
    out = defaultdict(int)
    for (bot, _), n in has.items():
        out[bot] += n > 0.01
    return {b: n for b, n in out.items() if n}


h, m, s = map(int, a.at.split(":"))
now = time.gmtime()
wait = (h - now.tm_hour) * 3600 + (m - now.tm_min) * 60 + s - now.tm_sec
if not 0 <= wait < 3600:
    sys.exit(f"{a.at} is not within the next hour, nothing done")
say(f"waiting {wait} s")
time.sleep(wait)
until, watch = time.time() + 240, set(filter(None, a.empty.split(",")))
while (still := watch & held().keys()) and time.time() < until:
    say("still holding:", *sorted(still))
    time.sleep(15)
say("open now:", held())
if still:
    sys.exit("not empty after four minutes, nothing restarted")
for x in a.services:
    r = subprocess.run(["systemctl", "restart", x], capture_output=True, text=True)
    say("restarted", x, r.returncode, r.stderr.strip())
    time.sleep(a.gap)
for x in a.services:
    say(x, subprocess.run(["systemctl", "is-active", x], capture_output=True, text=True).stdout.strip())
