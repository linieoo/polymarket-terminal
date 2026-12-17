"""Compact archives for recorded market hours: ``market-YYYYMMDD-HH.pack.zst``.

    polysim-pack data/raw/market-20261217-15.jsonl.gz            # writes the .pack.zst next to it
    polysim-pack data/raw/market-2026121*.jsonl.gz --replace     # and deletes each .gz once verified
    polysim-pack --dir data/raw --auto --replace --keep-hour 12  # every finished hour (the systemd timer)

The recorder writes every websocket frame as a JSON line with the frame's
text inside (``{"recv_ns", "mono_ns", "run", "ingest", "conn", "raw"}``).
On NEX about 99% of messages are ``price_change`` and each one repeats a
66-character market id, two 77-digit token ids, a 40-character hash,
best bid/ask, epoch and seq, and carries the other token's mirror entry
(same size, price 1 - p, other side, same seq). gzip of that is ~880 MB an
hour. This format keeps the same frames with the repetition taken out:

- one zstd stream (level 9, 128 MB window) of JSON lines;
- line 1 is ``{"pack": 1}``; control lines (``{"ctl": ...}``) are kept as
  they are;
- a frame is ``[dt_ns, conn, kind, m1, m2, ...]``: ``dt_ns`` is the receive
  time minus the previous frame's, ``kind`` 0 = the frame was one message,
  1 = a JSON array, 2 = not JSON (``m1`` is the text);
- a ``price_change`` is ``[0, market, ts - recv_ms, entry, ...]`` with an
  entry ``[asset, price, size, side (0 BUY, 1 SELL), best_bid, best_ask,
  epoch, seq - previous seq of the market]``, or ``[asset]`` when it is the
  exact mirror of the entry before it;
- a ``book`` is ``[1, asset, market, ts - recv_ms, [p, s, p, s...] bids,
  [...] asks, hash, epoch, seq]`` (kind 2: without epoch/seq);
- market ids, token ids and epochs are written in full the first time in a
  file and as their index after that;
- every other message (trades, tick size changes, anything unusual) is kept
  as its JSON object.

Left out: the per-entry ``hash`` of price changes (nothing reads it; the
book ``hash`` is kept) and the recorder's ``mono_ns``/``run``/``ingest``
(readers renumber frames). A message is only written compactly when every
field has the expected type and round-trips exactly; otherwise it is kept
whole. ``--replace`` deletes a .gz only after the new file has been read
back and every frame compared with the original.

Readers get ``{"recv_ns", "conn", "data"}`` records (the parsed frame) from
``feed.read_records``; ``feed.frame_data`` gives the frame of either kind.
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import time
from collections.abc import Iterable, Iterator
from decimal import Decimal, InvalidOperation
from pathlib import Path

try:
    import orjson

    def _dumps(x) -> bytes:
        return orjson.dumps(x)
except ImportError:  # pragma: no cover
    import json

    def _dumps(x) -> bytes:
        return json.dumps(x, separators=(",", ":")).encode()

from .fastjson import loads as _loads

log = logging.getLogger("polysim.pack")

MAGIC = {"pack": 1}
SUFFIX = ".pack.zst"
WINDOW_LOG = 27
PC_KEYS = frozenset(("asset_id", "price", "size", "side", "hash", "best_bid", "best_ask", "epoch", "seq"))
PC_MSG_KEYS = frozenset(("event_type", "market", "timestamp", "price_changes"))
BOOK_KEYS = frozenset(("event_type", "asset_id", "market", "timestamp", "bids", "asks", "hash"))
BOOK_KEYS_SEQ = BOOK_KEYS | {"epoch", "seq"}
SIDES = ("BUY", "SELL")
OTHER = {"BUY": "SELL", "SELL": "BUY"}


def _zstd():
    try:
        import zstandard
    except ImportError as e:  # pragma: no cover
        raise SystemExit("reading or writing .pack.zst needs the zstandard package (pip install zstandard)") from e
    return zstandard


_flip_cache: dict[str, str | None] = {}


def flip(s) -> str | None:
    """The mirror price ``1 - s`` written the way the exchange writes it
    (``"0.47"`` -> ``"0.53"``), or None for anything that is not a price."""
    r = _flip_cache.get(s) if isinstance(s, str) else None
    if r is None and isinstance(s, str) and s not in _flip_cache:
        try:
            d = Decimal(s)
            r = str(Decimal(1) - d) if d.is_finite() and 0 <= d <= 1 and "e" not in s.lower() else None
        except InvalidOperation:
            r = None
        _flip_cache[s] = r
    return r


def _ts_ok(ts) -> bool:
    return isinstance(ts, str) and ts.isdigit() and str(int(ts)) == ts


def _levels_ok(rows) -> bool:
    return isinstance(rows, list) and all(
        isinstance(r, dict) and len(r) == 2 and isinstance(r.get("price"), str) and isinstance(r.get("size"), str)
        for r in rows)


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


class Packer:
    """Encodes recorder lines (dicts) into pack lines. One per file."""

    def __init__(self) -> None:
        self.table: dict[str, int] = {}
        self.prev_ns = 0
        self.last_seq: dict[str, int] = {}

    def ref(self, s: str):
        i = self.table.get(s)
        if i is None:
            self.table[s] = len(self.table)
            return s
        return i

    # --------------------------------------------------------- messages
    def _pc_ok(self, m: dict) -> bool:
        if m.keys() != PC_MSG_KEYS or not isinstance(m["market"], str) or not _ts_ok(m["timestamp"]):
            return False
        es = m["price_changes"]
        if not isinstance(es, list) or not es:
            return False
        for e in es:
            if not isinstance(e, dict) or e.keys() != PC_KEYS:
                return False
            if not (isinstance(e["asset_id"], str) and isinstance(e["price"], str) and isinstance(e["size"], str)
                    and e["side"] in OTHER and isinstance(e["best_bid"], str) and isinstance(e["best_ask"], str)
                    and isinstance(e["epoch"], str) and _int(e["seq"])):
                return False
        return True

    @staticmethod
    def _is_mirror(e: dict, prev: dict) -> bool:
        return (e["asset_id"] != prev["asset_id"] and e["size"] == prev["size"] and e["side"] == OTHER[prev["side"]]
                and e["epoch"] == prev["epoch"] and e["seq"] == prev["seq"]
                and e["price"] == flip(prev["price"]) and e["best_bid"] == flip(prev["best_ask"])
                and e["best_ask"] == flip(prev["best_bid"]))

    def _pc(self, m: dict, recv_ms: int) -> list:
        mk = m["market"]
        out = [0, self.ref(mk), int(m["timestamp"]) - recv_ms]
        prev = None
        for e in m["price_changes"]:
            if prev is not None and self._is_mirror(e, prev):
                out.append([self.ref(e["asset_id"])])
                prev = None  # a mirror is never the base of another
                continue
            last = self.last_seq.get(mk, 0)
            self.last_seq[mk] = e["seq"]
            out.append([self.ref(e["asset_id"]), e["price"], e["size"], 0 if e["side"] == "BUY" else 1,
                        e["best_bid"], e["best_ask"], self.ref(e["epoch"]), e["seq"] - last])
            prev = e
        return out

    def _book_kind(self, m: dict) -> int | None:
        k = m.keys()
        if k == BOOK_KEYS_SEQ:
            if not (isinstance(m["epoch"], str) and _int(m["seq"])):
                return None
            kind = 1
        elif k == BOOK_KEYS:
            kind = 2
        else:
            return None
        if not (isinstance(m["asset_id"], str) and isinstance(m["market"], str) and _ts_ok(m["timestamp"])
                and isinstance(m["hash"], str) and _levels_ok(m["bids"]) and _levels_ok(m["asks"])):
            return None
        return kind

    def _book(self, m: dict, kind: int, recv_ms: int) -> list:
        out = [kind, self.ref(m["asset_id"]), self.ref(m["market"]), int(m["timestamp"]) - recv_ms,
               [x for r in m["bids"] for x in (r["price"], r["size"])],
               [x for r in m["asks"] for x in (r["price"], r["size"])], m["hash"]]
        if kind == 1:
            out += [self.ref(m["epoch"]), m["seq"]]
        return out

    def message(self, m, recv_ms: int):
        if isinstance(m, dict):
            et = m.get("event_type")
            if et == "price_change" and self._pc_ok(m):
                return self._pc(m, recv_ms)
            if et == "book":
                kind = self._book_kind(m)
                if kind:
                    return self._book(m, kind, recv_ms)
        return m  # kept whole (a dict, or anything else inside an array)

    # ------------------------------------------------------------ lines
    def line(self, rec: dict) -> list | dict:
        raw = rec.get("raw")
        recv_ns = rec.get("recv_ns")
        if raw is None or not isinstance(raw, str) or not _int(recv_ns) or "src" in rec or "ctl" in rec:
            return rec  # control lines (and anything odd) as they are
        conn = rec.get("conn")
        dt = recv_ns - self.prev_ns
        self.prev_ns = recv_ns
        try:
            data = _loads(raw)
        except ValueError:
            return [dt, conn, 2, raw]
        recv_ms = recv_ns // 1_000_000
        if isinstance(data, list):
            return [dt, conn, 1, *(self.message(m, recv_ms) for m in data)]
        if isinstance(data, dict):
            return [dt, conn, 0, self.message(data, recv_ms)]
        return [dt, conn, 2, raw]  # a bare number or string: keep the text


class Unpacker:
    """Decodes pack lines back into ``{"recv_ns", "conn", "data"}`` records."""

    def __init__(self) -> None:
        self.table: list[str] = []
        self.prev_ns = 0
        self.last_seq: dict[str, int] = {}

    def ref(self, x) -> str:
        if isinstance(x, str):
            self.table.append(x)
            return x
        return self.table[x]

    def _pc(self, m: list, recv_ms: int) -> dict:
        mk = self.ref(m[1])
        es = []
        prev = None
        for e in m[3:]:
            if len(e) == 1:
                es.append({"asset_id": self.ref(e[0]), "price": flip(prev["price"]), "size": prev["size"],
                           "side": OTHER[prev["side"]], "best_bid": flip(prev["best_ask"]),
                           "best_ask": flip(prev["best_bid"]), "epoch": prev["epoch"], "seq": prev["seq"]})
                continue
            seq = self.last_seq.get(mk, 0) + e[7]
            self.last_seq[mk] = seq
            prev = {"asset_id": self.ref(e[0]), "price": e[1], "size": e[2], "side": SIDES[e[3]],
                    "best_bid": e[4], "best_ask": e[5], "epoch": self.ref(e[6]), "seq": seq}
            es.append(prev)
        return {"market": mk, "price_changes": es, "timestamp": str(recv_ms + m[2]), "event_type": "price_change"}

    def _book(self, m: list, recv_ms: int) -> dict:
        b, a = m[4], m[5]
        asset = self.ref(m[1])  # interned in the order the packer met them
        out = {"market": self.ref(m[2]), "asset_id": asset, "timestamp": str(recv_ms + m[3]),
               "hash": m[6], "bids": [{"price": b[i], "size": b[i + 1]} for i in range(0, len(b), 2)],
               "asks": [{"price": a[i], "size": a[i + 1]} for i in range(0, len(a), 2)], "event_type": "book"}
        if m[0] == 1:
            out["epoch"] = self.ref(m[7])
            out["seq"] = m[8]
        return out

    def message(self, m, recv_ms: int):
        if isinstance(m, list) and m and _int(m[0]):
            return self._pc(m, recv_ms) if m[0] == 0 else self._book(m, recv_ms)
        return m

    def line(self, x) -> dict:
        if isinstance(x, dict):
            return x
        recv_ns = self.prev_ns + x[0]
        self.prev_ns = recv_ns
        kind = x[2]
        if kind == 2:
            return {"recv_ns": recv_ns, "conn": x[1], "raw": x[3]}
        recv_ms = recv_ns // 1_000_000
        if kind == 0:
            data = self.message(x[3], recv_ms)
        else:
            data = [self.message(m, recv_ms) for m in x[3:]]
        return {"recv_ns": recv_ns, "conn": x[1], "data": data}


# ---------------------------------------------------------------- files
def write_pack(records: Iterable[dict], path: Path, level: int = 9) -> int:
    """Pack ``records`` into ``path``. Returns the number of lines."""
    z = _zstd()
    params = z.ZstdCompressionParameters.from_level(level, window_log=WINDOW_LOG, enable_ldm=True)
    cctx = z.ZstdCompressor(compression_params=params)
    p = Packer()
    n = 0
    with open(path, "wb") as fh, cctx.stream_writer(fh, closefd=False) as w:
        w.write(_dumps(MAGIC) + b"\n")
        buf: list[bytes] = []
        for rec in records:
            buf.append(_dumps(p.line(rec)))
            n += 1
            if len(buf) >= 4096:
                w.write(b"\n".join(buf) + b"\n")
                buf = []
        if buf:
            w.write(b"\n".join(buf) + b"\n")
    return n


def read_pack(path: Path | str) -> Iterator[dict]:
    """Records of a .pack.zst, up to any damage (a file cut off mid-write)."""
    import io

    z = _zstd()
    u = Unpacker()
    dctx = z.ZstdDecompressor(max_window_size=1 << WINDOW_LOG)
    with open(path, "rb") as fh:
        reader = io.BufferedReader(dctx.stream_reader(fh, read_across_frames=True), buffer_size=1 << 20)
        first = True
        try:
            for line in reader:
                try:
                    x = _loads(line)
                except ValueError:
                    return  # half-written last line
                if first:
                    first = False
                    if x != MAGIC:
                        raise ValueError(f"{path}: not a polysim pack file")
                    continue
                yield u.line(x)
        except z.ZstdError:
            return


def _normal(rec: dict):
    """A record as the readers see it, for comparing original and packed:
    the parsed frame without price-change hashes."""
    if "ctl" in rec or "src" in rec or "raw" not in rec and "data" not in rec:
        return ("line", rec)
    if "data" in rec:
        data = rec["data"]
    else:
        try:
            data = _loads(rec["raw"])
            if not isinstance(data, (dict, list)):
                raise ValueError
        except ValueError:
            return ("text", rec.get("recv_ns"), rec.get("conn"), rec["raw"])
    msgs = data if isinstance(data, list) else [data]
    for m in msgs:
        if isinstance(m, dict) and m.get("event_type") == "price_change" and isinstance(m.get("price_changes"), list):
            for e in m["price_changes"]:
                if isinstance(e, dict) and e.keys() == PC_KEYS:
                    e.pop("hash", None)
    return ("frame", rec.get("recv_ns"), rec.get("conn"), isinstance(data, list), data)


def verify(original: Path, packed: Path) -> int:
    """Compare every record; raises ValueError at the first difference."""
    from itertools import zip_longest

    from .feed import read_records

    n = 0
    missing = object()
    for a, b in zip_longest(read_records([original]), read_pack(packed), fillvalue=missing):
        if a is missing or b is missing or _normal(a) != _normal(b):
            raise ValueError(f"{packed}: record {n + 1} differs from {original}")
        n += 1
    return n


HOUR_RE = re.compile(r"^market-(\d{8})-(\d{2})(?:-\d+)?\.jsonl\.gz$")


def pack_file(src: Path, level: int = 9, replace: bool = False, check: bool = True) -> dict:
    from .feed import read_records

    dst = src.with_name(src.name.removesuffix(".jsonl.gz").removesuffix(".jsonl") + SUFFIX)
    if dst.exists():
        raise FileExistsError(f"{dst} exists")
    tmp = dst.with_name(dst.name + ".part")
    t0 = time.monotonic()
    n = write_pack(read_records([src]), tmp, level)
    t1 = time.monotonic()
    if check:
        verify(src, tmp)
    t2 = time.monotonic()
    os.replace(tmp, dst)
    out = {"file": src.name, "lines": n, "in_mb": round(src.stat().st_size / 1e6, 1),
           "out_mb": round(dst.stat().st_size / 1e6, 1), "pack_s": round(t1 - t0), "verify_s": round(t2 - t1)}
    out["ratio"] = round(out["in_mb"] / max(out["out_mb"], 0.1), 2)
    if replace:
        if not check:
            raise ValueError("--replace needs the check")
        src.unlink()
        marker = src.with_name(src.name + ".copied")
        if marker.exists():
            marker.unlink()
        out["replaced"] = True
    return out


def finished_hours(d: Path, keep_hours: set[int], settle_min: float = 10.0, now: float | None = None) -> list[Path]:
    """Recorded market hours that are complete: not the current hour, not
    written to for ``settle_min`` minutes, not kept as raw samples."""
    now = time.time() if now is None else now
    cur = time.strftime("%Y%m%d-%H", time.gmtime(now))
    out = []
    for p in sorted(d.glob("market-*.jsonl.gz")):
        m = HOUR_RE.match(p.name)
        if not m or f"{m[1]}-{m[2]}" >= cur or int(m[2]) in keep_hours:
            continue
        if now - p.stat().st_mtime < settle_min * 60:
            continue
        out.append(p)
    return out


def main(argv: list[str] | None = None) -> None:
    import json

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="*", type=Path, help="market-*.jsonl.gz files")
    ap.add_argument("--dir", type=Path, help="with --auto: the recorder's folder")
    ap.add_argument("--auto", action="store_true", help="every finished hour in --dir")
    ap.add_argument("--keep-hour", type=int, action="append", default=[],
                    help="with --auto: UTC hour of day left as .jsonl.gz (a raw sample per day); repeatable")
    ap.add_argument("--max", type=int, default=1000, help="at most this many files per run")
    ap.add_argument("--level", type=int, default=9)
    ap.add_argument("--replace", action="store_true", help="delete each .jsonl.gz once its pack is verified")
    ap.add_argument("--no-check", action="store_true", help="skip reading the pack back (not with --replace)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    files = list(args.files)
    if args.auto:
        if not args.dir:
            ap.error("--auto needs --dir")
        files += finished_hours(args.dir, set(args.keep_hour))
    bad = 0
    for f in files[: args.max]:
        try:
            print(json.dumps(pack_file(f, args.level, args.replace, not args.no_check)), flush=True)
        except (OSError, ValueError) as e:
            bad += 1
            tmp = f.with_name(f.name.removesuffix(".jsonl.gz") + SUFFIX + ".part")
            tmp.unlink(missing_ok=True)
            log.error("%s: %s", f.name, e)
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
