"""Thin, defensive wrappers around the Windows primitives Zyoon needs.

Everything here degrades gracefully: on a non-Windows host (the preview
sandbox) registry and service operations are simulated by an in-memory fake
so the whole GUI can be exercised without touching a real machine.
"""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import threading
import time
import uuid

from . import config, logbus

IS_WINDOWS = config.IS_WINDOWS
PREVIEW = not IS_WINDOWS

CREATE_NO_WINDOW = 0x08000000

# ────────────────────────────────────────────────────────────────────────────
# simulated registry (preview only)
# ────────────────────────────────────────────────────────────────────────────
_FAKE_REG: dict[tuple[str, str, str], tuple[str, object]] = {}
_FAKE_SERVICES: dict[str, dict] = {
    "SysMain": {"start": "auto", "running": True},
    "WSearch": {"start": "auto", "running": True},
    "DiagTrack": {"start": "auto", "running": True},
    "wuauserv": {"start": "demand", "running": False},
    "Audiosrv": {"start": "auto", "running": True},
    "AudioEndpointBuilder": {"start": "auto", "running": True},
    "Spooler": {"start": "auto", "running": True},
    "bthserv": {"start": "demand", "running": False},
    "w32time": {"start": "demand", "running": True},
    "WlanSvc": {"start": "auto", "running": True},
    "Dhcp": {"start": "auto", "running": True},
    "Dnscache": {"start": "auto", "running": True},
    "cbdhsvc": {"start": "demand", "running": True},
    "games": {"start": "demand", "running": False},
    "DPS": {"start": "auto", "running": True},
    "dosvc": {"start": "auto", "running": True},
    "WinDefend": {"start": "auto", "running": True},
    "WmiPrvSE": {"start": "demand", "running": True},
    "Winmgmt": {"start": "auto", "running": True},
    "SearchHost": {"start": "demand", "running": True},
    "ClipSVC": {"start": "demand", "running": True},
}

HIVES = {
    "HKLM": "HKEY_LOCAL_MACHINE",
    "HKCU": "HKEY_CURRENT_USER",
    "HKCR": "HKEY_CLASSES_ROOT",
    "HKU": "HKEY_USERS",
}


# ────────────────────────────────────────────────────────────────────────────
# process execution
# ────────────────────────────────────────────────────────────────────────────
def _creation_flags() -> int:
    return CREATE_NO_WINDOW if IS_WINDOWS else 0


def run(cmd, timeout: float = 180.0, shell_kind: str = "cmd", env: dict | None = None) -> dict:
    """Run a command and capture output.

    shell_kind: 'cmd' → cmd.exe /c, 'ps' → powershell, 'direct' → argv list
    Returns {"ok", "code", "out"}.
    """
    if PREVIEW:
        return _simulate(cmd, shell_kind)

    if isinstance(cmd, (list, tuple)):
        argv = list(cmd)
        use_shell = False
    elif shell_kind == "ps":
        argv = [
            "powershell.exe", "-NoProfile", "-NonInteractive",
            "-ExecutionPolicy", "Bypass", "-Command", str(cmd),
        ]
        use_shell = False
    else:
        argv = ["cmd.exe", "/c", str(cmd)]
        use_shell = False

    logbus.command("$ " + (shell_kind if not isinstance(cmd, str) else cmd)[:280].strip(), "shell")
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            shell=use_shell,
            creationflags=_creation_flags(),
            env={**os.environ, **(env or {})},
        )
        out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
        return {"ok": proc.returncode == 0, "code": proc.returncode, "out": out.strip(), "cmd": argv}
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": -1, "out": "Timed out"}
    except FileNotFoundError as exc:
        return {"ok": False, "code": -2, "out": str(exc)}
    except OSError as exc:
        return {"ok": False, "code": -3, "out": str(exc)}


