"""Audit extraction, batch 2 (read-only: reads data/, writes only to --out).

    nice -n 19 ~/polysim-venv/bin/python batch2.py telemetry --out /root/audit2 [--since 20261217-161250]
    nice -n 19 ~/polysim-venv/bin/python batch2.py prices    --out /root/audit2 --from 20261214-21
    nice -n 19 ~/polysim-venv/bin/python batch2.py wallets   --out /root/audit2
    nice -n 19 ~/polysim-venv/bin/python batch2.py raw       --out /root/audit2 --newest-first

Run in ~/polymarket-terminal. Every input file gives its own output file, a finished one is
skipped, so it can be stopped and started again. Streaming: memory stays under ~300 MB.
"""
import argparse
import gzip
import zlib
import io
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import orjson
import zstandard

loads = orjson.loads


class Out:
    """A csv.zst written to a .part first, renamed when complete."""

    def __init__(self, path, cols):
        self.path = Path(path)
        self.tmp = Path(str(path) + ".part")
        self.fh = open(self.tmp, "wb")
        self.z = zstandard.ZstdCompressor(level=12).stream_writer(self.fh)
        self.buf = [",".join(cols)]
        self.n = 0

    def row(self, vals):
        self.buf.append(",".join("" if v is None else (repr(round(v, 9)) if type(v) is float else str(v)) for v in vals))
        self.n += 1
        if len(self.buf) > 5000:
            self.flush()

    def flush(self):
        if self.buf:
            self.z.write(("\n".join(self.buf) + "\n").encode())
            self.buf = []

    def close(self):
        self.flush()
        self.z.close()
        os.replace(self.tmp, self.path)


def log(*a):
    print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)


def slim(x, nd=6):
    return None if x is None else round(float(x), nd)


# ------------------------------------------------------------------ telemetry
FEAT = ["ts", "exch_ts", "start", "series", "secs_left", "k", "k_src", "k_official", "own_k", "twap_err", "basis", "spot",
        "spot_src", "spot_age_ms", "spot_lead", "cl_twap", "s10", "s60", "s300", "sigma", "p_up", "p_model", "mean", "sd",
        "book_age_ms"] + [f"{s}{i}{c}" for s in ("b", "a") for i in range(1, 6) for c in ("p", "s")]
ORD = ["bot", "ts", "did", "window", "action", "reason", "outcome", "q", "p_up", "ask", "edge", "usd", "limit", "clipped",
       "k_src", "z", "fields", "kind", "send_ts", "answer_ts", "status", "shares", "error", "book_age_ms", "order_id"]
FIL = ["bot", "ts", "order_id", "side", "liquidity", "price", "shares", "fee", "outcome_tok", "cause", "ms_resting"]
RACE = ["bot", "order_id", "outcome", "seen_ts", "send_ts", "arrival_ts", "match_ts", "feed_delay_ms", "decision_ms",
        "order_leg_ms", "race_window_ms", "seen_best", "avg_fill", "slippage", "wanted", "seen_avail", "match_avail", "filled",
        "slack_ms", "required_lead_ms"]


def lines_of(p):
    if str(p).endswith(".gz"):
        with gzip.open(p, "rb") as g:
            try:
                yield from io.BufferedReader(g, 1 << 20)
            except (EOFError, OSError, zlib.error) as e:  # a damaged or unfinished .gz: keep what was readable
                print("damaged gz, rest skipped:", p, repr(e), flush=True)
    else:
        with open(p, "rb", 1 << 20) as g:
            yield from g


