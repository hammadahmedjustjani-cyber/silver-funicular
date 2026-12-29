"""The local HTTP server that feeds the Zyoon GUI (stdlib only)."""
from __future__ import annotations

import json
import mimetypes
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import (autostart, catalog, cleaner, config, engine, games, jobs, logbus,
               monitor, store, sysinfo, tools, winapi)
from .actions import DNS_PROFILES

STORE = store.STORE
UI = config.UI_DIR


def ui_candidates() -> list[str]:
    """Every place the GUI files could live: one-file temp bundle, onedir _internal,
    next to the exe, or the source tree. A packaged build that put them elsewhere
    used to answer "not found" — the window was blank and the app looked broken."""
    here = os.path.dirname(os.path.abspath(__file__))
    exe_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else here
    meipass = getattr(sys, "_MEIPASS", None) or ""
    roots = [meipass, os.path.join(meipass, "_internal"), exe_dir,
             os.path.join(exe_dir, "_internal"), config.ROOT, here,
             os.path.dirname(here)]
    out = []
    for root in roots:
        if not root:
            continue
        for rel in (("zyoon", "ui"), ("ui",)):
            cand = os.path.normpath(os.path.join(root, *rel))
            if cand not in out:
                out.append(cand)
    return out


_UI_CACHE: dict = {}


def _search_tree(root: str, limit: int = 4000) -> str:
    """Last resort: walk the bundle looking for the folder that holds the GUI files.
    Costs a few milliseconds and saves the user from a blank window."""
    if not root or not os.path.isdir(root):
        return ""
    seen = 0
    for base, dirs, files in os.walk(root):
        seen += 1
        if seen > limit:
            break
        lower = [f.lower() for f in files]
        if "index.html" in lower and ("app.js" in lower or "app.css" in lower):
            return base
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "node_modules", ".git")]
    return ""


def ui_root() -> str:
    """The folder that really contains the GUI, wherever this build put it."""
    known = _UI_CACHE.get("root")
    if known and os.path.isfile(os.path.join(known, "index.html")):
        return known
    for cand in ui_candidates():
        if os.path.isfile(os.path.join(cand, "index.html")):
            _UI_CACHE["root"] = cand
            return cand
    for root in (getattr(sys, "_MEIPASS", "") or "", os.path.dirname(os.path.abspath(sys.executable)),
                 config.ROOT):
        found = _search_tree(root)
        if found:
            _UI_CACHE["root"] = found
            return found
    return UI


def ui_report() -> dict:
    return {"version": config.VERSION, "frozen": bool(getattr(sys, "frozen", False)),
            "meipass": getattr(sys, "_MEIPASS", ""), "config_ui": config.UI_DIR,
            "in_use": ui_root(),
            "candidates": [{"path": c, "index": os.path.isfile(os.path.join(c, "index.html"))}
                           for c in ui_candidates()]}


MISSING_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Zyoon Optimizer</title><style>
:root{color-scheme:dark}
body{margin:0;height:100vh;display:grid;place-items:center;background:#0b0f14;color:#e6edf6;
     font:15px/1.6 "Segoe UI",system-ui,sans-serif}
