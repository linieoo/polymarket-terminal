"""The reward bots' total (cash + value of what they hold) over time, from the dashboard's rows. python3 rnow.py ROWS"""
import collections, datetime as dt, json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
E = lambda t: (dt.datetime.fromtimestamp(t / 1000, dt.UTC) - dt.timedelta(hours=5)).strftime("%d %H:%M")
cut = dt.datetime(2026, 12, 23, 11, 50, tzinfo=dt.UTC).timestamp() * 1000
ov = collections.defaultdict(list); rew = collections.defaultdict(list); fl = collections.defaultdict(list)
for r in rows:
    if r["type"] == "open_value": ov[r["bot_id"]].append((r["ts"], r["cash"] + r["value"] + r.get("not_booked", 0), r["value"], r["cash"], r.get("pays_a_day", 0)))
    if r["type"] == "reward": rew[r["bot_id"]].append((r["ts"], r["usd"]))
    if r["type"] == "fill": fl[r["bot_id"]].append(r)
end = rows[-1]["ts"]; print("New York time; since", E(cut), "to", E(end), f"= {(end-cut)/3.6e6:.1f} h")
print("bot    total | since cut  a day | rewards since  fills | open value  cash  pays/day now | total every 3 h since cut")
tot = 0
for b in sorted(ov, key=lambda b: int(b[1:])):
    v = ov[b]; before = [x for x in v if x[0] <= cut]; a = before[-1][1] if before else v[0][1]; z = v[-1]
    h = (end - max(cut, v[0][0])) / 3.6e6; g = sum(u for t, u in rew[b] if t > cut); n = sum(r["ts"] > cut for r in fl[b])
    steps = [next((x[1] for x in reversed(v) if x[0] <= cut + k * 3 * 3.6e6), float("nan")) - 1000 for k in range(8)]
    print(f"{b:4s} {z[1]-1000:+8.1f} | {z[1]-a:+8.1f} {(z[1]-a)*24/h:+7.0f} | {g:8.1f} {n:6d} | {z[2]:8.0f} {z[3]:7.0f} {z[4]:7.0f} | " + " ".join(f"{x:+5.0f}" for x in steps)); tot += z[1] - a
print("all", round(tot, 1))
