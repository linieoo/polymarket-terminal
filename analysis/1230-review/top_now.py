import gzip, json, datetime as dt, sys
D = json.load(gzip.open("n/page-now.json.gz")); O = json.load(gzip.open("d/page.json.gz"))
old = {b["bot"]: b for b in O["bots"]}; run = set(D["running"]); at = D["at"]
def back(s, h):
    t = (at - h * 3600) * 1000; v = 0.0
    for x, y in s:
        if x > t: break
        v = y
    return v
rows = []
for b in D["bots"]:
    n = b["bot"]
    if n not in run: continue
    s = D["series"].get(n) or []; w = b["windows"]
    rows.append((b["market"], n, b["total"], b["unrealized"], b["total"] - old.get(n, b)["total"], (s[-1][1] - back(s, 24)) if s else 0, w, b["win_rate"], b["fills"], b["worst"], b["max_drawdown"], b["fees"], b["rewards"], b["open_n"], b["capital"], dt.datetime.fromtimestamp(s[0][0] / 1000, dt.timezone(dt.timedelta(hours=-5))).strftime("%d %b %H:%M") if s else "-"))
rows.sort(key=lambda r: (r[0], -r[2]))
print(f"{'market':14}{'bot':7}{'total':>8}{'open':>7}{'since6am':>9}{'24h':>7}{'ends':>6}{'won':>6}{'fills':>6}{'worst':>8}{'fall':>7}{'fees':>7}{'rew':>7}{'open#':>6}{'capital':>9}  first")
m = None
for r in rows:
    if r[2] < float(sys.argv[1]) and r[1] not in ("h10", "h11", "v38", "r21", "e13"): continue
    print(f"{r[0][:13]:14}{r[1]:7}{r[2]:8.0f}{(r[3] or 0):7.0f}{r[4]:9.0f}{r[5]:7.0f}{r[6]:6}{(r[7] or 0)*100:6.0f}{r[8]:6}{r[9] or 0:8.0f}{r[10] or 0:7.0f}{r[11] or 0:7.0f}{r[12] or 0:7.0f}{r[13]:6}{r[14]:9.0f}  {r[15]}")
print("total of all running", round(sum(r[2] for r in rows)), "bots up", sum(r[2] > 0 for r in rows), "of", len(rows), "at", dt.datetime.fromtimestamp(at, dt.timezone(dt.timedelta(hours=-5))))
