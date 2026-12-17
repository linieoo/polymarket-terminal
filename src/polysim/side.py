"""Data for markets beyond BTC Up/Down: Elon Musk post counts and daily
temperature markets (linie, 17 Dec: build a base for strategies there).

    polysim-side collect --out data/side            # live, runs until stopped
    polysim-side backfill --out data/side/hist --since 2026-10-01

Polymarket's rules (read 17 Dec):

- "Elon Musk # of tweets <dates>": buckets of 20 posts; resolves on the
  "Post Counter" of xtracker.polymarket.com (main posts, quotes, reposts;
  replies only when the tracker shows them), 12:00 PM ET to 12:00 PM ET.
- "Highest temperature in <city> on <date>": 2 F buckets (1 C abroad);
  resolves on the highest routine METAR temperature of that local day at
  one airport station (T-group tenths of C, converted, halves up);
  Weather Underground as the fallback.

Collect (every loop, each source on its own period):

- ``events``: Gamma events whose slug matches ``PATTERNS`` (open ones,
  found through their tags and a slug scan), every ``discover_s``.
- ``markets``: each tracked event again every ``markets_s``: per bucket its
  best bid/ask, last price, volume, liquidity, outcome prices.
- ``xtracker``: active trackings with their stats, and the tracked users'
  posts (id and time) since the earliest active tracking start.
- ``metar``: the latest routine observations of every station named in a
  tracked weather event's rules, every ``metar_s``.
- ``forecast``: Open-Meteo hourly temperature and the daily maximum from
  several models for each station, every ``forecast_s``.

Every record is one JSON line ``{"src", "ts", "data"}`` in
``<out>/<src>-YYYYMMDD.jsonl.gz`` (UTC day), so nothing is lost when a
format changes; parsing happens at analysis time.

Backfill: closed events of both kinds since ``--since`` with their buckets
and results, each bucket's price history (data-api ``v2/prices-history``), the
stations' hourly observations from the Iowa Environmental Mesonet ASOS
archive, Open-Meteo's archived forecasts for those days (``previous_day``
leads 0-3), and every xtracker tracking with its daily counts.
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

GAMMA = "https://gamma-api.polymarket.com"
PRICES = "https://data-api.polymarket.com/v2/prices-history"  # CLOB prices-history is 410 since NEX
XTRACKER = "https://xtracker.polymarket.com/api"
AWC = "https://aviationweather.gov/api/data"
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_PREV = "https://previous-runs-api.open-meteo.com/v1/forecast"
MESONET = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"

PATTERNS = {
    "elon": re.compile(r"^elon-musk-of-tweets"),
    "weather": re.compile(r"^(highest|lowest)-temperature-in-"),
}
TAGS = ("daily-temperature", "tweets-markets", "weather", "elon-musk")  # slugs as on Gamma, 17 Dec
MODELS = "best_match,gfs_seamless,ecmwf_ifs025,icon_seamless,gem_seamless,jma_seamless"
# "/KORD", "ids=EGLC", "(EGLC)": station links and names in the rules
STATION_RE = re.compile(r"(?:/|ids=|\()([A-Z]{4})(?=[/?#&)\s\"',.]|$)")
UA = {"User-Agent": "polysim-side/1", "Accept-Encoding": "gzip"}  # Gamma: pages over 50 are gzip-only

log = logging.getLogger("polysim.side")


def get(url: str, params: dict | None = None, timeout: float = 20.0, raw: bool = False, tries: int = 3):
    """GET, retried on 5xx, 429 and network errors (aviationweather.gov
    answers 502 now and then)."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params, doseq=True)}"
    for i in range(tries):
        try:
            return _get(url, timeout, raw)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or i == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if i == tries - 1:
                raise
        time.sleep(2 * (i + 1))


def _get(url: str, timeout: float, raw: bool):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        body = body.decode("utf-8", "replace")
    return body if raw else json.loads(body)


def kind_of(slug: str) -> str | None:
    for k, rx in PATTERNS.items():
        if rx.search(slug or ""):
            return k
    return None


