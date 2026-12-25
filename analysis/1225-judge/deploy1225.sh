#!/bin/bash
# 25 December, on the server: r19 and r20 in, r10 and r12 only sell; v9h, v35 and v35b in, v11, v32 and v33 out. Needs the new main in ~/polymarket-terminal. Start it in the background, then read its log:
#   setsid nohup bash deploy1225.sh > /root/deploy1225.log 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }

$PY - <<'PYEOF' || { say "STOP: the new code is not here or the settings don't fit it; nothing was changed"; exit 1; }
import shlex
from polysim.dashboard import DESC
from polysim.rewards import RewardBot
from polysim.slow import SlowBot
for name, make, new in (("rewards", RewardBot.make, "r19 r20"), ("slow", SlowBot.make, "v9h v35 v35b")):
    line = next(x for x in open(f"deploy/vps/{name}.env.example") if x.startswith(f"{name.upper()}_ARGS="))
    w, bots = shlex.split(line.split("=", 1)[1]), {}
    for k, v in zip(w[::2], w[1::2]):
        if k == "--bot": bots[v] = {}
        elif k == "--param": b, _, rest = v.partition("."); bots[b].update([rest.split("=", 1)])
    for b, p in bots.items(): make(b, **p)
    assert all(b in bots and b in DESC for b in new.split()), new
    print(name, len(bots), "bots are fine")
PYEOF
cp data/rewards.env /root/rewards.env.before-r19 && cp data/slow.env /root/slow.env.before-v35
$PY "$HERE/../1224-slowcheck/slowenv.py" data/slow.env --stop v11,v32,v33 --new v9h,v35,v35b --example deploy/vps/slow.env.example || { say "STOP: slow.env was not changed; nothing was restarted"; exit 1; }
cp deploy/vps/rewards.env.example data/rewards.env
systemctl restart polysim-rewards && say "reward bots restarted"
AT=$(( ($(date +%s) / 900 + 1) * 900 + 45 ))  # when a quarter of an hour has just ended
say "slow bots at $(date -u -d @$AT +%H:%M:%S) UTC"
sleep $((AT - $(date +%s)))
systemctl restart polysim-slow polysim-dashboard && say "slow bots and dashboard restarted"
sleep 240
say "services: $(systemctl is-active polysim-paper polysim-slow polysim-far polysim-rewards polysim-tweets polysim-dashboard polysim-dash-tunnel polysim-record polysim-prices | tr '\n' ' ')"
$PY - <<'PYEOF'
import collections, json, time
for name, watch in (("rewards", "r10 r12 r13 r19 r20"), ("slow", "v9 v9h v34 v35 v35b")):
    n, bots, bad, buys, last = collections.Counter(), {}, collections.Counter(), collections.Counter(), {}
    with open(f"data/paper-{name}/telemetry.jsonl", "rb") as fh:
        fh.seek(0, 2); fh.seek(max(0, fh.tell() - 30_000_000)); fh.readline()
        for line in fh:
            try: r = json.loads(line)
            except ValueError: continue
            if r.get("ts", 0) < (time.time() - (245 if name == "slow" else 1500)) * 1000: continue
            n[r["type"]] += 1
            if r["type"] == "bot_run": bots[r["bot_id"]] = r["params"]
            if r["type"] == "fill": buys[r["bot_id"], r["side"]] += 1
            if r["type"] in ("open_value", "quoting"): last[r["bot_id"], r["type"]] = r
            if "error" in r: bad[str(r["error"])[:120]] += 1
    print(name, len(bots), "bots since the restart:", *bots); print("  rows", dict(n), "| errors", bad.most_common(3))
    for b in watch.split():
        v, q = last.get((b, "open_value"), {}), last.get((b, "quoting"), {}).get("markets") or {}
        print(f"  {b}: fills {buys[b, 'BUY']} buys {buys[b, 'SELL']} sales | cash {v.get('cash')}, holds {v.get('value')} for {v.get('cost')}" + (f" | {len(q)} markets, promises {v.get('pays_a_day')} a day" if name == "rewards" else ""))
PYEOF
say "dashboard answers $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/) (401 = up, asks for the login)"
say "tape: $(pgrep -af rewardtape.py | head -1 | cut -c1-80); load $(cut -d' ' -f1-3 /proc/loadavg), free memory $(free -m | awk '/Mem/{print $7}') MB, disk $(df -h / | awk 'END{print $5}')"
tail -n 2 data/rewards.log | cut -c1-400; tail -n 2 data/slow.log | cut -c1-400
say "ALL DONE"
