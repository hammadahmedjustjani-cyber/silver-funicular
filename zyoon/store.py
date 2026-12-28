"""Persistent settings, per-feature applied state and revert backups."""
from __future__ import annotations

import copy
import json
import os
import threading
import time

from . import config

_LOCK = threading.RLock()

DEFAULT_SETTINGS = {
    # ── Section 1 · daemon ───────────────────────────────────────────────
    "autostart": False,            # 1. silent Task Scheduler auto-start
    "tray_daemon": True,           # 2. close to tray, keep running
    "close_to_tray": True,
    "start_minimized": False,
    "ram_guard": True,             # 3. unlimited smart RAM guard
    "ram_threshold": 88,           # percent
    "unlimited_boost": False,      # 24/7 booster, never times out
    "ram_interval": 8,             # seconds between probes
    "game_detector": True,         # 4. instant game detector
    "game_auto_boost": True,
    "priority_booster": True,      # 5. high CPU + IO priority for the game
    "ecoqos": True,                # 6. efficiency mode for idle apps
    "eco_after_idle": 45,          # seconds
    "thermal_balancer": True,      # 7. thermal / power balancer
    "thermal_limit": 82,           # °C
    "thermal_restore": 72,         # °C
    "hourly_cleaner": True,        # 8. hourly temp & clip cache sweep
    "clean_interval": 60,          # minutes
    "paused": False,               # master pause from tray/UI

    # ── power plans ─────────────────────────────────────────────────────
    "plan_normal": "Ultimate Performance",
    "plan_eco": "Balanced",

    # ── misc ────────────────────────────────────────────────────────────
    "boot_notified": False,
    "first_run_done": False,
    "restore_point_made": False,
    "dns_profile": "cloudflare",
    "whitelist": [
        "csrss.exe", "wininit.exe", "winlogon.exe", "smss.exe", "services.exe",
        "lsass.exe", "dwm.exe", "explorer.exe", "audiodg.exe", "svchost.exe",
        "System", "Registry", "Memory Compression", "MsMpEng.exe",
        "zyoon", "python.exe", "pythonw.exe",
    ],
    "ui": {
        "theme": "onyx",
        "accent": "violet",
        "reduced_motion": False,
        "compact": False,
    },
}


def _blank_state() -> dict:
    return {
        "settings": copy.deepcopy(DEFAULT_SETTINGS),
        "applied": {},          # feature id -> {"ts": float, "title": str}
        "backups": {},          # feature id -> [ {kind, ...} ]
        "stats": {
            "boosts": 0,
            "ram_freed_mb": 0.0,
            "startup_cleaned": 0,
            "created": time.time(),
        },
        "last_run": {},         # tool id -> ts
        "restore_points": [],   # [{ts, name, kind}]
        "system_restore_point": None,
    }


class Store:
    def __init__(self, path: str = config.STATE_FILE):
        self.path = path
        self.data = _blank_state()
        self._dirty = False
        self.load()

    # ── io ──────────────────────────────────────────────────────────────
    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            return
        base = _blank_state()
        base["settings"].update(raw.get("settings") or {})
        for key in ("applied", "backups", "stats", "last_run", "restore_points"):
            if isinstance(raw.get(key), dict) and key in ("applied", "backups", "stats", "last_run"):
                base[key].update(raw[key])
            elif isinstance(raw.get(key), list) and key == "restore_points":
                base[key] = raw[key]
        if raw.get("system_restore_point"):
            base["system_restore_point"] = raw["system_restore_point"]
        self.data = base

    def save(self) -> None:
        with _LOCK:
            tmp = self.path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(self.data, fh, indent=2)
                os.replace(tmp, self.path)
            except OSError:
                pass

    # ── settings ────────────────────────────────────────────────────────
    @property
    def settings(self) -> dict:
        return self.data["settings"]

    def patch_settings(self, patch: dict) -> dict:
        with _LOCK:
            for k, v in (patch or {}).items():
                if k in ("ui",) and isinstance(v, dict):
                    self.settings.setdefault("ui", {}).update(v)
                elif k == "whitelist" and isinstance(v, list):
                    self.settings["whitelist"] = [str(x).strip().lower() for x in v if str(x).strip()]
                else:
                    self.settings[k] = v
            self.save()
            return self.settings

    # ── applied / backups ───────────────────────────────────────────────
    def mark_applied(self, fid: str, title: str, backups: list[dict] | None = None) -> None:
        with _LOCK:
            self.data["applied"][fid] = {"ts": time.time(), "title": title}
            if backups is not None:
                self.data["backups"][fid] = backups
            self.save()

    def mark_reverted(self, fid: str) -> None:
        with _LOCK:
            self.data["applied"].pop(fid, None)
            self.data["backups"].pop(fid, None)
            self.save()

    def is_applied(self, fid: str) -> bool:
        return fid in self.data["applied"]

    def backups_for(self, fid: str) -> list[dict]:
        return self.data["backups"].get(fid) or []

    def applied_count(self) -> int:
        return len(self.data["applied"])

    def mark_tool_run(self, tid: str) -> None:
        with _LOCK:
            self.data["last_run"][tid] = time.time()
            self.save()

    def bump(self, key: str, amount: float = 1) -> None:
        with _LOCK:
            self.data["stats"][key] = self.data["stats"].get(key, 0) + amount
            self.save()

    def add_restore_point(self, name: str, kind: str = "restore") -> None:
        with _LOCK:
            self.data["restore_points"].insert(0, {"ts": time.time(), "name": name, "kind": kind})
            del self.data["restore_points"][12:]
            self.save()

    def snapshot(self) -> dict:
        with _LOCK:
            return copy.deepcopy(self.data)


STORE = Store()
