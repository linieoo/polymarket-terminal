import json

from polysim.health import Health


def test_health_rows_summarise_the_interval_and_flag_spikes(tmp_path):
    h = Health(tmp_path / "health.jsonl")
    for i in range(100):
        h.frame(1_000_000, 1_000_020 * 1_000_000, 1_000_021 * 1_000_000)  # 20 ms network, 1 ms ours
        h.loop_late(2.0)
    r = h.row()
    assert r["frames"] == 100 and r["net_ms"][0] == 20.0 and r["queue_ms"][0] == 1.0
    assert r["loop_ms"][2] == 2.0 and "lag" not in r
    h.loop_late(900.0)  # the loop slept 0.9 s too long: a lag, with who used the CPU
    r = h.row()
    assert r["lag"] is True and isinstance(r.get("top"), list)
    rows = [json.loads(x) for x in open(tmp_path / "health.jsonl")]
    assert len(rows) == 2 and rows[1]["lag"] and rows[0]["frames"] == 100
    assert h.row()["frames"] == 0  # every row starts a new interval
