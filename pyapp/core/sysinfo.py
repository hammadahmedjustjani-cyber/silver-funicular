"""Hardware / system information for Zyon PC Optimizer (psutil + WMI)."""

from __future__ import annotations

import os
import platform
import subprocess
import sys

import psutil

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_IS_WIN = sys.platform == "win32"
_cache: dict[str, str] = {}


def _powershell(command: str, timeout: int = 8) -> str:
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        return " ".join((done.stdout or "").split())
    except Exception:
        return ""


def cpu_name() -> str:
    if "cpu" in _cache:
        return _cache["cpu"]
    name = ""
    if _IS_WIN:
        name = _powershell(
            "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"
        )
    if not name:
        name = platform.processor() or platform.machine() or "Unknown CPU"
    _cache["cpu"] = name
    return name


def gpu_name() -> str:
    if "gpu" in _cache:
        return _cache["gpu"]
    name = ""
    if _IS_WIN:
        name = _powershell(
            "(Get-CimInstance Win32_VideoController | Select-Object -First 1 -ExpandProperty Name)"
        )
    if not name:
        name = "Not detected"
    _cache["gpu"] = name
    return name


def os_name() -> str:
    if _IS_WIN:
        release = platform.release() or "Windows"
        version = platform.version()
        return f"Windows {release} · {version}".strip()
    return f"{platform.system()} {platform.release()}"


def system_disk() -> tuple[str, int, int]:
    """Return (label, total bytes, free bytes) for the Windows system drive."""
    try:
        if _IS_WIN:
            drive = os.environ.get("SystemDrive", "C:") + "\\"
            usage = psutil.disk_usage(drive)
            return f"{drive.rstrip(chr(92))}", usage.total, usage.free
        usage = psutil.disk_usage("/")
        return "/", usage.total, usage.free
    except Exception:
        return "--", 0, 0


def collect() -> dict:
    memory = psutil.virtual_memory()
    label, disk_total, disk_free = system_disk()
    try:
        load = psutil.cpu_percent(interval=0.12)
    except Exception:
        load = 0

    disk_kind = "Disk"
    total_gb = disk_total / (1024 ** 3) if disk_total else 0
    if total_gb:
        disk_kind = f"{label} · {total_gb:.0f} GB"

    return {
        "cpu": cpu_name(),
        "cores": psutil.cpu_count(logical=True) or 0,
        "load": round(load, 1),
        "ram_total": int(memory.total),
        "ram_used_pct": round(memory.percent, 1),
        "gpu": gpu_name(),
        "disk": disk_kind,
        "disk_free": int(disk_free),
        "os": os_name(),
        "processes": len(psutil.pids()),
        "platform": "windows" if _IS_WIN else sys.platform,
    }
