#!/usr/bin/env python3
"""Zyoon Optimizer — launcher / entry point.

  Zyoon.exe                     open the GUI in an app window (elevates itself)
  Zyoon.exe --daemon            background only (used by Task Scheduler)
  Zyoon.exe --no-browser        serve the UI without opening a window
  python app.py [same flags]
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser


def _bundle_root() -> str:
    """Folder that holds the zyoon package (works frozen and from source)."""
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))


if _bundle_root() not in sys.path:
    sys.path.insert(0, _bundle_root())

from zyoon import config, logbus, monitor, server, store, tools, winapi  # noqa: E402

STORE = store.STORE
TRAY = None


# ────────────────────────────────────────────────────────────────────────────
# startup breadcrumbs — the last thing written tells us where a silent exe died
# ────────────────────────────────────────────────────────────────────────────
def stage(name: str, extra: str = "") -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {name:<22} {extra}".rstrip()
    try:
        path = os.path.join(config.LOG_DIR, "startup.log")
        if os.path.exists(path) and os.path.getsize(path) > 512 * 1024:
            os.replace(path, path + ".1")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass
    if sys.stdout:  # console build / debug exe
        try:
            print(line, flush=True)
        except Exception:
            pass


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


# ────────────────────────────────────────────────────────────────────────────
# browser window
# ────────────────────────────────────────────────────────────────────────────
def find_browser() -> str | None:
    if not config.IS_WINDOWS:
        return None
    roots = [os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"),
             os.environ.get("LOCALAPPDATA"), os.environ.get("PROGRAMFILES", r"C:\Program Files") + r"\.."]
    rels = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
            r"BraveSoftware\Brave-Browser\Application\brave.exe"]
    for root in roots:
        if not root:
            continue
        for rel in rels:
            path = os.path.normpath(os.path.join(root, rel))
            if os.path.isfile(path):
                return path
    return None


def open_ui_window(announce_failure: bool = False) -> bool:
    url = f"http://127.0.0.1:{config.PORT}/"
    browser = find_browser()
    if browser:
        profile = os.path.join(config.DATA_DIR, "webview")
        try:
            subprocess.Popen(
                [browser, f"--app={url}", "--window-size=1280,860",
                 f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                 "--disable-features=Translate,msEdgeSplitScreen"],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            stage("ui-window", browser)
            return True
        except OSError as exc:
            stage("ui-window-failed", str(exc))
    try:
        if config.IS_WINDOWS and hasattr(os, "startfile"):
            os.startfile(url)  # type: ignore[attr-defined]
        else:
            webbrowser.open(url)
        stage("ui-browser-default", url)
        return True
    except Exception as exc:
        stage("ui-open-failed", str(exc))
        if announce_failure and config.IS_WINDOWS:
            try:
                import ctypes

                ctypes.windll.user32.MessageBoxW(
                    None,
                    "Zyoon is running in the background, but no browser could be opened.\n\n"
                    f"Open this address manually:\n{url}\n\nThe tray icon is next to the clock.",
                    "Zyoon Optimizer", 0x40)
            except Exception:
                pass
        return False


# ────────────────────────────────────────────────────────────────────────────
# elevation — must pass the *exe* its own flags, never a script path
# ────────────────────────────────────────────────────────────────────────────
def ensure_admin() -> str:
    """Returns 'already' | 'spawned' | 'declined' | 'failed'."""
    if not config.IS_WINDOWS or config.is_admin():
        return "already"
    if os.environ.get("ZYOON_ELEVATED") == "1":
        return "declined"
    try:
        import ctypes

        flags = [a for a in sys.argv[1:] if a != "--elevated"]
        if is_frozen():
            exe = sys.executable
            params = subprocess.list2cmdline(flags)
            workdir = os.path.dirname(os.path.abspath(exe))
        else:
            exe = sys.executable
            params = subprocess.list2cmdline([os.path.abspath(__file__)] + flags)
            workdir = config.ROOT
        os.environ["ZYOON_ELEVATED"] = "1"
        stage("elevate-request", f"{exe} {params}")
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, workdir, 1)
        stage("elevate-result", str(ret))
        if ret > 32:
            return "spawned"
        return "declined" if ret in (5,) else "failed"   # 5 = access denied / cancelled
    except Exception as exc:
        stage("elevate-error", str(exc))
        return "failed"


# ────────────────────────────────────────────────────────────────────────────
# tray
# ────────────────────────────────────────────────────────────────────────────
def tray_callbacks() -> dict:
    def boost():
        tools.run_tool("boost_now")
        if TRAY:
            TRAY.notify("Zyoon", "Boost running — trimming memory")

    def game_mode():
        if monitor.MONITOR.game_mode:
            monitor.MONITOR._leave_game_mode()  # noqa: SLF001
        else:
            monitor.MONITOR._enter_game_mode({"label": "Manual game mode", "pid": 0})  # noqa: SLF001

    def flush_network():
        from zyoon import jobs

        jobs.start("flush_network", "Flush network", lambda j, p: server._flush_network(j))
        if TRAY:
            TRAY.notify("Zyoon", "Network flushed — DNS, ARP and lease renewed")

    def pause():
        paused = not bool(STORE.settings.get("paused"))
        STORE.patch_settings({"paused": paused})
        if paused:
            monitor.MONITOR.restore_services()
            winapi.TIMER.release()
            logbus.warn("Guards paused from the tray", "daemon")
        else:
            logbus.ok("Guards resumed from the tray", "daemon")
            if STORE.settings.get("timer_lock"):
                winapi.TIMER.lock(0.5)

    def open_ui():
        open_ui_window(announce_failure=True)

    def exit_app():
        shutdown(0)

    return {"boost": boost, "game_mode": game_mode, "flush_network": flush_network,
            "pause": pause, "open": open_ui, "logs": open_ui, "exit": exit_app}


def shutdown(code: int = 0):
    global TRAY
    logbus.info("Zyoon shutting down", "app")
    stage("shutdown", str(code))
    try:
        monitor.MONITOR.stop()
        monitor.MONITOR.restore_services()
        winapi.TIMER.release()
    except Exception:
        pass
    try:
        if TRAY:
            TRAY.stop()
    except Exception:
        pass
    STORE.save()
    os._exit(code)


def run_selftest() -> int:
    """`Zyoon.exe --selftest` — verifies the bundle without starting the daemon."""
    import json
    import urllib.request

    lines: list[str] = []
    ok = True

    def check(label, fn):
        nonlocal ok
        try:
            lines.append(f"[ OK ] {label}: {fn()}")
        except Exception as exc:  # noqa: BLE001
            ok = False
            lines.append(f"[FAIL] {label}: {exc}")

    check("version", lambda: config.VERSION)
    check("frozen exe", is_frozen)
    def data_dir_probe():
        probe = os.path.join(config.DATA_DIR, ".write-test")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        return config.DATA_DIR

    check("data dir", data_dir_probe)
    check("administrator", config.is_admin)
    check("ui folder", lambda: config.UI_DIR if os.path.isdir(config.UI_DIR)
          else (_ for _ in ()).throw(FileNotFoundError(config.UI_DIR)))
    for name in ("index.html", "app.css", "app.js", "assets/zyoon.ico"):
        check(f"ui/{name}", lambda n=name: os.path.join(config.UI_DIR, n)
              if os.path.isfile(os.path.join(config.UI_DIR, n)) else (_ for _ in ()).throw(FileNotFoundError(n)))
    check("feature catalog", lambda: f"{len(__import__('zyoon.catalog', fromlist=['FEATURES']).FEATURES)} features")

    def http_probe():
        test_port = 18099
        httpd = server.serve(test_port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{test_port}/api/bootstrap", timeout=8) as res:
                data = json.loads(res.read().decode("utf-8"))
            return f"HTTP {res.status} · {sum(len(s['features']) for s in data['sections'])} features"
        finally:
            httpd.shutdown()

    check("local server + API", http_probe)

    def tray_probe():
        from zyoon.tray import Tray

        return "module ok" if Tray({}) else "module ok"

    check("tray module", tray_probe)

    def browser_probe():
        return find_browser() or "none found (default browser will be used)"

    check("browser", browser_probe)
    check("port free", lambda: f"{config.PORT} available" if not port_in_use(config.PORT) else f"{config.PORT} busy (another copy is running)")

    header = f"Zyoon Optimizer {config.VERSION} self-test\n" + "=" * 42
    report = "\n".join([header] + lines + ["", "RESULT: " + ("PASS" if ok else "FAIL")])
    try:
        with open(os.path.join(config.LOG_DIR, "selftest.txt"), "w", encoding="utf-8") as fh:
            fh.write(report + "\n")
    except OSError:
        pass
    print(report)
    if config.IS_WINDOWS and not sys.stdout:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, report, "Zyoon self-test", 0x40 if ok else 0x10)
        except Exception:
            pass
    return 0 if ok else 1


def crash_report(exc: BaseException):
    """A --windowed exe has no console: keep the traceback on disk + show a box."""
    import traceback

    text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        with open(os.path.join(config.LOG_DIR, "crash.log"), "a", encoding="utf-8") as fh:
            fh.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n{text}\n")
    except OSError:
        pass
    if config.IS_WINDOWS:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None,
                f"Zyoon could not start.\n\n{exc}\n\nDetails: {config.LOG_DIR}\\crash.log",
                "Zyoon Optimizer", 0x10)
        except Exception:
            pass


# ────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Zyoon Optimizer")
    parser.add_argument("--port", type=int, default=config.PORT)
    parser.add_argument("--daemon", action="store_true", help="background only, no UI window")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-tray", action="store_true")
    parser.add_argument("--elevated", action="store_true")
    parser.add_argument("--selftest", action="store_true", help="verify the bundle and exit")
    args, _unknown = parser.parse_known_args()   # never die on a stray argument
    config.PORT = args.port

    stage("start", f"v{config.VERSION} frozen={is_frozen()} admin={config.is_admin()} "
                   f"argv={sys.argv[1:]}")

    if args.selftest:
        return sys.exit(run_selftest())

    # already running? just bring up the window
    if port_in_use(args.port):
        logbus.info("Zyoon is already running — opening the existing window", "app")
        stage("already-running", f"port {args.port}")
        if not args.daemon and not args.no_browser:
            open_ui_window(announce_failure=True)
        return

    # hand over to an elevated copy when launched from an explorer double-click
    if not args.daemon and config.IS_WINDOWS and not config.is_admin():
        result = ensure_admin()
        if result == "spawned":
            logbus.info("Elevation requested — the administrator copy takes over", "app")
            stage("handoff-elevated", "parent exits")
            return
        logbus.warn(f"Running without administrator rights ({result}) — tweaks will be limited", "app")
        stage("limited-mode", result)

    try:
        httpd = server.serve_async(args.port)
    except OSError as exc:
        stage("port-error", str(exc))
        raise
    logbus.ok(f"{config.APP_NAME} {config.VERSION} started · port {args.port}", "app")
    logbus.info(f"Mode: {config.runtime_mode()} · admin: {config.is_admin()} · frozen: {is_frozen()}", "app")
    stage("server-up", f"port {args.port} mode={config.runtime_mode()}")

    monitor.MONITOR.start()
    stage("daemon-started")

    if STORE.settings.get("timer_lock") and not STORE.settings.get("paused"):
        winapi.TIMER.lock(0.5)

    global TRAY
    if not args.no_tray and (STORE.settings.get("tray_daemon") or args.daemon):
        try:
            from zyoon.tray import Tray

            TRAY = Tray(tray_callbacks())
            TRAY.start()
            stage("tray-started", "ok" if TRAY.running else "unavailable")
        except Exception as exc:
            logbus.warn(f"Tray unavailable: {exc}", "tray")
            stage("tray-error", str(exc))

    if not args.daemon and not args.no_browser:
        threading.Timer(0.6, lambda: open_ui_window(announce_failure=True)).start()
    else:
        logbus.info("Daemon mode · guards running silently in the background", "daemon")
        stage("daemon-mode", "no window")

    if not STORE.settings.get("first_run_done"):
        STORE.patch_settings({"first_run_done": True})
        logbus.info("First run · Zyoon will create a restore point before its first tweak", "safety")

    stage("running")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        shutdown(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 — show it, never die silently
        crash_report(exc)
        raise
