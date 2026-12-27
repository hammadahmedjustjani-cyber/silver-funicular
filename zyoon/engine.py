"""Apply / revert engine with automatic per-value backups."""
from __future__ import annotations

import os

from . import catalog, config, logbus, store, winapi
from .actions import HANDLERS

STORE = store.STORE


class Ctx:
    """Small helper handed to custom handlers so they can log and track undo."""

    def __init__(self, feature: dict):
        self.feature = feature
        self.backups: list[dict] = []
        self.ok = True

    def log(self, msg: str, level: str = "info"):
        logbus.push(f"[{self.feature['num']:02d}] {msg}", level, self.feature["section"])

    def reg(self, hive, path, name, value, vtype="REG_DWORD"):
        res = winapi.reg_set(hive, path, name, value, vtype)
        self.backups.append({"k": "reg", "hive": hive, "path": path, "name": name,
                             "previous": res.get("previous")})
        if not res.get("ok"):
            self.ok = False
            self.log(f"registry write failed · {path}\\{name} ({res.get('error')})", "error")
        return res.get("ok")

    def delete(self, hive, path, name):
        prev = winapi.reg_get(hive, path, name)
        if prev:
            self.backups.append({"k": "reg", "hive": hive, "path": path, "name": name, "previous": prev})
        return winapi.reg_delete(hive, path, name).get("ok")

    def cmd(self, command, undo=None, ps=False, timeout=240):
        res = winapi.run(command, timeout=timeout, shell_kind="ps" if ps else "cmd")
        if undo:
            self.backups.append({"k": "undo", "cmd": undo, "ps": ps})
        if not res.get("ok"):
            self.ok = False
            self.log(f"command failed · {str(command)[:120]}", "warn")
        return res

    def svc(self, name, action="stop", start=None):
        before = winapi.service_state(name)
        self.backups.append({"k": "svc", "name": name,
                             "prev_start": before.get("start"), "prev_running": before.get("running")})
        if start:
            winapi.service_control(name, start)
        if action in ("stop", "start", "pause"):
            winapi.service_control(name, action)
        return True


def _run_steps(feature: dict, ctx: Ctx) -> bool:
    for step in feature.get("steps") or []:
        kind = step.get("k")
        if kind == "reg":
            if not ctx.reg(step["hive"], step["path"], step["name"], step["value"], step.get("type", "REG_DWORD")):
                return False
        elif kind == "cmd":
            res = ctx.cmd(step["cmd"], step.get("undo"), step.get("ps", False))
            if not res.get("ok"):
                return False
        elif kind == "svc":
            ctx.svc(step["name"], step.get("action", "stop"), step.get("start"))
        else:
            ctx.log(f"unknown step kind '{kind}'", "warn")
    return True


# ────────────────────────────────────────────────────────────────────────────
def apply(fid: str) -> dict:
    f = catalog.get(fid)
    if not f:
        return {"ok": False, "error": "Unknown feature"}

    if f["kind"] == "setting":
        key = f.get("setting")
        if key:
            if key == "nagle_off_apply":
                res = apply_custom("nagle_off", f)
                if res["ok"]:
                    STORE.patch_settings({"nagle_off": True})
                return res
            if key == "timer_lock":
                res = apply_custom("timer_lock", f)
                STORE.patch_settings({"timer_lock": True})
                return res
            if key == "autostart":
                from . import autostart

                res = autostart.install()
                if res.get("ok"):
                    STORE.patch_settings({"autostart": True})
                    STORE.mark_applied(fid, f["title"])
                return res
            STORE.patch_settings({key: True})
            STORE.mark_applied(fid, f["title"])
            logbus.ok(f"{f['title']} enabled", f["section"])
            return {"ok": True, "message": f"{f['title']} enabled"}

    if f["kind"] == "link":
        return {"ok": True, "message": "Use the Logs tab", "nav": "logs"}

    if f["kind"] == "tool":
        return {"ok": False, "error": "Tools run as jobs", "job": True}

    if config.IS_WINDOWS and not config.is_admin():
        return {"ok": False, "error": "Administrator rights required — restart Zyoon as admin."}

    if f.get("custom"):
        return apply_custom(f["custom"], f)

    ctx = Ctx(f)
    logbus.info(f"Applying · {f['title']}", f["section"])
    ok = _run_steps(f, ctx)
    if ok:
        STORE.mark_applied(fid, f["title"], ctx.backups)
        STORE.bump("boosts")
        logbus.ok(f"Applied · {f['title']}", f["section"])
        return {"ok": True, "message": f"Applied · {f['title']}", "restart": f.get("restart", False)}
    STORE.mark_applied(fid, f["title"], ctx.backups)
    logbus.warn(f"Partially applied · {f['title']} — see log for the failing step", f["section"])
    return {"ok": False, "error": "One or more steps failed — check the log", "restart": f.get("restart", False)}


