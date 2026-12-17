"""Copy finished recordings from the recording server to this computer.

    polysim-pull --host polysim-vps                # once
    polysim-pull --host polysim-vps --every 600    # keep going, every 10 minutes

Lists the server's hourly files that are no longer being written (not
modified for ``--settle-min`` minutes), copies each one missing here with
``scp``, checks its SHA-256 against the server's, and only then marks it as
copied on the server (``<file>.copied``). The server's prune job deletes a
file only once it has that mark (deploy/vps/prune.sh). Nothing is ever
deleted here. Needs only the OpenSSH client (Linux, macOS, Windows 10+) and a
key the server accepts (``--identity`` or the ssh config's ``Host`` entry).
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import shlex
import subprocess
import time
from pathlib import Path
from typing import Callable

log = logging.getLogger("polysim.pull")

KINDS = ("raw", "prices")
Run = Callable[[list[str]], str]


def _run(args: list[str]) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=3600).stdout


class Puller:
    def __init__(self, host: str, remote_dir: str = "polymarket-terminal/data", local_dir: str | Path = "data",
                 identity: str | None = None, settle_min: int = 3, kinds=KINDS, run: Run = _run) -> None:
        self.host = host
        self.remote_dir = remote_dir.rstrip("/")
        self.local_dir = Path(local_dir)
        self.opts = ["-o", "BatchMode=yes", "-o", "ServerAliveInterval=30"] + (["-i", identity] if identity else [])
        self.settle_min = settle_min
        self.kinds = tuple(kinds)
        self.run = run

    def _ssh(self, command: str) -> str:
        return self.run(["ssh", *self.opts, self.host, command])

    def remote_files(self) -> tuple[dict[str, int], set[str]]:
        """Finished files on the server (relative path -> size) and those marked copied."""
        d = shlex.quote(self.remote_dir)
        dirs = " ".join(shlex.quote(k) for k in self.kinds)
        out = self._ssh(f"cd {d} && find {dirs} -maxdepth 1 \\( -name '*.jsonl.gz' -o -name '*.pack.zst' \\) "
                        f"-mmin +{int(self.settle_min)} -printf 'F %p %s\\n' 2>/dev/null; find {dirs} -maxdepth 1 "
                        f"\\( -name '*.jsonl.gz.copied' -o -name '*.pack.zst.copied' \\) -printf 'C %p\\n' 2>/dev/null; true")
        files, copied = {}, set()
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] == "F":
                files[parts[1]] = int(parts[2])
            elif len(parts) == 2 and parts[0] == "C":
                copied.add(parts[1][: -len(".copied")])
        return files, copied

    def remote_sha256(self, rel: str) -> str:
        return self._ssh(f"sha256sum {shlex.quote(self.remote_dir + '/' + rel)}").split()[0]

    def mark_copied(self, rel: str) -> None:
        self._ssh(f"touch {shlex.quote(self.remote_dir + '/' + rel + '.copied')}")

    def pull_once(self) -> dict:
        files, copied = self.remote_files()
        stats = {"copied": 0, "marked": 0, "skipped": 0, "failed": 0, "bytes": 0}
        for rel in sorted(files):
            size = files[rel]
            local = self.local_dir / rel
            if rel in copied and local.exists() and local.stat().st_size == size:
                stats["skipped"] += 1
                continue
            try:
                if not (local.exists() and local.stat().st_size == size):
                    local.parent.mkdir(parents=True, exist_ok=True)
                    part = local.with_name(local.name + ".part")
                    self.run(["scp", "-q", *self.opts, f"{self.host}:{self.remote_dir}/{rel}", str(part)])
                    if part.stat().st_size != size:
                        raise RuntimeError(f"size {part.stat().st_size} != {size}")
                    if _sha256(part) != self.remote_sha256(rel):
                        raise RuntimeError("checksum differs")
                    part.replace(local)
                    stats["copied"] += 1
                    stats["bytes"] += size
                elif _sha256(local) != self.remote_sha256(rel):
                    raise RuntimeError("a local file of the same size has a different checksum; left as is")
                self.mark_copied(rel)
                stats["marked"] += 1
                log.info("copied %s (%.1f MB)", rel, size / 1e6)
            except (subprocess.SubprocessError, OSError, RuntimeError) as e:
                stats["failed"] += 1
                log.warning("%s not copied: %s", rel, e)
        return stats


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Copy finished recordings from the recording server")
    ap.add_argument("--host", required=True, help="ssh host or user@address")
    ap.add_argument("--identity", default=None, help="ssh private key file")
    ap.add_argument("--remote-dir", default="polymarket-terminal/data")
    ap.add_argument("--local-dir", default="data")
    ap.add_argument("--settle-min", type=int, default=3, help="a file untouched this long is finished")
    ap.add_argument("--every", type=int, default=0, help="seconds between runs (0: once)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = Puller(args.host, args.remote_dir, args.local_dir, args.identity, args.settle_min)
    while True:
        try:
            log.info("pull: %s", p.pull_once())
        except subprocess.SubprocessError as e:
            log.warning("server not reachable: %s", e)
        if not args.every:
            break
        time.sleep(args.every)


__all__ = ["Puller", "main"]
