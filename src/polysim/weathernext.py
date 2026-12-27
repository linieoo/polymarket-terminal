"""Google's WeatherNext 3 at the airports of the temperature markets, straight from Google's own storage.

    polysim-weathernext --out data/paper-temps/runs                                  # every new run, as soon as it is there
    polysim-weathernext --out data/wn3 --since 2026-10-23 --until 2026-12-27         # past runs, for tests

Google starts a run every hour and puts the mean and the percentiles of its 64 forecasts into one large Zarr store some
six and a half hours later. The runs of 0, 6, 12 and 18 UTC reach fifteen days ahead, the others two. We take the temperature of its
"station head", which has learned from the reports of weather stations, at the grid point next to every airport.

The store costs nothing, but only accounts that Google has let in may read it: ``--key`` names the file with the key of such
an account, which stays outside the repo. This program needs zarr and obstore (``pip install polysim[weathernext]``). The
bots don't: they read the plain files it writes, one for each run and statistic (``wn3-2026122700.json.gz``).
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from .temps import KEEP_H, REACH, STATIONS

BUCKET, PREFIX = "weathernext_3_0_0_statistics", "zarr/predictions.zarr"
GROUP, FIELD = "res_0p05", "station_head_temperature_2m"  # one point every 0.05 degrees
STATS = ("mean", "p10", "p50", "p90")
HOUR = 3600
MAIN, OTHERS = 6.65, 6.15  # hours from the start of a run until we begin to look for it: since 14 December 2026 they came after 6.7 to 7.4 h and 6.2 to 6.7 h
SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}

log = logging.getLogger("polysim.weathernext")


def google(key: str | None):
    """Google's store, opened with the key of an account that may read it."""
    from obstore.store import GCSStore
    from zarr.storage import ObjectStore

    return ObjectStore(GCSStore(BUCKET, prefix=PREFIX, **({"service_account": str(Path(key).expanduser())} if key else {})), read_only=True)


def seconds(a) -> np.ndarray:
    """A time axis in seconds: since 1970 if its unit names a date, else as a length of time."""
    x = a[:]
    if x.dtype.kind in "mM":
        return x.astype(f"{x.dtype.kind}8[s]").astype("int64")
    unit, _, since = a.attrs["units"].partition(" since ")
    zero = datetime.fromisoformat(since.replace("UTC", "").strip()).replace(tzinfo=timezone.utc).timestamp() if since else 0
    return np.round(np.asarray(x, "float64") * SECONDS[unit.strip().rstrip("s")] + zero).astype("int64")


class Store:
    """The open store, and where our airports lie in it."""

    def __init__(self, place, stations: dict = STATIONS, threads: int = 16) -> None:
        import zarr

        self.group = zarr.open_group(place, mode="r", zarr_format=3)[GROUP]
        self.starts = seconds(self.group["init_time"])
        self.lead = seconds(self.group["lead_time"]) // HOUR
        lat, lon = self.group["lat"][:], self.group["lon"][:]
        self.points = {s: (int(np.abs(lat - v[2]).argmin()), int(np.abs((lon - v[3] + 180) % 360 - 180).argmin())) for s, v in stations.items()}
        self.pool = ThreadPoolExecutor(threads)

    def runs(self, since: float, until: float) -> dict[int, int]:
        """start -> hours ahead it reaches, of the complete runs started from ``since`` up to ``until``."""
        a, b = np.searchsorted(self.starts, (since, until))
        done, reach = (np.nan_to_num(np.asarray(self.group[x][int(a):int(b)], "float64")) for x in ("is_processed", "max_lead_hours"))
        return {int(t): int(r) for t, d, r in zip(self.starts[a:b], done, reach) if d == 1 and r > 0}

    def read(self, start: int, reach: int, stats=STATS) -> dict[str, dict[str, list[float | None]]]:
        """statistic -> airport -> degrees C at every hour from the start of the run on (the first is empty)."""
        i, n = int(np.searchsorted(self.starts, start)), int(np.searchsorted(self.lead, min(reach, REACH - 1), side="right"))

        def one(stat: str, station: str) -> list[float | None]:
            la, lo = self.points[station]
            x = np.asarray(self.group[f"{FIELD}_{stat}"][i, :n, la, lo], "float64") - 273.15
            if not (np.abs(x[np.isfinite(x)]) < 65).all():
                raise ValueError(f"{station} {stat}: not a temperature in kelvin")
            out: list[float | None] = [None] * (int(self.lead[n - 1]) + 1)
            for h, v in zip(self.lead[:n], x):
                out[h] = round(float(v), 2) if np.isfinite(v) else None
            return out

        jobs = {(stat, s): self.pool.submit(one, stat, s) for stat in stats for s in self.points}
        out = {stat: {s: jobs[stat, s].result() for s in self.points} for stat in stats}
        if sum(v is not None for x in out[stats[0]].values() for v in x) < 0.9 * n * len(self.points):
            raise ValueError(f"the run of {when(start)} is not complete")
        return out


def when(start: float) -> str:
    return datetime.fromtimestamp(start, timezone.utc).strftime("%d %b %H UTC")