_SIM_HINTS = [
    (r"sfc\s+/scannow", "Windows Resource Protection found corrupt files and successfully repaired them."),
    (r"DISM.*RestoreHealth", "The restore operation completed successfully. The component store corruption was repaired."),
    (r"powercfg /list", "Existing Power Schemes (* Active)\n  Ultimate Performance\n  Balanced"),
    (r"ipconfig /flushdns", "Successfully flushed the DNS Resolver Cache."),
    (r"netsh.*reset", "Resetting, OK!"),
    (r"schtasks", "SUCCESS: The scheduled task \"Zyoon Optimizer\" has successfully been created."),
    (r"winget upgrade", "Name                Id                     Version   Available\nChrome              Google.Chrome          128.0     131.0\nVLC media player    VideoLAN.VLC           3.0.20    3.0.21"),
    (r"chkdsk", "Stage 1: Examining basic file system structure ... 100 percent complete."),
    (r"wsreset", "The operation completed successfully."),
    (r"wevtutil", "Event logs cleared successfully."),
    (r"sc\s+", "[SC] ChangeServiceConfig SUCCESS"),
    (r"reg\s+", "The operation completed successfully."),
    (r"Get-MpComputerStatus|Update-MpSignature", "Antivirus signature version 1.421.912.0 installed."),
    (r"Checkpoint-Computer", "System restore point created."),
    (r"Get-WinEvent|dump", "BugCheck 0x00000116 (VIDEO_TDR_FAILURE) · nvlddmkm.sys"),
    (r"pnputil", "Scanning for hardware changes... 0 devices updated."),
]


def _simulate(cmd, shell_kind: str = "cmd") -> dict:
    text = cmd if isinstance(cmd, str) else " ".join(cmd)
    logbus.command("$ " + text[:280].strip(), "shell")
    time.sleep(0.12)
    out = "The operation completed successfully."
    for pat, sample in _SIM_HINTS:
        if re.search(pat, text, re.I):
            out = sample
            break
    return {"ok": True, "code": 0, "out": out, "simulated": True}


# ────────────────────────────────────────────────────────────────────────────
# registry
# ────────────────────────────────────────────────────────────────────────────
_DWORD, _SZ, _EXPAND, _BINARY, _QWORD, _MULTI = "REG_DWORD", "REG_SZ", "REG_EXPAND_SZ", "REG_BINARY", "REG_QWORD", "REG_MULTI_SZ"


def _winreg():
    import winreg

    return winreg


def reg_get(hive: str, path: str, name: str | None = None) -> dict | None:
    """Return {'type','value'} or None when the value does not exist."""
    key = (hive.upper(), path, (name or "").lower())
    if PREVIEW:
        hit = _FAKE_REG.get(key)
        return {"type": hit[0], "value": hit[1], "exists": True} if hit else None
    try:
        wr = _winreg()
        with wr.OpenKey(wr.HKEY_LOCAL_MACHINE if hive.upper() == "HKLM" else wr.HKEY_CURRENT_USER, path, 0, wr.KEY_READ) as k:
            try:
                value, vtype = wr.QueryValueEx(k, name)
            except FileNotFoundError:
                if name is None:
                    value, vtype = "", _SZ
                else:
                    return None
            mapping = {
                wr.REG_SZ: _SZ, wr.REG_EXPAND_SZ: _EXPAND, wr.REG_DWORD: _DWORD,
                wr.REG_QWORD: _QWORD, wr.REG_BINARY: _BINARY, wr.REG_MULTI_SZ: _MULTI,
            }
            return {"type": mapping.get(vtype, _SZ), "value": value, "exists": True}
    except OSError:
        return None


def reg_set(hive: str, path: str, name: str, value, vtype: str = _DWORD) -> dict:
    previous = reg_get(hive, path, name)
    if PREVIEW:
        _FAKE_REG[(hive.upper(), path, (name or "").lower())] = (vtype, value)
        return {"ok": True, "previous": previous, "simulated": True}
    try:
        wr = _winreg()
        root = wr.HKEY_LOCAL_MACHINE if hive.upper() == "HKLM" else wr.HKEY_CURRENT_USER
        types = {
            _DWORD: wr.REG_DWORD, _SZ: wr.REG_SZ, _EXPAND: wr.REG_EXPAND_SZ,
            _BINARY: wr.REG_BINARY, _QWORD: wr.REG_QWORD, _MULTI: wr.REG_MULTI_SZ,
        }
        with wr.CreateKeyEx(root, path, 0, wr.KEY_SET_VALUE) as k:
            if vtype == _MULTI and isinstance(value, str):
                value = [value]
            wr.SetValueEx(k, name, 0, types.get(vtype, wr.REG_DWORD), value)
        return {"ok": True, "previous": previous}
    except OSError as exc:
        return {"ok": False, "error": str(exc), "previous": previous}


