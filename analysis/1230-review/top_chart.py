"""One row per bot for the doc's figure: profit (open shares included where the bot says it) every 6 hours plus the peak and the bottom of its deepest fall."""
import gzip, json, datetime as dt, bisect
D = json.load(gzip.open("n/page-now.json.gz")); NY = dt.timezone(dt.timedelta(hours=-5)); B = {b["bot"]: b for b in D["bots"]}
z = dt.datetime(2026, 12, 21, 12, tzinfo=NY).timestamp() * 1000; end = D["at"] * 1000; H = lambda t: (t - z) / 3.6e6
rows = []
for n in "h3b g8b v4b h9 g11 g10 r13 k11 v26 f4g".split():
    s = [(t, v) for t, v, *_ in (D["total"].get(n) or D["series"][n])]
    if n == "k11": s = [x for x in s]
    p, pt, best = 0.0, s[0][0], (0, s[0][0], s[0][0])
    for t, v in s:
        if v > p: p, pt = v, t
        if p - v > best[0]: best = (p - v, pt, t)
    T = [t for t, _ in s]; at = lambda t: s[bisect.bisect_right(T, t) - 1][1]
    first = next(t for t, v in s if abs(v) > 1e-9); grid = {first - 6e5: 0.0}
    for h in range(0, 24 * 10, 8):
        t = z + h * 3.6e6
        if first < t < end: grid[t] = at(t)
    grid[best[1]] = at(best[1]); grid[best[2]] = at(best[2]); grid[end] = B[n]["total"]
    pts = " ".join(f"{H(t):.0f},{v:.0f}" for t, v in sorted(grid.items()))
    rows.append("{bot:'%s',profit:%d,fall:%d,a:%d,b:%d,pts:'%s'}" % (n, round(B[n]["total"]), round(best[0]), round(H(best[1])), round(H(best[2])), pts))
    print(n, round(best[0]), dt.datetime.fromtimestamp(best[1] / 1000, NY).strftime("%d %b %H:%M"), dt.datetime.fromtimestamp(best[2] / 1000, NY).strftime("%d %b %H:%M"), len(grid))
print(",".join(rows)); print(len(",".join(rows)), "chars, now at hour", round(H(end)))
