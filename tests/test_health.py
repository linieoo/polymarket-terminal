import json

from polysim.health import Health, cause_of


def test_health_rows_summarise_the_interval_and_end_spikes_in_one_row(tmp_path):
    h = Health(tmp_path / "health.jsonl")
    for _ in range(100):
        h.frame(1_000_000, 1_000_020 * 1_000_000, 1_000_021 * 1_000_000)  # 20 ms feed, 1 ms ours
        h.beat(2.0)
    h.bot_cpu["a1"] = 0.5
    r = h.row()
    assert r["frames"] == 100 and r["feed_ms"][0] == 20.0 and r["own_ms"][0] == 1.0
    assert r["stall_ms"] == 2.0 and "lag" not in r and r["bots"]["a1"] > 0
    assert h.lag_now == 1.0 and not h.bot_cpu  # cleared for the next interval
    h.beat(1500.0)  # the process stood still for 1.5 s
    r = h.row()
    assert r["lag"] is True and r["stalls"] == [1, 1] and r["cause"] in ("paper process", "server", "garbage collector")
    r = h.row()  # quiet again: the spike is written as one row
    assert "lag" not in r and r["spike_ended"]["stall_ms"] == 1500.0
    rows = [json.loads(x) for x in open(tmp_path / "health.jsonl")]
    assert [x.get("type") for x in rows] == [None, None, None, "spike"]


def test_spike_causes():
    base = {"own_ms": [1, 2, 3], "feed_ms": [10, 20, 30], "stall_ms": 5, "gc_ms": [0, 0], "steal": 0, "iowait": 0, "top": []}
    assert cause_of({**base, "feed_ms": [900, 2500, 4000]}) == "exchange"
    assert cause_of({**base, "own_ms": [100, 900, 2000], "gc_ms": [400, 800]}) == "garbage collector"
    assert cause_of({**base, "stall_ms": 1200, "steal": 0.4}) == "server"
    assert cause_of({**base, "own_ms": [100, 900, 2000]}) == "paper process"