def stations_of(ev: dict) -> list[str]:
    """ICAO station ids named in an event's rules (Weather Underground or
    Aviation Weather links), e.g. KORD for Chicago O'Hare."""
    text = " ".join([ev.get("description") or "", ev.get("resolutionSource") or ""] +
                    [(m.get("description") or "") + " " + (m.get("resolutionSource") or "")
                     for m in ev.get("markets") or []])
    out = []
    for s in STATION_RE.findall(text):
        if s not in out and s[0] in "KCEPLRVWYZONSUDFGHMT":  # ICAO regions; skips words like "HTTP"
            out.append(s)
    return out


def compact_market(m: dict) -> dict:
    keys = ("id", "slug", "question", "groupItemTitle", "clobTokenIds", "outcomes", "outcomePrices",
            "bestBid", "bestAsk", "lastTradePrice", "spread", "volume", "volumeNum", "liquidity",
            "liquidityNum", "closed", "active", "acceptingOrders", "umaResolutionStatus", "endDate",
            "orderPriceMinTickSize", "orderMinSize")
    return {k: m.get(k) for k in keys if k in m}


def compact_event(ev: dict, with_rules: bool = False) -> dict:
    out = {k: ev.get(k) for k in ("id", "slug", "title", "startDate", "endDate", "closed", "volume",
                                  "liquidity", "negRisk")}
    out["markets"] = [compact_market(m) for m in ev.get("markets") or []]
    if with_rules:
        out["description"] = ev.get("description")
        out["resolutionSource"] = ev.get("resolutionSource")
        out["tags"] = [t.get("slug") for t in ev.get("tags") or []]
        out["stations"] = stations_of(ev)
    return out


class Writer:
    def __init__(self, out: Path) -> None:
        self.out = out
        out.mkdir(parents=True, exist_ok=True)
        self.fh: dict[str, tuple[str, gzip.GzipFile]] = {}

    def write(self, src: str, data) -> None:
        day = time.strftime("%Y%m%d", time.gmtime())
        cur = self.fh.get(src)
        if cur is None or cur[0] != day:
            if cur is not None:
                cur[1].close()
            cur = (day, gzip.open(self.out / f"{src}-{day}.jsonl.gz", "at"))
            self.fh[src] = cur
        cur[1].write(json.dumps({"src": src, "ts": int(time.time() * 1000), "data": data},
                                separators=(",", ":")) + "\n")
        cur[1].flush()

    def close(self) -> None:
        for _, f in self.fh.values():
            f.close()


def find_events(closed: bool, limit_pages: int = 20, since: str | None = None) -> dict[str, dict]:
    """Events of the tracked kinds, by tag and by a slug-ordered scan."""
    found: dict[str, dict] = {}
    # the slug scan over all events is for open ones only (closed: far too many)
    queries = [{"tag_slug": t} for t in TAGS] + ([] if closed else [{}])
    if closed and since:
        # Gamma stops at offset ~2,000 (422), ~40 weather events end each day: ask 2 days at a time
        d, end = datetime.fromisoformat(since[:10]), datetime.now(timezone.utc).replace(tzinfo=None)
        spans = []
        while d < end:
            spans.append({"end_date_min": d.strftime("%Y-%m-%d"),
                          "end_date_max": (d + timedelta(days=2)).strftime("%Y-%m-%d")})
            d += timedelta(days=2)
        queries = [q | sp for q in queries for sp in spans]
    n = 100  # Gamma serves at most 100 events a page (17 Dec)
    for q in queries:
        for page in range(limit_pages if q else 3 * limit_pages):
            params = {"closed": str(closed).lower(), "limit": n, "offset": n * page, **q}
            if not q:
                params.update({"order": "endDate", "ascending": "false"})
            try:
                evs = get(f"{GAMMA}/events", params)
            except Exception as e:  # noqa: BLE001 - one bad page must not stop the scan
                log.warning("gamma events %s page %d: %s", q, page, e)
                break
            if not evs:
                break
            for ev in evs:
                if kind_of(ev.get("slug", "")) and ev["slug"] not in found:
                    found[ev["slug"]] = ev
            if len(evs) < n:
                break
            time.sleep(0.3)
    return found