def path(out: Path, stat: str, start: int) -> Path:
    return out / f"wn3{'' if stat == 'mean' else '_' + stat}-{datetime.fromtimestamp(start, timezone.utc):%Y%m%d%H}.json.gz"


def keep(out: Path, start: int, run: dict[str, dict[str, list[float | None]]]) -> None:
    """Write a run. The file with the mean comes last and all at once: when it is there, the others are too."""
    for stat, temps in sorted(run.items(), key=lambda x: x[0] == "mean"):
        file = path(out, stat, start)
        tmp = file.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json.dumps(temps, separators=(",", ":")).encode()))
        tmp.replace(file)


def fetch_runs(store: Store, out: Path, since: float, until: float, stats=STATS) -> int:
    """Read every complete run of that time that we don't have. The number of runs read."""
    n = 0
    for start, reach in sorted(store.runs(since, until).items()):
        if not (missing := [s for s in stats if not path(out, s, start).exists()]):
            continue
        for wait in (2, 10, None):
            try:
                keep(out, start, store.read(start, reach, missing))
                n += 1
                break
            except Exception as e:  # noqa: BLE001 (every library underneath has its own errors)
                log.warning("run of %s: %s %s", when(start), type(e).__name__, str(e)[:200])
                if wait is None:
                    break
                time.sleep(wait)
    return n


def follow(opened, out: Path, every: float, clock=time.time, sleep=time.sleep, rounds: int | None = None) -> None:
    """Fetch every new run. ``opened`` opens the store: anew after every error, as the store's description may have changed."""
    store = None
    while rounds is None or rounds > 0:
        rounds = None if rounds is None else rounds - 1
        now, wait = clock(), every
        try:
            store = store or opened()
            if fetch_runs(store, out, now - KEEP_H * HOUR, now):
                newest = max(out.glob("wn3-*.json.gz")).name[4:14]
                start = datetime.strptime(newest, "%Y%m%d%H").replace(tzinfo=timezone.utc).timestamp()
                log.info("run of %s here %.2f h after its start", when(start), (clock() - start) / HOUR)
                due = start + HOUR
                wait = max(every, due + (OTHERS if due % (6 * HOUR) else MAIN) * HOUR - clock())
        except Exception as e:  # noqa: BLE001
            log.warning("%s %s", type(e).__name__, str(e)[:200])
            store, wait = None, max(every, 300)
        sleep(wait)


def check(store: Store) -> None:
    """What is in the store, and how long does reading take?"""
    a = store.group[f"{FIELD}_mean"]
    print(f"{GROUP}: {a.shape}, chunks {a.chunks}, shards {a.shards}, {a.dtype}; lat {store.group['lat'][:2]}, lon {store.group['lon'][:2]}, first forecast after {store.lead[0]} h")
    print("statistics of our field:", ", ".join(sorted(k.removeprefix(FIELD + "_") for k in store.group.array_keys() if k.startswith(FIELD))))
    now = time.time()
    runs = store.runs(now - KEEP_H * HOUR, now)
    print(f"{len(runs)} complete runs since {when(now - KEEP_H * HOUR)}")
    for start in sorted(runs)[-3:]:
        t0 = time.time()
        temps = store.read(start, runs[start])["mean"]
        print(f"{when(start)}: {(now - start) / HOUR:.1f} h old, reaches {runs[start]} h, read in {time.time() - t0:.1f} s; New York by the hour: {temps['KLGA'][1:13]}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Google's WeatherNext 3 at the airports of the temperature markets")
    ap.add_argument("--out", default="data/paper-temps/runs", help="folder for the runs")
    ap.add_argument("--key", default="~/.polysim-google.json", help="key file of the account that may read Google's store")
    ap.add_argument("--since", type=datetime.fromisoformat, help="read the runs of past days from this one on, then stop")
    ap.add_argument("--until", type=datetime.fromisoformat, help="... up to and with this day (default: the same day)")
    ap.add_argument("--stats", default=",".join(STATS), help="which of mean, p10, p25, p50, p75, p90")
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--every", type=float, default=20.0, help="seconds between looks for a run that is due")
    ap.add_argument("--check", action="store_true", help="only see whether the store can be read")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    opened = lambda: Store(google(a.key), threads=a.threads)
    if a.check:
        try:
            return check(opened())
        except Exception as e:  # noqa: BLE001 (in one line: is it the key, the permission or the network?)
            raise SystemExit(f"{type(e).__name__}: {' '.join(str(e).split())[:700]}") from None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if not a.since:
        return follow(opened, out, a.every)
    store, day, last = opened(), a.since.replace(tzinfo=timezone.utc), (a.until or a.since).replace(tzinfo=timezone.utc)
    while day <= last:
        t0 = time.time()
        n = fetch_runs(store, out, day.timestamp(), (day + timedelta(days=1)).timestamp(), a.stats.split(","))
        log.info("%s: %d runs, %.0f s", day.strftime("%d %b %Y"), n, time.time() - t0)
        day += timedelta(days=1)


if __name__ == "__main__":
    main()
