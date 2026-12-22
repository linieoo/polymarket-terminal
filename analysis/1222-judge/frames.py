"""Every raw frame of one market between two moments, and every telemetry row of some bots around a moment, for replaying one trade at home. Read-only.

    nice -n 19 ~/polysim-venv/bin/python frames.py ~/polymarket-terminal/data/raw 0x01baa277... "2026-12-22 15:14:50" "2026-12-22 15:21:00" frames.jsonl.gz
"""
import calendar
import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

raw, market, a, b, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
sec = lambda s: calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
t0, t1 = sec(a) * 1e9, sec(b) * 1e9
h = time.strftime("%Y%m%d-%H", time.gmtime(t0 / 1e9))
gz, packed, n = raw / f"market-{h}.jsonl.gz", raw / f"market-{h}.pack.zst", 0
with gzip.open(out, "wt") as fh:
    if gz.exists():
        p = subprocess.Popen(f"zcat '{gz}' | grep -a -F '{market}'", shell=True, stdout=subprocess.PIPE)
        for line in p.stdout:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("recv_ns", 0) > t1:
                break
            if r.get("ctl") or r.get("recv_ns", 0) >= t0:
                fh.write(line.decode())
                n += 1
        p.kill()
    else:
        from polysim.pack import read_pack
        for r in read_pack(packed):
            if r.get("recv_ns", 0) > t1:
                break
            if market in json.dumps(r) and (r.get("ctl") or r.get("recv_ns", 0) >= t0):
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
                n += 1
print(n, "frames from", gz if gz.exists() else packed)
