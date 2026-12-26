"""Are the dashboard's numbers right after a restart from its own copies (dashboard-rows.jsonl)?

Reads the telemetry of the newest paper run and of the slow services from its first to its last byte, without the
copies, and compares every bot with what the running dashboard answers at that moment. Then shows who won and lost in
the last minutes.

Run in the repo on the VPS (about 15 s of one core, so with low priority):
  nice -n 19 ~/polysim-venv/bin/python check_numbers.py ~/polymarket-terminal [MINUTES]
The page's login is read from ~/.polysim-dash.env and never printed."""
import base64
import collections
import json
import sys
import time
import urllib.request
from pathlib import Path

repo, minutes = Path(sys.argv[1]).expanduser(), float(sys.argv[2]) if len(sys.argv) > 2 else 15
sys.path.insert(0, str(repo / "src"))
from polysim import dashboard as d  # noqa: E402

paper, slow = repo / "data/paper", [repo / "data" / n for n in ("paper-slow", "paper-far", "paper-rewards", "paper-tweets")]
f = d.Follower(paper, None, "20261217-161250", lambda miss: {}, slow)
runs = f._runs()
load, whole = d.Kept.load, {str(paper / runs[-1]), *map(str, slow)}
d.Kept.load = lambda self, size, row: 0 if str(self.path.parent) in whole else load(self, size, row)
d.Kept.add = d.Kept.note = lambda *a: None  # writes nothing
t0 = time.time()
for r in [*runs, *f.steady]:
    f._read(r)
f._settle_late()
for r in [runs[-1], *f.steady]:  # what came in the meantime
    f._read(r)
mine = {b["bot"]: b for b in json.loads(f.data_json())["bots"]}
env = dict(x.strip().split("=", 1) for x in (Path.home() / ".polysim-dash.env").read_text().splitlines() if "=" in x)
login = base64.b64encode(f"{env['POLYSIM_DASH_USER'].strip(chr(34))}:{env['POLYSIM_DASH_PASS'].strip(chr(34))}".encode()).decode()
req = urllib.request.Request("http://127.0.0.1:8787/data", headers={"Authorization": "Basic " + login})
page = {b["bot"]: b for b in json.load(urllib.request.urlopen(req))["bots"]}
print(f"read in {time.time() - t0:.0f} s; bots here {len(mine)}, on the page {len(page)}")
keys = ("fills", "windows", "pnl", "fees", "open_cost", "rewards", "capital")
off = [(b, {k: (mine[b][k], page[b][k]) for k in keys if mine[b][k] != page[b][k]}) for b in sorted(mine) if b in page]
off = [(b, x) for b, x in off if x]
print("sum of pnl here", round(sum(b["pnl"] for b in mine.values()), 2), "on the page", round(sum(b["pnl"] for b in page.values()), 2))
print("bots that differ (here, page):", len(off), *off[:12], sep="\n  ")
since, won = (time.time() - 60 * minutes) * 1000, collections.Counter()
m = f._cache[2]
for b, ws in m.windows.items():
    won[b] += sum(x for ts, x in ws if ts >= since)
print(f"settled in the last {minutes:.0f} minutes:", round(sum(won.values()), 2))
by = [(b, round(x, 2)) for b, x in won.most_common() if x]
print("  best", by[:8], "\n  worst", by[-14:])
