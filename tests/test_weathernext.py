"""The reader of Google's WeatherNext store (weathernext.py), on a small store built the way Google describes its own."""

import gzip
import json
from datetime import datetime, timezone

import pytest

np = pytest.importorskip("numpy")
zarr = pytest.importorskip("zarr")

from polysim import weathernext as wn  # noqa: E402

START = int(datetime(2026, 12, 27, tzinfo=timezone.utc).timestamp())
STATIONS = {"KLGA": ("KLGA", "America/New_York", 40.779, -73.88), "EGLC": ("EGLC", "Europe/London", 51.505, 0.055), "NZWN": ("NZWN", "Pacific/Auckland", -41.331, 174.806)}
true = lambda lat, lon, t, stat=0.0: 10 + lat / 10 + lon / 100 + 5 * np.sin(t / 86400 * 2 * np.pi) + stat  # degrees C


def slot(t):
    return (t - int(datetime(2026, 12, 26, tzinfo=timezone.utc).timestamp())) // 3600


@pytest.fixture
def place(tmp_path):
    """48 hourly slots from 26 December on, of which nothing is written yet."""
    root = zarr.create_group(str(tmp_path / "store"), zarr_format=3)
    g = root.create_group(wn.GROUP)
    lat, lon = np.arange(-90, 90.01, 0.05), np.arange(0, 360, 0.05)

    def axis(name, x, dim, **attrs):
        g.create_array(name, data=x, dimension_names=[dim]).attrs.update(attrs)

    axis("init_time", np.arange(48, dtype="int64"), "init_time", units="hours since 2026-12-26 00:00:00")
    axis("lead_time", np.arange(1, 361, dtype="int64"), "lead_time", units="hours")
    axis("lat", lat, "lat")
    axis("lon", lon, "lon")
    axis("is_processed", np.zeros(48, bool), "init_time")
    axis("max_lead_hours", np.full(48, np.nan), "init_time", units="hours")
    for stat in wn.STATS:
        g.create_array(f"{wn.FIELD}_{stat}", shape=(48, 360, len(lat), len(lon)), dtype="float32", shards=(1, 48, 405, 360), chunks=(1, 48, 45, 45), fill_value=np.nan)
    zarr.consolidate_metadata(root.store)

    def publish(start, reach, hours=None):
        """Google puts a run into the store; ``hours``: only so many of it have arrived."""
        for k, stat in enumerate(wn.STATS):
            a = g[f"{wn.FIELD}_{stat}"]
            for _, _, y, x in STATIONS.values():
                i, j = int(np.abs(lat - y).argmin()), int(np.abs(lon - x % 360).argmin())
                t = start + 3600 * np.arange(1, min(hours or reach, 96) + 1)
                a[slot(start), : len(t), i, j] = (true(lat[i], lon[j], t, k) + 273.15).astype("float32")
        g["max_lead_hours"][slot(start)] = reach
        g["is_processed"][slot(start)] = True

    return str(tmp_path / "store"), publish


def test_a_run_is_read_at_the_grid_point_next_to_every_airport(place):
    where, publish = place
    store = wn.Store(where, STATIONS, threads=4)
    assert store.runs(START - 86400, START + 86400) == {}
    publish(START, 360)
    publish(START + 3600, 48)
    assert store.runs(START - 86400, START + 86400) == {START: 360, START + 3600: 48}
    assert store.runs(START + 3600, START + 7200) == {START + 3600: 48}
    main, short = store.read(START, 360), store.read(START + 3600, 48)
    assert set(main) == set(wn.STATS) and set(main["mean"]) == set(STATIONS)
    assert len(main["mean"]["KLGA"]) == wn.REACH and len(short["mean"]["KLGA"]) == 49
    assert main["mean"]["KLGA"][0] is None  # a run's first forecast is for one hour after its start
    assert main["mean"]["KLGA"][30] == pytest.approx(true(40.8, 286.1, START + 30 * 3600), abs=0.01)
    assert short["p90"]["NZWN"][48] == pytest.approx(true(-41.35, 174.8, START + 49 * 3600, 3), abs=0.01)
    assert main["mean"]["EGLC"][5] == pytest.approx(true(51.5, 0.05, START + 5 * 3600), abs=0.01)


def test_new_runs_become_files_and_nothing_is_read_twice(place, tmp_path):
    where, publish = place
    out, now = tmp_path / "runs", [START + 6.85 * 3600]
    out.mkdir()
    publish(START, 360)
    opened, slept = [], []

    def sleep(s):
        slept.append(s)
        now[0] += s
        if len(slept) == 1:
            publish(START + 3600, 48)

    def open_store():
        opened.append(1)
        return wn.Store(where, STATIONS, threads=4)

    wn.follow(open_store, out, 60, clock=lambda: now[0], sleep=sleep, rounds=3)
    assert sorted(f.name for f in out.glob("wn3-*")) == ["wn3-2026122700.json.gz", "wn3-2026122701.json.gz"]
    assert len(list(out.glob("*.json.gz"))) == 8 and not list(out.glob("*.tmp"))
    assert opened == [1]
    assert slept[0] == pytest.approx(0.3 * 3600) and slept[1] == pytest.approx(3600)  # until a good six hours after the start of the next one
    assert slept[2] == 60  # that one is due and not there yet
    temps = json.loads(gzip.decompress((out / "wn3-2026122700.json.gz").read_bytes()))
    assert temps["KLGA"][30] == pytest.approx(true(40.8, 286.1, START + 30 * 3600), abs=0.01)


def test_a_half_written_run_is_refused_and_tried_again_later(place, tmp_path, monkeypatch):
    where, publish = place
    monkeypatch.setattr(wn.time, "sleep", lambda s: None)
    store = wn.Store(where, STATIONS, threads=4)
    publish(START, 360, hours=20)
    assert wn.fetch_runs(store, tmp_path, START, START + 3600) == 0 and not list(tmp_path.glob("wn3*"))
    publish(START, 360)
    assert wn.fetch_runs(store, tmp_path, START, START + 3600, ["mean"]) == 1
    assert [f.name for f in tmp_path.glob("wn3*")] == ["wn3-2026122700.json.gz"]
    assert wn.fetch_runs(store, tmp_path, START, START + 3600) == 1  # what is still missing: the percentiles
    assert len(list(tmp_path.glob("wn3*"))) == 4 and wn.fetch_runs(store, tmp_path, START, START + 3600) == 0


def test_an_error_opens_the_store_anew(place, tmp_path):
    where, publish = place
    publish(START, 360)
    slept, tries = [], []

    def open_store():
        tries.append(1)
        if len(tries) == 1:
            raise OSError("no way in yet")
        return wn.Store(where, STATIONS, threads=4)

    wn.follow(open_store, tmp_path, 60, clock=lambda: START + 7.2 * 3600, sleep=slept.append, rounds=2)
    assert slept[0] == 300 and len(tries) == 2 and len(list(tmp_path.glob("wn3-*"))) == 1
