"""Paper bots for the daily temperature markets ("Highest temperature in Paris on December 27?").

    polysim-temps --out data/paper-temps --bot w1 --bot w2 --param w2.kinds=low

For every day Polymarket asks how warm it gets at some fifty airports, and at half of them how cold, in eleven ranges
of one degree Celsius or two degrees Fahrenheit. The airport's routine weather reports (METAR) settle it.
"""

from __future__ import annotations

import gzip
import json
import logging
import math
import re
import time
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .desk import Desk, Holding, Order, read_args
from .kalshi import SERIES, Kalshi
from .official import fetch_results
from .slow import GAMMA, MIN_SHARES, fee_of, fetch, fetch_books, side_levels
from .slowfeed import Book

AWC = "https://aviationweather.gov/api/data/metar"
METEO = "https://{}.open-meteo.com"  # single-runs-api, api or ensemble-api
HOUR, DAY = 3600.0, 86400.0
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"), 1)}

# city as the markets' names write it -> airport, time zone, latitude, longitude
PLACES = {
    "amsterdam": ("EHAM", "Europe/Amsterdam", 52.315, 4.79),
    "ankara": ("LTAC", "Europe/Istanbul", 40.128, 32.995),
    "atlanta": ("KATL", "America/New_York", 33.63, -84.442),
    "austin": ("KAUS", "America/Chicago", 30.183, -97.681),
    "beijing": ("ZBAA", "Asia/Shanghai", 40.082, 116.603),
    "buenos-aires": ("SAEZ", "America/Argentina/Buenos_Aires", -34.822, -58.536),
    "busan": ("RKPK", "Asia/Seoul", 35.179, 128.938),
    "cape-town": ("FACT", "Africa/Johannesburg", -33.965, 18.602),
    "chengdu": ("ZUUU", "Asia/Shanghai", 30.576, 103.95),
    "chicago": ("KORD", "America/Chicago", 41.96, -87.932),
    "chongqing": ("ZUCK", "Asia/Shanghai", 29.718, 106.639),
    "dallas": ("KDAL", "America/Chicago", 32.838, -96.836),
    "denver": ("KDEN", "America/Denver", 39.847, -104.656),
    "guangzhou": ("ZGGG", "Asia/Shanghai", 23.392, 113.307),
    "helsinki": ("EFHK", "Europe/Helsinki", 60.327, 24.957),
    "houston": ("KHOU", "America/Chicago", 29.646, -95.282),
    "istanbul": ("LTFM", "Europe/Istanbul", 41.262, 28.74),
    "jeddah": ("OEJN", "Asia/Riyadh", 21.685, 39.166),
    "karachi": ("OPKC", "Asia/Karachi", 24.902, 67.139),
    "kuala-lumpur": ("WMKK", "Asia/Kuala_Lumpur", 2.747, 101.714),
    "london": ("EGLC", "Europe/London", 51.505, 0.055),
    "los-angeles": ("KLAX", "America/Los_Angeles", 33.938, -118.387),
    "lucknow": ("VILK", "Asia/Kolkata", 26.761, 80.889),
    "madrid": ("LEMD", "Europe/Madrid", 40.466, -3.555),
    "manila": ("RPLL", "Asia/Manila", 14.507, 121.004),
    "mexico-city": ("MMMX", "America/Mexico_City", 19.436, -99.072),
    "miami": ("KMIA", "America/New_York", 25.788, -80.317),
    "milan": ("LIMC", "Europe/Rome", 45.631, 8.728),
    "moscow": ("UUWW", "Europe/Moscow", 55.592, 37.261),
    "munich": ("EDDM", "Europe/Berlin", 48.348, 11.813),
    "nyc": ("KLGA", "America/New_York", 40.779, -73.88),
    "panama-city": ("MPMG", "America/Panama", 8.967, -79.555),
    "paris": ("LFPB", "Europe/Paris", 48.967, 2.428),
    "qingdao": ("ZSQD", "Asia/Shanghai", 36.362, 120.087),
    "san-francisco": ("KSFO", "America/Los_Angeles", 37.62, -122.366),
    "sao-paulo": ("SBGR", "America/Sao_Paulo", -23.432, -46.469),
    "seattle": ("KSEA", "America/Los_Angeles", 47.445, -122.314),
    "seoul": ("RKSI", "Asia/Seoul", 37.469, 126.451),
    "shanghai": ("ZSPD", "Asia/Shanghai", 31.146, 121.8),
    "shenzhen": ("ZGSZ", "Asia/Shanghai", 22.639, 113.803),
    "singapore": ("WSSS", "Asia/Singapore", 1.368, 103.982),
    "taipei": ("RCSS", "Asia/Taipei", 25.069, 121.552),
    "tel-aviv": ("LLBG", "Asia/Jerusalem", 32.011, 34.887),
    "tokyo": ("RJTT", "Asia/Tokyo", 35.553, 139.781),
    "toronto": ("CYYZ", "America/Toronto", 43.679, -79.629),
    "warsaw": ("EPWA", "Europe/Warsaw", 52.163, 20.961),
    "wellington": ("NZWN", "Pacific/Auckland", -41.331, 174.806),
    "wuhan": ("ZHHH", "Asia/Shanghai", 30.783, 114.205),
}
STATIONS = {v[0]: v for v in PLACES.values()}

log = logging.getLogger("polysim.temps")


# ------------------------------------------------------------------ markets
@dataclass
class Range:
    """One yes/no market: is the highest (or lowest) temperature of the day ``lo`` to ``hi``, in whole degrees?"""

    slug: str
    condition: str
    event: str
    name: str
    lo: int | None  # None: no lower end
    hi: int | None  # None: no upper end
    unit: str  # C or F
    high: bool  # the day's highest temperature, or its lowest
    city: str
    station: str
    start: float  # the day, midnight to midnight at the place
    end: float
    yes: str
    no: str
    fee_rate: float


def degrees(name: str) -> tuple[int | None, int | None, str] | None:
    """'46°F to 47°F', '-3°C', '18°C or below', '58°F or higher' -> lower end, upper end, unit."""
    name = name.replace("−", "-").replace("º", "°").replace(" ", "")
    if x := re.fullmatch(r"(-?\d+)°([CF])or(below|lower|higher|above)", name):
        n = int(x[1])
        return (None, n, x[2]) if x[3] in ("below", "lower") else (n, None, x[2])
    if x := re.fullmatch(r"(-?\d+)(?:°[CF])?(?:to|-)(-?\d+)°([CF])", name):
        return int(x[1]), int(x[2]), x[3]
    if x := re.fullmatch(r"(-?\d+)°([CF])", name):
        return int(x[1]), int(x[1]), x[2]
    return None


def local_day(zone: str, day: date) -> tuple[float, float]:
    at = lambda d: datetime(d.year, d.month, d.day, tzinfo=ZoneInfo(zone)).timestamp()
    return at(day), at(day + timedelta(days=1))


