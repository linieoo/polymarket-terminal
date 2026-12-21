"""Order-book tapes of the BTC Up/Down windows, one small file per recorded hour (read-only on data/raw).

    cd ~/polymarket-terminal
    chrt --idle 0 nice -n 19 ~/polysim-venv/bin/python batch3.py --out /root/audit3 [--days 20261221,20261220,...]
        [--hours 2,6,10] [--series 5m] [--near 12]

Per hour: every change of the Up token's book (the Down book is its mirror) and every trade, for each
5m window from 60 s before its start to 60 s after its end, and for each 15m window over its whole life
from 60 s before its start. Days are done in the order given (newest first by default), the hours of a
day oldest first (a market's tokens are listed once, when it is first followed). A finished hour is
skipped, so it can be stopped and started again.

--near 12 writes only the levels within 12 cents of the middle of the newest full book (one comes after every
trade); a level that comes into that zone is written then. --series 5m leaves the 15m windows out.

File: zstd of 8 bytes header length + json header (columns, n, markets) + the columns' raw bytes.
Columns: dr = receive ms minus the previous row's, dt = exchange ts minus receive ms, mk = market index,
kd = 0 bid level, 1 ask level (new size), 2 trade that bought Up, 3 trade that sold Up, 4 book rebuilt after
a gap in our view (levels follow as 0/1), px = price x 1000 (Up), sz = size x 100.
"""
import argparse
import array
import gzip
import io
import json
import os
import struct
import sys
import time
from pathlib import Path

import orjson
import zstandard

loads = orjson.loads
LEN = {"5m": 300, "15m": 900}


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


class Tape:
    def __init__(self):
        self.dr, self.dt, self.mk, self.kd, self.px, self.sz = (array.array(c) for c in "iiBBHI")
        self.prev = 0
        self.markets = []

    def add(self, recv, ts, mk, kd, px, sz):
        self.dr.append(min(recv - self.prev, 2_000_000_000) if self.prev else 0)
        if not self.prev:
            self.first = recv
        self.prev = recv
        self.dt.append(max(-2_000_000_000, min(2_000_000_000, ts - recv)))
        self.mk.append(mk)
        self.kd.append(kd)
        self.px.append(px)
        self.sz.append(min(sz, 4_294_967_295))

    def save(self, path, extra):
        cols = [("dr", self.dr), ("dt", self.dt), ("mk", self.mk), ("kd", self.kd), ("px", self.px), ("sz", self.sz)]
        head = json.dumps({"n": len(self.dr), "first": getattr(self, "first", 0), "markets": self.markets,
                           "cols": [[n, a.typecode] for n, a in cols], **extra}).encode()
        tmp = Path(str(path) + ".part")
        c = zstandard.ZstdCompressor(level=12)
        with open(tmp, "wb") as fh, c.stream_writer(fh) as w:
            w.write(struct.pack("<Q", len(head)))
            w.write(head)
            for _, a in cols:
                w.write(a.tobytes())
        os.replace(tmp, path)