def telemetry(out, since, feat_bots, paths):
    runs = [Path(p) for p in paths] if paths else sorted(p for p in Path("data/paper").iterdir() if p.is_dir() and p.name >= since)
    for run in runs:
        f = run / "telemetry.jsonl"
        if not f.exists():
            f = run / "telemetry.jsonl.gz"
        name = run.name if not paths else "_".join(run.parts[-2:])
        done = out / f"tele-{name}.json"
        if not f.exists() or (done.exists() and json.loads(done.read_text()).get("size") == f.stat().st_size):
            continue
        size = f.stat().st_size
        t0 = time.time()
        fe = Out(out / f"feat-{name}.csv.zst", FEAT)
        od = Out(out / f"orders-{name}.csv.zst", ORD)
        fi = Out(out / f"fills-{name}.csv.zst", FIL)
        ra = Out(out / f"races-{name}.csv.zst", RACE)
        decs, wins, holds, params, types, bytes_by, errors = {}, {}, Counter(), {}, Counter(), Counter(), []
        calib = []
        for line in lines_of(f):
            m = re.match(rb'\{"type":"([a-z_]+)","mode":"[^"]*"(?:,"bot_id":"([^"]*)")?', line)
            if not m:
                continue
            t, bot = m.group(1).decode(), (m.group(2) or b"").decode()
            types[(t, bot)] += 1
            bytes_by[(t, bot)] += len(line)
            if t == "features":
                if bot not in feat_bots:
                    continue
                if feat_bots[bot] and (b'"series":"%s"' % feat_bots[bot].encode()) not in line:
                    continue
                r = loads(line)
                lv = []
                for side in ("up_bids", "up_asks"):
                    x = (r.get(side) or [])[:5]
                    for i in range(5):
                        lv += [x[i][0], round(x[i][1], 1)] if i < len(x) else [None, None]
                fe.row([r["ts"], r.get("exch_ts"), int(r["window"].rsplit("-", 1)[1]), r["series"], slim(r["secs_left"], 3), slim(r["k"], 3),
                        r["k_src"], slim(r["k_official"], 3), slim(r.get("own_k"), 3), slim(r["twap_err"], 2), slim(r["basis"], 2),
                        slim(r["spot"], 3), r["spot_src"], r["spot_age_ms"], slim(r["spot_lead"], 3), slim(r["cl_twap"], 3),
                        slim(r["s10"], 8), slim(r["s60"], 8), slim(r["s300"], 8), slim(r["sigma"], 8), slim(r["p_up"], 5),
                        slim(r["p_model"], 5), slim(r["mean"], 3), slim(r["sd"], 3), r["book_age_ms"]] + lv)
            elif t == "decision":
                if b'"action":"hold"' in line:
                    r = re.search(rb'"reason":"([^"]*)"', line)
                    ts = re.search(rb'"ts":(\d+)', line)
                    holds[(bot, int(ts.group(1)) // 3_600_000 if ts else 0, r.group(1).decode() if r else "")] += 1
                    continue
                r = loads(line)
                decs[r.get("decision_id")] = r
                if len(decs) > 4000:
                    for k in list(decs)[:2000]:
                        x = decs.pop(k)
                        if x is not None:
                            _order(od, x, None)
            elif t == "order_link":
                r = loads(line)
                d = decs.get(r.get("decision_id"))
                _order(od, d or {"bot_id": bot, "ts": r.get("ts"), "decision_id": r.get("decision_id"), "window": r.get("window")}, r)
                if r.get("decision_id") in decs:
                    decs[r.get("decision_id")] = None
            elif t == "fill":
                r = loads(line)
                ex = r.get("extra") or {}
                fi.row([bot or r.get("bot_id"), r["ts"], r["order_id"], r["side"], r["liquidity"], r["price_u"] / 1e6,
                        r["size_u"] / 1e6, r.get("fee"), r["asset"][-8:], ex.get("cause"), ex.get("ms_resting")])
            elif t == "race":
                r = loads(line)
                u = lambda k: None if r.get(k) is None else r[k] / 1e6
                ra.row([r["bot_id"], r["order_id"], r["outcome"], r["seen_ts"], r["send_ts"], r["arrival_ts"], r["match_ts"],
                        r["feed_delay_ms"], r["decision_ms"], r["order_leg_ms"], r["race_window_ms"], u("seen_best_price_u"),
                        u("avg_fill_price_u"), u("slippage_u"), u("wanted_u"), u("seen_available_u"), u("match_available_u"),
                        u("filled_u"), r.get("slack_ms"), r.get("required_lead_ms")])
            elif t == "window_end":
                r = loads(line)
                w = wins.setdefault(r["window"], {"winner": r["winner"], "k": r.get("k_official"), "k_ours": r.get("k_ours"),
                                                  "own_final": r.get("own_final_twap"), "ts": r["ts"], "bots": {}})
                if r.get("shares_up") or r.get("shares_down"):
                    w["bots"][bot] = [round(r["shares_up"], 4), round(r["shares_down"], 4), round(r["cost"], 4), round(r["fees"], 4),
                                      round(r["payout"], 4)]
            elif t == "final_calib":
                r = loads(line)
                w = wins.get(r["window"])
                if w is not None and w.get("final") is None:
                    w["final"] = r.get("official")
            elif t == "k_calib" and bot in ("a1", "c3r"):
                calib.append(loads(line))
            elif t == "bot_run":
                r = loads(line)
                params[bot] = {"strategy": r.get("strategy"), "params": r.get("params"), "start": r.get("ts"), "code": r.get("code_version")}
            elif t == "bot_error" and len(errors) < 200:
                errors.append(loads(line))
        for x in decs.values():
            if x is not None:
                _order(od, x, None)
        for o in (fe, od, fi, ra):
            o.close()
        done.write_text(json.dumps({"run": name, "size": size, "params": params, "wins": wins, "errors": errors, "calib": calib,
                                    "holds": [[*k, n] for k, n in holds.items()],
                                    "types": [[*k, n, bytes_by[k]] for k, n in types.items()]}))
        log(name, f"{size / 1e6:.0f} MB in {time.time() - t0:.0f} s; feat {fe.n} orders {od.n} fills {fi.n} races {ra.n} errors {len(errors)}")


KNOWN = {"type", "mode", "bot_id", "ts", "decision_id", "window", "action", "reason", "outcome", "q", "p_up", "ask", "edge_after_fee",
         "usd", "limit", "clipped_by", "k_src", "z", "book_age_ms"}


def _order(od, d, r):
    r = r or {}
    extra = {k: (round(v, 6) if type(v) is float else v) for k, v in d.items() if k not in KNOWN and v is not None}
    fields = json.dumps(extra, separators=(";", ":")).replace(",", ";") if extra else None
    od.row([d.get("bot_id"), d.get("ts"), d.get("decision_id"), d.get("window"), d.get("action"), d.get("reason"), d.get("outcome") or r.get("outcome"),
            slim(d.get("q")), slim(d.get("p_up")), d.get("ask"), slim(d.get("edge_after_fee")), d.get("usd"), d.get("limit") if d.get("limit") is not None else r.get("price"),
            d.get("clipped_by"), d.get("k_src"), slim(d.get("z")), fields, r.get("kind"), r.get("send_ts"), r.get("answer_ts"), r.get("status"),
            r.get("shares") or r.get("size"), (r.get("error") or "").replace(",", ";")[:60] or None, r.get("book_age_ms"), r.get("order_id")])


# --------------------------------------------------------------------- prices
def prices(out, first):
    from polysim.prices import parse_price
    for f in sorted(Path("data/prices").glob("prices-*.jsonl.gz")):
        h = f.name.split("prices-", 1)[1].split(".", 1)[0]
        dst = out / f"px-{h}.csv.zst"
        if h < first or dst.exists() or time.time() - f.stat().st_mtime < 120:
            continue
        o = Out(dst, ["src", "recv_ms", "ts", "price", "variant"])
        last = {}
        try:
            for line in lines_of(f):
                try:
                    r = loads(line)
                except ValueError:
                    continue
                src, raw = r.get("src"), r.get("raw")
                if raw is None:
                    continue
                recv = r["recv_ns"] // 1_000_000
                if src == "gamma":
                    try:
                        g = loads(raw)
                        o.row(["gamma", recv, g.get("slug"), g.get("priceToBeat"), f"{g.get('finalPrice')}|{g.get('closed')}"])
                    except ValueError:
                        pass
                    continue
                if src == "gravia":
                    m = loads(raw)
                    if m.get("type") == "price":
                        o.row(["cl", recv, m.get("observed_at_ms"), m.get("price"), m.get("variant")])
                    continue
                b = recv // 100
                for ev in parse_price(src, raw, 0, 0):
                    cur = last.get(src)
                    if cur is not None and cur[0] != b:
                        o.row([src[:2], cur[1], cur[2], cur[3], None])
                    last[src] = (b, recv, ev.ts, ev.price)
        except (EOFError, OSError) as e:
            log(f.name, "cut short", e)
        for src, cur in last.items():
            o.row([src[:2], cur[1], cur[2], cur[3], None])
        o.close()
        log(dst.name, o.n)


# -------------------------------------------------------------------- wallets
def wallets(out):
    idf = out / "wallet-ids.json"
    ids = json.loads(idf.read_text()) if idf.exists() else {}
    shown = False
    for f in sorted(Path("data/wallets/live").glob("trades-*.jsonl.gz")):
        h = f.name.split("trades-", 1)[1].split(".", 1)[0]
        dst = out / f"wt-{h}.csv.zst"
        if dst.exists() or time.time() - f.stat().st_mtime < 120:
            continue
        o = Out(dst, ["recv_ms", "ts", "slug", "outcome", "side", "price", "size", "wallet", "role"])
        try:
            for line in lines_of(f):
                try:
                    r = loads(line)
                except ValueError:
                    continue
                if r.get("src") != "trades":
                    continue
                rows = r.get("data") or []
                if rows and not shown:
                    log("a trade row:", json.dumps(rows[0])[:700])
                    shown = True
                for t in rows:
                    w = t.get("proxy_wallet") or t.get("proxyWallet") or t.get("wallet") or t.get("user") or t.get("maker_address") or ""
                    i = ids.setdefault(w, len(ids))
                    o.row([(r.get("recv_ns") or 0) // 1_000_000 or r.get("ts"), t.get("timestamp"), r.get("slug") or t.get("slug"), t.get("outcome"),
                           (t.get("side") or "")[:1], t.get("price"), t.get("size"), i,
                           t.get("trader_side") or t.get("role") or t.get("liquidity") or t.get("type")])
        except (EOFError, OSError) as e:
            log(f.name, "cut short", e)
        o.close()
        idf.write_text(json.dumps(ids))
        log(dst.name, o.n)


# ------------------------------------------------------------------------ raw
PRE, POST = 60, 75  # seconds around each 5-minute mark whose books are kept


def raw(out, newest_first, limit, only, packs):
    tokf = out / "tokens.json"
    tok = json.loads(tokf.read_text()) if tokf.exists() else {}  # asset -> [slug, outcome index]
    files = sorted(Path("data/raw").glob("market-*.jsonl.gz"))
    if packs:
        files = sorted(files + list(Path("data/raw").glob("market-*.pack.zst")))
    todo = []
    for f in files:
        h = f.name.split("market-", 1)[1].split(".", 1)[0]
        if only and not any(h.startswith(x) for x in only):
            continue
        if (out / f"bell-{h}.csv.zst").exists() or time.time() - f.stat().st_mtime < 120:
            continue
        todo.append((h, f))
    if newest_first:
        todo.reverse()
    for h, f in todo[:limit or None]:
        t0 = time.time()
        bell = Out(out / f"bell-{h}.csv.zst", ["recv_ms", "ts", "asset"] + [f"{s}{i}{c}" for s in ("b", "a") for i in range(1, 6) for c in ("p", "s")])
        prints = Out(out / f"prints-{h}.csv.zst", ["recv_ms", "ts", "asset", "price", "size", "side"])
        evs = []
        books = {}  # asset -> [bids, asks, slot, recv_ms, ts, dirty]
        n = 0

        def short(a):
            return a[-10:]

        def flush(a, st):
            if st[5]:
                b = sorted(st[0], key=float, reverse=True)[:5]
                k = sorted(st[1], key=float)[:5]
                row = [st[3], st[4], short(a)]
                for ps, d in ((b, st[0]), (k, st[1])):
                    for i in range(5):
                        row += [ps[i], d[ps[i]]] if i < len(ps) else [None, None]
                bell.row(row)
                st[5] = False

        def touch(a, recv_ms, ts):
            """Before a change: write the state the book had when its last time slot ended."""
            s = recv_ms % 300_000
            slot = recv_ms // (100 if (s >= 295_000 or s < 10_000) else 250)
            st = books.get(a)
            if st is not None and st[2] != slot:
                flush(a, st)
            if st is not None:
                st[2], st[3], st[4], st[5] = slot, recv_ms, ts, True
            return slot

        def handle(msg, recv_ms, slice_on):
            et = msg.get("event_type")
            if et == "last_trade_price":
                prints.row([recv_ms, msg.get("timestamp"), short(msg["asset_id"]), msg["price"], msg["size"], (msg.get("side") or "")[:1]])
            elif et in ("market_resolved", "tick_size_change"):
                evs.append([recv_ms, msg])
            elif not slice_on:
                return
            elif et == "book":
                a = msg["asset_id"]
                if a in down:  # the Down book is the Up book mirrored
                    return
                slot = touch(a, recv_ms, msg.get("timestamp"))
                b = {x["price"]: x["size"] for x in msg.get("bids") or [] if float(x["size"]) > 0}
                k = {x["price"]: x["size"] for x in msg.get("asks") or [] if float(x["size"]) > 0}
                books[a] = [b, k, slot, recv_ms, msg.get("timestamp"), True]
            elif et == "price_change":
                for e in msg.get("price_changes") or []:
                    a = e["asset_id"]
                    if a not in books:
                        continue
                    touch(a, recv_ms, msg.get("timestamp"))
                    st = books[a]
                    d = st[0] if e["side"] == "BUY" else st[1]
                    if float(e["size"]) > 0:
                        d[e["price"]] = e["size"]
                    else:
                        d.pop(e["price"], None)

        def slice_off():
            for a, st in books.items():
                flush(a, st)
            books.clear()

        down = {a for a, v in tok.items() if v[1] == 1}

        def market(rec):
            m = rec.get("market") or {}
            ids = m.get("clobTokenIds")
            ids = loads(ids) if isinstance(ids, str) else (ids or [])
            outs = m.get("outcomes")
            outs = loads(outs) if isinstance(outs, str) else (outs or [])
            for a, nm in zip(ids, outs):
                i = 0 if nm == "Up" else 1
                tok[a] = [rec.get("slug"), i]
                if i == 1:
                    down.add(a)
                    books.pop(a, None)

        if f.name.endswith(".pack.zst"):
            from polysim.pack import read_pack
            for rec in read_pack(f):
                n += 1
                if "ctl" in rec:
                    if rec["ctl"] == "market":
                        market(rec)
                    continue
                recv_ms = rec["recv_ns"] // 1_000_000
                s = recv_ms // 1000 % 300
                on = s >= 300 - PRE or s < POST
                if not on and books:
                    slice_off()
                data = rec.get("data")
                for msg in data if isinstance(data, list) else [data]:
                    if isinstance(msg, dict):
                        handle(msg, recv_ms, on)
        else:
            try:
                for line in lines_of(f):
                    n += 1
                    try:
                        recv_ms = int(line[11:24])
                    except ValueError:
                        continue
                    s = recv_ms // 1000 % 300
                    on = s >= 300 - PRE or s < POST
                    if not on:
                        if books:
                            slice_off()
                        if b"last_trade_price" not in line and b'"ctl":"market"' not in line and b"market_resolved" not in line \
                                and b"tick_size_change" not in line:
                            continue
                    try:
                        rec = loads(line)
                        if "ctl" in rec:
                            if rec["ctl"] == "market":
                                market(rec)
                            continue
                        rw = rec.get("raw")
                        if not rw or rw in ("PONG", "PING"):
                            continue
                        data = loads(rw)
                    except ValueError:
                        continue
                    for msg in data if isinstance(data, list) else [data]:
                        if isinstance(msg, dict):
                            handle(msg, recv_ms, on)
            except (EOFError, OSError) as e:
                log(f.name, "cut short", e)
        slice_off()
        bell.close()
        prints.close()
        (out / f"events-{h}.json").write_text(json.dumps(evs))
        tokf.write_text(json.dumps(tok))
        log(h, f"{n} lines in {time.time() - t0:.0f} s; bell {bell.n} prints {prints.n} events {len(evs)} tokens {len(tok)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["telemetry", "prices", "wallets", "raw"])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--out", required=True)
    ap.add_argument("--since", default="20261217-161250")
    ap.add_argument("--from", dest="first", default="20261214-21")
    ap.add_argument("--newest-first", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--packs", action="store_true")
    ap.add_argument("--feat-bots", default="a1:5m,c3r:15m")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fb = {x.split(":")[0]: (x.split(":") + [""])[1] for x in a.feat_bots.split(",") if x}
    if a.what == "telemetry":
        telemetry(out, a.since, fb, a.paths)
    elif a.what == "prices":
        prices(out, a.first)
    elif a.what == "wallets":
        wallets(out)
    else:
        raw(out, a.newest_first, a.limit, [x for x in a.only.split(",") if x], a.packs)