def read_event(e: dict) -> list[Range]:
    """The open ranges of a Gamma event, coldest first, or nothing when it is not a market we understand."""
    slug = e.get("slug", "")
    x = re.fullmatch(rf"(highest|lowest)-temperature-in-(.+)-on-({'|'.join(MONTHS)})-(\d+)-(20\d\d)", slug)
    if not x or x[2] not in PLACES:
        return []
    station, zone, _, _ = PLACES[x[2]]
    source = e.get("resolutionSource") or next((m.get("resolutionSource") for m in e.get("markets") or [] if m.get("resolutionSource")), "")
    if "aviationweather.gov" not in source or f"ids={station}" not in source:
        log.warning("%s is settled by %s, not by %s: left out", slug, source[:80], station)
        return []
    span, out = local_day(zone, date(int(x[5]), MONTHS[x[3]], int(x[4]))), []
    for m in e.get("markets") or []:
        ids, sides = (json.loads(v) if isinstance(v, str) else v or [] for v in (m.get("clobTokenIds"), m.get("outcomes")))
        ends = degrees(m.get("groupItemTitle") or "")
        if ends is None or len(ids) != 2 or sides != ["Yes", "No"]:
            log.warning("%s: %r is no range we can read: event left out", slug, m.get("groupItemTitle"))
            return []
        fee = float((m.get("feeSchedule") or {}).get("rate", 0.01)) if m.get("feesEnabled", True) else 0.0
        out.append(Range(m.get("slug", ""), m.get("conditionId", ""), slug, m["groupItemTitle"], ends[0], ends[1], ends[2], x[1] == "highest",
                         x[2], station, *span, str(ids[0]), str(ids[1]), fee))
    out.sort(key=lambda r: -math.inf if r.lo is None else r.lo)
    whole = len(out) > 2 and out[0].lo is None and out[-1].hi is None and all(a.hi is not None and b.lo == a.hi + 1 for a, b in zip(out, out[1:]))
    if not whole:
        log.warning("%s: its ranges leave gaps: left out", slug)
    return out if whole else []


# ----------------------------------------------------------------- reports
def reading(raw: str) -> int | None:
    """The temperature of a report in tenths of a degree C, as the markets' rules read it: the T group of the remarks, else
    the whole degrees in the body."""
    body, _, remarks = raw.partition(" RMK")
    if x := re.search(r"\bT([01])(\d{3})[01]\d{3}\b", remarks):
        return (-1 if x[1] == "1" else 1) * int(x[2])
    if x := re.search(r"\s(M?)(\d\d)/(?:M?\d\d|//)?(?=\s|$)", body):
        return (-1 if x[1] else 1) * int(x[2]) * 10
    return None


def whole(tenths: int, unit: str) -> int:
    """Whole degrees as the rules round them: halves up."""
    return (tenths + 5) // 10 if unit == "C" else (9 * tenths + 1625) // 50


