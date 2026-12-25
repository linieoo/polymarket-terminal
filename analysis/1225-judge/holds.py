"""Why do fast bots not trade? On the server, in ~/polymarket-terminal (read only): holds.py a1,a1fav,f4 [MB]   the reasons they wrote down in the last MB of the newest run, their last fill, their cash."""
import collections, json, os, sys, time
bots = set(sys.argv[1].split(",")); mb = float(sys.argv[2]) if len(sys.argv) > 2 else 80
run = max(x for x in os.listdir("data/paper") if x[:8].isdigit() and os.path.exists(f"data/paper/{x}/telemetry.jsonl")); f = f"data/paper/{run}/telemetry.jsonl"
size = os.path.getsize(f); why = collections.defaultdict(collections.Counter); did = collections.defaultdict(collections.Counter); last = {}; cash = {}; t0 = None; t = 0
ny = lambda ms: time.strftime("%d %H:%M", time.gmtime(ms / 1000 - 5 * 3600))
with open(f, "rb") as fh:
    fh.seek(max(0, size - int(mb * 1e6))); fh.readline()
    for line in fh:
        if not any(b'"' + b.encode() + b'"' in line for b in bots): continue
        try: r = json.loads(line)
        except ValueError: continue
        b = r.get("bot_id")
        if b not in bots: continue
        t = r.get("ts") or t; t0 = t0 or t
        if r["type"] == "decision":
            if r.get("action") == "hold": why[b][r.get("reason")] += 1
            else: did[b][f"{r.get('action')} {r.get('reason')}"] += 1
            if r.get("reason") == "no_balance": cash[b] = (r.get("cash"), r.get("usd"), ny(t))
        elif r["type"] == "fill": last[b] = ny(t)
print(f"run {run}, {size/1e6:.0f} MB, looked from {ny(t0) if t0 else '-'} to {ny(t) if t else '-'} New York")
for b in sorted(bots): print(f"{b}: last fill {last.get(b, 'none in this part')} | no money for an order (cash, order, when): {cash.get(b, '-')} | holds {why[b].most_common(5)} | acts {did[b].most_common(4)}")
