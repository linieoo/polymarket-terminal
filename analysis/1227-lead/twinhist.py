"""The small questions that both exchanges repeat every day or week, back to August: rain, gas price, ship traffic, polls, charts, film scores.  Public data, read only, no account.
twinhist.py OUTDIR [MINUTES]    1. lists both sides' events with their rules  2. pairs them by date or name  3. Kalshi's minute prices and Polymarket's real trades (pairmin.py does that part)
OUTDIR/rules.json.gz: {"poly": {family: [[slug, rules], ...]}, "kalshi": {series: [[event, rules], ...]}} (each different text once), OUTDIR/pairs.json.gz: the pairs, ready for pairmin.py"""
import sys, json, gzip, time, re, runpy, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); MIN = sys.argv[2] if len(sys.argv) > 2 else "40"
K = "https://api.elections.kalshi.com/trade-api/v2"; G = "https://gamma-api.polymarket.com"; FROM = date(2026, 8, 1); now = datetime.now(timezone.utc); last = {}
def say(*x): print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *x, flush=True)
def get(base, path, **q):
    url = base + path + ("?" + urllib.parse.urlencode(q) if q else "")
    for k in range(6):
        time.sleep(max(0, last.get(base, 0) + .25 - time.time())); last[base] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research)", "Accept": "application/json", "Accept-Encoding": "gzip"}), timeout=60); b = r.read()
            return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404, 422): return {"error": e.code, "text": e.read()[:200].decode("utf8", "replace")}
            time.sleep(2 + 3 * k)
        except Exception: time.sleep(2 + 2 * k)
    return {"error": "gave up"}
MON = "january february march april may june july august september october november december".split(); SHORT = [m[:3].upper() for m in MON]
def day(slug, end):
    """the last "month day" in a slug; the year from the event's end when the slug has none"""
    m = re.findall(rf"({'|'.join(MON)})-(\d{{1,2}})(?:-(20\d\d))?(?!\d)", slug)
    if not m: return None
    mo, d, y = MON.index(m[-1][0]) + 1, int(m[-1][1]), int(m[-1][2] or end[:4]); x = date(y, mo, d); e = date.fromisoformat(end[:10])
    return x if m[-1][2] or abs((x - e).days) < 200 else x.replace(year=y + (1 if x < e else -1))
code = lambda d: f"{d:%y}{SHORT[d.month - 1]}{d:%d}"
word = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
# family: (tag on Polymarket, pattern of the slug, Kalshi's series or a function of the match, days between the two dates, days to fetch before the end)
STRAIT = {"strait-of-hormuz": "HORMUZ", "bab-el-mandeb-strait": "BABELMANDEB", "suez-canal": "SUEZ", "panama-canal": "PANAMA", "malacca-strait": "MALACCA"}
FAM = {
    "rain": ("rain", r"where-will-it-rain-on-", lambda m: "KXRAIN", 0, 4), "gas": ("gas", r"us-gas-price-on-", lambda m: "KXAAAGASD", 0, 2.5),
    "ships": ("shipping", r"ship-traffic-through-the-(.+?)-week-of-", lambda m: f"KX{STRAIT.get(m[1], '?')}WEEKLY", 6, 10), "shippeak": ("shipping", r"peak-daily-ship-traffic-through-the-(.+?)-week-of-", lambda m: f"KX{STRAIT.get(m[1], '?')}PEAK", 6, 10),
    "fear": (None, r"fear-greed-index-on-", lambda m: "KXFEAR", 0, 10), "approval": ("approvals", r"trump-approval-rating-(?:at-least-)?on-", lambda m: "KXTRUMPAPPROVE", 0, 9),
    "netflix": ("netflix", r"what-will-be-the-(top|2)-(us|global)-netflix-(movie|show)-this-week-", lambda m: "KXNETFLIXRANK" + m[3].upper() + {("top", "us"): "", ("top", "global"): "GLOBAL", ("2", "us"): "RUNNERUP", ("2", "global"): "GLOBAL2"}[m[1], m[2]], -1, 8),
    "billboard": ("billboard", r"billboard-(hot-100-1-song|hot-100-2-song|200-1-album)-week-of-", lambda m: {"hot-100-1-song": "KXTOPSONG", "hot-100-2-song": "KXBILLBOARDRUNNERUPSONG", "200-1-album": "KXTOPALBUM"}[m[1]], 0, 10),
    "ai": ("ai-rankings", r"best-ai-model-on-", lambda m: "KXLLM1", 0, 8), "rotten": ("rotten-tomatoes", r"(.+?)-rotten-tomatoes-score", lambda m: "KXRT", None, 14),
    "wetmonth": ("precipitation", rf"precipitation-in-(nyc|seattle)-in-({'|'.join(MON)})", lambda m: {"nyc": "KXRAINNYCM", "seattle": "KXRAINSEAM"}[m[1]], None, 31)}
