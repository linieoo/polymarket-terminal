"""Reads .jsonl.gz files that a killed or still running program left behind: every complete line, also of the parts after a broken one."""
import json
import re
import zlib
from pathlib import Path


def rows(path):
    raw = Path(path).read_bytes()
    name = re.escape(Path(path).name.removesuffix(".gz").encode())
    starts = [m.start() for m in re.finditer(rb"\x1f\x8b\x08\x08.{6}(?:" + name + rb")\x00", raw, re.S)] or [0]  # each start of the program begins a new part
    for a, b in zip(starts, [*starts[1:], len(raw)]):
        d, rest = zlib.decompressobj(31), b""
        for i in range(a, b, 1 << 16):
            try:
                rest += d.decompress(raw[i:min(b, i + (1 << 16))])
            except zlib.error:  # the end of a part that was cut off
                break
            *lines, rest = rest.split(b"\n")
            for line in lines:
                try:
                    yield json.loads(line)
                except ValueError:
                    pass
