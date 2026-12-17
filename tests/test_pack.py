import gzip
import json
import os
import time

import pytest

from polysim.feed import frame_data, read_archive, read_records
from polysim.pack import finished_hours, flip, pack_file, read_pack, verify, write_pack

MK = "0x" + "ab" * 32
UP, DN = "1" * 77, "2" * 77


def pc(ts, seq, price="0.47", size="150", side="BUY", bb="0.46", ba="0.48", mirror=True, **over):
    up = {"asset_id": UP, "price": price, "size": size, "side": side, "hash": "f" * 40, "best_bid": bb,
          "best_ask": ba, "epoch": "e1", "seq": seq}
    es = [up]
    if mirror:
        es.append({"asset_id": DN, "price": flip(price), "size": size, "side": "SELL" if side == "BUY" else "BUY",
                   "hash": "0" * 40, "best_bid": flip(ba), "best_ask": flip(bb), "epoch": "e1", "seq": seq})
    m = {"market": MK, "price_changes": es, "timestamp": str(ts), "event_type": "price_change"}
    m.update(over)
    return m


BOOK = {"market": MK, "asset_id": UP, "timestamp": "1797250000000", "hash": "h" * 40,
        "bids": [{"price": "0.48", "size": "30"}], "asks": [{"price": "0.52", "size": "25"}],
        "event_type": "book", "epoch": "e1", "seq": 9}
SNAP = {k: v for k, v in BOOK.items() if k not in ("epoch", "seq")}
LTP = {"event_type": "last_trade_price", "asset_id": UP, "market": MK, "price": "0.456", "size": "219.2",
       "fee_rate_bps": "0", "side": "BUY", "timestamp": "1797250001500"}


def records():
    t = 1797250000000 * 1_000_000
    frames = [BOOK, SNAP, [pc(1797250000010, 10), pc(1797250000011, 11, price="0.5", bb="0.49", ba="0.51")],
              pc(1797250000020, 12, mirror=False), pc(1797250000030, 13, price="0.999", bb="0.998", ba="1"),
              pc(1797250000040, 14, bb=""),  # not a price: kept whole
              pc(1797250000050, 15, extra=1), LTP, "PONG", [BOOK, LTP]]
    out = [{"ctl": "market", "slug": "btc-updown-5m-1797250000", "market": {"clobTokenIds": json.dumps([UP, DN])}}]
    for i, f in enumerate(frames):
        raw = f if isinstance(f, str) else json.dumps(f)
        out.append({"recv_ns": t + i * 7_123_456, "mono_ns": i, "run": "r", "ingest": i, "conn": 1, "raw": raw})
    # mirror with a different price wording than flip() gives: kept explicit
    odd = pc(1797250000060, 16)
    odd["price_changes"][1]["price"] = "0.530"
    out.append({"recv_ns": t + 99_000_000, "conn": 2, "raw": json.dumps(odd)})
    out.append({"ctl": "disconnected", "conn": 2})
    return out


def write_gz(path, recs):
    with gzip.open(path, "wt") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")


def test_flip():
    assert flip("0.47") == "0.53" and flip("0.5") == "0.5" and flip("0.999") == "0.001" and flip("1") == "0"
    assert flip("") is None and flip("abc") is None and flip("1.5") is None and flip("1e-2") is None


def test_round_trip_and_verify(tmp_path):
    src = tmp_path / "market-20261217-15.jsonl.gz"
    write_gz(src, records())
    r = pack_file(src)
    dst = tmp_path / "market-20261217-15.pack.zst"
    assert dst.exists() and src.exists() and r["lines"] == len(records())
    assert verify(src, dst) == len(records())
    a = list(read_archive([src]))
    b = list(read_archive([dst]))
    assert a == b and len(a) > 10
    packed = list(read_pack(dst))
    assert packed[0]["ctl"] == "market" and packed[-1]["ctl"] == "disconnected"
    assert packed[9]["raw"] == "PONG" and frame_data(packed[9]) is None
    # hashes of price-change entries are left out, everything else is equal
    orig = json.loads(records()[3]["raw"])
    got = frame_data(packed[3])
    for e in orig[0]["price_changes"] + orig[1]["price_changes"]:
        e.pop("hash")
    assert got == orig


def test_replace_deletes_only_after_check(tmp_path):
    src = tmp_path / "market-20261217-15.jsonl.gz"
    write_gz(src, records())
    (tmp_path / "market-20261217-15.jsonl.gz.copied").write_text("")
    r = pack_file(src, replace=True)
    assert r["replaced"] and not src.exists() and not (tmp_path / "market-20261217-15.jsonl.gz.copied").exists()
    assert len(list(read_records([tmp_path / "market-20261217-15.pack.zst"]))) == len(records())
    with pytest.raises(FileExistsError):
        write_gz(src, records())
        pack_file(src)


def test_compact_is_much_smaller(tmp_path):
    recs = [{"recv_ns": 1797250000000_000_000 + i * 345_678, "conn": 1,
             "raw": json.dumps(pc(1797250000000 + i // 3, 100 + i, price=f"0.{40 + i % 20}",
                                  size=str(10 + i % 97), bb="0.39", ba="0.61"))} for i in range(20000)]
    src = tmp_path / "market-20261217-15.jsonl.gz"
    write_gz(src, recs)
    pack_file(src)
    assert (tmp_path / "market-20261217-15.pack.zst").stat().st_size * 3 < src.stat().st_size


def test_truncated_pack_reads_up_to_damage(tmp_path):
    src = tmp_path / "market-20261217-15.jsonl.gz"
    write_gz(src, records() * 50)
    pack_file(src)
    dst = tmp_path / "market-20261217-15.pack.zst"
    data = dst.read_bytes()
    cut = tmp_path / "market-20261217-16.pack.zst"
    cut.write_bytes(data[: len(data) // 2])
    got = list(read_pack(cut))  # no error; whatever whole blocks hold
    assert len(got) < len(records()) * 50


def test_finished_hours(tmp_path):
    now = time.mktime(time.strptime("20261217-15:30", "%Y%m%d-%H:%M")) - time.timezone
    for h in ("20261217-12", "20261217-13", "20261217-14", "20261217-15"):
        p = tmp_path / f"market-{h}.jsonl.gz"
        p.write_bytes(b"")
        os.utime(p, (now - 3600, now - 3600))
    late = tmp_path / "market-20261217-14.jsonl.gz"
    os.utime(late, (now - 60, now - 60))  # still being written a minute ago
    got = [p.name for p in finished_hours(tmp_path, {12}, now=now)]
    assert got == ["market-20261217-13.jsonl.gz"]


def test_write_pack_counts(tmp_path):
    assert write_pack(iter(records()), tmp_path / "x.pack.zst") == len(records())