class Hour:
    def __init__(self, tok, near=0, series=("5m", "15m")):
        self.tok = tok  # asset -> [slug, 0 Up / 1 Down]
        self.near = near  # x 1000; 0 = every level
        self.series = series
        self.mids = {}  # market index -> middle of its newest full book
        self.wr = {}  # market index -> the book as written so far (near > 0)
        self.t = Tape()
        self.idx = {}  # up asset -> market index
        self.books = {}  # market index -> ({px: sz} bids, asks)
        self.live = {}  # asset -> (market index, from ms, to ms, is_down)
        self.missing = {}
        for a, (slug, side) in list(tok.items()):
            self.know(a, slug, side)

    def know(self, a, slug, side):
        if not slug or not slug.startswith("btc-updown-"):
            return
        ser = slug.split("-")[2]
        if ser not in self.series or a in self.live:
            return
        st = int(slug.rsplit("-", 1)[1])
        lo, hi = (st - 60) * 1000, (st + LEN[ser] + 60) * 1000
        self.live[a] = [None, lo, hi, side == 1, slug]

    def index(self, slug):
        i = self.idx.get(slug)
        if i is None:
            i = self.idx[slug] = len(self.t.markets)
            self.t.markets.append(slug)
        return i

    def market(self, rec):
        m = rec.get("market") or {}
        ids = m.get("clobTokenIds")
        ids = loads(ids) if isinstance(ids, str) else (ids or [])
        outs = m.get("outcomes")
        outs = loads(outs) if isinstance(outs, str) else (outs or [])
        for a, nm in zip(ids, outs):
            side = 0 if nm == "Up" else 1
            if str(rec.get("slug") or "").startswith("btc-updown-"):
                self.tok[a] = [rec["slug"], side]
                self.know(a, rec["slug"], side)

    def get(self, a, recv):
        v = self.live.get(a)
        if v is None or not v[1] <= recv <= v[2]:
            return None
        if v[0] is None:
            v[0] = self.index(v[4])
        return v

    def level(self, v, recv, ts, px, sz, side):  # side 0 bid, 1 ask of the asset
        if v[3]:
            px, side = 1000 - px, 1 - side
        bk = self.books.get(v[0])
        if bk is None:
            bk = self.books[v[0]] = ({}, {})
        d = bk[side]
        if d.get(px, 0) != sz:
            if sz:
                d[px] = sz
            else:
                d.pop(px, None)
            if self.near:
                mid = self.mids.get(v[0])
                if mid is None or abs(px - mid) > self.near:
                    return
                w = self.wr[v[0]][side]
                if sz:
                    w[px] = sz
                else:
                    w.pop(px, None)
            self.t.add(recv, ts, v[0], side, px, sz)

    def book(self, v, recv, ts, bids, asks):
        """A full book: only what differs from ours is written."""
        if v[3]:
            bids, asks = {1000 - p: s for p, s in asks.items()}, {1000 - p: s for p, s in bids.items()}
        if self.near:
            return self.near_book(v, recv, ts, bids, asks)
        bk = self.books.get(v[0])
        if bk is None:
            self.t.add(recv, ts, v[0], 4, 0, 0)
            bk = self.books[v[0]] = ({}, {})
        for side, new in ((0, bids), (1, asks)):
            d = bk[side]
            for p in [p for p in d if p not in new]:
                del d[p]
                self.t.add(recv, ts, v[0], side, p, 0)
            for p, s in new.items():
                if d.get(p, 0) != s:
                    d[p] = s
                    self.t.add(recv, ts, v[0], side, p, s)

    def near_book(self, v, recv, ts, bids, asks):
        i = v[0]
        self.books[i] = (bids, asks)
        hi, lo = max(bids) if bids else 0, min(asks) if asks else 1000
        mid = self.mids[i] = (hi + lo) / 2
        wr = self.wr.get(i)
        if wr is None:
            self.t.add(recv, ts, i, 4, 0, 0)
            wr = self.wr[i] = ({}, {})
        for side, new in ((0, bids), (1, asks)):
            w = wr[side]
            for p in [p for p in w if p not in new]:
                del w[p]
                self.t.add(recv, ts, i, side, p, 0)
            for p, s in new.items():
                if abs(p - mid) <= self.near and w.get(p, 0) != s:
                    w[p] = s
                    self.t.add(recv, ts, i, side, p, s)

    def trade(self, m, recv):
        v = self.get(m["asset_id"], recv)
        if v is None:
            return
        px, up = mil(m["price"]), (m.get("side") or "BUY") == "BUY"
        if v[3]:
            px, up = 1000 - px, not up
        self.t.add(recv, int(m["timestamp"]), v[0], 2 if up else 3, px, cent(m["size"]))


    def message(self, m, recv):
        """One message as the exchange sent it."""
        et = m.get("event_type")
        if et == "price_change":
            done = None
            for e in m["price_changes"]:
                if e.get("seq") is not None and e["seq"] == done:
                    continue  # the other token's mirror of the entry before
                v = self.get(e["asset_id"], recv)
                if v is not None:
                    self.level(v, recv, int(m["timestamp"]), mil(e["price"]), cent(e["size"]), 0 if e["side"] == "BUY" else 1)
                    done = e.get("seq")
        elif et == "book":
            v = self.get(m["asset_id"], recv)
            if v is not None:
                self.book(v, recv, int(m["timestamp"]), {mil(x["price"]): cent(x["size"]) for x in m.get("bids") or ()},
                          {mil(x["price"]): cent(x["size"]) for x in m.get("asks") or ()})
        elif et == "last_trade_price":
            self.trade(m, recv)


def mil(s):
    return round(float(s) * 1000)


def cent(s):
    return round(float(s) * 100)


