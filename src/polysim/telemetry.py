"""Append-only telemetry sinks.

Every record is one JSON object per line with a ``type`` field. The schema is
the same in paper and live mode (``mode`` column), so comparing them is a join.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

try:
    import orjson as _orjson

    _ORJSON_OPT = _orjson.OPT_NON_STR_KEYS
except ImportError:  # pragma: no cover
    _orjson = None


class Sink(Protocol):
    def write(self, record: dict[str, Any]) -> None: ...


def _default(o: Any) -> Any:
    if isinstance(o, Decimal):
        return str(o)
    if hasattr(o, "to_dict"):
        return o.to_dict()
    if hasattr(o, "__dict__"):
        return o.__dict__
    raise TypeError(type(o))


class MemorySink:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def write(self, record: dict[str, Any]) -> None:
        self.records.append(record)

    def of_type(self, t: str) -> list[dict[str, Any]]:
        return [r for r in self.records if r.get("type") == t]


class JsonlSink:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.path.open("a", encoding="utf-8")

    def write(self, record: dict[str, Any]) -> None:
        if _orjson is not None:  # several times faster: the paper process writes thousands of rows a minute
            try:
                self._fh.write(_orjson.dumps(record, default=_default, option=_ORJSON_OPT).decode() + "\n")
                return
            except (TypeError, _orjson.JSONEncodeError):
                pass  # e.g. an integer beyond 64 bits: the standard library writes it
        self._fh.write(json.dumps(record, default=_default, separators=(",", ":")) + "\n")

    def flush(self) -> None:
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


class FanoutSink:
    def __init__(self, *sinks: Sink) -> None:
        self.sinks = sinks

    def write(self, record: dict[str, Any]) -> None:
        for s in self.sinks:
            s.write(record)
