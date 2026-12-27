"""Threaded job runner — every long action streams its output to the GUI."""
from __future__ import annotations

import threading
import time
import uuid

from . import logbus

_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_ORDER: list[str] = []
_MAX = 40


class Job:
    def __init__(self, feature_id: str, title: str, params: dict | None = None):
        self.id = uuid.uuid4().hex[:10]
        self.feature_id = feature_id
        self.title = title
        self.params = params or {}
        self.status = "running"
        self.lines: list[dict] = []
        self.progress = 0
        self.started = time.time()
        self.ended: float | None = None
        self.result: dict = {}
        self._lock = threading.Lock()
        self.log(f"{title} · started", "info")

    def log(self, msg: str, level: str = "info"):
        with self._lock:
            self.lines.append({"t": round(time.time() - self.started, 2), "msg": str(msg), "level": level})
            if len(self.lines) > 900:
                del self.lines[:200]
        if level in ("error", "warn", "ok"):
            logbus.push(str(msg), level, "job")

    def step(self, msg: str, level: str = "info"):
        self.log(msg, level)

    def set_progress(self, pct: int):
        self.progress = max(0, min(100, int(pct)))

    def finish(self, ok: bool = True, message: str = "", **extra):
        self.status = "done" if ok else "error"
        self.progress = 100 if ok else self.progress
        self.ended = time.time()
        self.result = {"ok": ok, "message": message, **extra}
        self.log(message or ("Finished" if ok else "Failed"), "ok" if ok else "error")

    def as_dict(self, since: int = 0) -> dict:
        with self._lock:
            lines = self.lines[since:]
            total = len(self.lines)
        return {
            "id": self.id, "feature": self.feature_id, "title": self.title,
            "status": self.status, "progress": self.progress, "lines": lines,
            "line_count": total, "elapsed": round((self.ended or time.time()) - self.started, 1),
            "result": self.result,
        }


def start(feature_id: str, title: str, runner, params: dict | None = None) -> Job:
    job = Job(feature_id, title, params)
    with _LOCK:
        _JOBS[job.id] = job
        _ORDER.append(job.id)
        while len(_ORDER) > _MAX:
            old = _ORDER.pop(0)
            _JOBS.pop(old, None)

    def _target():
        try:
            ok, msg, extra = runner(job, job.params)
            job.finish(bool(ok), msg or "", **(extra or {}))
        except Exception as exc:  # keep the daemon alive
            job.log(f"Unhandled error: {exc}", "error")
            job.finish(False, f"Failed: {exc}")

    threading.Thread(target=_target, name=f"job-{feature_id}", daemon=True).start()
    return job


def get(job_id: str, since: int = 0) -> dict | None:
    with _LOCK:
        job = _JOBS.get(job_id)
    return job.as_dict(since) if job else None


def running() -> list[dict]:
    with _LOCK:
        jobs = [_JOBS[i] for i in _ORDER if i in _JOBS]
    return [j.as_dict() for j in jobs if j.status == "running"]


def recent(limit: int = 6) -> list[dict]:
    with _LOCK:
        jobs = [_JOBS[i] for i in _ORDER if i in _JOBS]
    rows = []
    for j in reversed(jobs[-limit * 2:]):
        d = j.as_dict()
        d.pop("lines", None)
        rows.append(d)
    return rows[:limit]