def from_gz(f, h):
    n = 0
    with gzip.open(f, "rb") as g:
        try:
            for line in io.BufferedReader(g, 1 << 20):
                n += 1
                try:
                    rec = loads(line)
                    raw = rec.get("raw")
                    if raw is None:
                        if rec.get("ctl") == "market":
                            h.market(rec)
                        continue
                    data = loads(raw)
                except ValueError:
                    continue
                recv = rec["recv_ns"] // 1_000_000
                for m in data if type(data) is list else (data,):
                    if type(m) is dict:
                        h.message(m, recv)
        except (EOFError, OSError, zlib_error) as e:
            log(f.name, "cut short:", e)
    return n


import zlib  # noqa: E402

zlib_error = zlib.error


def from_pack(f, h):
    """The pack's own lines (see polysim/pack.py), without rebuilding the frames."""
    n = 0
    table = []

    def ref(x):
        if type(x) is str:
            table.append(x)
            return x
        return table[x]

    prev_ns = 0
    with open(f, "rb") as fh:
        r = io.BufferedReader(zstandard.ZstdDecompressor(max_window_size=1 << 27).stream_reader(fh, read_across_frames=True), 1 << 20)
        try:
            next(r)
            for line in r:
                n += 1
                x = loads(line)
                if type(x) is dict:
                    if x.get("ctl") == "market":
                        h.market(x)
                    continue
                prev_ns += x[0]
                recv = prev_ns // 1_000_000
                if x[2] == 2:
                    continue
                for m in x[3:]:
                    if type(m) is dict:  # kept whole
                        h.message(m, recv)
                        continue
                    if type(m) is not list or not m:
                        continue
                    if m[0] == 0:
                        ref(m[1])
                        ts = recv + m[2]
                        used, base = False, None
                        for e in m[3:]:
                            a = ref(e[0])
                            if len(e) == 1:
                                if not used:  # its base was not one of ours: take the mirror itself
                                    v = h.get(a, recv)
                                    if v is not None and base is not None:
                                        h.level(v, recv, ts, 1000 - mil(base[1]), cent(base[2]), 1 - base[3])
                                continue
                            ref(e[6])
                            base = e
                            v = h.get(a, recv)
                            used = v is not None
                            if used:
                                h.level(v, recv, ts, mil(e[1]), cent(e[2]), e[3])
                    else:
                        a = ref(m[1])
                        ref(m[2])
                        if m[0] == 1:
                            ref(m[7])
                        v = h.get(a, recv)
                        if v is not None:
                            b, k = m[4], m[5]
                            h.book(v, recv, recv + m[3], {mil(b[i]): cent(b[i + 1]) for i in range(0, len(b), 2)},
                                   {mil(k[i]): cent(k[i + 1]) for i in range(0, len(k), 2)})
        except (ValueError, StopIteration, zstandard.ZstdError) as e:
            log(f.name, "cut short:", repr(e)[:100])
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--out", required=True)
    ap.add_argument("--days", default="")
    ap.add_argument("--tokens", default="", help="tokens.json of an earlier extraction to start from")
    ap.add_argument("--hours", default="", help="only these hours of the day (UTC), e.g. 2,6,10")
    ap.add_argument("--series", default="5m,15m")
    ap.add_argument("--near", type=float, default=0, help="only levels this many cents around the middle")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tokf = out / "tokens.json"
    tok = json.loads(tokf.read_text()) if tokf.exists() else (json.loads(Path(a.tokens).read_text()) if a.tokens else {})
    files = {}
    for f in list(Path(a.raw).glob("market-*.jsonl.gz")) + list(Path(a.raw).glob("market-*.pack.zst")):
        files[f.name.split("market-", 1)[1].split(".", 1)[0]] = f  # the pack wins when both are there
    hours = {int(x) for x in a.hours.split(",") if x}
    days = [d for d in a.days.split(",") if d] or sorted({h[:8] for h in files}, reverse=True)
    for d in days:
        for hr in sorted(h for h in files if h.startswith(d)):
            f = files[hr]
            dst = out / f"tape-{hr}.zst"
            if hours and int(hr[-2:]) not in hours:
                continue
            if dst.exists() or not f.exists() or time.time() - f.stat().st_mtime < 120:
                continue
            t0 = time.time()
            h = Hour(tok, round(a.near * 10), tuple(a.series.split(",")))
            n = (from_pack if f.name.endswith(".zst") else from_gz)(f, h)
            h.t.save(dst, {"hour": hr, "near": a.near})
            tokf.write_text(json.dumps(tok))
            log(hr, f.suffix, n, "lines ->", len(h.t.dr), "rows,", dst.stat().st_size // 1000, "KB,", len(h.t.markets), "windows,", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
