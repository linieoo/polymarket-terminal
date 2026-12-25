#!/bin/bash
# 25 December, second part, on the server: the reward bots read the day in the question; v35 and v35b with a limit over all coins; v9h and v30 buy nothing more. Needs the new main in ~/polymarket-terminal.
#   setsid nohup bash deploy1225b.sh > /root/deploy1225b.log 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
cd ~/polymarket-terminal || exit 1
PY=~/polysim-venv/bin/python
say() { echo "$(date -u +%H:%M:%S) $*"; }

$PY - <<'PYEOF' || { say "STOP: the new code is not here; nothing was changed"; exit 1; }
import shlex
from polysim.dashboard import DESC
from polysim.rewards import known_by, seconds
from polysim.slow import SlowBot
assert known_by("Shipping targeted in Hormuz on December 26, 2026?", seconds("2026-12-31T23:59:00Z")) == seconds("2026-12-27T05:00:00Z")
assert "all_end_usd" in SlowBot.defaults and DESC["v9h"].startswith("Stopped")
print("the new code is here")
PYEOF
cp data/slow.env /root/slow.env.before-allend
$PY "$HERE/../1224-slowcheck/slowenv.py" data/slow.env --still v9h,v30 --set v35.all_end_usd=160,v35b.all_end_usd=255 || { say "STOP: slow.env was not changed; nothing was restarted"; exit 1; }
$PY - <<'PYEOF' || { cp /root/slow.env.before-allend data/slow.env; say "STOP: the settings don't load; the old ones are back, nothing was restarted"; exit 1; }
import shlex
from polysim.slow import SlowBot
line = next(x for x in open("data/slow.env") if x.startswith("SLOW_ARGS=")).strip().split("=", 1)[1].strip("\"'")
w, bots = shlex.split(line), {}
for k, v in zip(w[::2], w[1::2]):
    if k == "--bot": bots[v] = {}
    elif k == "--param": b, _, rest = v.partition("."); bots[b].update([rest.split("=", 1)])
made = {b: SlowBot.make(b, **p) for b, p in bots.items()}
print(len(made), "slow bots load;", {b: {k: made[b].p[k] for k in ("max_buys", "max_end_usd", "all_end_usd")} for b in ("v9h", "v30", "v35", "v35b")})
PYEOF
systemctl restart polysim-rewards && say "reward bots restarted"
AT=$(( ($(date +%s) / 900 + 1) * 900 + 45 ))  # when a quarter of an hour has just ended
say "slow bots at $(date -u -d @$AT +%H:%M:%S) UTC"
sleep $((AT - $(date +%s)))
systemctl restart polysim-slow polysim-dashboard && say "slow bots and dashboard restarted"
sleep 200
$PY - <<'PYEOF'
import collections, json, re, time
from polysim.rewards import DAY
r = {}
with open("data/paper-rewards/telemetry.jsonl", "rb") as fh:
    fh.seek(0, 2); fh.seek(max(0, fh.tell() - 20_000_000)); fh.readline()
    for line in fh:
        try: x = json.loads(line)
        except ValueError: continue
        if x["type"] == "quoting": r[x["bot_id"]] = x
print("reward bots with orders now:", {b: len(x["markets"]) for b, x in sorted(r.items())})
seen = collections.Counter(s for x in r.values() for s in x["markets"])
print("markets with a day in their name that still get orders:", [s for s in seen if re.search(r"-(on|by|before|until|through)-(january|december)-\d+", s)][:12])
PYEOF
$PY "$HERE/flat.py" 2 | cut -c1-230
say "ALL DONE"