def reg_delete(hive: str, path: str, name: str) -> dict:
    previous = reg_get(hive, path, name)
    if PREVIEW:
        _FAKE_REG.pop((hive.upper(), path, (name or "").lower()), None)
        return {"ok": True, "previous": previous, "simulated": True}
    try:
        wr = _winreg()
        root = wr.HKEY_LOCAL_MACHINE if hive.upper() == "HKLM" else wr.HKEY_CURRENT_USER
        with wr.OpenKey(root, path, 0, wr.KEY_SET_VALUE) as k:
            wr.DeleteValue(k, name)
        return {"ok": True, "previous": previous}
    except OSError as exc:
        return {"ok": False, "error": str(exc), "previous": previous}


# ────────────────────────────────────────────────────────────────────────────
# services
# ────────────────────────────────────────────────────────────────────────────
def service_state(name: str) -> dict:
    if PREVIEW:
        st = _FAKE_SERVICES.get(name, {"start": "demand", "running": False})
        return {"name": name, "start": st["start"], "running": st["running"], "exists": name in _FAKE_SERVICES}
    res = run(f'sc query "{name}"')
    out = res.get("out", "")
    if "1060" in out or "does not exist" in out.lower():
        return {"name": name, "exists": False, "start": "unknown", "running": False}
    running = bool(re.search(r"STATE\s*:\s*\d+\s+RUNNING", out))
    start = "unknown"
    low = out.lower()
    if "demand_start" in low:
        start = "demand"
    elif "auto_start" in low:
        start = "auto"
    elif "disabled" in low:
        start = "disabled"
    return {"name": name, "exists": True, "start": start, "running": running}


def service_control(name: str, action: str) -> dict:
    """action: start | stop | pause | continue | disable | enable | demand | auto"""
    if PREVIEW:
        st = _FAKE_SERVICES.setdefault(name, {"start": "demand", "running": False})
        if action == "start":
            st["running"] = True
        elif action == "stop":
            st["running"] = False
        elif action in ("disable", "demand", "auto"):
            st["start"] = {"disable": "disabled", "demand": "demand", "auto": "auto"}[action]
        return {"ok": True, "simulated": True}
    if action in ("disable", "demand", "auto"):
        res = run(f'sc config "{name}" start= {action}')
    elif action == "enable":
        res = run(f'sc config "{name}" start= demand')
    else:
        res = run(f'net {action} "{name}" /y')
    return res


def stop_service(name: str, timeout: float = 12.0) -> bool:
    service_control(name, "stop")
    if PREVIEW:
        return True
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not service_state(name).get("running"):
            return True
        time.sleep(0.4)
    return not service_state(name).get("running")


# ────────────────────────────────────────────────────────────────────────────
# security identifiers / owner
# ────────────────────────────────────────────────────────────────────────────
def current_user() -> str:
    if IS_WINDOWS:
        try:
            return os.environ.get("USERNAME") or "user"
        except Exception:
            return "user"
    return os.environ.get("USER", "preview")


def machine_name() -> str:
    return os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "PC"


def new_guid() -> str:
    return str(uuid.uuid4())


# ────────────────────────────────────────────────────────────────────────────
# Win32 memory / process primitives
# ────────────────────────────────────────────────────────────────────────────
def _psapi():
    return ctypes.WinDLL("psapi", use_last_error=True)


