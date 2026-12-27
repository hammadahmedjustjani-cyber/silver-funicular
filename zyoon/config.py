"""Global configuration, paths and runtime flags for Zyoon Optimizer."""
from __future__ import annotations

import os
import sys
import platform
import tempfile

APP_NAME = "Zyoon Optimizer"
APP_SLUG = "zyoon-optimizer"
VERSION = "3.0.3"
BUILD = "2026.12"

IS_WINDOWS = os.name == "nt"

FROZEN = bool(getattr(sys, "frozen", False))
_MEIPASS = getattr(sys, "_MEIPASS", None)

if FROZEN:
    # one-file exe: the code lives in a temp bundle, the app lives next to the exe
    APP_DIR = _MEIPASS or os.path.dirname(os.path.abspath(sys.executable))
    ROOT = os.path.dirname(os.path.abspath(sys.executable))
    UI_DIR = os.path.join(APP_DIR, "zyoon", "ui")
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    UI_DIR = os.path.join(APP_DIR, "ui")

# last-resort fallbacks so the GUI can never 404 on a packaged build
if not os.path.isdir(UI_DIR) and _MEIPASS:
    for _cand in (os.path.join(_MEIPASS, "ui"), os.path.join(_MEIPASS, "zyoon", "ui")):
        if os.path.isdir(_cand):
            UI_DIR = _cand
            break

BIN_DIR = os.path.join(ROOT, "bin")

HOST = "0.0.0.0"
try:
    PORT = int(os.environ.get("ZYOON_PORT") or 8090)
except ValueError:  # a broken environment variable must not kill the app
    PORT = 8090

# Task Scheduler identity used for the silent auto-start entry.
AUTOSTART_TASK = "Zyoon Optimizer"


def _data_root() -> str:
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Zyoon")
    return os.path.join(ROOT, ".zyoon-data")


DATA_DIR = os.environ.get("ZYOON_DATA") or _data_root()
LOG_DIR = os.path.join(DATA_DIR, "logs")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
CACHE_DIR = os.path.join(DATA_DIR, "cache")
STATE_FILE = os.path.join(DATA_DIR, "state.json")

for _d in (DATA_DIR, LOG_DIR, BACKUP_DIR, CACHE_DIR):
    try:
        os.makedirs(_d, exist_ok=True)
    except OSError:
        pass


def is_admin() -> bool:
    """True when the process can write HKLM / control services."""
    if not IS_WINDOWS:
        return False
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def runtime_mode() -> str:
    """'live' on an elevated Windows box, otherwise 'preview'."""
    if IS_WINDOWS:
        return "live" if is_admin() else "user"
    return "preview"


def os_caption() -> str:
    return f"{platform.system()} {platform.release()}".strip()


def temp_dir() -> str:
    return tempfile.gettempdir()