ORDER = list(FAM); HOURLY = {"netflix", "billboard", "ai", "rotten", "wetmonth"}      # these get candles of an hour
def month(e, name):
    """the first day of the month a monthly question is about; it starts a little before or in it"""
    a = date.fromisoformat(e["startDate"][:10]) + timedelta(days=5); mo = MON.index(name) + 1; return date(a.year + (1 if mo < a.month - 6 else 0), mo, 1)
def series(fam):
    if fam == "ships": return [f"KX{s}WEEKLY" for s in STRAIT.values()]
    if fam == "netflix": return ["KXNETFLIXRANK" + a + b for a in ("SHOW", "MOVIE") for b in ("", "GLOBAL", "RUNNERUP", "GLOBAL2")]
    return dict(shippeak=["KXHORMUZPEAK"], billboard=["KXTOPSONG", "KXBILLBOARDRUNNERUPSONG", "KXTOPALBUM"], wetmonth=["KXRAINNYCM", "KXRAINSEAM"]).get(fam) or [FAM[fam][2](None)]
def match(fam, e, KE):
    """Kalshi's event for one event of Polymarket"""
    tag, pat, ks, shift, _ = FAM[fam]; m = re.match(pat, e["slug"])
    if not m: return None
    s = ks(m); E = KE.get(s, {})
    if fam == "rotten":
        n = word(m[1]); best = [k for k, v in E.items() if word(re.split(r"\s·\s|:\s*Rotten", v["t"])[0]) == n or word(v["t"]).startswith(n + "rotten")]; return (s, best[0]) if len(best) == 1 else None
    if fam == "wetmonth": k = f"{s}-{month(e, m[2]):%y}{m[2][:3].upper()}"
    else: d = day(e["slug"], e["endDate"]); k = f"{s}-{code(d + timedelta(days=shift))}" if d else ""
    return (s, k) if k in E else None
def stamp(s): return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()) if s else 0
def build(P, KE):
    """pairs in the form of pairmin.py"""
    X, no = [], {}
    for fam in ORDER:
        for e in P.get(fam, []):
            r = match(fam, e, KE)
            if not r: no.setdefault(fam, []).append(e["slug"]); continue
            ms = [m for m in e.get("markets") or [] if m.get("clobTokenIds") and m.get("conditionId")]
            if fam == "wetmonth": e = {**e, "endDate": f"{month(e, re.match(FAM[fam][1], e['slug'])[2]) + timedelta(days=32):%Y-%m-01}T05:00:00Z"}
            end = max([stamp(e["endDate"])] + [stamp(m.get("closedTime").replace(" ", "T")[:19] + "+00:00") for m in ms if m.get("closedTime")]); end = min(end, stamp(e["endDate"]) + 86400, int(now.timestamp()))
            X.append(dict(g=fam, k=r[1], ks=r[0], kt=KE[r[0]][r[1]]["t"], m=KE[r[0]][r[1]]["m"], per=60 if fam in HOURLY else 1, swap=0, slug=e["slug"], title=e.get("title"), names=[], start=stamp(e.get("startDate")), end=stamp(e["endDate"]), a=max(stamp(e.get("startDate")) - 3600, end - int(86400 * FAM[fam][4])), b=end,
                p=[dict(q=m.get("question"), c=m["conditionId"], t=json.loads(m["clobTokenIds"]), o=m.get("outcomes"), r=m.get("outcomePrices"), v=round(m.get("volumeNum") or 0), l=m.get("groupItemTitle")) for m in ms]))
    return X, no
