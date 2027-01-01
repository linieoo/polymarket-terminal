"""Starts our paper services with new code and takes back, in between, what they "traded" while nobody could (docs/stops.md).
On the server in ~/polymarket-terminal, PYTHONPATH=src, the venv's python:

redeploy.py 11:05:46 --empty h3b,h9 --undo 1798777705972 1798778581305 "nobody could trade" --expect -305.38 polysim-paper polysim-slow
First says what it would take back and stops right there if the dollars on paper and slow are not the expected ones (give or take one). Then
waits for that time (UTC) and until these fast bots hold nothing (four minutes at most). Then, one service after the other: stop, take back, start."""
import argparse, json, subprocess, sys, time
from collections import defaultdict
from pathlib import Path

from polysim.carry import rows
from polysim.undo import main as take_back
from polysim.undo import undo

ap = argparse.ArgumentParser()
ap.add_argument("at"); ap.add_argument("services", nargs="+"); ap.add_argument("--empty", default=""); ap.add_argument("--gap", type=float, default=12.0)
ap.add_argument("--undo", nargs=3, required=True); ap.add_argument("--expect", type=float, required=True); ap.add_argument("--leave", default="polysim-rewards", help="services whose trades stay")
a = ap.parse_args(); frm, to, why = int(a.undo[0]), int(a.undo[1]), a.undo[2]
say = lambda *x: print(time.strftime("%H:%M:%S", time.gmtime()), *x, flush=True)
newest = lambda: max(p for p in Path("data/paper").iterdir() if (p / "telemetry.jsonl").exists() and p.name[:8].isdigit())
folder = lambda service: newest() if service == "polysim-paper" else Path("data") / service.replace("polysim-", "paper-")


def held() -> dict[str, int]:
    has = defaultdict(float)
    for r in rows(newest()):
        if r["type"] == "fill": has[r["bot_id"], r["asset"]] += (1 if r["side"] == "BUY" else -1) * r["size_u"] / 1e6
        elif r["type"] == "settlement": has.pop((r["bot_id"], r["asset"]), None)
    out = defaultdict(int)
    for (bot, _), n in has.items(): out[bot] += n > 0.01
    return {b: n for b, n in out.items() if n}


undone = [x for x in a.services if x not in a.leave.split(",")]; total = 0.0
for x in undone:
    new = undo(rows(folder(x)), frm, to, why, 0); usd = {r["bot_id"]: r["usd"] for r in new if r["type"] == "correction"}
    total += sum(usd.values()) if x in ("polysim-paper", "polysim-slow") else 0.0
    say("would take back at", x, folder(x).name, usd, [(r["bot_id"], r["side"], r["size_u"] / 1e6, r["price_u"] / 1e6, r.get("slug")) for r in new if r["type"] == "fill"])
if abs(total - a.expect) > 1: sys.exit(f"{total:.2f} dollars instead of {a.expect}: nothing done")
h, m, s = map(int, a.at.split(":")); now = time.gmtime(); wait = (h - now.tm_hour) * 3600 + (m - now.tm_min) * 60 + s - now.tm_sec
if not 0 <= wait < 3600: sys.exit(f"{a.at} is not within the next hour, nothing done")
say(f"waiting {wait} s"); time.sleep(wait)
until, watch = time.time() + 240, set(filter(None, a.empty.split(",")))
while (still := watch & held().keys()) and time.time() < until: say("still holding:", *sorted(still)); time.sleep(15)
say("open now:", held())
if still: sys.exit("not empty after four minutes, nothing restarted")
ctl = lambda *x: subprocess.run(["systemctl", *x], capture_output=True, text=True)
for x in a.services:
    at = folder(x) / "telemetry.jsonl"; r = ctl("stop", x); say("stopped", x, r.returncode, r.stderr.strip())
    try:
        if x in undone: take_back([str(at), str(frm), str(to), why, "--write"])
    except Exception as e: say("NOT TAKEN BACK:", x, type(e).__name__, e)  # the service must run again whatever happens here
    finally: r = ctl("start", x); say("started", x, r.returncode, r.stderr.strip())
    time.sleep(a.gap)
for x in a.services: say(x, ctl("is-active", x).stdout.strip())
