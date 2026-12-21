"""Lag catcher for the live paper process.

Every ``every_s`` seconds one row goes to ``health.jsonl`` in the run folder:

- ``own_ms`` [p50, p90, max]: socket receive -> the bots handled the frame. This is OUR delay.
- ``feed_ms`` [p50, p90, max]: exchange timestamp -> our socket received it (Polymarket/network).
- ``stall_ms``: the longest gap between two beats of a 50 ms heartbeat; ``stalls`` counts beats
  late by over 250 ms and over 1 s.
- ``gc_ms`` [longest, total]: garbage-collector pauses.
- ``steal``, ``iowait``: share of the server's CPU time (from /proc/stat), ``load``, ``mem_free_mb``.
- ``cpu`` (1.0 = one core) and ``rss_mb`` of this process; ``bots``: CPU seconds per bot's
  handlers over the interval.
- ``frames``, ``backlog``.

When an interval is a spike (own p90 > 500 ms, a stall > 1 s, or feed p90 > 1 s) the row has
``lag``: true, a ``cause`` and the busiest processes (``top``). A run of spike intervals ends in one
``{"type": "spike", start, end, worst..., cause, top}`` row. Causes: "exchange" (feed late, us
fine), "server" (CPU steal / iowait / another process busy), "garbage collector", "paper process"
(our own delay with our CPU busy).
"""
from __future__ import annotations

import gc
import json
import os
import time
from pathlib import Path

SPIKE_OWN_P90_MS = 500
SPIKE_STALL_MS = 1000
SPIKE_FEED_P90_MS = 1000


def pct(v: list[float], q: float) -> float | None:
    if not v:
        return None
    v = sorted(v)
    return round(v[min(len(v) - 1, int(len(v) * q))], 1)


def trio(v: list[float]) -> list:
    return [pct(v, .5), pct(v, .9), round(max(v), 1) if v else None]


def proc_times() -> dict[int, tuple[str, int]]:
    """pid -> (name, utime+stime ticks) for every process (Linux /proc; empty elsewhere)."""
    out = {}
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return out
    for p in pids:
        try:
            with open(f"/proc/{p}/stat", "rb") as fh:
                s = fh.read().decode(errors="replace")
            name = s[s.index("(") + 1:s.rindex(")")]
            f = s[s.rindex(")") + 2:].split()
            out[int(p)] = (name, int(f[11]) + int(f[12]))
        except (OSError, ValueError, IndexError):
            continue
    return out


def cmdline(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            return fh.read().replace(b"\0", b" ").decode(errors="replace").strip()[:80]
    except OSError:
        return ""


def cpu_stat() -> list[int] | None:
    """The 'cpu' line of /proc/stat: user nice system idle iowait irq softirq steal."""
    try:
        with open("/proc/stat") as fh:
            return [int(x) for x in fh.readline().split()[1:9]]
    except (OSError, ValueError):
        return None


def mem_free_mb() -> int | None:
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, ValueError):
        pass
    return None


def rss_mb() -> int | None:
    try:
        with open("/proc/self/statm") as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // (1 << 20)
    except (OSError, ValueError, AttributeError):
        return None


def cause_of(r: dict) -> str:
    own90, feed90 = r["own_ms"][1] or 0, r["feed_ms"][1] or 0
    ours = own90 >= SPIKE_OWN_P90_MS or (r["stall_ms"] or 0) >= SPIKE_STALL_MS
    if not ours:
        return "exchange" if feed90 >= SPIKE_FEED_P90_MS else "none"
    if (r["gc_ms"][0] or 0) >= 300:
        return "garbage collector"
    if (r.get("steal") or 0) >= 0.2 or (r.get("iowait") or 0) >= 0.2:
        return "server"
    me = os.getpid()
    if any(p["pid"] != me and p["cpu"] >= 0.5 for p in r.get("top", [])):
        return "server"
    return "paper process"