if __name__ == "__main__":
    P, KE, RP, RK = {}, {}, {}, {}; lo, hi = f"{FROM}T00:00:00Z", f"{now:%Y-%m-%dT%H:%M:%SZ}"
    for fam in ORDER:
        tag, pat = FAM[fam][:2]; ev = {}
        if tag:
            for page in range(25):
                r = get(G, "/events", tag_slug=tag, limit=100, offset=100 * page, end_date_min=lo, end_date_max=hi if fam != "wetmonth" else f"{now + timedelta(days=120):%Y-%m-%dT%H:%M:%SZ}", order="endDate", ascending="false")
                if isinstance(r, dict): say(fam, page, str(r)[:150]); break
                ev.update({e["slug"]: e for e in r if re.match(pat, e["slug"])})
                if len(r) < 100: break
        else:
            d = now.date()
            while d >= FROM:
                r = get(G, "/events", slug=f"fear-greed-index-on-{MON[d.month - 1]}-{d.day}-{d.year}"); ev.update({e["slug"]: e for e in r} if isinstance(r, list) else {}); d -= timedelta(days=1)
        P[fam] = sorted(ev.values(), key=lambda e: e.get("endDate") or "", reverse=True); seen = {}
        for e in P[fam]:
            t = e.get("description") or (e.get("markets") or [{}])[0].get("description") or ""; seen.setdefault(re.sub(r"\d+|" + "|".join(m.capitalize() for m in MON), "#", t)[:1500], [e["slug"], t[:4000]])
        RP[fam] = list(seen.values())[:6]
        for s in series(fam):
            E, T, one, cur = {}, {}, {}, ""
            while True:
                r = get(K, "/events", series_ticker=s, limit=200, **({"cursor": cur} if cur else {})); L = r.get("events") or []; cur = r.get("cursor") or ""; T.update({x["event_ticker"]: x.get("title") or "" for x in L})
                if not L or not cur: break
            for where in ("/markets", "/historical/markets"):
                cur = ""
                while True:
                    r = get(K, where, series_ticker=s, limit=1000, **({"cursor": cur} if cur else {})); L = r.get("markets") or []; cur = r.get("cursor") or ""
                    for m in L:
                        if (m.get("close_time") or "9") < lo: continue
                        v = E.setdefault(m["event_ticker"], {"t": "", "m": {}}); one[m["event_ticker"]] = (m.get("rules_primary") or "") + " || " + (m.get("rules_secondary") or "")
                        v["m"].setdefault(m["ticker"], [m["ticker"], m.get("yes_sub_title"), m.get("result"), m.get("strike_type"), m.get("floor_strike"), m.get("cap_strike"), float(m.get("volume_fp") or 0), m.get("open_time"), m.get("close_time")])
                    if not L or not cur or L[-1].get("close_time", "9") < lo: break
            for t, v in E.items(): v["m"] = list(v["m"].values()); v["t"] = T.get(t) or (get(K, f"/events/{t}").get("event") or {}).get("title") or "" if fam == "rotten" else T.get(t, "")
            KE[s] = E; seen = {}
            for t in sorted(one): seen.setdefault(re.sub(r"\d+|" + "|".join(m[:3].capitalize() + r"\w*" for m in MON), "#", one[t])[:900], [t, one[t][:4000]])
            RK[s] = list(seen.values())[-8:]
        say(fam, len(P[fam]), "events on Polymarket", [(e["slug"][-26:], round(e.get("volume") or 0)) for e in P[fam][-1:]], "| Kalshi", {s: len(KE[s]) for s in series(fam)})
    gzip.open(OUT / "rules.json.gz", "wt").write(json.dumps({"poly": RP, "kalshi": RK})); X, no = build(P, KE)
    gzip.open(OUT / "pairs.json.gz", "wt").write(json.dumps(X)); n = {}
    for x in X: n[x["g"]] = n.get(x["g"], 0) + 1
    say("PAIRS", len(X), n, "| markets", sum(len(x["p"]) for x in X), "| no partner", {f: (len(v), v[:3]) for f, v in no.items()})
    sys.argv = ["pairmin.py", str(OUT / "pairs.json.gz"), str(OUT), MIN]; runpy.run_path(str(Path(__file__).with_name("pairmin.py")), run_name="__main__")
