#!/usr/bin/env python3
"""Zyon PC Optimizer - Windows desktop app.

    python                 version  : 3.3 (pywebview build)
    window                 : frameless, 1180 x 720, hides to the system tray
    frontend               : web/index.html + web/style.css + web/app.js (canvas)
    system layer           : psutil + ctypes (EmptyWorkingSet / priority) +
                             powercfg + pnputil through PowerShell

Run:
    pip install -r requirements.txt
    python main.py            (add --debug for the webview inspector)

Build a single EXE:
    pyinstaller --noconfirm --onefile --windowed --name ZyonPCOptimizer ^
        --add-data "web;web" --add-data "ps;ps" main.py

Created by Hammad. Free for everyone.
"""

from __future__ import annotations

import os
import pathlib
import sys
import threading
import time

BASE_DIR = pathlib.Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import webview  # noqa: E402  (needs the path fix above when frozen)

from core import sysinfo, tray  # noqa: E402
from core.booster import Booster  # noqa: E402
from core.drivers import DriverService  # noqa: E402

APP_NAME = "Zyon PC Optimizer"
APP_VERSION = "3.3"


def resource_path(relative: str) -> pathlib.Path:
    """Works both from source and from a PyInstaller one-file build."""
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return pathlib.Path(frozen_root) / relative
    return BASE_DIR / relative


class Api:
    """Everything the webview can call. Keep it small and predictable."""

    def __init__(self) -> None:
        self.window = None
        self.icon = None
        self.booster = Booster()
        self.drivers = DriverService(resource_path(os.path.join("ps", "drivers.ps1")))
        self._quitting = False

    # ------------------------------------------------------------- system
    def stats(self) -> dict:
        return sysinfo.collect()

    # ------------------------------------------------------------ booster
    def booster_state(self) -> dict:
        return self.booster.state()

    def booster_toggle(self) -> dict:
        state = self.booster.toggle()
        self._refresh_tray_title(state)
        return state

    # ------------------------------------------------------------ drivers
    def drivers_state(self) -> dict:
        state = self.drivers.state()
        state["items"] = self.drivers.items
        return state

    def drivers_scan(self) -> dict:
        return self.drivers.scan()

    def drivers_update(self) -> dict:
        return self.drivers.update()

    def driver_logs(self, since: int = 0) -> dict:
        return self.drivers.new_logs(int(since or 0))

    # ------------------------------------------------------------- window
    def window_minimize(self) -> dict:
        if self.window:
            self.window.minimize()
        return {"ok": True}

    def window_hide(self) -> dict:
        if self.window:
            self.window.hide()
        return {"ok": True}

    def move_window(self, dx: int, dy: int) -> dict:
        if self.window:
            try:
                self.window.move(int(self.window.x + dx), int(self.window.y + dy))
            except Exception:
                pass
        return {"ok": True}

    def quit_app(self) -> dict:
        threading.Thread(target=self._shutdown, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------- helpers
    def show_window(self) -> None:
        if not self.window:
            return
        try:
            self.window.show()
            self.window.restore()
        except Exception:
            pass

    def _shutdown(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        try:
            self.booster.stop()
        except Exception:
            pass
        try:
            if self.icon:
                self.icon.stop()
        except Exception:
            pass
        try:
            if self.window:
                self.window.destroy()
        except Exception:
            pass
        time.sleep(0.3)
        os._exit(0)

    def _refresh_tray_title(self, state: dict) -> None:
        if not self.icon:
            return
        try:
            self.icon.title = (
                f"Zyon PC Optimizer - booster {'ON' if state.get('on') else 'OFF'}"
            )
        except Exception:
            pass


def build_window(api: Api):
    index = resource_path(os.path.join("web", "index.html"))
    window = webview.create_window(
        APP_NAME,
        str(index),
        js_api=api,
        width=1180,
        height=720,
        min_size=(1020, 660),
        frameless=True,
        easy_drag=False,
        background_color="#0A0A0D",
        text_select=False,
    )
    api.window = window

    def on_closing():
        """Closing the window hides it to the tray; the booster keeps running."""
        try:
            window.hide()
        except Exception:
            pass
        return False  # cancel the close

    window.events.closing += on_closing
    return window


def main() -> None:
    api = Api()
    build_window(api)
    tray.start(api)
    webview.start(debug="--debug" in sys.argv)


if __name__ == "__main__":
    main()
