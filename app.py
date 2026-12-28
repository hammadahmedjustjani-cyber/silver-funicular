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


# remembered before we silence anything: a --windowed exe arrives with sys.stdout None
_ORIG_STDOUT = sys.stdout


def no_console_output() -> bool:
    """True only for a double-clicked windowed build (no usable stdout at all)."""
    return _ORIG_STDOUT is None


def _fix_stdio() -> None:
    """A --windowed exe has no stdout/stderr. Without this every stray print()
    raises AttributeError and the app dies before it can show anything."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            try:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8", errors="ignore"))
            except OSError:
                pass


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _log_dir() -> str:
    """Log folder that works even if importing zyoon.config fails."""
    override = os.environ.get("ZYOON_DATA")
    if override:
        return os.path.join(override, "logs")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Zyoon", "logs")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), ".zyoon-data", "logs")


def _boot_log(line: str) -> None:
    try:
        os.makedirs(_log_dir(), exist_ok=True)
        with open(os.path.join(_log_dir(), "startup.log"), "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  boot  {line}\n")
    except OSError:
        pass


def _has_console() -> bool:
    if os.name != "nt":
        return sys.stdout is not None
    try:
        import ctypes

        return bool(ctypes.windll.kernel32.GetConsoleWindow())
    except Exception:  # noqa: BLE001
        return False


def _msgbox(text: str, title: str = "Zyoon Optimizer", flags: int = 0x10) -> None:
    """Show a dialog even in the windowed exe — silence is the worst outcome."""
    if os.name != "nt":
        print(f"{title}: {text}", flush=True)
        return
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text[:1800], title, flags)
    except Exception:  # noqa: BLE001
        pass


def _is_admin_early() -> bool:
    if os.name != "nt":
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def _early_elevate() -> None:
    """Ask for admin *before* the heavy imports: a crash inside an import would
    otherwise kill the app before the UAC prompt ever appears."""
    argv = sys.argv[1:]
    if os.name != "nt" or "--no-elevate" in argv or os.environ.get("ZYOON_ELEVATED") == "1":
        return
    if _is_admin_early() or any(f in argv for f in ("--daemon", "--selftest", "--diag",
                                                    "--ui-selftest", "--install", "--uninstall")):
        return
    flags = [a for a in argv if a not in ("--elevated",)]
    exe = sys.executable
    if _is_frozen():
        params = subprocess.list2cmdline(flags)
        workdir = os.path.dirname(os.path.abspath(exe))
    else:
        params = subprocess.list2cmdline([os.path.abspath(__file__)] + flags)
        workdir = os.path.dirname(os.path.abspath(__file__))
    os.environ["ZYOON_ELEVATED"] = "1"     # one prompt only, even if declined
    try:
        import ctypes

        _boot_log(f"elevate-request {exe} {params}")
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, workdir, 1)
        _boot_log(f"elevate-result {ret}")
        if ret > 32:
            raise SystemExit(0)            # the elevated copy takes over
        _boot_log("elevate-declined — continuing without admin rights")
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        _boot_log(f"elevate-error {exc}")


def _bundle_root() -> str:
    """Folder that holds the zyoon package (works frozen and from source)."""
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))


if _bundle_root() not in sys.path:
    sys.path.insert(0, _bundle_root())

_fix_stdio()
_boot_log(f"frozen={_is_frozen()} admin={_is_admin_early()} argv={sys.argv[1:]} exe={sys.executable}")
_early_elevate()

try:
    from zyoon import config, logbus, monitor, server, store, tools, winapi  # noqa: E402
except BaseException as _exc:  # noqa: BLE001 — an import error must never be silent
    import traceback as _tb

    _details = "".join(_tb.format_exception(type(_exc), _exc, _exc.__traceback__))
    _boot_log("IMPORT-FAILED " + _details.replace("\n", " | ")[:2000])
    try:
        with open(os.path.join(_log_dir(), "crash.log"), "a", encoding="utf-8") as _fh:
            _fh.write(f"\n=== import failure {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n{_details}\n")
    except OSError:
        pass
    _msgbox("Zyoon could not load its own modules, so it cannot start.\n\n"
            f"{type(_exc).__name__}: {_exc}\n\n"
            f"Full details: {os.path.join(_log_dir(), 'crash.log')}\n\n"
            "Please send this message to support.", "Zyoon Optimizer — startup error")
    raise SystemExit(1)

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


def ui_url(host: str = "127.0.0.1") -> str:
    """The address the GUI is served on — always the port we really bound."""
    port = getattr(server, "BOUND_PORT", 0) or config.PORT
    return f"http://{host}:{port}/"


def http_get(url: str, timeout: float = 3.0) -> tuple[int, str]:
    """GET that ignores the system proxy — an antivirus/proxy shim that intercepts
    localhost is exactly what turns the app window into an "HTTP ERROR" page."""
    import urllib.error
    import urllib.request

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=timeout) as res:
            return res.status, res.read(400).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(400).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return 0, f"{type(exc).__name__}: {exc}"


def zyoon_answers(port: int) -> bool:
    """True only when the thing on that port is really Zyoon (and healthy)."""
    import json as _json

    code, body = http_get(f"http://127.0.0.1:{port}/api/ping", timeout=2.5)
    if code == 200:
        try:
            data = _json.loads(body)
            if str(data.get("app", {}).get("name", "")).lower().startswith("zyoon"):
                return True
        except ValueError:
            pass
    # an older Zyoon build has no /api/ping — recognise it by its bootstrap header
    code, body = http_get(f"http://127.0.0.1:{port}/api/bootstrap", timeout=4)
    return code == 200 and "zyoon" in body.lower()


def find_free_port(start: int, tries: int = 25) -> int:
    for port in range(start + 1, start + 1 + tries):
        if not port_in_use(port):
            return port
    return start


def _launch_app_window(browser: str, url: str) -> bool:
    profile = os.path.join(config.DATA_DIR, "webview")
    args = [browser, f"--app={url}", "--window-size=1280,880",
            f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
            # a proxy / AV web-shield between the window and 127.0.0.1 is what
            # produces "HTTP ERROR 501" pages; this keeps the traffic strictly local
            "--no-proxy-server", "--proxy-bypass-list=*",
            "--disable-features=Translate,msEdgeSplitScreen,msEdgeSidebar",
            "--disable-extensions"]
    try:
        subprocess.Popen(args, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        stage("ui-window", f"{os.path.basename(browser)} {url}")
        return True
    except OSError as exc:
        stage("ui-window-failed", f"{exc}")
        return False


def _waited_for_hits(expect_hits: int, wait: float) -> bool:
    import time as _time

    deadline = _time.time() + wait
    while _time.time() < deadline:
        if server.hits() > expect_hits:
            return True
        _time.sleep(0.4)
    return False


def confirm_window(expect_hits: int, wait: float = 9.0) -> None:
    """If the opened window never talks to us, fall back once more and then show the
    address — the user must never be left with a dead "HTTP ERROR" page."""
    if _waited_for_hits(expect_hits, wait):
        stage("ui-window-confirmed", f"{server.hits() - expect_hits} request(s)")
        return

    # second chance: a plain browser tab, no dedicated profile, no app mode. Some
    # machines have an Edge/AV policy that breaks the app-mode profile.
    stage("ui-window-silent", "retrying with the default browser")
    logbus.warn("The app window did not reach Zyoon — retrying in the default browser", "ui")
    try:
        url = ui_url()
        if config.IS_WINDOWS and hasattr(os, "startfile"):
            os.startfile(url)  # type: ignore[attr-defined]
        else:
            webbrowser.open(url)
    except Exception as exc:  # noqa: BLE001
        stage("ui-retry-failed", f"{exc}")
    if _waited_for_hits(expect_hits, wait):
        stage("ui-window-confirmed", "default browser reached the server")
        return
    logbus.error("No window reached the local server — see the dialog for the address", "ui")
    _msgbox("Zyoon is running, but the window could not load.\n\n"
            f"Open this address in your browser:\n{ui_url()}\n\n"
            "If your browser shows an error, another program is blocking localhost — "
            "the tray icon (next to the clock) can open the window again.\n\n"
            f"Logs: {config.LOG_DIR}", "Zyoon Optimizer", 0x30)


def open_ui_window(announce_failure: bool = False) -> bool:
    """Opens the GUI. Verifies the server first, then proves the window reached it."""
    code, body = http_get(ui_url() + "api/bootstrap")
    expect = server.hits()
    if code != 200:
        stage("ui-selfcheck-failed", f"HTTP {code} {body[:120]}")
        logbus.error(f"Local server did not answer (HTTP {code}): {body[:160]}", "ui")
    browser = find_browser()
    if browser and _launch_app_window(browser, ui_url()):
        threading.Thread(target=confirm_window, args=(expect,), daemon=True).start()
        return True
    # no Chromium browser found — hand it to the default browser
    for host in ("127.0.0.1", "localhost"):
        url = ui_url(host)
        try:
            if config.IS_WINDOWS and hasattr(os, "startfile"):
                os.startfile(url)  # type: ignore[attr-defined]
            else:
                webbrowser.open(url)
            stage("ui-browser-default", url)
            threading.Thread(target=confirm_window, args=(expect,), daemon=True).start()
            return True
        except Exception as exc:  # noqa: BLE001
            stage("ui-open-failed", f"{host}: {exc}")
    if announce_failure and config.IS_WINDOWS:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None,
                "Zyoon is running in the background, but no browser could be opened.\n\n"
                f"Open this address manually:\n{ui_url()}\n\nThe tray icon is next to the clock.",
                "Zyoon Optimizer", 0x40)
        except Exception:
            pass
    return False


# ────────────────────────────────────────────────────────────────────────────
# elevation — must pass the *exe* its own flags, never a script path
# ────────────────────────────────────────────────────────────────────────────
def elevation_target() -> tuple[str, str, str]:
    """The exact (exe, params, workdir) the UAC prompt will launch.

    Inside the one-file exe the script is a throw-away file in %TEMP%\_MEI…, so we
    must re-run the exe itself with nothing but flags — passing the temp script path
    makes the elevated copy die inside argparse, which is what used to happen.
    """
    flags = [a for a in sys.argv[1:] if a not in ("--elevated", "--selftest")]
    exe = sys.executable
    if is_frozen():
        params = subprocess.list2cmdline(flags)
        workdir = os.path.dirname(os.path.abspath(exe))
    else:
        params = subprocess.list2cmdline([os.path.abspath(__file__)] + flags)
        workdir = config.ROOT
    return exe, params, workdir


def ensure_admin() -> str:
    """Returns 'already' | 'spawned' | 'declined' | 'failed'."""
    if not config.IS_WINDOWS or config.is_admin():
        return "already"
    if os.environ.get("ZYOON_ELEVATED") == "1":
        return "declined"
    try:
        import ctypes

        exe, params, workdir = elevation_target()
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
    import traceback
    import urllib.error
    import urllib.request

    lines: list[str] = []
    ok = True
    header = f"Zyoon Optimizer {config.VERSION} self-test"
    live_path = os.path.join(config.LOG_DIR, "selftest.txt")

    try:
        with open(live_path, "w", encoding="utf-8") as fh:
            fh.write(f"Zyoon Optimizer {config.VERSION} self-test\n{'=' * 42}\n")
    except OSError:
        pass

    def emit(line: str) -> None:
        """Record a line and flush it to disk right away: if a Windows call freezes
        the machine we still know exactly which check was running."""
        lines.append(line)
        try:
            print(line, flush=True)
        except Exception:
            pass
        try:
            with open(live_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
                fh.flush()
        except OSError:
            pass

    def short(value, limit: int = 90) -> str:
        text = str(value).replace("\n", " ")
        return text[:limit] + ("…" if len(text) > limit else "")

    def probe(label, fn, hard: bool = True, limit: float = 25.0):
        """Run one check in its own thread so a Windows driver/WMI call can never
        freeze the whole self-test — a hang is reported like any other failure."""
        nonlocal ok
        box: dict = {}

        def runner():
            try:
                box["value"] = fn()
            except BaseException as exc:  # noqa: BLE001
                box["error"] = exc
                box["trace"] = traceback.format_exc()

        worker = threading.Thread(target=runner, name=f"probe:{label}", daemon=True)
        worker.start()
        worker.join(limit)
        if worker.is_alive():
            note = f"timed out after {limit:.0f}s (hung call)"
            if hard:
                ok = False
                emit(f"[FAIL] {label}: {note}")
            else:
                emit(f"[warn] {label}: {note}")
            return
        if "error" not in box:
            emit(f"[ OK ] {label}: {short(box.get('value'))}")
            return
        exc = box["error"]
        if hard:
            ok = False
            where = short((box.get("trace") or "").strip().splitlines()[-2], 120)
            emit(f"[FAIL] {label}: {type(exc).__name__}: {exc} @ {where}")
        else:
            emit(f"[warn] {label}: {type(exc).__name__}: {exc}")

    print(f"{header}\n{'=' * 42}", flush=True)
    try:
        with open(live_path, "w", encoding="utf-8") as fh:
            fh.write(f"{header}\n{'=' * 42}\n")
    except OSError:
        pass

    probe("version", lambda: config.VERSION)
    probe("frozen exe", is_frozen, hard=False)
    probe("administrator", config.is_admin, hard=False)

    def data_dir_probe():
        probe_file = os.path.join(config.DATA_DIR, ".write-test")
        with open(probe_file, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe_file)
        return config.DATA_DIR

    probe("data dir", data_dir_probe)
    probe("ui folder", lambda: config.UI_DIR)
    for ui_file in ("index.html", "app.css", "app.js", "assets/zyoon.ico"):
        probe(f"ui/{ui_file}",
              lambda n=ui_file: os.path.getsize(os.path.join(config.UI_DIR, n)))

    # ── backend pieces one by one, so a 500 can always be traced ──────────
    from zyoon import autostart as autostart_mod
    from zyoon import catalog as catalog_mod
    from zyoon import cleaner as cleaner_mod
    from zyoon import games as games_mod
    from zyoon import jobs as jobs_mod
    from zyoon import logbus as logbus_mod
    from zyoon import sysinfo as sysinfo_mod

    probe("catalog", lambda: f"{len(catalog_mod.FEATURES)} features")
    probe("logbus", lambda: f"{len(logbus_mod.tail(5))} entries")
    probe("monitor snapshot", lambda: monitor.MONITOR.snapshot()["timer_ms"], limit=10)
    probe("system inventory", lambda: sysinfo_mod.inventory(force=True)["cpu"], limit=12)
    probe("game scan", lambda: f"{len(games_mod.discover(force=True))} games", limit=15, hard=False)
    probe("running processes", lambda: f"{len(games_mod.running_processes(force=True))} processes", limit=15)
    probe("auto-start status", lambda: autostart_mod.status()["state"], limit=12)
    probe("disk space", lambda: cleaner_mod.free_space(), limit=8)
    probe("junk scan", lambda: cleaner_mod.scan(["temp"])["total_mb"], limit=20, hard=False)
    probe("insights", lambda: f"{len(server.insights())} items", limit=12)
    probe("bootstrap payload", lambda: f"{len(json.dumps(server.bootstrap(), default=str))} bytes", limit=20)
    probe("jobs", lambda: f"{len(jobs_mod.recent(3))} recent", limit=8)

    def http_probe():
        test_port = 18099
        httpd = server.serve(test_port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{test_port}/api/bootstrap", timeout=10) as res:
                    data = json.loads(res.read().decode("utf-8"))
                return f"HTTP {res.status} · {sum(len(s['features']) for s in data['sections'])} features"
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", "replace")[:400]
                raise RuntimeError(f"HTTP {exc.code} → {body}") from None
        finally:
            httpd.shutdown()

    probe("local server + API", http_probe, limit=25)

    def page_probe():
        """The window loads "/" — if only the API works the user sees a blank page."""
        import urllib.request

        test_port = 18097
        httpd = server.serve(test_port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            def fetch(path):
                with opener.open(f"http://127.0.0.1:{test_port}{path}", timeout=8) as res:
                    return res.status, res.read()

            code, page = fetch("/")
            cc, css = fetch("/app.css")
            jc, js = fetch("/app.js")
            text = page.decode("utf-8", "replace").lower()
            assert code == cc == jc == 200, f"HTTP {code}/{cc}/{jc}"
            assert "zyoon" in text, "the served page does not mention Zyoon"
            assert "gui files not found" not in text, "the window would show the fallback page"
            assert len(page) > 6000, f"page is only {len(page)} bytes"
            assert len(css) > 5000 and len(js) > 20000, f"css {len(css)} js {len(js)}"
            return (f"page {len(page)} B · css {len(css)} B · js {len(js)} B "
                    f"from {os.path.basename(server.ui_root())}")
        finally:
            httpd.shutdown()
            httpd.server_close()

    probe("gui page", page_probe, limit=25)

    def desktop_probe():
        """The desktop UI must at least import cleanly (Tk itself is tested by --ui-selftest)."""
        from zyoon import desktop as desktop_mod

        views = 1 + len(desktop_mod.config_sections()) + 4
        return f"{views} screens ready · tkinter import ok"

    probe("desktop ui", desktop_probe, hard=config.IS_WINDOWS, limit=25)

    def installer_probe():
        from zyoon import installer as installer_mod

        info = installer_mod.summary()
        return f"installed={info['installed']} · {os.path.basename(info['root'])}"

    probe("installer", installer_probe, limit=15)

    def verbs_probe():
        """Chromium/AV shims probe with HEAD and other verbs — a 501 there is shown to
        the user as a blank "HTTP ERROR 501" page instead of the app."""
        import http.client

        test_port = 18098
        httpd = server.serve(test_port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            seen = {}
            for verb in ("HEAD", "OPTIONS", "PUT"):
                conn = http.client.HTTPConnection("127.0.0.1", test_port, timeout=6)
                conn.request(verb, "/")
                res = conn.getresponse()
                res.read()
                seen[verb] = res.status
                conn.close()
            assert seen["HEAD"] == 200, seen
            assert 501 not in seen.values(), seen
            assert zyoon_answers(test_port), "self-identification failed"
            return " · ".join(f"{k} {v}" for k, v in seen.items())
        finally:
            httpd.shutdown()
            httpd.server_close()

    probe("http verbs", verbs_probe, limit=25)

    def tray_probe():
        from zyoon.tray import Tray

        return "module ok" if Tray({}) else "module ok"

    probe("tray module", tray_probe, limit=10)
    def elevation_probe():
        exe, params, workdir = elevation_target()
        if is_frozen():
            assert ".py" not in params.lower(), f"elevated copy would re-run a script: {params}"
            base = os.path.basename(exe).lower()
            assert base.startswith("zyoon") and base.endswith(".exe"), f"unexpected launcher: {exe}"
        return f"{os.path.basename(exe)} {params or '(no flags)'}".strip()

    probe("elevation command", elevation_probe, hard=is_frozen(), limit=10)
    probe("browser", lambda: find_browser() or "none found (default browser)", hard=False)
    probe("port free", lambda: f"{config.PORT} available" if not port_in_use(config.PORT)
          else f"{config.PORT} busy (another copy is running)", hard=False)

    verdict = "PASS" if ok else "FAIL"
    report = "\n".join([header, "=" * 42] + lines + ["", "RESULT: " + verdict])
    try:
        with open(live_path, "w", encoding="utf-8") as fh:
            fh.write(report + "\n")
    except OSError:
        pass
    print(f"\nRESULT: {verdict}", flush=True)
    # Only a double-clicked *windowed* exe needs a dialog — never block scripted runs.
    if no_console_output() and not os.environ.get("ZYOON_SILENT_DIALOGS"):
        _msgbox(report, "Zyoon self-test", 0x40 if ok else 0x10)
    # Leave immediately: a stuck probe thread (WMI / driver query) must never keep
    # the frozen exe alive after the report has been written.
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(0 if ok else 1)
    return 0 if ok else 1


INSTANCE_LOCK = None


def _take_instance_lock() -> bool:
    """One Zyoon window per user — a second double-click just says where it is."""
    global INSTANCE_LOCK
    lock_port = (config.PORT + 7) % 65000
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        sock.bind(("127.0.0.1", lock_port))
        sock.listen(1)
        INSTANCE_LOCK = sock
        return True
    except OSError:
        return False


def run_desktop(args) -> int:
    """Default launch: a real native window (tkinter), tray icon, background guards."""
    stage("desktop", f"v{config.VERSION} admin={config.is_admin()}")
    if not _take_instance_lock():
        logbus.info("Zyoon is already running — look for the tray icon", "app")
        _msgbox("Zyoon already running hai.\n\n"
                "Tray icon (clock ke paas) par double-click karein window kholne ke liye.",
                "Zyoon Optimizer", 0x40)
        return 0

    try:
        from zyoon import desktop  # imported late: tkinter must never break --selftest
    except Exception as exc:  # noqa: BLE001
        stage("desktop-import-failed", str(exc))
        _msgbox("Desktop UI load nahi hui.\n\n"
                f"{type(exc).__name__}: {exc}\n\n"
                "Aap --web flag ke sath browser UI chala sakte hain:\n"
                f"  {os.path.basename(sys.executable)} --web",
                "Zyoon Optimizer — startup error")
        return 1

    monitor.MONITOR.start()
    stage("daemon-started", "desktop")
    if STORE.settings.get("timer_lock") and not STORE.settings.get("paused"):
        try:
            winapi.TIMER.lock(0.5)
        except Exception:  # noqa: BLE001
            pass
    if not STORE.settings.get("first_run_done"):
        STORE.patch_settings({"first_run_done": True})
        logbus.info("First run · a restore point is created before the first tweak", "safety")

    start = "overview"
    if STORE.settings.get("start_minimized") and STORE.settings.get("tray_daemon"):
        start = "overview"
    try:
        code = desktop.launch(start_section=start, with_tray=not args.no_tray)
    except Exception as exc:  # noqa: BLE001
        crash_report(exc)
        return 1
    stage("desktop-closed", str(code))
    return code


def run_ui_selftest() -> int:
    """`Zyoon.exe --ui-selftest` — builds every screen once (used by CI)."""
    print(f"{config.APP_NAME} {config.VERSION} desktop self-test", flush=True)
    try:
        from zyoon import desktop
    except Exception as exc:  # noqa: BLE001
        import traceback

        print(f"[FAIL] desktop import: {type(exc).__name__}: {exc}", flush=True)
        try:
            with open(os.path.join(config.LOG_DIR, "ui-selftest.txt"), "w",
                      encoding="utf-8") as fh:
                fh.write("desktop import failed\n" + traceback.format_exc() + "\nRESULT: FAIL\n")
        except OSError:
            pass
        return 1
    code = desktop.ui_selftest(verbose=True)
    if code != 0 and no_console_output() and not os.environ.get("ZYOON_SILENT_DIALOGS"):
        _msgbox("Desktop self-test failed — details in ui-selftest.txt",
                "Zyoon desktop self-test", 0x10)
    return code


def run_install() -> int:
    """`Zyoon.exe --install` — copy into the user profile, shortcuts, Apps entry."""
    import threading

    from zyoon import installer

    holder: dict = {}

    def work() -> None:
        holder["result"] = installer.install(
            desktop=True, start_menu=True, autostart=bool(STORE.settings.get("autostart")))

    worker = threading.Thread(target=work, name="zyoon-install", daemon=True)
    worker.start()
    worker.join(150)
    if worker.is_alive():
        done = [e.get("msg", "") for e in logbus.tail(40) if e.get("cat") == "install"]
        report = "install timed out after 150s\n" + "\n".join(f"· {m}" for m in done)
        print(report, flush=True)
        stage("install-timeout", report.replace("\n", " | ")[:400])
        if no_console_output() and not os.environ.get("ZYOON_SILENT_DIALOGS"):
            _msgbox(report, "Zyoon Optimizer — install", 0x10)
        return 1

    result = holder.get("result", {"ok": False, "error": "install did not return a result",
                                   "steps": []})
    lines = [f"Installed: {'yes' if result.get('ok') else 'no'}",
             f"Folder: {result.get('root', installer.install_root())}"]
    lines += [f"· {step}" for step in result.get("steps", [])]
    if result.get("error"):
        lines.append(f"Error: {result['error']}")
    report = "\n".join(lines)
    print(report, flush=True)
    stage("install", report.replace("\n", " | ")[:400])
    if no_console_output() and not os.environ.get("ZYOON_SILENT_DIALOGS"):
        _msgbox(report + "\n\nDesktop shortcut se Zyoon khul jayegi.",
                "Zyoon Optimizer — install", 0x40 if result.get("ok") else 0x10)
    return 0 if result.get("ok") else 1


def run_uninstall() -> int:
    """`Zyoon.exe --uninstall` — remove shortcuts, Apps entry and the program folder."""
    from zyoon import installer

    result = installer.uninstall(keep_files=False)
    report = "Uninstalled.\n" + "\n".join(f"· {s}" for s in result.get("steps", []))
    print(report, flush=True)
    stage("uninstall", report.replace("\n", " | ")[:400])
    if no_console_output() and not os.environ.get("ZYOON_SILENT_DIALOGS"):
        _msgbox(report, "Zyoon Optimizer — uninstall", 0x40)
    return 0


def run_diag() -> int:
    """`Zyoon.exe --diag` — one screen that answers "why does the window not load?"."""
    import platform
    import subprocess

    lines = [f"Zyoon {config.VERSION} connection report", "=" * 46,
             f"time       : {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"windows    : {platform.platform()}",
             f"frozen exe : {is_frozen()}",
             f"admin      : {config.is_admin()}",
             f"data dir   : {config.DATA_DIR}",
             f"ui folder  : {server.ui_root()}  (index.html: "
             f"{os.path.isfile(os.path.join(server.ui_root(), 'index.html'))})",
             f"host/port  : {config.HOST}:{config.PORT}",
             f"url        : {ui_url()}",
             f"browser    : {find_browser() or 'none found — default browser used'}",
             f"port busy  : {port_in_use(config.PORT)}"]

    if config.IS_WINDOWS:
        try:
            lines.append("system proxy: " + str(urllib_proxies()))
        except Exception as exc:  # noqa: BLE001
            lines.append(f"system proxy: unknown ({exc})")
        try:
            net = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                                 timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            hits = [ln.strip() for ln in net.stdout.splitlines() if f":{config.PORT}" in ln]
            lines.append("listener    : " + ("; ".join(hits[:4]) if hits else "nothing on that port"))
        except Exception as exc:  # noqa: BLE001
            lines.append(f"listener    : netstat failed ({exc})")

    try:
        for cand in server.ui_candidates():
            lines.append(f"ui candidate: {cand}  index={os.path.isfile(os.path.join(cand, 'index.html'))}")
    except Exception:  # noqa: BLE001
        pass

    if port_in_use(config.PORT):
        page_code, page_body = http_get(ui_url())
        lines.append(f"GET /              → HTTP {page_code} ({len(page_body)} bytes)")
        if page_code == 200 and "not found" in page_body.lower():
            lines.append("  !! the server has no GUI files — use the folder build")
        code, body = http_get(ui_url() + "api/bootstrap")
        lines.append(f"GET /api/bootstrap → HTTP {code}")
        lines.append(f"answers as Zyoon   → {zyoon_answers(config.PORT)}")
        if code != 200:
            lines.append(f"body: {str(body)[:300]}")
        code2, _ = http_get(ui_url() + "api/state")
        lines.append(f"GET /api/state     → HTTP {code2}")
    else:
        lines.append("Zyoon is not running right now — start Zyoon.exe, then run --diag again")

    try:
        log_tail = logbus.tail(12)
    except Exception:  # noqa: BLE001
        log_tail = []
    if log_tail:
        lines.append("")
        lines.append("last log lines:")
        for entry in log_tail:
            text = entry.get("text") if isinstance(entry, dict) else str(entry)
            lines.append("  " + str(text)[:160])

    report = "\n".join(lines)
    print(report, flush=True)
    try:
        with open(os.path.join(config.LOG_DIR, "diag.txt"), "w", encoding="utf-8") as fh:
            fh.write(report + "\n")
    except OSError:
        pass
    if no_console_output() and not os.environ.get("ZYOON_SILENT_DIALOGS"):
        _msgbox(report, "Zyoon connection report", 0x40)
    return 0


def urllib_proxies() -> dict:
    import urllib.request

    return urllib.request.getproxies()


def crash_report(exc: BaseException):
    """A --windowed exe has no console: keep the traceback on disk + show a box."""
    import traceback

    text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    log_dir = globals().get("config").LOG_DIR if "config" in globals() else _log_dir()
    try:
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "crash.log"), "a", encoding="utf-8") as fh:
            fh.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n{text}\n")
    except OSError:
        pass
    _msgbox(f"Zyoon could not start.\n\n{type(exc).__name__}: {exc}\n\n"
            f"Details: {log_dir}\\crash.log\n\nPlease send this message to support.",
            "Zyoon Optimizer — startup error")


# ────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Zyoon Optimizer")
    parser.add_argument("--port", type=int, default=config.PORT)
    parser.add_argument("--daemon", action="store_true", help="background only, no UI window")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-tray", action="store_true")
    parser.add_argument("--elevated", action="store_true")
    parser.add_argument("--selftest", action="store_true", help="verify the bundle and exit")
    parser.add_argument("--ui-selftest", dest="ui_selftest", action="store_true",
                        help="build every window/screen once and exit")
    parser.add_argument("--diag", action="store_true", help="write a connection report and exit")
    parser.add_argument("--web", action="store_true", help="use the old browser window instead of the desktop UI")
    parser.add_argument("--install", action="store_true", help="install Zyoon into this user profile and exit")
    parser.add_argument("--uninstall", action="store_true", help="remove Zyoon from this user profile and exit")
    parser.add_argument("--no-elevate", dest="no_elevate", action="store_true")
    parser.add_argument("--ui-screenshot", dest="ui_screenshot", default="",
                        help="save the window to a .bmp and exit (CI)")
    parser.add_argument("--ui-view", dest="ui_view", default="overview",
                        help="which screen to capture with --ui-screenshot")
    parser.add_argument("--register-autostart", dest="register_autostart", action="store_true")
    parser.add_argument("--remove-autostart", dest="remove_autostart", action="store_true")
    args, _unknown = parser.parse_known_args()   # never die on a stray argument
    config.PORT = args.port

    stage("start", f"v{config.VERSION} frozen={is_frozen()} admin={config.is_admin()} "
                   f"argv={sys.argv[1:]}")

    if args.selftest:
        return sys.exit(run_selftest())

    if getattr(args, "ui_selftest", False):
        return sys.exit(run_ui_selftest())

    if args.diag:
        return sys.exit(run_diag())

    if getattr(args, "ui_screenshot", ""):
        from zyoon import desktop as desktop_mod

        return sys.exit(desktop_mod.screenshot(args.ui_screenshot, view=args.ui_view))

    if getattr(args, "register_autostart", False):
        from zyoon import autostart

        res = autostart.install()
        STORE.patch_settings({"autostart": bool(res.get("ok"))})
        print(f"auto-start: {res}", flush=True)
        return sys.exit(0 if res.get("ok") else 1)

    if getattr(args, "remove_autostart", False):
        from zyoon import autostart

        autostart.remove()
        STORE.patch_settings({"autostart": False})
        print("auto-start removed", flush=True)
        return sys.exit(0)

    if getattr(args, "install", False):
        return sys.exit(run_install())

    if getattr(args, "uninstall", False):
        return sys.exit(run_uninstall())

    # ── the normal path: the real desktop window (no browser) ─────────────
    if not args.web:
        return run_desktop(args)

    # something already on the port?
    if port_in_use(args.port):
        if zyoon_answers(args.port):
            logbus.info("Zyoon is already running — opening the existing window", "app")
            stage("already-running", f"port {args.port}")
            config.PORT = args.port
            server.BOUND_PORT = args.port
            if not args.daemon and not args.no_browser:
                open_ui_window(announce_failure=True)
            return
        # a foreign program (or a half-dead leftover) owns this port: it would answer
        # the app window with someone else's page — move to a port of our own
        spare = find_free_port(args.port)
        stage("port-foreign", f"port {args.port} is not Zyoon → using {spare}")
        logbus.warn(f"Port {args.port} is used by another program — Zyoon switched to {spare}", "app")
        args.port = spare
        config.PORT = spare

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
    config.PORT = getattr(server, "BOUND_PORT", 0) or args.port
    logbus.ok(f"{config.APP_NAME} {config.VERSION} started · {ui_url()}", "app")
    code, body = http_get(ui_url() + "api/bootstrap")
    stage("selfcheck", f"HTTP {code} ({(body[:90] if isinstance(body, str) else '')})")
    if code != 200:
        logbus.error(f"Local server self-check failed: HTTP {code} {str(body)[:160]}", "app")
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