def empty_working_set_all() -> dict:
    """Trim working sets of every trimmable user process (RAM Guard core)."""
    if PREVIEW:
        time.sleep(0.25)
        return {"trimmed": 42, "freed_mb": 512 + (int(time.time()) % 197), "simulated": True}
    processed = 0
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = _psapi()
        pid_arr = (ctypes.c_ulong * 4096)()
        needed = ctypes.c_ulong()
        if not psapi.EnumProcesses(ctypes.byref(pid_arr), ctypes.sizeof(pid_arr), ctypes.byref(needed)):
            return {"trimmed": 0, "freed_mb": 0}
        count = needed.value // ctypes.sizeof(ctypes.c_ulong)
        protected = {"system", "registry", "memory compression", "csrss.exe", "wininit.exe",
                     "winlogon.exe", "smss.exe", "services.exe", "lsass.exe", "dwm.exe"}
        for i in range(count):
            pid = pid_arr[i]
            if pid <= 4:
                continue
            h = k32.OpenProcess(0x0100 | 0x0400, False, pid)  # QUERY_LIMITED | SET_QUOTA
            if not h:
                continue
            try:
                name = _process_image_name(h)
                if name.lower() in protected:
                    continue
                if psapi.EmptyWorkingSet(h):
                    processed += 1
            finally:
                k32.CloseHandle(h)
            if processed % 24 == 0:
                time.sleep(0)  # hand the GIL back so the window keeps painting
    except Exception as exc:  # pragma: no cover
        logbus.warn(f"Working set trim failed: {exc}", "ram")
    return {"trimmed": processed, "simulated": False}


def _process_image_name(handle) -> str:
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        buf = ctypes.create_unicode_buffer(1024)
        size = ctypes.c_ulong(1024)
        if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
    except Exception:
        pass
    return ""


def set_process_priority(pid: int, level: str = "high") -> bool:
    """level: idle|below|normal|above|high|realtime"""
    flags = {"idle": 0x40, "below": 0x4000, "normal": 0x20, "above": 0x8000,
             "high": 0x80, "realtime": 0x100}
    if PREVIEW:
        return True
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        h = k32.OpenProcess(0x0200, False, pid)  # PROCESS_SET_INFORMATION
        if not h:
            return False
        try:
            return bool(k32.SetPriorityClass(h, flags.get(level, 0x20)))
        finally:
            k32.CloseHandle(h)
    except Exception:
        return False


class _IO_PRIORITY_HINT(ctypes.Structure):
    _fields_ = [("IoPriorityHint", ctypes.c_int)]


def set_io_priority(pid: int, high: bool = True) -> bool:
    """IoPriorityHint: 0=VeryLow 1=Low 2=Normal 3=High"""
    if PREVIEW:
        return True
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        h = k32.OpenProcess(0x0200, False, pid)
        if not h:
            return False
        hint = _IO_PRIORITY_HINT(3 if high else 2)
        ok = _set_info(h, 33, ctypes.byref(hint), ctypes.sizeof(hint))  # ProcessIoPriority
        k32.CloseHandle(h)
        return bool(ok)
    except Exception:
        return False


def _set_info(handle, cls: int, buf, size: int) -> bool:
    try:
        ntdll = ctypes.WinDLL("ntdll")
        fn = getattr(ntdll, "NtSetInformationProcess", None)
        if fn is None:
            return False
        status = fn(handle, cls, buf, size)
        return status == 0
    except Exception:
        return False


class _POWER_THROTTLING_STATE(ctypes.Structure):
    _fields_ = [
        ("Version", ctypes.c_ulong),
        ("ControlMask", ctypes.c_ulong),
        ("StateMask", ctypes.c_ulong),
    ]


def set_eco_qos(pid: int, enable: bool = True) -> bool:
    """Windows 11 Efficiency Mode (EcoQoS) via ProcessPowerThrottling."""
    if PREVIEW:
        return True
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        h = k32.OpenProcess(0x0200, False, pid)
        if not h:
            return False
        # PROCESS_POWER_THROTTLING_EXECUTION_SPEED = 0x1
        state = _POWER_THROTTLING_STATE(1, 0x1, 0x1 if enable else 0)
        ok = _set_info(h, 4, ctypes.byref(state), ctypes.sizeof(state))  # ProcessPowerThrottling
        k32.CloseHandle(h)
        return bool(ok)
    except Exception:
        return False


def memory_info() -> dict:
    """Total/available physical memory in MB."""
    if PREVIEW:
        total = 16384.0
        avail = total * (0.34 + 0.06 * (0.5 + 0.5 * __import__("math").sin(time.time() / 9)))
        return {"total_mb": total, "avail_mb": round(avail), "used_pct": round(100 * (1 - avail / total), 1)}
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        total = stat.ullTotalPhys / (1024 * 1024)
        avail = stat.ullAvailPhys / (1024 * 1024)
        return {"total_mb": round(total), "avail_mb": round(avail), "used_pct": round(100 * (1 - avail / max(total, 1)), 1)}
    except Exception:
        return {"total_mb": 0, "avail_mb": 0, "used_pct": 0}


