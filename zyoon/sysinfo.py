"""Hardware / OS inventory shown on the dashboard."""
from __future__ import annotations

import os
import platform
import socket
import time

from . import config, winapi

_CACHE: dict = {"ts": 0, "data": {}}


def _ps(query: str, timeout: float = 25) -> str:
    res = winapi.run(query, timeout=timeout, shell_kind="ps")
    return (res.get("out") or "").strip()


def cpu_name() -> str:
    if not config.IS_WINDOWS:
        return "Intel Core i7-12700H @ 2.30GHz"
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    except OSError:
        return platform.processor() or "CPU"


def gpu_name() -> str:
    if not config.IS_WINDOWS:
        return "NVIDIA GeForce RTX 4060 Laptop GPU"
    try:
        import winreg

        path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as root:
            best = ""
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(root, sub) as sk:
                        name = str(winreg.QueryValueEx(sk, "DriverDesc")[0])
                        if name and (not best or "Microsoft Basic" in best):
                            best = name
                except OSError:
                    continue
            return best or "GPU"
    except OSError:
        return "GPU"


def inventory(force: bool = False) -> dict:
    if not force and time.time() - _CACHE["ts"] < 120 and _CACHE["data"]:
        return _CACHE["data"]
    mem = winapi.memory_info()
    build = platform.version()
    data = {
        "host": winapi.machine_name(),
        "user": winapi.current_user(),
        "os": ("Preview sandbox · Linux" if not config.IS_WINDOWS else config.os_caption()),
        "build": build,
        "arch": platform.machine(),
        "cpu": cpu_name(),
        "cores": winapi.cpu_count(),
        "gpu": gpu_name(),
        "ram_gb": round((mem.get("total_mb") or 0) / 1024, 1),
        "admin": config.is_admin(),
        "mode": config.runtime_mode(),
        "version": config.VERSION,
        "ip": _local_ip(),
        "boot_time": time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - time.monotonic())),
        "in_preview": not config.IS_WINDOWS,
    }
    _CACHE.update({"ts": time.time(), "data": data})
    return data


def _local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("1.1.1.1", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def uptime_str(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"