.card{max-width:720px;padding:28px 32px;background:#121a24;border:1px solid #22303f;border-radius:14px}
h1{margin:0 0 6px;font-size:19px;letter-spacing:.2px}
p{margin:8px 0;color:#a9b8c9}
code{background:#0b1119;border:1px solid #22303f;border-radius:6px;padding:1px 5px;color:#cfe3ff}
ul{margin:6px 0 0;padding-left:18px;color:#a9b8c9;font-size:13px}
.badge{display:inline-block;font-size:12px;color:#ffcf8f;border:1px solid #4a3a22;
       background:#241a10;border-radius:999px;padding:2px 10px;margin-bottom:12px}
</style></head><body><div class="card">
<div class="badge">GUI files not found in this build</div>
<h1>Zyoon is running, but its web files are missing.</h1>
<p>The local server answered, so the background engine works — only the interface
files (<code>index.html</code>, <code>app.js</code>, <code>app.css</code>) could not be located.</p>
<p>Version <code>__VERSION__</code> · port <code>__PORT__</code> · admin <code>__ADMIN__</code></p>
<p>Searched these folders:</p><ul>__PATHS__</ul>
<p style="margin-top:14px">Fix: use the <b>folder build</b> (<code>Zyoon-…-folder.zip</code>) or re-download
<code>Zyoon.exe</code> from the latest release. A self-test writes a full report to
<code>%LOCALAPPDATA%\Zyoon\logs\selftest.txt</code>.</p>
</div></body></html>"""


def missing_ui_page() -> str:
    info = ui_report()
    rows = "".join(f"<li><code>{c['path']}</code> — {'found' if c['index'] else 'missing'}</li>"
                   for c in info["candidates"])
    return (MISSING_UI_PAGE.replace("__VERSION__", config.VERSION)
            .replace("__PORT__", str(BOUND_PORT or config.PORT))
            .replace("__ADMIN__", "yes" if config.is_admin() else "no")
            .replace("__PATHS__", rows))


def _changes(f: dict) -> list[str]:
    out = []
    for step in f.get("steps") or []:
        if step.get("k") == "reg":
            val = step.get("value")
            if isinstance(val, str):
                val = f'"{val}"'
            out.append(f'{step["hive"]}\\{step["path"]}  ·  {step["name"]} = {val}')
        elif step.get("k") == "cmd":
            out.append(str(step.get("cmd"))[:200])
        elif step.get("k") == "svc":
            out.append(f'service {step["name"]} → {step.get("start") or step.get("action")}')
    return out


def feature_view(f: dict) -> dict:
    data = STORE.data
    applied = f["id"] in data["applied"]
    view = {
        "id": f["id"], "num": f["num"], "section": f["section"], "title": f["title"],
        "desc": f["desc"], "why": f.get("why", ""), "kind": f["kind"], "risk": f.get("risk", "low"),
        "restart": bool(f.get("restart")), "impact": f.get("impact", "Medium"),
        "danger": bool(f.get("danger")), "quick": bool(f.get("quick")),
        "tags": f.get("tags", []), "applied": applied,
        "applied_ts": data["applied"].get(f["id"], {}).get("ts"),
        "last_run": data["last_run"].get(f["id"]),
        "changes": _changes(f), "action": f.get("action"),
        "default_action": f.get("default_action"), "depth": f.get("depth"),
        "setting": f.get("setting"),
        "setting_on": bool(data["settings"].get(f["setting"])) if f.get("setting") else False,
    }
    if f["id"] == "safe_whitelist":
        view["whitelist"] = data["settings"].get("whitelist", [])
    return view


def _safe(label: str, fn, fallback):
    """One broken subsystem (a driver query, a launcher folder, a locked registry
    key) must never take the whole UI down with a 500 — degrade that piece only."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        try:
            logbus.warn(f"{label} unavailable: {type(exc).__name__}: {exc}", "api")
        except Exception:
            pass
        return fallback


def bootstrap() -> dict:
    snap = _safe("monitor", lambda: monitor.MONITOR.snapshot(), {})
    sections = []
    grouped = catalog.by_section()
    for sec in catalog.SECTIONS:
        rows = [feature_view(f) for f in grouped.get(sec["id"], [])]
        sections.append({**sec, "features": rows,
                         "applied": sum(1 for r in rows if r["applied"] or r["setting_on"])})
    settings = STORE.data["settings"]
    return {
        "app": {"name": config.APP_NAME, "version": config.VERSION, "build": config.BUILD},
        "system": _safe("system info", lambda: sysinfo.inventory(), {}),
        "mode": config.runtime_mode(),
        "sections": sections,
        "metrics": snap,
        "state": {
            "applied_count": len(STORE.data["applied"]),
            "settings": settings,
            "stats": STORE.data["stats"],
            "restore_points": STORE.data["restore_points"],
        },
        "autostart": _safe("auto-start", lambda: autostart.status(),
                           {"state": "Unavailable", "task": "", "startup": False}),
        "games": _safe("game scan", lambda: games.discover()[:30], []),
        "dns_profiles": [{"id": k, "name": v[0], "servers": v[1]} for k, v in DNS_PROFILES.items()]
                       + [{"id": "dhcp", "name": "Automatic (DHCP)", "servers": []}],
        "disk": _safe("disk space", lambda: cleaner.free_space(), {}),
        "logs": _safe("log tail", lambda: logbus.tail(40), []),
        "jobs": _safe("job history", lambda: jobs.recent(5), []),
        "insights": _safe("insights", lambda: insights(), []),
        "cleaner": None,
    }


def insights() -> list[dict]:
    out = []
    settings = STORE.settings
    disk = cleaner.free_space()
    if not STORE.data["applied"]:
        out.append({"level": "info", "title": "First run — start with the core four",
                    "text": "Core unparking, HAGS, Ultimate Performance and MMCSS give the biggest "
                            "single jump. Zyoon creates a restore point first.",
                    "action": "apply_core"})
    if not settings.get("autostart"):
        out.append({"level": "info", "title": "Zyoon is not starting with Windows",
                    "text": "Register the silent scheduled task so the guards run from boot with no UAC prompt.",
                    "action": "autostart"})
    if not settings.get("ram_guard"):
        out.append({"level": "warn", "title": "RAM guard is off",
                    "text": "Memory is never trimmed, so standby memory can starve a game.",
                    "action": "enable_ram_guard"})
    if disk.get("free_gb", 100) < 25:
        out.append({"level": "warn", "title": "C: drive is getting full",
                    "text": f"Only {disk.get('free_gb')} GB free. Cleaner can usually recover "
                            f"8–20 GB without touching your files.",
                    "action": "cleaner"})
    if not settings.get("restore_point_made"):
        out.append({"level": "warn", "title": "No restore point yet",
                    "text": "Create a System Restore point before applying tweaks — it takes 20 s.",
                    "action": "restore_point"})
    if not winapi.TIMER.active and not settings.get("timer_lock"):
        out.append({"level": "info", "title": "System timer is at Windows default (15.6 ms)",
                    "text": "A 0.5 ms timer removes frame-pacing jitter in competitive titles.",
                    "action": "timer"})
    return out[:5]


# ────────────────────────────────────────────────────────────────────────────
# lightweight request bookkeeping: the launcher uses it to prove that the browser
# window actually reached this server (a foreign/AV-intercepted page never will)
HITS = 0
HITS_LOCK = threading.Lock()
BOUND_PORT = 0


def note_hit() -> None:
    global HITS
    with HITS_LOCK:
        HITS += 1


def hits() -> int:
    with HITS_LOCK:
        return HITS


# ────────────────────────────────────────────────────────────────────────────
class Handler(BaseHTTPRequestHandler):
    server_version = "Zyoon/" + config.VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # keep the console clean
        pass

    # ── helpers ─────────────────────────────────────────────────────────
    def _json(self, payload: dict, code: int = 200):
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _text(self, body: str, ctype="text/plain; charset=utf-8", code: int = 200):
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _file(self, rel: str):
        rel = (rel or "index.html").lstrip("/") or "index.html"
        root = ui_root()
        safe = os.path.normpath(os.path.join(root, rel))
        if not safe.startswith(os.path.abspath(root)):
            return self._text("forbidden", code=403)
        if not os.path.isfile(safe):
            if self._embedded(rel):
                return None
            if rel in ("index.html", "", "/"):
                # the window must never be a blank page with the word "not found"
                return self._text(missing_ui_page(), "text/html; charset=utf-8")
            return self._text("not found", code=404)
        ctype = mimetypes.guess_type(safe)[0] or "application/octet-stream"
        if safe.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        if safe.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        with open(safe, "rb") as fh:
            raw = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _embedded(self, rel: str):
        """Serve the GUI from the copy baked into the package (ui_embedded.py).

        A one-file build that failed to unpack `zyoon/ui` used to leave the user with
        a blank window; the embedded copy always works, with or without files on disk.
        """
        try:
            from . import ui_embedded
        except Exception:  # noqa: BLE001
            return None
        raw = ui_embedded.get(rel)
        if raw is None:
            return None
        ctype = mimetypes.guess_type(rel)[0] or "application/octet-stream"
        if rel.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        elif rel.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif rel.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)
        return True

    def _body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, OSError):
            return {}

    # ── routes ──────────────────────────────────────────────────────────
    def do_HEAD(self):
        """Chromium and some antivirus shims probe with HEAD; without this Python
        answers 501 and the app window shows "HTTP ERROR 501"."""
        note_hit()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def __getattr__(self, name):
        # Any other verb (OPTIONS, CONNECT, PUT…) gets a polite 405 instead of the
        # stock 501 that Chromium renders as a blank error page.
        if name.startswith("do_"):
            def _unsupported(*_a, **_kw):
                note_hit()
                try:
                    self._json({"ok": False, "error": f"method {name[3:]} not supported"}, 405)
                except Exception:
                    pass
            return _unsupported
        raise AttributeError(name)

    def do_GET(self):
        note_hit()
        url = urlparse(self.path)
        path, qs = url.path, parse_qs(url.query)
        try:
            if path in ("/", "/index.html"):
                return self._file("index.html")
            if path.startswith("/api/"):
                return self._api_get(path, qs)
            return self._file(path)
        except Exception as exc:
            logbus.error(f"GET {path} failed: {exc}", "server")
            return self._json({"ok": False, "error": str(exc)}, 500)

    def do_POST(self):
        note_hit()
        url = urlparse(self.path)
        payload = self._body()
        try:
            return self._api_post(url.path, payload)
        except Exception as exc:
            logbus.error(f"POST {url.path} failed: {exc}", "server")
            return self._json({"ok": False, "error": str(exc)}, 500)

    # ── GET api ─────────────────────────────────────────────────────────
    def _api_get(self, path: str, qs: dict):
        if path == "/api/ping":
            # tiny, fast identity check — used before opening the window and by
            # the port-conflict guard to tell Zyoon apart from other software
            return self._json({"ok": True, "app": {"name": config.APP_NAME,
                                                   "version": config.VERSION},
                               "pid": os.getpid()})
        if path == "/api/ui":
            return self._json({"ok": True, **ui_report()})
        if path == "/api/bootstrap":
            return self._json(bootstrap())
        if path == "/api/metrics":
            snap = monitor.MONITOR.snapshot()
            snap["disk"] = cleaner.free_space()
            return self._json({"ok": True, "metrics": snap, "jobs": jobs.running(),
                               "applied_count": len(STORE.data["applied"]),
                               "autostart": bool(STORE.settings.get("autostart"))})
        if path == "/api/logs":
            since = int((qs.get("since") or ["0"])[0])
            level = (qs.get("level") or ["all"])[0]
            return self._json({"ok": True, "entries": logbus.since(since, 400, level),
                               "counters": logbus.counters()})
        if path == "/api/logs/export":
            return self._text(logbus.export_text())
        if path == "/api/job":
            jid = (qs.get("id") or [""])[0]
            since = int((qs.get("since") or ["0"])[0])
            job = jobs.get(jid, since)
            return self._json({"ok": bool(job), "job": job})
        if path == "/api/cleaner/scan":
            return self._json({"ok": True, "scan": cleaner.scan(), "disk": cleaner.free_space()})
        if path == "/api/games":
            active = games.detect_active_game()
            return self._json({"ok": True, "games": games.discover(), "active": active})
        if path == "/api/catalog":
            return self._json({"ok": True, "sections": [
                {**s, "features": [feature_view(f) for f in catalog.by_section()[s["id"]]]}
                for s in catalog.SECTIONS]})
        if path == "/api/search":
            term = (qs.get("q") or [""])[0]
            return self._json({"ok": True, "results": [feature_view(f) for f in catalog.search(term)]})
        if path == "/api/insights":
            return self._json({"ok": True, "insights": insights()})
        return self._json({"ok": False, "error": "unknown endpoint"}, 404)

    # ── POST api ────────────────────────────────────────────────────────
    def _api_post(self, path: str, body: dict):
        action = path.rsplit("/", 1)[-1]

        if path == "/api/feature":
            fid = body.get("id")
            mode = body.get("action", "apply")
            f = catalog.get(fid)
            if not f:
                return self._json({"ok": False, "error": "unknown feature"}, 404)
            if f["kind"] == "tool":
                job = tools.run_tool(fid, body.get("params") or {})
                return self._json({"ok": bool(job), "job": job.as_dict() if job else None})
            res = engine.apply(fid) if mode == "apply" else engine.revert(fid)
            res["feature"] = feature_view(catalog.get(fid))
            return self._json(res)

        if path == "/api/features":
            ids = body.get("ids") or []
            results = []
            for fid in ids:
                f = catalog.get(fid)
                if not f:
                    continue
                if f["kind"] == "tool":
                    job = tools.run_tool(fid, {})
                    results.append({"id": fid, "job": job.as_dict() if job else None})
                else:
                    results.append({"id": fid, **engine.apply(fid)})
            return self._json({"ok": True, "results": results, "count": len(results)})

        if path == "/api/tool":
            fid = body.get("id")
            job = tools.run_tool(fid, body.get("params") or {})
            if not job:
                return self._json({"ok": False, "error": "unknown tool"}, 404)
            return self._json({"ok": True, "job": job.as_dict()})

        if path == "/api/settings":
            patch = body.get("patch") or body
            if "ram_threshold" in patch:
                patch["ram_threshold"] = max(40, min(97, int(patch["ram_threshold"])))
            if "thermal_limit" in patch:
                patch["thermal_limit"] = max(55, min(99, int(patch["thermal_limit"])))
            if "ram_interval" in patch:
                patch["ram_interval"] = max(2, min(120, int(patch["ram_interval"])))
            if "eco_after_idle" in patch:
                patch["eco_after_idle"] = max(5, min(600, int(patch["eco_after_idle"])))
            if "clean_interval" in patch:
                patch["clean_interval"] = max(15, min(720, int(patch["clean_interval"])))
            settings = STORE.patch_settings(patch)
            logbus.info("Settings updated", "app")
            return self._json({"ok": True, "settings": settings})


        if path == "/api/cleaner/clean":
            ids = body.get("ids") or []
            if not ids:
                return self._json({"ok": False, "error": "nothing selected"}, 400)
            job = jobs.start("cl_selected", "Clean selected categories",
                             lambda j, p: _clean_job(j, ids))
            return self._json({"ok": True, "job": job.as_dict()})

        if path == "/api/game":
            mode = body.get("action")
            if mode == "simulate":
                STORE.patch_settings({"sim_game_running": bool(body.get("on"))})
                return self._json({"ok": True})
            if mode == "boost":
                job = tools.run_tool("boost_now")
                return self._json({"ok": True, "job": job.as_dict() if job else None})
            return self._json({"ok": True})

        if path == "/api/boost":
            job = tools.run_tool("boost_now")
            return self._json({"ok": True, "job": job.as_dict() if job else None})

        if path == "/api/unlimited":
            # 24/7 booster: timer + priorities stay pinned until it is switched off.
            want = body.get("on")
            if want is None:
                want = not bool(STORE.settings.get("unlimited_boost"))
            res = monitor.MONITOR.set_unlimited(bool(want))
            res["metrics"] = monitor.MONITOR.snapshot()
            return self._json(res)

        if path == "/api/flush-net":
            job = jobs.start("flush_network", "Flush network", lambda j, p: _flush_network(j))
            return self._json({"ok": True, "job": job.as_dict()})

        if path == "/api/pause":
            paused = not bool(STORE.settings.get("paused"))
            STORE.patch_settings({"paused": paused})
            if paused:
                monitor.MONITOR.restore_services()
                winapi.TIMER.release()
                logbus.warn("Guards paused by user — nothing is being throttled", "daemon")
            else:
                logbus.ok("Guards resumed", "daemon")
                if STORE.settings.get("timer_lock"):
                    winapi.TIMER.lock(0.5)
            return self._json({"ok": True, "paused": paused})

        if path == "/api/autostart":
            mode = body.get("action", "install")
            if mode == "install":
                res = autostart.install()
                if res.get("ok"):
                    STORE.patch_settings({"autostart": True})
                    STORE.mark_applied("silent_autostart", "Silent Windows auto-start")
            elif mode == "remove":
                res = autostart.remove()
                STORE.patch_settings({"autostart": False})
                STORE.mark_reverted("silent_autostart")
            else:
                res = {"ok": True, "status": autostart.status()}
            return self._json({**res, "status": autostart.status()})

        if path == "/api/restore-defaults":
            job = tools.run_tool("safe_restore_defaults")
            return self._json({"ok": True, "job": job.as_dict() if job else None})

        if path == "/api/logs/clear":
            logbus._ENTRIES.clear()  # noqa: SLF001 - internal by design
            logbus.info("Log cleared", "app")
            return self._json({"ok": True})

        if path == "/api/games/add":
            path_in = (body.get("path") or "").strip().strip('"')
            name = (body.get("name") or os.path.basename(path_in)).strip()
            extra = list(STORE.settings.get("extra_games") or [])
            if path_in:
                extra.append({"name": name, "path": path_in})
                STORE.patch_settings({"extra_games": extra})
                logbus.ok(f"Game added · {name}", "game")
            return self._json({"ok": True, "games": games.discover(force=True)})

        if path == "/api/games/remove":
            path_in = (body.get("path") or "").strip()
            extra = [g for g in (STORE.settings.get("extra_games") or []) if g.get("path") != path_in]
            STORE.patch_settings({"extra_games": extra})
            return self._json({"ok": True, "games": games.discover(force=True)})

        if path == "/api/window":
            mode = body.get("action")
            if mode == "open":
                import sys

                opener = getattr(sys.modules.get("__main__", None), "open_ui_window", None)
                if opener:
                    opener()
                else:  # running as a plain module (e.g. python -m zyoon.server)
                    import webbrowser

                    webbrowser.open(f"http://127.0.0.1:{config.PORT}/")
                return self._json({"ok": True})
            if mode in ("close", "minimize"):
                logbus.info("Window closed — daemon keeps running in the tray", "tray")
                return self._json({"ok": True, "tray": True})

        return self._json({"ok": False, "error": f"unknown action {action}"}, 404)



def _clean_job(job, ids):
    from . import cleaner as cl

    job.log("Measuring selected categories", "info")
    scan = cl.scan(ids)
    for item in scan["items"]:
        job.log(f"{item['title']} · {item['mb']:.0f} MB", "info")
    job.set_progress(30)
    res = cl.clean(ids, log=lambda m, l: job.log(m, l))
    before = cl.free_space()
    return True, f"{res['freed_mb']:.0f} MB freed · {before['free_gb']} GB now free", {"freed_mb": res["freed_mb"]}


def _flush_network(job):
    job.step("Flushing DNS resolver cache")
    winapi.run("ipconfig /flushdns")
    job.step("Renewing DHCP lease")
    winapi.run("ipconfig /release", timeout=60)
    winapi.run("ipconfig /renew", timeout=120)
    job.step("Resetting ARP cache", "info")
    winapi.run("arp -d *", timeout=30)
    job.step("DNS and network caches cleared", "ok")
    return True, "Network flushed", {}


def serve(port: int | None = None) -> ThreadingHTTPServer:
    global BOUND_PORT
    port = port or config.PORT
    httpd = ThreadingHTTPServer((config.HOST, port), Handler)
    httpd.daemon_threads = True
    BOUND_PORT = httpd.server_address[1]
    return httpd


def serve_async(port: int | None = None) -> ThreadingHTTPServer:
    httpd = serve(port)
    threading.Thread(target=httpd.serve_forever, name="zyoon-http", daemon=True).start()
    return httpd
