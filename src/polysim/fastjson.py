"""``loads`` for the hot paths (archive lines, feed frames, price records) and
``dumps`` (to bytes) for the dashboard's answers: orjson when installed
(several times faster), else the standard library.

orjson turns integers beyond 64 bits into floats; nothing these paths read
has one (token ids are strings, nanosecond times fit in 64 bits)."""

from __future__ import annotations

import json

try:
    import orjson

    def loads(s: str | bytes):
        return orjson.loads(s)

    def dumps(o) -> bytes:
        return orjson.dumps(o)

    JSONDecodeError = orjson.JSONDecodeError  # a ValueError
except ImportError:  # pragma: no cover - the standard library fallback
    loads = json.loads
    JSONDecodeError = json.JSONDecodeError

    def dumps(o) -> bytes:
        return json.dumps(o, separators=(",", ":")).encode()

__all__ = ["JSONDecodeError", "dumps", "loads"]
