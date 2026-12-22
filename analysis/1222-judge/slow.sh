#!/bin/bash
# Second update of 22 December: the slow bots after the correction of their resting orders. Start it in the background, then read its log:
#   setsid nohup bash slow.sh > slow.log 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }

$PY - <<'PYEOF' || { say "STOP: the new code is not here or does not load; nothing was restarted"; exit 1; }
import polysim.dashboard, polysim.slow, polysim.slowrest
assert "v33" in polysim.dashboard.DESC and "front" in polysim.slowrest.Desk.passed.__code__.co_varnames
PYEOF
$PY "$HERE/slowenv.py" data/slow.env --again v19=v31,v22=v32,v29=v33 --stop v18,v18b,v18c,v18d,v18e,v20,v20b,v20c,v19b,v21,v21b,v22b,v25,v25b,v29b \
  || { say "STOP: the settings were not changed; nothing was restarted"; exit 1; }
AT=$(( ($(date +%s) / 900 + 1) * 900 + 30 ))  # when a quarter of an hour has just ended
say "restart at $(date -u -d @$AT +%H:%M:%S) UTC"
sleep $((AT - $(date +%s)))
systemctl restart polysim-slow polysim-dashboard
say "restarted"
sleep 300
say "services: $(systemctl is-active polysim-paper polysim-slow polysim-far polysim-dashboard polysim-dash-tunnel polysim-record polysim-prices | tr '\n' ' ')"
$PY - <<'PYEOF'
import collections, json, time
since, n, bots, bad = (time.time() - 320) * 1000, collections.Counter(), {}, collections.Counter()
with open("data/paper-slow/telemetry.jsonl", "rb") as fh:
    fh.seek(0, 2); fh.seek(max(0, fh.tell() - 20_000_000)); fh.readline()
    for line in fh:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("ts", 0) < since:
            continue
        n[r["type"]] += 1
        if r["type"] == "bot_run":
            bots[r["bot_id"]] = r
        if "error" in r:
            bad[str(r["error"])[:120]] += 1
print(len(bots), "slow bots since the restart:", " ".join(bots)); print("rows", dict(n)); print("errors", bad.most_common(5))
PYEOF
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/) (401 = up, asks for the login)"
say "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB, disk $(df -h / | awk 'END{print $5}')"
tail -n 4 data/slow.log
say "CHECKED"

RUNS=$(for d in data/paper/2026*; do n=$(basename "$d"); { [[ $n > 20261214-21 && $n < 20261217-161250 ]] || [[ $n > 20261221-2022 ]]; } && echo "$d"; done | head -n -1)
nice -n 19 ionice -c3 $PY "$HERE/../1221-audit/batch2.py" telemetry $RUNS --out /root/audit4 --feat-bots a1:5m,a3:15m,c3r:15m
say "extracted $(ls /root/audit4 | wc -l) files, $(du -sh /root/audit4 | cut -f1)"
say "ALL DONE"
