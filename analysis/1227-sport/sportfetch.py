"""Every buy of $20 and more made before a game's start, since 1 November, with the wallet; and all buys in the big slow questions ($400,000 and more). Polymarket's public lists, read only, on the server.
sportfetch.py OUT [MINUTES] [REQUESTS A SECOND] [BACK TO yyyy-mm-dd]
OUT/events.jsonl.gz: finished games of $5,000 and more, then slow questions. OUT/buys-NN.txt.zst, newest first, a line each: seconds before the line above, event (line number, from 0), token (line in tokens.txt), price, shares, wallet (line in wallets.txt).
The list of all buys can only be read backwards from now; OUT/state.json keeps the place, so that it goes on where it stopped."""
import gzip, http.client, json, resource, sys, time, urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import zstandard
try: from orjson import loads
except ImportError: from json import loads
from polysim.experts import RACES, SEARCHED
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); MINUTES = float(sys.argv[2]) if len(sys.argv) > 2 else 110; RATE = float(sys.argv[3]) if len(sys.argv) > 3 else 6.; FROM = date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else date(2026, 11, 1)
T0 = time.time(); GAME, BIG, PART = 5_000, 400_000, 250_000; conns, last, calls = {}, [0.], [0]; back = datetime(FROM.year, FROM.month, FROM.day, tzinfo=timezone.utc).timestamp()
def say(*a): print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)
def get(host, path, **q):
    for i in range(8):
        w = max(0., last[0] + 1 / RATE - time.time()); time.sleep(w); last[0] = time.time(); calls[0] += 1
        try:
            c = conns.get(host) or conns.setdefault(host, http.client.HTTPSConnection(host, timeout=40)); c.request("GET", path + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "polysim-research", "Accept-Encoding": "gzip"}); r = c.getresponse(); b = r.read()
            if r.status == 200: return loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
            say(host, r.status, b[:120]); 
            if r.status in (400, 404, 422): return None
        except Exception as x: say(host, type(x).__name__, str(x)[:100]); conns.pop(host, None)
        time.sleep(2 * (i + 1))
    raise SystemExit("gave up: " + path)