class Health:
    def __init__(self, path: Path | None, every_s: float = 10.0) -> None:
        self.path, self.every_s = path, every_s
        self.own: list[float] = []
        self.feed: list[float] = []
        self.stall = 0.0
        self.stalls = [0, 0]
        self.gc_max = self.gc_total = 0.0
        self._gc_t0 = 0.0
        self.frames = 0
        self.backlog = 0
        self.bot_cpu: dict[str, float] = {}  # the venue adds each bot's handler seconds here
        self._cpu = (time.monotonic(), time.process_time())
        self._procs = proc_times()
        self._stat = cpu_stat()
        self._tick = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        self.spike: dict | None = None  # the spike in progress
        self.last: dict = {}
        self.lag_now = 0.0  # own delay of the frame being handled (for the bots' server_lag guard)

    # --------------------------------------------------------------- samples
    def frame(self, exch_ms: int, recv_ns: int, now_ns: int) -> None:
        own = (now_ns - recv_ns) / 1e6
        self.lag_now = own
        if len(self.own) < 20000:
            self.own.append(own)
            if exch_ms:
                self.feed.append(recv_ns / 1e6 - exch_ms)
        self.frames += 1

    def beat(self, gap_ms: float) -> None:
        """Gap between two heartbeats beyond their 50 ms period."""
        if gap_ms > self.stall:
            self.stall = gap_ms
        if gap_ms > 250:
            self.stalls[0] += 1
        if gap_ms > 1000:
            self.stalls[1] += 1

    def gc_callback(self, phase: str, info: dict) -> None:
        if phase == "start":
            self._gc_t0 = time.perf_counter()
        elif self._gc_t0:
            ms = (time.perf_counter() - self._gc_t0) * 1000
            self._gc_t0 = 0.0
            self.gc_total += ms
            self.gc_max = max(self.gc_max, ms)

    def watch_gc(self) -> None:
        if self.gc_callback not in gc.callbacks:
            gc.callbacks.append(self.gc_callback)

    # --------------------------------------------------------------- rows
    def _write(self, r: dict) -> None:
        if self.path is not None:
            with open(self.path, "a") as fh:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")

    def row(self, now_s: float | None = None) -> dict:
        """The interval's summary (and starts the next interval)."""
        now_s = time.time() if now_s is None else now_s
        mono, cpu = time.monotonic(), time.process_time()
        span = max(mono - self._cpu[0], 1e-6)
        cpu_share = (cpu - self._cpu[1]) / span
        self._cpu = (mono, cpu)
        try:
            load = round(os.getloadavg()[0], 2)
        except OSError:
            load = None
        st, prev = cpu_stat(), self._stat
        steal = iowait = None
        if st and prev:
            d = [a - b for a, b in zip(st, prev)]
            tot = sum(d) or 1
            steal, iowait = round(d[7] / tot, 3), round(d[4] / tot, 3)
        self._stat = st
        r = {"ts": int(now_s * 1000), "frames": self.frames, "backlog": self.backlog,
             "own_ms": trio(self.own), "feed_ms": trio(self.feed),
             "stall_ms": round(self.stall, 1), "stalls": self.stalls,
             "gc_ms": [round(self.gc_max, 1), round(self.gc_total, 1)],
             "cpu": round(cpu_share, 2), "rss_mb": rss_mb(), "load": load, "mem_free_mb": mem_free_mb(),
             "steal": steal, "iowait": iowait,
             "bots": {b: round(s / span, 3) for b, s in sorted(self.bot_cpu.items(), key=lambda x: -x[1]) if s > 0}}
        spike = ((r["own_ms"][1] or 0) >= SPIKE_OWN_P90_MS or r["stall_ms"] >= SPIKE_STALL_MS
                 or (r["feed_ms"][1] or 0) >= SPIKE_FEED_P90_MS)
        procs = proc_times()
        if spike:
            used = sorted(((t - self._procs.get(pid, (n, t))[1], pid, n) for pid, (n, t) in procs.items()),
                          reverse=True)[:5]
            r["top"] = [{"pid": pid, "name": n, "cpu": round(d / self._tick / span, 2), "cmd": cmdline(pid)}
                        for d, pid, n in used if d > 0]
            r["lag"] = True
            r["cause"] = cause_of(r)
            s = self.spike
            if s is None:
                s = self.spike = {"type": "spike", "start": r["ts"] - int(self.every_s * 1000), "end": r["ts"],
                                  "own_p90_ms": 0, "feed_p90_ms": 0, "stall_ms": 0, "causes": {}, "top": r["top"]}
            s["end"] = r["ts"]
            s["own_p90_ms"] = max(s["own_p90_ms"], r["own_ms"][1] or 0)
            s["feed_p90_ms"] = max(s["feed_p90_ms"], r["feed_ms"][1] or 0)
            if r["stall_ms"] > s["stall_ms"]:
                s["stall_ms"] = r["stall_ms"]
                s["top"] = r["top"]
            s["causes"][r["cause"]] = s["causes"].get(r["cause"], 0) + 1
        self._procs = procs
        self._write(r)
        if not spike and self.spike is not None:
            s, self.spike = self.spike, None
            s["cause"] = max(s.pop("causes").items(), key=lambda x: x[1])[0]
            self._write(s)
            r["spike_ended"] = s
        self.own, self.feed, self.frames = [], [], 0
        self.stall, self.stalls = 0.0, [0, 0]
        self.gc_max = self.gc_total = 0.0
        self.bot_cpu.clear()
        self.last = r
        return r