def apply_custom(name: str, feature: dict) -> dict:
    fn = HANDLERS.get(name)
    if not fn:
        return {"ok": False, "error": f"Handler '{name}' missing"}
    ctx = Ctx(feature)
    try:
        fn(ctx)
    except Exception as exc:  # keep the UI alive whatever happens
        logbus.error(f"{feature['title']} failed: {exc}", feature["section"])
        return {"ok": False, "error": str(exc)}
    STORE.mark_applied(feature["id"], feature["title"], ctx.backups)
    if ctx.ok:
        STORE.bump("boosts")
        logbus.ok(f"Applied · {feature['title']}", feature["section"])
        return {"ok": True, "message": f"Applied · {feature['title']}", "restart": feature.get("restart", False)}
    logbus.warn(f"Partially applied · {feature['title']}", feature["section"])
    return {"ok": False, "error": "Some steps failed — check the log"}


def revert(fid: str) -> dict:
    f = catalog.get(fid)
    if not f:
        return {"ok": False, "error": "Unknown feature"}

    if f["kind"] == "setting":
        key = f.get("setting")
        if key == "autostart":
            from . import autostart

            autostart.remove()
        if key == "timer_lock":
            winapi.TIMER.release()
        if key == "nagle_off_apply":
            apply_custom("nagle_off_revert", f)
            STORE.patch_settings({"nagle_off": False})
        if key:
            STORE.patch_settings({key: False})
        STORE.mark_reverted(fid)
        logbus.info(f"Disabled · {f['title']}", f["section"])
        return {"ok": True, "message": f"Disabled · {f['title']}"}

    if f.get("custom"):
        reverter = HANDLERS.get(f["custom"] + "_revert")
        if reverter:
            ctx = Ctx(f)
            try:
                reverter(ctx)
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
            STORE.mark_reverted(fid)
            logbus.ok(f"Reverted · {f['title']}", f["section"])
            return {"ok": True, "message": f"Reverted · {f['title']}"}

    backups = STORE.backups_for(fid)
    failures = _restore(backups)
    STORE.mark_reverted(fid)
    if failures:
        logbus.warn(f"Reverted with {failures} warning(s) · {f['title']}", f["section"])
        return {"ok": True, "message": f"Reverted (with {failures} warnings)"}
    logbus.ok(f"Reverted · {f['title']}", f["section"])
    return {"ok": True, "message": f"Reverted · {f['title']}"}


def _restore(backups: list[dict]) -> int:
    failures = 0
    for b in reversed(backups or []):
        kind = b.get("k")
        if kind == "reg":
            prev = b.get("previous")
            try:
                if prev and prev.get("exists"):
                    winapi.reg_set(b["hive"], b["path"], b["name"], prev["value"], prev.get("type", "REG_DWORD"))
                else:
                    winapi.reg_delete(b["hive"], b["path"], b["name"])
            except Exception:
                failures += 1
        elif kind == "svc":
            name = b.get("name")
            prev_start = b.get("prev_start") or "demand"
            mapping = {"auto": "auto", "demand": "demand", "disabled": "disable", "unknown": "demand"}
            winapi.service_control(name, mapping.get(prev_start, "demand"))
            if b.get("prev_running"):
                winapi.service_control(name, "start")
        elif kind == "undo" and b.get("cmd"):
            winapi.run(b["cmd"], timeout=180, shell_kind="ps" if b.get("ps") else "cmd")
    return failures


def revert_all() -> dict:
    applied = list(STORE.data["applied"].keys())
    if not applied:
        return {"ok": True, "message": "Nothing to revert", "count": 0}
    logbus.info(f"Restoring Windows defaults · {len(applied)} tweaks", "safety")
    done = 0
    for fid in applied:
        try:
            res = revert(fid)
            if res.get("ok"):
                done += 1
        except Exception as exc:
            logbus.error(f"Revert failed for {fid}: {exc}", "safety")
    # settings-style daemons back to Windows defaults
    STORE.patch_settings({
        "ram_guard": False, "game_detector": False, "ecoqos": False,
        "thermal_balancer": False, "hourly_cleaner": False, "priority_booster": False,
        "game_auto_boost": False, "timer_lock": False,
    })
    winapi.TIMER.release()
    STORE.data["applied"] = {}
    STORE.save()
    logbus.ok(f"Windows defaults restored · {done} tweaks reverted", "safety")
    return {"ok": True, "message": f"Restored Windows defaults — {done} tweaks reverted", "count": done}


def status() -> dict:
    """Per-feature applied map + settings snapshot for the GUI."""
    data = STORE.data
    return {
        "applied": {k: v.get("ts") for k, v in data["applied"].items()},
        "settings": data["settings"],
        "last_run": data["last_run"],
        "stats": data["stats"],
        "restore_points": data["restore_points"],
    }
