import gzip, json, datetime as dt, sys
D = json.load(gzip.open("n/page-now.json.gz")); NY = dt.timezone(dt.timedelta(hours=-5)); B = {b["bot"]: b for b in D["bots"]}
for n in sys.argv[1:]:
    s = D["series"].get(n)
    if not s: print(n, "no series"); continue
    day = {}
    for t, v in s: day[dt.datetime.fromtimestamp(t / 1000, NY).strftime("%d")] = v
    prev, out = 0.0, []
    for k, v in day.items(): out.append((k, v - prev)); prev = v
    up = sum(x > 0 for _, x in out); peak, fall = 0.0, 0.0
    for t, v in s: peak = max(peak, v); fall = max(fall, peak - v)
    h = (s[-1][0] - s[0][0]) / 3.6e6
    print(f"{n:5} total {B[n]['total']:7.0f} last {s[-1][1]:7.0f} days up {up}/{len(out)} fall {fall:5.0f} {h/24:4.1f} days | " + " ".join(f"{k}:{x:+.0f}" for k, x in out))