class Reports:
    """The airports' routine reports, as the public feed shows them."""

    def __init__(self, get=fetch) -> None:
        self.get = get
        self.temps: dict[str, dict[int, int]] = {s: {} for s in STATIONS}  # station -> time of the report -> tenths of a degree C
        self.got = 0.0  # when the feed last answered

    def update(self, now: float) -> None:
        hours, names = 40 if not self.got else 3 + int((now - self.got) // HOUR), sorted(STATIONS)
        for i in range(0, len(names), 24):
            for r in self.get(f"{AWC}?ids={','.join(names[i:i + 24])}&format=json&hours={hours}") or []:
                raw = r.get("rawOb") or ""
                if r.get("icaoId") in self.temps and r.get("metarType") != "SPECI" and not raw.startswith("SPECI") and (v := reading(raw)) is not None:
                    self.temps[r["icaoId"]][int(r["obsTime"])] = v
        self.got = now
        for x in self.temps.values():
            for t in [t for t in x if t < now - 3 * DAY]:
                del x[t]

    def of(self, station: str, start: float, end: float) -> list[tuple[int, int]]:
        """(time, tenths) of the reports from ``start`` up to ``end``, oldest first."""
        return sorted((t, v) for t, v in self.temps[station].items() if start <= t < end)

    def last(self, station: str, now: float) -> tuple[int, int] | None:
        """(time, tenths) of the newest report, if it is not older than some two hours."""
        t = max(self.temps[station], default=0)
        return (t, self.temps[station][t]) if now - t < 2.2 * HOUR else None

    def overdue(self, station: str, now: float) -> bool:
        """Whether the airport has made a report by now that we don't know: whoever gets it earlier trades on it."""
        times = sorted(self.temps[station])[-7:]
        if len(times) < 3:
            return True
        gaps = sorted(b - a for a, b in zip(times, times[1:]))
        return now > times[-1] + gaps[len(gaps) // 2] - 60

    def at_hour(self, station: str, t: int) -> float | None:
        """Degrees C at a full hour: the report nearest to it if within 10 minutes, else the line between its neighbours."""
        x = self.temps[station]
        a, b = max((u for u in x if u < t), default=-math.inf), min((u for u in x if u >= t), default=math.inf)
        if min(t - a, b - t) <= 600:
            return x[a if t - a <= b - t else b] / 10
        if min(t - a, b - t) > 2400 or max(t - a, b - t) > 5400:
            return None
        return (x[a] + (x[b] - x[a]) * (t - a) / (b - a)) / 10


# --------------------------------------------------------------- forecasts
@dataclass(frozen=True)
class Model:
    """A weather model, as Open-Meteo hands it out."""

    name: str  # how its forecasts are asked for
    news: str  # the folder of the file that tells its newest run
    every: int  # hours between the runs we read
    delay: float  # hours from the start of a run until it can be read, as measured on 26 December 2026
    host: str = "single-runs-api"  # where its runs are read; "files": another program puts them into our folder
    only: str = ""  # the first letter of the only airports it covers


MODELS = {
    "ifs": Model("ecmwf_ifs", "ecmwf_ifs", 6, 6.55),
    "aifs": Model("ecmwf_aifs025_single", "ecmwf_aifs025_single", 6, 5.66),
    "gfs": Model("gfs_seamless", "ncep_gfs013", 6, 5.4),
    "icon": Model("icon_seamless", "dwd_icon", 6, 5.41),
    "gem": Model("gem_global", "cmc_gem_gdps_15km", 12, 5.05),
    "ukmo": Model("ukmo_global_deterministic_10km", "ukmo_global_deterministic_10km", 6, 7.22),
    "arpege": Model("meteofrance_arpege_world025", "meteofrance_arpege_world025", 6, 4.7),
    "jma": Model("jma_gsm", "jma_gsm", 6, 9.5),
    "nbm": Model("ncep_nbm_conus", "ncep_nbm_conus", 3, 0.95, "api", "K"),
    "google": Model("google_weathernext3_ensemble_mean", "google_weathernext3_ensemble_mean", 6, 9.65, "ensemble-api"),
    "wn3": Model("", "", 1, 7.2, "files"),  # the same from Google's own storage (weathernext.py): every hour, and sooner
}
GOOGLE = "wn3", "google"
OLDER = range(3, 9)  # hours before the newest run: what Google said then is in the prices by now
FRESH_H = 10.0  # Google's runs are here 6 to 8.5 hours after their start; bots that live from their news wait when the newest one is older
REACH = 84  # hours of a run that are kept
KEEP_H = 54.0  # a run is forgotten this long after its start
LEARN = range(12, 24)  # a model's errors are taken from these hours of its 00 and 12 UTC runs
HALF_D, SHY = 15.0, 4.0  # an error's weight halves every HALF_D days, and SHY days without any error are added


def started(path: Path) -> int:
    """When the run in a file (model-YYYYMMDDHH.json.gz) began."""
    return int(datetime.strptime(path.name.split("-")[1][:10], "%Y%m%d%H").replace(tzinfo=timezone.utc).timestamp())


class Weather:
    """The newest runs of every model at every airport, corrected by how far off the model usually is there at that hour of
    the day. Runs and errors are kept in ``folder``: they survive a restart, and make later tests possible."""

    def __init__(self, folder: Path, models=MODELS, get=fetch) -> None:
        self.folder, self.models, self.get = folder, {m: MODELS[m] for m in models}, get
        self.runs: dict[str, dict[int, dict[str, list[float | None]]]] = {m: {} for m in self.models}  # model -> start -> airport -> degrees C by hour
        self.read_at: dict[str, float] = {}  # model -> when its newest run was read, if that was soon after it came out
        self.ask_at = dict.fromkeys(self.models, 0.0)
        self.tries = dict.fromkeys(self.models, 0)
        self.off: dict[str, dict[str, list[list[float]]]] = {m: {} for m in self.models}  # model -> airport -> hour (UTC) -> [sum of errors, weight]
        self.learned = dict.fromkeys(self.models, 0)  # start of the last run whose errors are in
        self.version = 0  # grows with everything new
        folder.mkdir(parents=True, exist_ok=True)
        if (path := folder / "errors.json").exists():
            x = json.loads(path.read_text())
            self.off |= {m: v for m, v in x["off"].items() if m in self.models}
            self.learned |= {m: v for m, v in x["learned"].items() if m in self.models}
        for path in sorted(folder.glob("*.json.gz")):
            if (m := path.name.partition("-")[0]) in self.models:
                self.runs[m][started(path)] = None  # read when it is needed

    def airports(self, m: str) -> list[str]:
        return sorted(s for s in STATIONS if s.startswith(self.models[m].only))

    def path(self, m: str, start: int) -> Path:
        return self.folder / f"{m}-{datetime.fromtimestamp(start, timezone.utc):%Y%m%d%H}.json.gz"

    def ask(self, m: str, start: int) -> dict[str, list[float | None]]:
        """One run at all airports."""
        x, names = self.models[m], self.airports(m)
        more = {"single-runs-api": f"&run={datetime.fromtimestamp(start, timezone.utc):%Y-%m-%dT%H:%M}&forecast_hours={REACH}"}.get(x.host, "&past_days=1&forecast_days=4")
        rows = self.get(f"{METEO.format(x.host)}/v1/{'ensemble' if x.host == 'ensemble-api' else 'forecast'}?latitude={','.join(str(STATIONS[s][2]) for s in names)}"
                        f"&longitude={','.join(str(STATIONS[s][3]) for s in names)}&hourly=temperature_2m&models={x.name}&timezone=GMT{more}")
        out = {}
        for s, r in zip(names, rows if isinstance(rows, list) else [rows], strict=True):
            first = datetime.fromisoformat(r["hourly"]["time"][0]).replace(tzinfo=timezone.utc).timestamp()
            skip = int((start - first) // HOUR)
            out[s] = r["hourly"]["temperature_2m"][skip:skip + REACH] if skip >= 0 else []
        if sum(any(v is not None for v in x) for x in out.values()) < 0.7 * len(names):
            raise ValueError(f"run {start} of {x.name} is empty")
        return out

    def run(self, m: str, start: int) -> dict[str, list[float | None]] | None:
        """A run from memory, or from the disk."""
        if self.runs[m].get(start) is None and start in self.runs[m]:
            try:
                self.runs[m][start] = json.loads(gzip.decompress(self.path(m, start).read_bytes()))
            except (OSError, ValueError, EOFError):  # cut short by a kill
                del self.runs[m][start]
        return self.runs[m].get(start)

    def same(self, m: str, old: int, new: int, temps: dict[str, list[float | None]]) -> bool:
        """Whether two runs say the same for all hours they share: then it is one run under two names."""
        before, k = self.run(m, old) or {}, (new - old) // 3600
        return bool(before) and all(temps.get(s, [])[12:60] == v[12 + k:60 + k] for s, v in before.items())

    def keep(self, m: str, start: int, temps: dict[str, list[float | None]]) -> None:
        self.runs[m][start] = temps
        self.path(m, start).write_bytes(gzip.compress(json.dumps(temps, separators=(",", ":")).encode()))

    def update(self, now: float, reports: Reports) -> None:
        """Read the runs that have come in, and learn from those whose hours are over."""
        for m, x in self.models.items():
            if now < self.ask_at[m]:
                continue
            if x.host == "files":
                self.arrived(m, now)
            else:
                self.fetch(m, now)
            for old in [t for t in self.runs[m] if t < now - KEEP_H * HOUR]:
                del self.runs[m][old]
            self.learn(m, now, reports)

    def arrived(self, m: str, now: float) -> None:
        """Note the runs that another program has put into the folder."""
        for path in self.folder.glob(f"{m}-*.json.gz"):
            start = started(path)
            if start not in self.runs[m] and start >= now - KEEP_H * HOUR:
                self.runs[m][start] = None
                self.version += 1
                if now - start < (self.models[m].delay + 1.5) * HOUR:
                    self.read_at[m] = now
                    log.info("%s: run of %s is here %.2f h after its start", m, datetime.fromtimestamp(start, timezone.utc).strftime("%d %b %H UTC"), (now - start) / HOUR)
        self.ask_at[m] = now + 60

    def fetch(self, m: str, now: float) -> None:
        """Ask Open-Meteo for the newest run."""
        x = self.models[m]
        try:
            news = self.get(f"{METEO.format('ensemble-api' if x.host == 'ensemble-api' else 'api')}/data/{x.news}/static/meta.json")
            start = int(news["last_run_initialisation_time"])
            start -= start % int(x.every * HOUR)
            if x.host != "single-runs-api" and start not in self.runs[m] and now < (ready := news["last_run_availability_time"] + 660):
                self.ask_at[m] = ready  # its servers need some ten minutes until all of them have the new run
                return
            if start not in self.runs[m]:
                temps = self.ask(m, start)
                if x.host != "single-runs-api" and self.runs[m] and self.same(m, max(self.runs[m]), start, temps):
                    raise ValueError(f"run {start} is still the one before")
                self.keep(m, start, temps)
                self.version += 1
                if now - start < (x.delay + 1.5) * HOUR:  # not one that has been out for hours when the program starts
                    self.read_at[m] = now
                log.info("%s: run of %s read %.2f h after its start", m, datetime.fromtimestamp(start, timezone.utc).strftime("%d %b %H UTC"), (now - start) / HOUR)
            self.tries[m] = 0
            # the next one is due a while from now; from a quarter of an hour before that on we look every other minute, later less often
            due = start + (x.every + x.delay) * HOUR - 900
            self.ask_at[m] = due if now < due else now + (120 if now < due + 2 * HOUR else 900)
        except (OSError, ValueError, KeyError, TypeError) as e:
            self.tries[m] += 1
            self.ask_at[m] = now + min(120 * 2 ** self.tries[m], 3600)
            log.warning("%s: %s %s", m, type(e).__name__, str(e)[:160])

    def learn(self, m: str, now: float, reports: Reports) -> None:
        """Take in the errors of the 00 and 12 UTC runs whose hours 12 to 23 are over."""
        x, half = self.models[m], int(12 * HOUR)
        start = max(self.learned[m] + half, int(now - KEEP_H * HOUR) // half * half + half)
        while start + 24.5 * HOUR <= now:
            try:
                run = self.run(m, start) or (self.ask(m, start) if x.host not in ("ensemble-api", "files") else None)
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("%s: no errors of the run of %s: %s", m, datetime.fromtimestamp(start, timezone.utc).strftime("%d %b %H UTC"), str(e)[:160])
                run = None
            for s, temps in (run or {}).items():
                table = self.off[m].setdefault(s, [[0.0, 0.0] for _ in range(24)])
                for k in LEARN:
                    t = start + k * int(HOUR)
                    seen, said, cell = reports.at_hour(s, t), temps[k] if k < len(temps) else None, table[t // 3600 % 24]
                    cell[0] *= 0.5 ** (1 / HALF_D)
                    cell[1] *= 0.5 ** (1 / HALF_D)
                    if seen is not None and said is not None:
                        cell[0] += seen - said
                        cell[1] += 1
            self.learned[m], self.version = start, self.version + 1
            tmp = self.folder / "errors.tmp"
            tmp.write_text(json.dumps({"learned": self.learned, "off": {k: {s: [[round(a, 3), round(b, 3)] for a, b in t] for s, t in v.items()} for k, v in self.off.items()}}, separators=(",", ":")))
            tmp.replace(self.folder / "errors.json")
            start += half

    def last_news(self, models: list[str]) -> float:
        """When a fresh run of one of them was read."""
        return max(self.read_at.get(k, 0.0) for m in models for k in (GOOGLE if m == "google" else (m,)))

    def corrected(self, m: str, start: int, station: str) -> list[float | None]:
        """Degrees C at every hour from the start of a run on, less the model's usual error at that hour of the day."""
        table = self.off[m].get(station)
        fix = [a / (w + SHY) for a, w in table] if table else [0.0] * 24
        return [None if v is None else v + fix[(start // 3600 + k) % 24] for k, v in enumerate((self.run(m, start) or {}).get(station) or [])]

    def curve(self, m: str, station: str, end: float) -> tuple[int, list[float | None]] | None:
        """(start, corrected degrees C at every hour from it on) of the model's newest run that reaches ``end``."""
        for start in sorted(self.runs[m], reverse=True):
            temps, last = (self.run(m, start) or {}).get(station) or [], math.ceil((end - start) / HOUR) - 1
            if 0 <= last < len(temps) and temps[last] is not None:
                return start, self.corrected(m, start, station)
        return None

    def before(self, m: str, station: str, start: int, temps: list[float | None]) -> list[float | None]:
        """What the runs ``OLDER`` hours before the one of ``start`` said on average for each of its hours: that is no news any
        more. Hours that none of them reaches stay as the run itself has them (``temps``)."""
        old = [(k, self.corrected(m, start - k * 3600, station)) for k in OLDER if start - k * 3600 in self.runs[m]]
        out = []
        for i, v in enumerate(temps):
            x = [t[i + k] for k, t in old if i + k < len(t) and t[i + k] is not None]
            out.append(v if v is None or not x else sum(x) / len(x))
        return out


# -------------------------------------------------------------- fair prices
def student(x: float) -> float:
    """Distribution function of Student's t with 8 degrees of freedom: like the normal one, with fatter tails."""
    c = 8 / (8 + x * x)
    return 0.5 + 0.5 * x / math.sqrt(8 + x * x) * (1 + c * (1 / 2 + c * (3 / 8 + c * 5 / 16)))


@dataclass
class View:
    """What we expect of one day's highest or lowest temperature at one airport."""

    mean: float  # the highest (lowest) among the reports still to come, degrees C
    sd: float
    seen: int | None  # among those we know, tenths of a degree C

    def chances(self, ranges: list[Range]) -> list[float]:
        """The chance of every range of an event."""
        r = ranges[0]
        f = 1.8 if r.unit == "F" else 1.0
        mean, sd = self.mean * f + (32 if r.unit == "F" else 0), self.sd * f * math.sqrt(6 / 8)
        seen = None if self.seen is None else whole(self.seen, r.unit)

        def under(x: float) -> float:  # the chance that the day's highest (or lowest) ends under x
            if seen is not None and (seen > x if r.high else seen < x):
                return 0.0 if r.high else 1.0
            return student((x - mean) / sd)

        return [(1.0 if b.hi is None else under(b.hi + 0.5)) - (0.0 if b.lo is None else under(b.lo - 0.5)) for b in ranges]


class Habits:
    """How far an airport's highest and lowest temperature usually end from what Google's forecast says, and how much they
    scatter around it: learned from the days that are over, for every six hours to go separately."""

    BLOCK_H, FIRST_H, LAST_H, HALF_D, SHY_SD = 6, -36, 23, 12.0, 8.0

    def __init__(self, path: Path) -> None:
        self.path = path
        x = json.loads(path.read_text()) if path.exists() else {}
        self.sums: dict[str, list[list[float]]] = x.get("sums", {})  # "EGLC high" -> block of hours -> [errors, weight, squares of errors by sd]
        self.said: dict[str, list[list[float]]] = x.get("said", {})  # "EGLC high 1798329600" (start of the day) -> [time, mean, sd] at every hour
        self.noted = x.get("noted", 0.0)

    def block(self, h: float) -> int:
        return int(min(max(h, self.FIRST_H), self.LAST_H) - self.FIRST_H) // self.BLOCK_H

    def fix(self, r: Range, h: float) -> tuple[float, float]:
        """What to add to the mean, and by how much to widen the sd."""
        table = self.sums.get(f"{r.station} {'high' if r.high else 'low'}")
        s, w, v = table[self.block(h)] if table else (0.0, 0.0, 0.0)
        return s / (w + SHY), math.sqrt((v + self.SHY_SD) / (w + self.SHY_SD))

    def update(self, now: float, reports: Reports, view) -> None:
        """Once an hour: note what the forecast says of every airport's days, and learn from the days that are over."""
        if now < self.noted + HOUR:
            return
        self.noted = now // HOUR * HOUR
        for station, (_, zone, _, _) in STATIONS.items():
            today = datetime.fromtimestamp(now, ZoneInfo(zone)).date()
            for start, end in (local_day(zone, today + timedelta(days=i)) for i in range(3)):
                if self.FIRST_H <= (now - start) / HOUR < self.LAST_H:
                    for high in (True, False):
                        if v := view(Range("", "", "", "", None, None, "C", high, "", station, start, end, "", "", 0.0), now):
                            self.said.setdefault(f"{station} {'high' if high else 'low'} {start:.0f}", []).append([round(now), round(v.mean, 3), round(v.sd, 3)])
        for key in list(self.said):
            station, kind, start = key.split()
            start, end = local_day(STATIONS[station][1], datetime.fromtimestamp(float(start) + DAY / 2, ZoneInfo(STATIONS[station][1])).date())
            if now < end + HOUR:
                continue
            seen, errors = reports.of(station, start, end), {}
            for t, mean, sd in self.said.pop(key):
                rest = [v / 10 for u, v in seen if u > t - 480]
                if len(seen) >= 16 and rest:
                    e = (max if kind == "high" else min)(rest) - mean
                    errors.setdefault(self.block((t - start) / HOUR), []).append((min(max(e, -6.0), 6.0), min((e / sd) ** 2, 16.0)))
            if errors:
                table = self.sums.setdefault(f"{station} {kind}", [[0.0, 0.0, 0.0] for _ in range(self.block(self.LAST_H) + 1)])
                for i, cell in enumerate(table):
                    x = errors.get(i, [])
                    cell[:] = [round(c * 0.5 ** (1 / self.HALF_D) + new, 4) for c, new in zip(cell, (sum(e for e, _ in x) / len(x), 1.0, sum(z for _, z in x) / len(x)) if x else (0.0,) * 3)]
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"noted": self.noted, "sums": self.sums, "said": self.said}, separators=(",", ":")))
        tmp.replace(self.path)


class Outlook:
    """From the corrected forecasts and the day's reports to a View. Every number in it (temps.json) was fitted on the
    forecasts and reports of October to December 2026, none of them on prices, except ``pool``: how much our chances count
    next to the market's own. "google" holds the numbers for Google's forecast alone; those for a mix with a part of it
    ("google high") are a guess from before we had its old runs."""

    def __init__(self, weather: Weather, reports: Reports, numbers: dict | None = None) -> None:
        self.weather, self.reports = weather, reports
        self.n = json.loads(Path(__file__).with_name("temps.json").read_text()) if numbers is None else numbers
        self.habits = Habits(weather.folder / "habits.json") if weather else None
        self.curves: dict = {}
        self.version = -1

    def curve(self, m: str, station: str, end: float, older: bool = False):
        if self.version != self.weather.version:
            self.curves, self.version = {}, self.weather.version
        key = m, station, end, older
        if key not in self.curves:  # Google's newest run comes from its own storage, or from Open-Meteo if that is behind
            found = [(k, *x) for k in (GOOGLE if m == "google" else (m,)) if k in self.weather.models and (x := self.weather.curve(k, station, end))]
            k, start, temps = max(found, key=lambda x: x[1], default=(m, 0, None))
            self.curves[key] = temps and (start, self.weather.before(k, station, start, temps) if older else temps)
        return self.curves[key]

    def update(self, now: float) -> None:
        self.habits.update(now, self.reports, lambda r, t: self.view(r, t, 1.0, plain=True))

    def view(self, r: Range, now: float, google: float = 0.0, older: bool = False, plain: bool = False) -> View | None:
        """``google``: the share of Google's model in the forecast, the rest is the tested mix of the others. Google alone (1)
        has numbers of its own, and says nothing while its hourly runs don't come. ``older``: what its runs before the newest one
        said. ``plain``: without the airport's habits."""
        h, alone = (now - r.start) / HOUR, google == 1
        if alone and now - max(self.weather.runs.get("wn3") or (0,)) > FRESH_H * HOUR:
            return None
        weights = self.n["weights"]["us" if r.station.startswith("K") else "world"][bisect_right((-24, -12, 0), h)]
        weights = {} if alone else {m: w * (1 - google) for m, w in weights.items() if m in self.weather.models}
        weights |= {"wn3" if alone else "google": google} if google else {}
        known = self.reports.of(r.station, r.start, min(r.end, now))
        seen = (max if r.high else min)((v for _, v in known), default=None)
        last = self.reports.last(r.station, now)
        lately = [(t, v / 10) for t, v in self.reports.of(r.station, now - 3 * HOUR, now)] if last else []
        hours = [t for t in range(math.ceil(r.start / HOUR) * 3600, math.ceil(r.end), 3600) if t > now - 480]
        mix, error, share, single = [0.0] * len(hours), [0.0, 0.0], [0.0] * (len(hours) + 1), {}
        for m, w in weights.items():
            if not (got := self.curve(m, r.station, r.end, older)):
                continue
            start, temps = got
            at = [temps[(t - start) // 3600] if t >= start else None for t in hours]
            if any(v is None for v in at) and w == 0:
                continue
            for i, v in enumerate(at):
                if v is not None:
                    mix[i] += w * v
                    share[i] += w
            single[m] = at
            off = [v - (a + (b - a) * (u - k)) for t, v in lately if (u := (t - start) / HOUR) >= 0
                   and (a := temps[(k := int(u))]) is not None and (b := temps[k + 1]) is not None]
            if off:
                error[0] += w * off[-1]
                error[1] += w * sum(off) / len(off)
                share[-1] += w
        if not hours or min(share[:-1]) < 0.3:
            return None
        n = self.n["google"] if alone else self.n
        base, more, life, base3, more3 = n["echo"]
        now_off, mean_off = (e / share[-1] if share[-1] > 0.3 else 0.0 for e in error)
        fix = [0.0] * len(hours)
        if last:
            for i, t in enumerate(hours):
                fade = math.exp(-max(t - last[0], 0) / HOUR / life)
                fix[i] = (base + more * fade) * now_off + (base3 + more3 * fade) * mean_off
        top = max if r.high else min
        mean = top(x / w + f for x, w, f in zip(mix, share, fix))
        tops = [top(v + f for v, f in zip(at, fix) if v is not None) for m, at in single.items() if m != "nbm" and any(v is not None for v in at)]
        middle = sum(tops) / len(tops)
        spread = math.sqrt(sum((x - middle) ** 2 for x in tops) / len(tops))
        rest = n["rest"]["high" if r.high else "low"]
        mean, sd = mean + self.table(rest["shift"], h + 36), self.table(rest["sd"], h + 36) + (0 if alone else spread * self.table(rest["spread"], h + 36))
        if alone and not plain:
            more, wider = self.habits.fix(r, h)
            mean, sd = mean + more, sd * wider
        return View(mean, max(sd, 0.12), seen)

    @staticmethod
    def table(values: list[float], x: float) -> float:
        x = min(max(x, 0.0), len(values) - 1.0)
        i = min(int(x), len(values) - 2)
        return values[i] + (values[i + 1] - values[i]) * (x - i)

    def pooled(self, ours: list[float], middles: list[float], high: bool, h: float, trust: float = 1.0, google: bool = False) -> list[float]:
        """Our chances and the market's own, multiplied with the weights that would have forecast best at this hour of the
        day. ``trust``: our share of the weight as a multiple of that."""
        a, b = next((a, b) for upto, a, b in self.n["pool"][("google " if google else "") + ("high" if high else "low")] if h < upto)
        ours_share = min(a / (a + b) * trust, 1.0)
        a, b = (a + b) * ours_share, (a + b) * (1 - ours_share)
        return multiplied((ours, a, 1e-5), (middles, b, 1e-4))

    def news(self, ours: list[float], older: list[float], middles: list[float], high: bool, h: float, trust: float = 1.0) -> list[float]:
        """The same for Google's forecast alone. What its runs of three to eight hours earlier said is in the prices by now, so
        that part is taken off again: the news counts twice as much as the rest."""
        a, b, c = next(x for upto, *x in self.n["google"]["pool"]["high" if high else "low"] if h < upto)
        return multiplied((ours, a * trust, 1e-4), (middles, b, 1e-4), (older, c * trust, 1e-4))


def multiplied(*parts: tuple[list[float], float, float]) -> list[float]:
    """Several opinions on an event's ranges (chances, weight, smallest chance that counts) in one. What the first one rules
    out stays ruled out."""
    logs = [0.0] * len(parts[0][0])
    for chances, weight, least in parts:
        total = sum(chances)
        logs = [x + weight * math.log(max(p / total, least)) for x, p in zip(logs, chances)]
    x = [0.0 if p <= 0 else math.exp(v) for v, p in zip(logs, parts[0][0])]
    return [v / sum(x) for v in x]


# --------------------------------------------------------------------- bots
def affordable(orders: list[Order], usd: float) -> list[Order]:
    """The orders with the largest edge that ``usd`` pays for."""
    out = []
    for o in sorted(orders, key=lambda o: -o.why["edge"]):
        if o.usd <= usd:
            out.append(o)
            usd -= o.usd
    return out


@dataclass
class TempBot:
    """One set of rules with its own demo balance."""

    bot_id: str
    p: dict
    cash: float = 0.0
    held: dict[str, Holding] = field(default_factory=dict)  # token -> holding
    buys: dict[str, tuple[int, float]] = field(default_factory=dict)  # token -> buys so far, time of the last one
    cheap: dict[str, float] = field(default_factory=dict)  # token -> since when it has been cheap enough at every look

    defaults = {
        "bankroll": 1000.0,
        "kinds": "high,low",  # the day's highest temperature, its lowest, or both
        "sides": "yes,no",
        "without": "",  # airports it leaves out, e.g. KLGA,KORD
        "kalshi": 0.0,  # 1: our chances are what Kalshi's prices say (US cities), not a weather forecast
        "lasting": 1.0,  # ... how much a gap between the two counts that has been there for hours (0: only Kalshi's fresh moves)
        "wide": 0.2,  # ... and only while the spreads of its six ranges add up to no more than this: before that its prices were worth nothing
        "from_h": -36.0,  # buys from this local hour of the day (0 is midnight at its start) ...
        "to_h": 0.0,  # ... to this one
        "pause_h": "",  # ... but not in these hours, e.g. 5-9
        "trust": 1.0,  # weight of our own chances next to the market's price, as a multiple of the tested one (0: the market's alone)
        "google": 0.0,  # share of Google's model in our forecast; 1: Google's alone, priced with what the tests on its old runs found;
        # with kalshi=1: how much the news in Google's newest run counts on top of Kalshi's price (0.35 did best)
        "edge_min": 0.05,  # fair price less ask and fee, per share
        "edge_part": 0.0,  # ... and at least this part of what a share costs
        "cost_min": 0.02,  # prices it buys at
        "cost_max": 0.95,
        "usd": 20.0,  # per buy
        "max_shares": 200.0,  # per buy: long shots would be thousands
        "event_usd": 60.0,  # at most this much in one event
        "max_buys": 1.0,  # of one side of one range
        "rebuy_h": 6.0,  # hours between two of them
        "wait_min": 0.0,  # it must have been cheap enough for this long
        "news_h": 0.0,  # buys only in this many hours after one of these models' new runs has been read (0: always)
        "news": "google,ifs,aifs,icon,gfs",
        "exit_edge": -1.0,  # sell when the bid less the fee is this much over the fair price (-1: hold to the end)
        "exit_h": 0.0,  # sell at the best bid this many hours after the buy (0: hold to the end)
    }

    @classmethod
    def make(cls, bot_id: str, **kw) -> "TempBot":
        if unknown := set(kw) - set(cls.defaults):
            raise ValueError(f"{bot_id}: unknown {', '.join(sorted(unknown))} (known: {', '.join(cls.defaults)})")
        p = {k: type(v)(kw.get(k, v)) for k, v in cls.defaults.items()}
        return cls(bot_id, p, cash=p["bankroll"])

    @property
    def sells(self) -> bool:
        return self.p["exit_edge"] > -1 or self.p["exit_h"] > 0

    def looks_at(self, r: Range, now: float) -> bool:
        h, pause = (now - r.start) / HOUR, [float(x) for x in self.p["pause_h"].split("-")] if self.p["pause_h"] else (0.0, 0.0)
        return (("high" if r.high else "low") in self.p["kinds"].split(",") and self.p["from_h"] <= h < self.p["to_h"] and not pause[0] <= h < pause[1]
                and r.station not in self.p["without"].split(",") and (not self.p["kalshi"] or (r.station, r.high) in SERIES))

    def wants(self, now: float, ranges: list[Range], fair: list[float], books: dict[str, Book], sure: bool = True) -> list[Order]:
        """What to buy of one event, the best offer first. Not ``sure``: somebody may know a report that we don't, so nothing
        is bought, but it is still noted since when the offers have been cheap."""
        p, out = self.p, []
        spent = sum(x.cost for x in self.held.values() if x.bucket.event == ranges[0].event)
        for b, f_yes in zip(ranges, fair):
            for yes in (True, False):
                token, f = (b.yes, f_yes) if yes else (b.no, 1 - f_yes)
                good = [(x, size) for x, size in side_levels(books.get(token), "asks") if p["cost_min"] <= x <= p["cost_max"]
                        and f - (c := x + fee_of(x, b.fee_rate)) >= max(p["edge_min"], p["edge_part"] * c)]
                if not good or ("yes" if yes else "no") not in p["sides"].split(","):
                    self.cheap.pop(token, None)
                    continue
                since, (n, last), ask = self.cheap.setdefault(token, now), self.buys.get(token, (0, -math.inf)), good[0][0]
                if sure and now - since >= p["wait_min"] * 60 and n < p["max_buys"] and now - last >= p["rebuy_h"] * HOUR:
                    cost = ask + fee_of(ask, b.fee_rate)
                    out.append(Order(b, yes, True, good[-1][0], usd=min(p["usd"], p["max_shares"] * cost), why={
                        "fair": f, "ask": ask, "edge": f - cost, "local_h": (now - b.start) / HOUR, "cheap_min": (now - since) / 60,
                        "offered_usd": sum(x * size for x, size in good)}))
        return affordable(out, p["event_usd"] - spent)

    def exits(self, now: float, ranges: list[Range], fair: list[float], books: dict[str, Book], sure: bool = True) -> list[Order]:
        """What to sell of one event."""
        out = []
        for b, f_yes in zip(ranges, fair):
            for yes in (True, False):
                token, f = (b.yes, f_yes) if yes else (b.no, 1 - f_yes)
                x = self.held.get(token)
                bids = side_levels(books.get(token), "bids") if x and x.shares >= MIN_SHARES else []
                if not bids:
                    continue
                edge, age = bids[0][0] - fee_of(bids[0][0], b.fee_rate) - f, (now - x.since) / HOUR
                if self.p["exit_edge"] > -1 and sure and edge >= self.p["exit_edge"] or 0 < self.p["exit_h"] <= age:
                    out.append(Order(b, yes, False, bids[0][0], shares=x.shares, why={"fair": f, "edge": edge, "held_h": age}))
        return out


# ------------------------------------------------------------------ service
DISCOVER_S, REPORTS_S, SETTLE_S, VALUES_S, VIEWS_S, KALSHI_S, NEWS_S = 1800.0, 60.0, 600.0, 600.0, 1800.0, 60.0, 300.0


class TempPaper(Desk):
    market, strategy, name, letter = Range, "W-weather", "temps", "w"

    def __init__(self, out: Path, bots: list[TempBot], delay_s: float = 1.0, get=fetch, results=fetch_results, clock=time.time,
                 sleep=time.sleep, numbers: dict | None = None) -> None:
        self.out = out
        # bots that follow Kalshi run in a service of their own: they look three times as often, and need no forecasts
        self.follow = any(b.p["kalshi"] for b in bots)
        if self.follow and not all(b.p["kalshi"] for b in bots):
            raise SystemExit("bots that follow Kalshi and bots that follow the weather models need a service each")
        if self.follow:
            self.name, self.letter = "kalshi", "k"  # in the numbers of its trades
        self.reports, self.kalshi = Reports(get), Kalshi(out, get, sleep)
        self.weather = Weather(out / "runs", () if self.follow else MODELS, get)
        self.outlook, self.usual = Outlook(self.weather, self.reports, numbers), Usual()
        # what is new in Google's newest run: the service with the forecasts writes it down, the one that follows Kalshi reads it there
        self.news_file = out.with_name("paper-temps") / "google-news.json" if self.follow else out / "google-news.json"
        self.events: dict[str, list[Range]] = {}
        self.next_discover = self.next_reports = self.next_settle = self.next_values = self.next_views = 0.0
        super().__init__(out, bots, delay_s, get, results, clock, sleep)

    def find(self, now: float) -> None:
        found, page = {}, 0
        while rows := self.get(f"{GAMMA}/events?tag_slug=daily-temperature&closed=false&limit=100&offset={100 * page}"):
            found |= {e["slug"]: got for e in rows if (got := read_event(e))}
            page += 1
            if len(rows) < 100:
                break
        self.events, self.next_discover = found, now + DISCOVER_S

    def extreme(self, station: str, high: bool, day: date) -> float | None:
        """The highest (lowest) of the reports of a day that is over, degrees C."""
        start, end = local_day(STATIONS[station][1], day)
        x = [v for _, v in self.reports.of(station, start, end)]
        return (max(x) if high else min(x)) / 10 if len(x) >= 20 and self.clock() > end + 900 else None

    def followed(self, r: Range, now: float) -> View | None:
        """What Kalshi's prices say about this event."""
        x = self.kalshi.expects(r.station, r.high, place_day(r), now)
        known = self.reports.of(r.station, r.start, min(r.end, now))
        return x and View(*x, (max if r.high else min)((v for _, v in known), default=None))

    def google_news(self, now: float) -> dict[str, list[float]]:
        """Event -> what is new in Google's newest run for each of its ranges. Empty when nobody has written it for five minutes."""
        try:
            x = json.loads(self.news_file.read_text())
        except (OSError, ValueError):
            return {}
        return x["news"] if now - x["ts"] < NEWS_S else {}

    def look(self) -> None:
        """One round: reports, forecasts, books, every bot's decisions, fills."""
        now = self.clock()
        if now >= self.next_discover:
            self.find(now)
        if now >= self.next_reports:
            self.reports.update(now)
            self.next_reports = now + REPORTS_S
        self.weather.update(now, self.reports)
        if not self.follow:
            self.outlook.update(now)
        views_due, values_due = now >= self.next_views, now >= self.next_values
        if self.follow:
            self.kalshi.learn(now, self.extreme)
        held = {x.bucket.event for b in self.bots.values() if values_due or b.sells for x in b.held.values()}
        noted = {k for k, v in self.events.items() if views_due and (not self.follow or (v[0].station, v[0].high) in SERIES and -14 * HOUR <= now - v[0].start)}
        live = {k: v for k, v in self.events.items() if now < v[0].end and (k in noted or k in held or any(b.looks_at(v[0], now) for b in self.bots.values()))}
        books = fetch_books([t for v in live.values() for r in v for t in (r.yes, r.no)], self.get)
        if self.follow:
            self.kalshi.update(now, {(SERIES[r.station, r.high], place_day(r)) for r in (v[0] for v in live.values()) if (r.station, r.high) in SERIES})
        now = self.clock()
        buys, todo, rows = {b: [] for b in self.bots}, [], []
        news = self.google_news(now) if self.follow and any(b.p["google"] for b in self.bots.values()) else {}
        for slug, ranges in live.items():
            r, h = ranges[0], (now - ranges[0].start) / HOUR
            tops = [[next(iter(side_levels(books.get(x.yes), side)), (None, 0.0))[0] for side in ("bids", "asks")] for x in ranges]
            middles = [middle(bid, ask) for bid, ask in tops]
            sure = h < 0 or not self.reports.overdue(r.station, now)
            views, usual, wide = {}, None, 0.0
            if self.follow and (v := self.followed(r, now)):
                usual = self.usual.gap(slug, now, v.chances(ranges), tops)
                wide = self.kalshi.width(r.station, r.high, place_day(r))
            for b in self.bots.values():
                g = 0.0 if self.follow else b.p["google"]
                if g not in views:
                    v = self.followed(r, now) if self.follow else self.outlook.view(r, now, g)
                    old = v and g == 1 and self.outlook.view(r, now, g, older=True)
                    views[g] = v and (v.chances(ranges), old and old.chances(ranges))
                    if old and (r.station, r.high) in SERIES:
                        news[slug] = [round(math.log(limited(x) / limited(y)), 3) for x, y in zip(*views[g])]
                if not views[g] or sum(middles) <= 0:
                    continue
                if self.follow and (wide > b.p["wide"] + 1e-9 or b.p["lasting"] != 1 and usual is None):
                    continue
                if self.follow and b.p["google"] and slug not in news:
                    continue
                if self.follow:
                    fair = between(views[g][0], tops, min(b.p["trust"] / 2, 1.0), usual and [x * (1 - b.p["lasting"]) for x in usual],
                                   b.p["google"] and [x * b.p["google"] for x in news[slug]])
                elif g == 1:
                    fair = self.outlook.news(*views[g], middles, r.high, h, b.p["trust"])
                else:
                    fair = self.outlook.pooled(views[g][0], middles, r.high, h, b.p["trust"], g > 0)
                if b.looks_at(r, now) and (not b.p["news_h"] or now - self.weather.last_news(b.p["news"].split(",")) <= b.p["news_h"] * HOUR):
                    buys[b.bot_id] += b.wants(now, ranges, fair, books, sure)
                todo += [(b, o) for o in b.exits(now, ranges, fair, books, sure)]
            if slug in noted:  # for later tests: what Kalshi says, or the tested mix, Google's newest run and those before it, and the market
                said = [self.followed(r, now)] if self.follow else [self.outlook.view(r, now), *(self.outlook.view(r, now, 1.0, older) for older in (False, True))]
                rows.append([slug, round(h, 2), [v and [round(v.mean, 2), round(v.sd, 2), v.seen] for v in said], tops])
        self.trade(todo + [(b, o) for b in self.bots.values() for o in affordable(buys[b.bot_id], b.cash)], books)
        if news and not self.follow:
            tmp = self.news_file.with_suffix(".tmp")
            tmp.write_text(json.dumps({"ts": round(now), "news": news}, separators=(",", ":")))
            tmp.replace(self.news_file)
        if views_due:
            self.next_views = now + (KALSHI_S if self.follow else VIEWS_S)
            with gzip.open(self.out / f"views-{datetime.fromtimestamp(now, timezone.utc):%Y%m%d}.jsonl.gz", "at") as f:
                f.write(json.dumps({"ts": round(now), "views": rows}, separators=(",", ":")) + "\n")
        if values_due:
            self.next_values = now + VALUES_S
            self.values()
        if now >= self.next_settle:
            self.next_settle = now + SETTLE_S
            self.settle(lambda r: now > r.end + 600)

    def status(self) -> str:
        now = self.clock()
        if self.follow:
            return f"{len(self.events)} events, prices of {sum(now - t < 300 for t in self.kalshi.asked.values())} days on Kalshi"
        return f"{len(self.events)} events, newest runs " + ", ".join(f"{m} {(now - max(x)) / HOUR:.0f} h" if x else f"{m} none" for m, x in self.weather.runs.items())


def place_day(r: Range) -> date:
    """The day of an event in the Americas."""
    return datetime.fromtimestamp(r.start + DAY / 2, timezone.utc).date()


def limited(p: float) -> float:
    return min(max(p, 0.004), 0.996)


def odds(p: float) -> float:
    """The logarithm of the odds."""
    p = limited(p)
    return math.log(p / (1 - p))


def between(ours: list[float], tops: list[list[float | None]], share: float, off: list[float] | None = None, more: list[float] | None = None) -> list[float]:
    """Chances between ours and the middle of Polymarket's own bid and offer, on the scale of the odds: ``share`` of the way to
    ours. ``off``: how much of each gap is left out, because it has always been there. ``more``: what somebody else's news adds."""
    out = []
    for i, (f, (bid, ask)) in enumerate(zip(ours, tops)):
        m = odds(((bid or 0.0) + (1.0 if ask is None else ask)) / 2)
        out.append(1 / (1 + math.exp(-m - share * (odds(f) - m - (off[i] if off else 0.0)) - (more[i] if more else 0.0))))
    return out


class Usual:
    """The usual gap between our chances of an event's ranges and Polymarket's prices, on the scale of the odds: a running
    mean with a half-life of two hours."""

    HALF_S, FIRST_S = 7200.0, 1800.0

    def __init__(self) -> None:
        self.seen: dict[str, tuple] = {}  # event -> times of the first and the last look, the last look's gaps, weight, weighted sums

    def gap(self, event: str, now: float, ours: list[float], tops: list[list[float | None]]) -> list[float] | None:
        """The mean up to now, without what this look shows (None in the first half hour)."""
        new = [odds(f) - odds(((bid or 0.0) + (1.0 if ask is None else ask)) / 2) for f, (bid, ask) in zip(ours, tops)]
        first, last, gaps, weight, sums = self.seen.get(event, (now, now, new, 0.0, [0.0] * len(new)))
        f = 0.5 ** ((now - last) / self.HALF_S)
        weight, sums = weight * f + 1 - f, [x * f + g * (1 - f) for x, g in zip(sums, gaps)]
        self.seen[event] = first, now, new, weight, sums
        return [x / weight for x in sums] if now - first >= self.FIRST_S else None


def middle(bid: float | None, ask: float | None) -> float:
    """The market's own price of a range: a quarter of the way from the bid to the offer. In the wide books of the lows that
    foresaw the results best of six ways to read a book, next to our own chances; in the narrow ones of the highs all are alike."""
    bid = bid or 0.0
    return bid + ((1.0 if ask is None else ask) - bid) / 4


def main(argv: list[str] | None = None) -> None:
    args, bots = read_args(argv, "Paper bots for the daily temperature markets", "data/paper-temps", TempBot.make)
    TempPaper(Path(args.out), bots).run(args.every)


__all__ = ["Model", "MODELS", "Outlook", "PLACES", "Range", "Reports", "TempBot", "TempPaper", "View", "Weather", "main", "read_event"]
