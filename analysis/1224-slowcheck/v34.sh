#!/bin/bash
# 24 December, on the server: v10, v10s, v9b out (no money, nothing held), v11 buys nothing more, v34 and v34b in. Start it in the background, then read its log:
#   setsid nohup bash v34.sh > v34.log 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }

$PY - <<'PYEOF' || { say "STOP: the new code is not here or does not load; nothing was restarted"; exit 1; }
import polysim.dashboard, polysim.slow
assert "v34" in polysim.dashboard.DESC and hasattr(polysim.slow.SlowBot, "lowest")
PYEOF
$PY "$HERE/slowenv.py" data/slow.env --stop v10,v10s,v9b --still v11 --new v34,v34b --example deploy/vps/slow.env.example \
  || { say "STOP: the settings were not changed; nothing was restarted"; exit 1; }
AT=$(( ($(date +%s) / 900 + 1) * 900 + 45 ))  # when a quarter of an hour has just ended
say "restart at $(date -u -d @$AT +%H:%M:%S) UTC"
sleep $((AT - $(date +%s)))
systemctl restart polysim-slow polysim-dashboard
say "restarted"
sleep 240
say "services: $(systemctl is-active polysim-paper polysim-slow polysim-far polysim-rewards polysim-tweets polysim-dashboard polysim-dash-tunnel polysim-record polysim-prices | tr '\n' ' ')"
$PY - <<'PYEOF'
import collections, json, time
since, n, bots, bad, buys = (time.time() - 245) * 1000, collections.Counter(), {}, collections.Counter(), collections.Counter()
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
            bots[r["bot_id"]] = r["params"]
        if r["type"] == "fill" and r["side"] == "BUY":
            buys[r["bot_id"]] += 1
        if "error" in r:
            bad[str(r["error"])[:120]] += 1
print(len(bots), "slow bots since the restart:", " ".join(bots)); print("v11 max_buys", bots.get("v11", {}).get("max_buys"), "| v34", {k: bots.get("v34", {}).get(k) for k in ("kinds", "by_kind", "min_price", "side_usd", "exit_edge")})
print("rows", dict(n), "| buys", dict(buys)); print("errors", bad.most_common(5))
PYEOF
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/) (401 = up, asks for the login)"
say "load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB, disk $(df -h / | awk 'END{print $5}')"
tail -n 4 data/slow.log
say "ALL DONE"
