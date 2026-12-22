#!/bin/bash
# The server's side of the update of 22 December. Start it in the background, then read its log:
#   setsid nohup bash noon.sh > noon.log 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }

$PY - <<'PYEOF' || { say "STOP: the new code is not here or does not load; nothing was restarted"; exit 1; }
import polysim.dashboard, polysim.livepaper, polysim.marks
from polysim.strategy.bots import TwapTaker
assert "whole_cents" in TwapTaker.defaults and "f4g" in polysim.dashboard.DESC
PYEOF
$PY "$HERE/env1222.py" data/paper.env || { say "STOP: the settings were not changed; nothing was restarted"; exit 1; }

# all 5m, 15m, 1h and 4h windows end at 17:00 UTC; later than that: the next quarter of an hour
AT=$(date -u -d "2026-12-22 17:00:20" +%s); NOW=$(date +%s)
[ "$NOW" -gt "$AT" ] && AT=$(( (NOW / 900 + 1) * 900 + 20 ))
OLD=$(ls -d data/paper/2026* | tail -1)
say "restart at $(date -u -d @$AT +%H:%M:%S) UTC, running now: $OLD"
sleep $((AT - NOW))
systemctl restart polysim-paper polysim-dashboard
say "restarted"
sleep 240
NEW=$(ls -d data/paper/2026* | tail -1)
say "services: $(systemctl is-active polysim-paper polysim-dashboard polysim-dash-tunnel polysim-slow polysim-far polysim-record polysim-prices | tr '\n' ' ') new run: $NEW"
[ "$NEW" = "$OLD" ] && say "PROBLEM: no new run" || $PY "$HERE/check1222.py" "$OLD" "$NEW"
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/) (401 = up, asks for the login)"
say "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB, disk $(df -h / | awk 'END{print $5}')"
grep -i "error\|traceback\|exception" data/paper.log | tail -n 3
grep -i "lag" data/paper.log | tail -n 2
say "CHECKED"

nice -n 19 ionice -c3 $PY -m polysim.marks data/paper --since 20261217-161250 | tail -n 3
say "older trades added up: $(stat -c %s data/paper/marks-before.json) bytes"
RUNS=$(for d in data/paper/2026*; do n=$(basename "$d"); { [[ $n > 20261214-21 && $n < 20261217-161250 ]] || [[ $n > 20261221-2022 ]]; } && echo "$d"; done | head -n -1)
nice -n 19 ionice -c3 $PY "$HERE/../1221-audit/batch2.py" telemetry --out /root/audit4 --feat-bots a1:5m,a3:15m,c3r:15m $RUNS
say "extracted $(ls /root/audit4 | wc -l) files, $(du -sh /root/audit4 | cut -f1)"
say "ALL DONE"
