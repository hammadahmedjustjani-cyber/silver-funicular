#!/usr/bin/env python3
"""Zyoon Optimizer — launcher.

  python app.py                 open the GUI in an app window
  python app.py --daemon        background daemon only (used by the scheduler)
  python app.py --no-browser    serve the UI without opening a window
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from zyoon import config, logbus, monitor, server, store, sysinfo, tools, winapi  # noqa: E402

STORE = store.STORE
TRAY = None


# ────────────────────────────────────────────────────────────────────────────
def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def find_browser() -> str | None:
    if not config.IS_WINDOWS:
        return None
    candidates = [
        os.path.join(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                     r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     r"Google\Chrome\Application\chrome.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""),
                     r"Google\Chrome\Application\chrome.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""),
                     r"Microsoft\Edge\Application\msedge.exe"),
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


def open_ui_window():
    url = f"http://127.0.0.1:{config.PORT}/"
    browser = find_browser()
    if browser:
        profile = os.path.join(config.DATA_DIR, "webview")
        try:
            subprocess.Popen([
                browser, f"--app={url}", "--window-size=1280,860",
                f"--user-data-dir={profile}", "--no-first-run",
                "--no-default-browser-check", "--disable-features=Translate,msEdgeSplitScreen",
            ], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return True
        except OSError:
            pass
    webbrowser.open(url)
    return False


def ensure_admin() -> bool:
    """Re-launch elevated once (only for the interactive UI launch)."""
    if not config.IS_WINDOWS or config.is_admin():
        return True
    if os.environ.get("ZYOON_ELEVATED") == "1":
        return False
    try:
        import ctypes

        params = " ".join([f'"{os.path.abspath(__file__)}"'] + [a for a in sys.argv[1:] if a != "--elevated"])
        os.environ["ZYOON_ELEVATED"] = "1"
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, config.ROOT, 1)
        return ret > 32
    except Exception:
        return False


def tray_callbacks() -> dict:
    def boost():
        job = tools.run_tool("boost_now")
        if TRAY:
            TRAY.notify("Zyoon", "Boost running — trimming memory")

    def game_mode():
        cur = not monitor.MONITOR.game_mode
        if cur:
            monitor.MONITOR._enter_game_mode({"label": "Manual game mode", "pid": 0})  # noqa: SLF001
        else:
            monitor.MONITOR._leave_game_mode()  # noqa: SLF001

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
        open_ui_window()

    def logs():
        open_ui_window()

    def exit_app():
        shutdown(0)

    return {"boost": boost, "game_mode": game_mode, "flush_network": flush_network,
            "pause": pause, "open": open_ui, "logs": logs, "exit": exit_app}


def shutdown(code: int = 0):
    global TRAY
    logbus.info("Zyoon shutting down", "app")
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


# ────────────────────────────────────────────────────────────────────────────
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


def main():
    parser = argparse.ArgumentParser(description="Zyoon Optimizer")
    parser.add_argument("--port", type=int, default=config.PORT)
    parser.add_argument("--daemon", action="store_true", help="background only, no UI window")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--elevated", action="store_true")
    parser.add_argument("--no-tray", action="store_true")
    args = parser.parse_args()
    config.PORT = args.port

    # Interactive launch on a non-elevated Windows session: hand over to an
    # elevated copy and exit, so the daemon that keeps the port is the admin one.
    if not args.daemon and config.IS_WINDOWS and not config.is_admin():
        if ensure_admin():
            return

    if port_in_use(args.port):
        logbus.info("Zyoon is already running — opening the existing window", "app")
        if not args.daemon:
            open_ui_window()
        return

    httpd = server.serve_async(args.port)
    logbus.ok(f"{config.APP_NAME} {config.VERSION} started · port {args.port}", "app")
    logbus.info(f"Mode: {config.runtime_mode()} · admin: {config.is_admin()}", "app")

    monitor.MONITOR.start()

    if STORE.settings.get("timer_lock") and not STORE.settings.get("paused"):
        winapi.TIMER.lock(0.5)

    global TRAY
    if not args.no_tray and (STORE.settings.get("tray_daemon") or args.daemon):
        try:
            from zyoon.tray import Tray

            TRAY = Tray(tray_callbacks())
            TRAY.start()
        except Exception as exc:
            logbus.warn(f"Tray unavailable: {exc}", "tray")

    if not args.daemon and not args.no_browser:
        threading.Timer(0.7, open_ui_window).start()
        logbus.info("UI window opened", "app")
    else:
        logbus.info("Daemon mode · guards running silently in the background", "daemon")

    if not STORE.settings.get("first_run_done"):
        STORE.patch_settings({"first_run_done": True})
        logbus.info("First run · Zyoon will create a restore point before its first tweak", "safety")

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