def stamp(s):
    try: return round(datetime.fromisoformat(str(s).replace("Z", "+00:00").replace(" ", "T").replace("+00:00:00", "+00:00") + ("" if "+" in str(s) or "Z" in str(s) else "+00:00")).timestamp())
    except ValueError:
        try: return round(datetime.strptime(str(s)[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
        except ValueError: return 0
def event(e, game):
    M = []
    for m in e.get("markets") or []:
        t, o, p = (json.loads(x) if isinstance(x, str) else x or [] for x in (m.get("clobTokenIds"), m.get("outcomes"), m.get("outcomePrices")))
        if len(t) == 2: M.append([m.get("groupItemTitle") or m.get("question") or "", [str(x) for x in t], o, [float(x) for x in p], stamp(m.get("closedTime")) if m.get("closed") else 0, round(float(m.get("volumeNum") or 0)), float((m.get("feeSchedule") or {}).get("rate") or 0) if m.get("feesEnabled") else 0., m.get("sportsMarketType") or "", stamp(m.get("gameStartTime")) if m.get("gameStartTime") else 0])
    return dict(id=e["id"], slug=e["slug"], title=e.get("title"), tags=[t.get("slug") for t in e.get("tags") or []], game=int(game), start=stamp(e.get("startTime")) if e.get("startTime") else 0, end=stamp(e.get("endDate")) if e.get("endDate") else 0, done=stamp(e.get("closedTime")) if e.get("closed") else 0, over=stamp(e.get("finishedTimestamp")) if e.get("finishedTimestamp") else 0, v=round(float(e.get("volume") or 0)), m=M)
def listing():
    """writes events.jsonl.gz line by line (nothing is kept: a million markets would fill a gigabyte); then only names and starts are read back"""
    f = OUT / "events.jsonl.gz"
    if not f.exists():
        seen, n, big, v = set(), 0, 0, 0; d = FROM; tmp = OUT / "events.tmp"
        with gzip.open(tmp, "wt", compresslevel=6) as fh:
            def put(e, game):
                x = event(e, game); seen.add(int(e["id"]))
                if x["m"]: fh.write(json.dumps(x, separators=(",", ":")) + "\n")
                return x["v"]
            while d <= datetime.now(timezone.utc).date():
                for page in range(40):
                    r = get("gamma-api.polymarket.com", "/events", tag_slug="games", closed="true", volume_min=GAME, end_date_min=f"{d}T00:00:00Z", end_date_max=f"{d + timedelta(days=1)}T00:00:00Z", limit=100, offset=100 * page, order="endDate", ascending="false") or []
                    for e in r:
                        if float(e.get("volume") or 0) >= GAME and int(e["id"]) not in seen: v += put(e, True); n += 1
                    if len(r) < 100: break
                d += timedelta(days=1)
            say("listed", n, "games, $", round(v / 1e6), "m")
            for tag in SEARCHED:
                for closed in ("true", "false"):
                    for page in range(20):
                        r = get("gamma-api.polymarket.com", "/events", tag_slug=tag, closed=closed, volume_min=BIG, limit=50, offset=50 * page, order="closedTime" if closed == "true" else "id", ascending="false") or []
                        for e in r:
                            if float(e.get("volume") or 0) >= BIG and int(e["id"]) not in seen and not RACES & {t.get("slug") for t in e.get("tags") or []} and (closed == "false" or stamp(e.get("closedTime")) >= back): put(e, False); big += 1
                        if len(r) < 50 or closed == "true" and stamp(r[-1].get("closedTime")) < back: break
        tmp.replace(f); say("and", big, "big slow questions |", calls[0], "requests")
    where = {}
    for i, line in enumerate(gzip.open(f, "rb")):
        e = loads(line); where[e["slug"]] = (i, (e["start"] or min((m[8] for m in e["m"] if m[8]), default=0)) if e["game"] else 1 << 40)
    say(len(where), "events in all"); return where
def names(path):
    """the lines of a list written before, as numbers"""
    return {number(x): i for i, x in enumerate(path.read_text().split())} if path.exists() else {}
def number(x): return int(x, 16) if len(x) == 12 else int(x) % ((1 << 61) - 1)     # wallets have 12 digits here, tokens 77
def slim():
    """events-slim.jsonl.gz: the same with only the markets that were bought"""
    K = names(OUT / "tokens.txt"); n = [0, 0]
    with gzip.open(OUT / "events-slim.jsonl.gz", "wt") as fh:
        for line in gzip.open(OUT / "events.jsonl.gz", "rb"):
            e = loads(line); m = e["m"]; e["m"] = [x for x in m if number(x[1][0]) in K or number(x[1][1]) in K]; n[0] += len(m); n[1] += len(e["m"]); fh.write(json.dumps(e, separators=(",", ":")) + "\n")
    say("slim list:", n[1], "of", n[0], "markets")
def main():
    where = listing(); st = OUT / "state.json"; S = json.loads(st.read_text()) if st.exists() else dict(cursor=None, part=0, prev=0, pages=0, kept=0, seen=0, top=0); fw, fk = OUT / "wallets.txt", OUT / "tokens.txt"; W, K = names(fw), names(fk); newW, newK = [], []
    buf, shown, live, other = [], time.time(), 0, 0; prev = S["prev"]; cur = S["cursor"]; at = prev or time.time()
    def save():
        nonlocal buf
        if buf: (OUT / f"buys-{S['part']:02d}.txt.zst").write_bytes(zstandard.ZstdCompressor(level=9).compress("\n".join(buf).encode())); S["part"] += 1; buf = []
        for f, new in ((fw, newW), (fk, newK)):
            with open(f, "a") as fh: fh.write("".join(x + "\n" for x in new))
            new.clear()
        S.update(cursor=cur, prev=prev); (OUT / "state.tmp").write_text(json.dumps(S)); (OUT / "state.tmp").replace(st)
    def place(d, new, x):
        k = number(x)
        if k not in d: d[k] = len(d); new.append(x)
        return d[k]
    end = "TIME IS UP"
    while time.time() - T0 < 60 * MINUTES:
        if at <= back: end = "ALL DONE"; break
        r = get("data-api.polymarket.com", "/v2/trades", limit=1000, side="BUY", filter_type="CASH", filter_amount=20, **({"cursor": cur} if cur else {}))
        if not r or not r.get("data"): end = "ALL DONE, the list has no more: " + str(r)[:200]; break
        for x in r["data"]:
            ts = int(x["timestamp"]); S["top"] = S["top"] or ts; g = where.get(x.get("event_slug")); at = ts
            if g is None: other += 1; continue
            if ts >= g[1]: live += 1; continue
            w = next((x[c] for c in ("proxy_wallet", "user_id", "proxyWallet", "wallet", "user", "address") if isinstance(x.get(c), str) and x[c].startswith("0x")), "0x" + "0" * 40)
            buf.append(f"{(prev or ts) - ts},{g[0]},{place(K, newK, str(x['token_id']))},{float(x['price']):.4g},{float(x['size']):.5g},{place(W, newW, w[2:14])}"); prev = ts; S["kept"] += 1
        S["pages"] += 1; S["seen"] += len(r["data"]); cur = r["pagination"].get("next_cursor")
        if len(buf) >= PART: save()
        if time.time() - shown > 300: shown = time.time(); say("back to", time.strftime("%d %b %H:%M", time.gmtime(at)), "|", S["pages"], "pages,", S["kept"], "buys kept,", live, "after the start,", other, "other,", len(W), "wallets,", len(K), "tokens, memory", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, "MB")
        if not cur: end = "ALL DONE, the list ends here,"; break
    save(); slim() if end != "TIME IS UP" else None
    say(end, "back to", time.strftime("%d %b %H:%M", time.gmtime(at)), S["kept"], "buys of", S["seen"], "|", live, "after the start,", other, "other |", len(W), "wallets,", len(K), "tokens,", calls[0], "requests, memory", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, "MB, files", [(p.name, round(p.stat().st_size / 1e6, 1)) for p in sorted(OUT.iterdir())])
if __name__ == "__main__": main()
