"""Lag catcher for the live paper process.

Every ``every_s`` seconds it writes one row to ``health.jsonl`` in the run folder:

- ``loop_ms``: how late the event loop woke up from a 100 ms sleep (p50/p99/max). A busy or
  starved process shows here first.
- ``net_ms``: exchange timestamp -> our host received the frame (Polymarket / network side).
- ``queue_ms``: host received -> the bots saw it (our side: parsing, the loop's backlog).
- ``frames``, ``backlog``: frames handled, frames waiting at the last drain.
- ``cpu``: this process's CPU (1.0 = one core), ``load``: the server's 1-minute load.
- on a spike (``lag``: true), ``top``: the processes that used the most CPU over the interval,
  so a lag can be pinned on what ran at that moment.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

SPIKE_LOOP_MS = 250
SPIKE_QUEUE_MS = 500
SPIKE_NET_MS = 1500


def pct(v: list[float], q: float) -> float | None:
    if not v:
        return None
    v = sorted(v)
    return round(v[min(len(v) - 1, int(len(v) * q))], 1)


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


class Health:
    def __init__(self, path: Path | None, every_s: float = 10.0) -> None:
        self.path, self.every_s = path, every_s
        self.loop: list[float] = []
        self.net: list[float] = []
        self.queue: list[float] = []
        self.frames = 0
        self.backlog = 0
        self._cpu = (time.monotonic(), time.process_time())
        self._procs = proc_times()
        self._tick = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
        self.last: dict = {}

    def frame(self, exch_ms: int, recv_ns: int, now_ns: int) -> None:
        if len(self.net) < 20000:  # a 10 s interval sees up to ~2k frames a second
            if exch_ms:
                self.net.append(recv_ns / 1e6 - exch_ms)
            self.queue.append((now_ns - recv_ns) / 1e6)
        self.frames += 1

    def loop_late(self, ms: float) -> None:
        self.loop.append(ms)

    def row(self, now_s: float | None = None) -> dict:
        """The interval's summary (and starts the next interval)."""
        now_s = time.time() if now_s is None else now_s
        mono, cpu = time.monotonic(), time.process_time()
        cpu_share = (cpu - self._cpu[1]) / max(mono - self._cpu[0], 1e-6)
        self._cpu = (mono, cpu)
        try:
            load = os.getloadavg()[0]
        except OSError:
            load = None
        r = {"ts": int(now_s * 1000), "frames": self.frames, "backlog": self.backlog,
             "loop_ms": [pct(self.loop, .5), pct(self.loop, .99), max(self.loop, default=None)],
             "net_ms": [pct(self.net, .5), pct(self.net, .99), round(max(self.net), 1) if self.net else None],
             "queue_ms": [pct(self.queue, .5), pct(self.queue, .99), round(max(self.queue), 1) if self.queue else None],
             "cpu": round(cpu_share, 2), "load": load and round(load, 2)}
        spike = ((r["loop_ms"][2] or 0) >= SPIKE_LOOP_MS or (r["queue_ms"][1] or 0) >= SPIKE_QUEUE_MS
                 or (r["net_ms"][1] or 0) >= SPIKE_NET_MS)
        procs = proc_times()
        if spike:
            r["lag"] = True
            used = sorted(((t - self._procs.get(pid, (n, t))[1], pid, n) for pid, (n, t) in procs.items()),
                          reverse=True)[:5]
            r["top"] = [{"pid": pid, "name": n, "cpu": round(d / self._tick / self.every_s, 2), "cmd": cmdline(pid)}
                        for d, pid, n in used if d > 0]
        self._procs = procs
        self.loop, self.net, self.queue, self.frames = [], [], [], 0
        self.last = r
        if self.path is not None:
            with open(self.path, "a") as fh:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        return r