class Collector:
    def __init__(self, out: Path, discover_s: int = 600, markets_s: int = 60, xtracker_s: int = 60,
                 posts_s: int = 120, metar_s: int = 300, forecast_s: int = 3600) -> None:
        self.w = Writer(out)
        self.every = {"discover": discover_s, "markets": markets_s, "xtracker": xtracker_s, "posts": posts_s,
                      "metar": metar_s, "forecast": forecast_s}
        self.last = {k: 0.0 for k in self.every}
        self.events: dict[str, dict] = {}  # slug -> compact event with rules
        self.station_info: dict[str, dict] = {}
        self.post_ids: set[str] = set()

    def stations(self) -> list[str]:
        out: list[str] = []
        for ev in self.events.values():
            for s in ev.get("stations") or []:
                if s not in out:
                    out.append(s)
        return out

    def discover(self) -> None:
        found = find_events(closed=False, limit_pages=10)
        new = [s for s in found if s not in self.events]
        for slug, ev in found.items():
            self.events[slug] = compact_event(ev, with_rules=True) | {"kind": kind_of(slug)}
        for slug in [s for s in self.events if s not in found]:
            del self.events[slug]  # closed or gone: the last markets row has its final state
        self.w.write("events", {"open": sorted(self.events), "new": [self.events[s] for s in new]})
        missing = [s for s in self.stations() if s not in self.station_info]
        if missing:
            try:
                info = get(f"{AWC}/stationinfo", {"ids": ",".join(missing), "format": "json"})
                for st in info or []:
                    sid = st.get("icaoId") or st.get("id")
                    if sid:
                        self.station_info[sid] = {"lat": st.get("lat"), "lon": st.get("lon"),
                                                  "name": st.get("site"), "elev": st.get("elev")}
                self.w.write("stations", self.station_info)
            except Exception as e:  # noqa: BLE001
                log.warning("stationinfo: %s", e)
        log.info("tracking %d events (%d new), %d stations", len(self.events), len(new), len(self.stations()))

    def markets(self) -> None:
        for slug in list(self.events):
            try:
                evs = get(f"{GAMMA}/events", {"slug": slug, "_": time.time_ns() // 1_000_000})
            except Exception as e:  # noqa: BLE001
                log.warning("event %s: %s", slug, e)
                continue
            if evs:
                self.w.write("markets", compact_event(evs[0]))
            time.sleep(0.2)

    def xtracker(self) -> None:
        try:
            trk = get(f"{XTRACKER}/trackings", {"activeOnly": "true"})
            data = trk.get("data", trk) if isinstance(trk, dict) else trk
            stats = []
            for t in data or []:
                try:
                    s = get(f"{XTRACKER}/trackings/{t['id']}", {"includeStats": "true"})
                    stats.append(s.get("data", s) if isinstance(s, dict) else s)
                except Exception as e:  # noqa: BLE001
                    log.warning("tracking %s: %s", t.get("id"), e)
            self.w.write("xtracker", {"trackings": data, "stats": stats})
        except Exception as e:  # noqa: BLE001
            log.warning("xtracker: %s", e)

    def posts(self) -> None:
        since = (datetime.now(timezone.utc) - timedelta(days=8)).strftime("%Y-%m-%d")
        for handle in ("elonmusk",):
            try:
                r = get(f"{XTRACKER}/users/{handle}/posts", {"platform": "X", "startDate": since})
            except Exception as e:  # noqa: BLE001
                log.warning("posts %s: %s", handle, e)
                continue
            posts = r.get("data", r) if isinstance(r, dict) else r
            new = [p for p in posts or [] if str(p.get("id")) not in self.post_ids]
            for p in new:
                self.post_ids.add(str(p.get("id")))
            if new:
                self.w.write("posts", {"handle": handle, "posts": new})

    def metar(self) -> None:
        st = self.stations()
        for i in range(0, len(st), 20):
            try:
                obs = get(f"{AWC}/metar", {"ids": ",".join(st[i:i + 20]), "format": "json", "hours": 3})
                self.w.write("metar", obs)
            except Exception as e:  # noqa: BLE001
                log.warning("metar: %s", e)

    def forecast(self) -> None:
        for sid, info in self.station_info.items():
            if info.get("lat") is None:
                continue
            try:
                fc = get(OPEN_METEO, {"latitude": info["lat"], "longitude": info["lon"], "hourly": "temperature_2m",
                                      "daily": "temperature_2m_max,temperature_2m_min", "models": MODELS,
                                      "timezone": "auto", "forecast_days": 4, "temperature_unit": "celsius"})
                self.w.write("forecast", {"station": sid, "fc": fc})
            except Exception as e:  # noqa: BLE001
                log.warning("forecast %s: %s", sid, e)
            time.sleep(0.5)

    def run(self) -> None:
        order = ("discover", "markets", "xtracker", "posts", "metar", "forecast")
        while True:
            for k in order:
                now = time.time()
                if now - self.last[k] >= self.every[k]:
                    self.last[k] = now
                    t0 = time.time()
                    try:
                        getattr(self, k)()
                    except Exception:  # noqa: BLE001 - a source failing must not stop the others
                        log.exception("%s failed", k)
                    log.debug("%s took %.1f s", k, time.time() - t0)
            time.sleep(1.0)


def _ts(iso: str | None) -> int | None:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()) if iso else None


def price_history(token: str, ev: dict) -> dict:
    """The token's price from the event's start to an hour past its end, in
    the finest buckets data-api still keeps for that age (1 min for at least
    7 days, 5 min 60 days, 30 min 90 days; older: 3 h), as
    ``{"bucket_s", "points": [[ts, price], ...]}``. Ranges are at most 15 days."""
    now = int(time.time())
    end = min(now, (_ts(ev.get("endDate")) or now) + 3600)
    start = _ts(ev.get("startDate")) or end - 15 * 86400
    age = now - start
    bucket = 60 if age < 6 * 86400 else 300 if age < 58 * 86400 else 1800 if age < 88 * 86400 else 10800
    pts: list = []
    for a in range(start, end, 15 * 86400):
        params = {"token_id": token, "start": a, "end": min(end, a + 15 * 86400), "bucket_seconds": bucket}
        while True:  # pages of up to 10,000 points; a cursor needs the other params again
            r = get(PRICES, params)
            pts += [[p["timestamp"], p["price"]] for p in r.get("data") or []]
            page = r.get("pagination") or {}
            if not page.get("has_more") or not page.get("next_cursor"):
                break
            params = {**params, "cursor": page["next_cursor"]}
            time.sleep(0.1)
        time.sleep(0.1)
    return {"bucket_s": bucket, "points": pts}


def backfill(out: Path, since: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    evs = find_events(closed=True, limit_pages=200, since=since)
    log.info("backfill: %d closed events since %s", len(evs), since)
    with gzip.open(out / "events.jsonl.gz", "wt") as fh:
        for ev in evs.values():
            fh.write(json.dumps(compact_event(ev, with_rules=True) | {"kind": kind_of(ev["slug"])}) + "\n")
    # bucket price histories
    hist = out / "prices"
    hist.mkdir(exist_ok=True)
    for slug, ev in evs.items():
        dest = hist / f"{slug}.json.gz"
        if dest.exists():
            continue
        series = {}
        for m in ev.get("markets") or []:
            toks = m.get("clobTokenIds")
            toks = json.loads(toks) if isinstance(toks, str) else toks
            if not toks:
                continue
            try:
                series[m.get("groupItemTitle") or m.get("slug")] = price_history(toks[0], ev)
            except Exception as e:  # noqa: BLE001
                series[m.get("groupItemTitle") or m.get("slug")] = {"error": str(e)[:200]}
        with gzip.open(dest, "wt") as fh:
            json.dump(series, fh)
    # stations: observations and archived forecasts
    stations = sorted({s for ev in evs.values() for s in stations_of(ev)})
    (out / "stations.json").write_text(json.dumps(stations))
    start = since[:10]
    end = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        info = get(f"{AWC}/stationinfo", {"ids": ",".join(stations), "format": "json"}) if stations else []
    except Exception as e:  # noqa: BLE001
        log.warning("stationinfo: %s", e)
        info = []
    (out / "stationinfo.json").write_text(json.dumps(info))
    for st in stations:
        dest = out / f"asos-{st}.csv"
        if not dest.exists():
            sid = st[1:] if st.startswith("K") else st  # the Mesonet names US stations without the K
            y1, m1, d1 = start.split("-")
            y2, m2, d2 = end.split("-")
            try:
                body = get(MESONET, {"station": sid, "data": ["tmpf", "metar"], "year1": y1, "month1": m1,
                                     "day1": d1, "year2": y2, "month2": m2, "day2": d2, "tz": "Etc/UTC",
                                     "format": "onlycomma", "latlon": "no", "report_type": [3, 4]},
                           timeout=120, raw=True)
                dest.write_text(body)
            except Exception as e:  # noqa: BLE001
                log.warning("mesonet %s: %s", st, e)
            time.sleep(1.0)
    for s in info or []:
        sid = s.get("icaoId") or s.get("id")
        dest = out / f"forecast-{sid}.json.gz"
        if dest.exists() or s.get("lat") is None:
            continue
        try:
            fc = get(OPEN_METEO_PREV, {"latitude": s["lat"], "longitude": s["lon"],
                                       "hourly": "temperature_2m,temperature_2m_previous_day1,"
                                                 "temperature_2m_previous_day2,temperature_2m_previous_day3",
                                       "models": MODELS, "start_date": start, "end_date": end, "timezone": "auto"},
                     timeout=120)
            with gzip.open(dest, "wt") as fh:
                json.dump(fc, fh)
        except Exception as e:  # noqa: BLE001
            log.warning("forecast archive %s: %s", sid, e)
        time.sleep(1.0)
    # xtracker: every tracking with its daily counts, and the posts since
    try:
        trk = get(f"{XTRACKER}/trackings", {"activeOnly": "false"})
        data = trk.get("data", trk) if isinstance(trk, dict) else trk
        full = []
        for t in data or []:
            try:
                s = get(f"{XTRACKER}/trackings/{t['id']}", {"includeStats": "true"})
                full.append(s.get("data", s) if isinstance(s, dict) else s)
            except Exception as e:  # noqa: BLE001
                full.append({"id": t.get("id"), "error": str(e)[:200]})
            time.sleep(0.2)
        (out / "xtracker-trackings.json").write_text(json.dumps(full))
        posts = get(f"{XTRACKER}/users/elonmusk/posts", {"platform": "X", "startDate": start, "endDate": end},
                    timeout=120)
        with gzip.open(out / "xtracker-posts-elonmusk.json.gz", "wt") as fh:
            json.dump(posts, fh)
    except Exception as e:  # noqa: BLE001
        log.warning("xtracker backfill: %s", e)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Collect data for Elon Musk post-count and temperature markets")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--out", default="data/side")
    c.add_argument("--once", action="store_true", help="one pass of every source, then exit (a test)")
    b = sub.add_parser("backfill")
    b.add_argument("--out", default="data/side/hist")
    b.add_argument("--since", default="2026-10-01")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.cmd == "collect":
        col = Collector(Path(args.out))
        if args.once:
            for k in ("discover", "markets", "xtracker", "posts", "metar", "forecast"):
                getattr(col, k)()
            col.w.close()
            return
        col.run()
    else:
        backfill(Path(args.out), args.since)


if __name__ == "__main__":
    main()
