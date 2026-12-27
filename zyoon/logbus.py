"""In-memory + on-disk activity log used by the Live Action & Error Log Viewer."""
from __future__ import annotations

import json
import os
import threading
import time
import datetime as _dt

from . import config

_LOCK = threading.Lock()
_ENTRIES: list[dict] = []
_SEQ = 0
_MAX = 4000
_LOG_FILE = os.path.join(config.LOG_DIR, "activity.jsonl")

LEVELS = ("info", "ok", "warn", "error", "command")


def _now() -> tuple[float, str]:
    t = time.time()
    return t, _dt.datetime.fromtimestamp(t).strftime("%H:%M:%S")


def push(message: str, level: str = "info", cat: str = "app", detail: str | None = None) -> dict:
    """Append one line to the activity log."""
    global _SEQ
    ts, clock = _now()
    with _LOCK:
        _SEQ += 1
        entry = {
            "i": _SEQ,
            "ts": ts,
            "time": clock,
            "level": level,
            "cat": cat,
            "msg": message,
            "detail": detail,
        }
        _ENTRIES.append(entry)
        if len(_ENTRIES) > _MAX:
            del _ENTRIES[: len(_ENTRIES) - _MAX]
    try:
        with open(_LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return entry


def info(msg: str, cat: str = "app") -> dict:
    return push(msg, "info", cat)


def ok(msg: str, cat: str = "app") -> dict:
    return push(msg, "ok", cat)


def warn(msg: str, cat: str = "app") -> dict:
    return push(msg, "warn", cat)


def error(msg: str, cat: str = "app") -> dict:
    return push(msg, "error", cat)


def command(msg: str, cat: str = "app", detail: str | None = None) -> dict:
    return push(msg, "command", cat, detail)


def since(cursor: int = 0, limit: int = 400, level: str | None = None) -> list[dict]:
    with _LOCK:
        rows = [e for e in _ENTRIES if e["i"] > cursor]
    if level and level != "all":
        rows = [e for e in rows if e["level"] == level]
    return rows[-limit:]


def tail(limit: int = 60) -> list[dict]:
    with _LOCK:
        return list(_ENTRIES[-limit:])


def cursor() -> int:
    with _LOCK:
        return _SEQ


def counters() -> dict:
    out = {k: 0 for k in LEVELS}
    with _LOCK:
        for e in _ENTRIES:
            out[e["level"]] = out.get(e["level"], 0) + 1
    return out


def export_text() -> str:
    rows = since(0, _MAX)
    lines = []
    for e in rows:
        lines.append(f"[{e['time']}] {e['level'].upper():7} {e['cat']:10} {e['msg']}")
        if e.get("detail"):
            for dl in str(e["detail"]).splitlines():
                lines.append(f"                                   | {dl}")
    return "\n".join(lines)