def cpu_times() -> tuple[int, int, int]:
    """(idle, kernel, user) 100ns counters."""
    if not IS_WINDOWS:
        return (0, 0, 0)
    try:
        idle, kern, user = ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user))
        return (idle.value, kern.value, user.value)
    except Exception:
        return (0, 0, 0)


def cpu_count() -> int:
    try:
        return os.cpu_count() or 4
    except Exception:
        return 4


# ── timer resolution (0.5 ms) ───────────────────────────────────────────────
class TimerResolution:
    def __init__(self):
        self.active = False
        self._requested = 0

    def lock(self, ms: float = 0.5) -> bool:
        if PREVIEW:
            self.active = True
            self._requested = 5000
            return True
        try:
            ntdll = ctypes.WinDLL("ntdll")
            target = ctypes.c_ulong(0)
            units = int(ms * 10000)
            status = ntdll.NtSetTimerResolution(units, True, ctypes.byref(target))
            self.active = status == 0
            self._requested = target.value
            return self.active
        except Exception:
            return False

    def release(self) -> None:
        if PREVIEW:
            self.active = False
            return
        try:
            ntdll = ctypes.WinDLL("ntdll")
            cur = ctypes.c_ulong(0)
            ntdll.NtQueryTimerResolution(ctypes.byref(cur), ctypes.byref(cur), ctypes.byref(cur))
            ntdll.NtSetTimerResolution(self._requested or 5000, False, ctypes.byref(cur))
        except Exception:
            pass
        self.active = False

    def current_ms(self) -> float:
        if PREVIEW:
            if self.active:
                return 0.5
            return 15.6
        try:
            ntdll = ctypes.WinDLL("ntdll")
            mn, mx, cur = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_ulong()
            ntdll.NtQueryTimerResolution(ctypes.byref(mn), ctypes.byref(mx), ctypes.byref(cur))
            return round(cur.value / 10000, 2)
        except Exception:
            return 0.0


TIMER = TimerResolution()


# ────────────────────────────────────────────────────────────────────────────
# registry enumeration
# ────────────────────────────────────────────────────────────────────────────
_FAKE_SUBKEYS = {
    "tcpip_interfaces": [
        "{0b7a5c1e-5b3f-4a3a-9d9b-2a02f5e6f1a1}",
        "{7c3f1a52-6b2c-4d8e-9c11-4b8d2d1a9e77}",
    ]
}


def reg_enum_subkeys(hive: str, path: str) -> list[str]:
    if PREVIEW:
        if path.endswith("Tcpip\\Parameters\\Interfaces"):
            return list(_FAKE_SUBKEYS["tcpip_interfaces"])
        if "4d36e972-e325-11ce-bfc1-08002be10318" in path:
            return ["0001", "0002"]
        return []
    try:
        wr = _winreg()
        root = wr.HKEY_LOCAL_MACHINE if hive.upper() == "HKLM" else wr.HKEY_CURRENT_USER
        out = []
        with wr.OpenKey(root, path, 0, wr.KEY_READ) as k:
            i = 0
            while True:
                try:
                    out.append(wr.EnumKey(k, i))
                    i += 1
                except OSError:
                    break
        return out
    except OSError:
        return []


def reg_delete_tree(hive: str, path: str) -> bool:
    """Delete a whole key (used by revert paths)."""
    if PREVIEW:
        return True
    try:
        wr = _winreg()
        root = wr.HKEY_LOCAL_MACHINE if hive.upper() == "HKLM" else wr.HKEY_CURRENT_USER
        wr.DeleteKey(root, path)
        return True
    except OSError:
        return False


def foreground_pid() -> int:
    """PID owning the foreground window (0 when unknown)."""
    if not IS_WINDOWS:
        return 0
    try:
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        hwnd = u32.GetForegroundWindow()
        if not hwnd:
            return 0
        pid = ctypes.c_ulong(0)
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0
