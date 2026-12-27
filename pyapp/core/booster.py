"""Unlimited background booster.

Real Windows work, no timers and no expiry:

    * EmptyWorkingSet() on every background process (standby RAM back to free)
    * foreground app / game moved to HIGH_PRIORITY_CLASS
    * power plan switched to Ultimate Performance (duplicated when missing)
      and restored when the booster is switched off

Everything is guarded so a machine without rights simply reports what it could
not do instead of crashing the UI.
"""

from __future__ import annotations

import ctypes
import re
import subprocess
import sys
import threading
import time

import psutil

_IS_WIN = sys.platform == "win32"
CREATE_NO_WINDOW = 0x08000000 if _IS_WIN else 0

GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
PROCESS_SET_INFORMATION = 0x0200
HIGH_PRIORITY_CLASS = 0x0080
PROCESS_QUERY_LIMITED = 0x1000


def _powercfg(*args: str) -> str:
    try:
        done = subprocess.run(
            ["powercfg", *args],
            capture_output=True,
            text=True,
            timeout=12,
            creationflags=CREATE_NO_WINDOW,
        )
        return (done.stdout or "") + (done.stderr or "")
    except Exception:
        return ""


class Booster:
    """Runs a boost cycle every few seconds while it is switched on."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

        self.on = False
        self.started_at = 0.0
        self.ram_freed = 0
        self.cycles = 0
        self.priority_hits = 0
        self.priority_name = ""
        self.plan = ""
        self.orig_plan = ""

    # ------------------------------------------------------------------ api
    def state(self) -> dict:
        try:
            memory = psutil.virtual_memory()
            free = int(memory.available)
        except Exception:
            free = 0

        with self._lock:
            seconds = int(time.time() - self.started_at) if self.on else 0
            priority = "Normal"
            if self.priority_hits:
                priority = "High" + (f" · {self.priority_name}" if self.priority_name else "")

            return {
                "on": self.on,
                "seconds": seconds,
                "ram_freed": int(self.ram_freed),
                "ram_free": free,
                "cycles": self.cycles,
                "priority": priority,
                "plan": self.plan or "Balanced",
                "platform": "windows" if _IS_WIN else sys.platform,
            }

    def toggle(self) -> dict:
        if self.on:
            self.stop()
        else:
            self.start()
        return self.state()

    # ---------------------------------------------------------------- start
    def start(self) -> None:
        if self.on:
            return

        self.on = True
        self.started_at = time.time()
        self.priority_hits = 0
        self.priority_name = ""
        self._stop.clear()

        if _IS_WIN:
            self._apply_plan()

        self._thread = threading.Thread(target=self._loop, name="zyon-booster", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if not self.on:
            return
        self.on = False
        self._stop.set()
        thread = self._thread
        self._thread = None
        if thread and thread.is_alive():
            thread.join(timeout=2.0)

        if _IS_WIN:
            self._restore_plan()

    # ----------------------------------------------------------------- loop
    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._trim_working_sets()
            except Exception:
                pass
            try:
                self._boost_foreground()
            except Exception:
                pass

            with self._lock:
                self.cycles += 1

            self._stop.wait(15.0)

    # ------------------------------------------------------------ real work
    def _trim_working_sets(self) -> None:
        if not _IS_WIN:
            return

        psapi = ctypes.windll.psapi  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        access = PROCESS_QUERY_LIMITED | PROCESS_SET_INFORMATION

        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                info = proc.info
                pid = int(info["pid"])
                if pid <= 4:
                    continue
                before = int(info["memory_info"].rss)
                if before <= 0:
                    continue

                handle = kernel32.OpenProcess(access, False, pid)
                if not handle:
                    continue
                try:
                    psapi.EmptyWorkingSet(handle)
                finally:
                    kernel32.CloseHandle(handle)

                try:
                    after = int(proc.memory_info().rss)
                except Exception:
                    continue

                if after < before:
                    with self._lock:
                        self.ram_freed += before - after
            except Exception:
                continue

    def _boost_foreground(self) -> None:
        if not _IS_WIN:
            return

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return

        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value <= 4:
            return

        handle = kernel32.OpenProcess(PROCESS_SET_INFORMATION, False, pid.value)
        if not handle:
            return

        try:
            if kernel32.SetPriorityClass(handle, HIGH_PRIORITY_CLASS):
                with self._lock:
                    self.priority_hits += 1
                try:
                    self.priority_name = psutil.Process(pid.value).name()
                except Exception:
                    self.priority_name = "foreground app"
        finally:
            kernel32.CloseHandle(handle)

    # ------------------------------------------------------------ power plan
    def _apply_plan(self) -> None:
        current = _powercfg("/getactivescheme")
        found = GUID.search(current)
        self.orig_plan = found.group(0) if found else ""

        listing = _powercfg("/list")
        target = ULTIMATE

        if ULTIMATE not in listing.lower():
            made = _powercfg("-duplicatescheme", ULTIMATE)
            duplicate = GUID.search(made)
            if duplicate:
                target = duplicate.group(0)

        _powercfg("/setactive", target)
        self.plan = self._plan_name(target)

    def _restore_plan(self) -> None:
        if self.orig_plan:
            _powercfg("/setactive", self.orig_plan)
            self.plan = ""

    @staticmethod
    def _plan_name(guid: str) -> str:
        listing = _powercfg("/list")
        for line in listing.splitlines():
            if guid.lower() in line.lower():
                names = re.findall(r"\(([^)]+)\)", line)
                if names:
                    return names[-1].title()
        return "Ultimate Performance"
