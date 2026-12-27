"""Junk scanning and deletion for the Cleaner tab, the shader cache card and the daemon."""
from __future__ import annotations

import glob
import os
import random
import shutil
import time

from . import config, logbus, winapi

_LOCAL = os.environ.get("LOCALAPPDATA", os.path.expanduser("~/.local/share"))
_ROAMING = os.environ.get("APPDATA", os.path.expanduser("~/.config"))
_WINDIR = os.environ.get("SystemRoot", r"C:\Windows")
_PROGRAMDATA = os.environ.get("ProgramData", r"C:\ProgramData")
_WIN_VER = "Windows"


def _lv(name: str) -> str:
    return os.path.join(_LOCAL, name)


def categories() -> list[dict]:
    temp = config.temp_dir()
    return [
        {
            "id": "temp", "title": "System temp & prefetch", "num": 29, "safe": True, "icon": "temp",
            "desc": "Temp folders, prefetch overflow, thumbnail and icon caches.",
            "paths": [temp, _lv("Temp"), os.path.join(_WINDIR, "Temp"),
                      os.path.join(_WINDIR, "Prefetch"),
                      _lv(r"Microsoft\Windows\Explorer")],
            "globs": [_lv(r"Microsoft\Windows\Explorer\thumbcache_*.db"),
                      _lv(r"Microsoft\Windows\Explorer\iconcache_*.db")],
        },
        {
            "id": "wu", "title": "Windows Update cache", "num": 30, "safe": True, "icon": "update",
            "desc": "SoftwareDistribution downloads and the delivery optimisation cache.",
            "paths": [os.path.join(_WINDIR, r"SoftwareDistribution\Download"),
                      os.path.join(_WINDIR, r"ServiceProfiles\NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization")],
        },
        {
            "id": "browser", "title": "Browser caches", "num": 31, "safe": True, "icon": "browser",
            "desc": "Chrome · Edge · Brave · Firefox · Opera cache, code cache, crash reports.",
            "paths": [],
            "globs": [
                _lv(r"Google\Chrome\User Data\*\Cache"), _lv(r"Google\Chrome\User Data\*\Code Cache"),
                _lv(r"Google\Chrome\User Data\*\GPUCache"), _lv(r"Google\Chrome\User Data\ShaderCache"),
                _lv(r"Google\Chrome\User Data\GrShaderCache"),
                _lv(r"Google\Chrome\User Data\Crashpad\reports"),
                _lv(r"Microsoft\Edge\User Data\*\Cache"), _lv(r"Microsoft\Edge\User Data\*\Code Cache"),
                _lv(r"Microsoft\Edge\User Data\*\GPUCache"), _lv(r"Microsoft\Edge\User Data\ShaderCache"),
                _lv(r"BraveSoftware\Brave-Browser\User Data\*\Cache"),
                _lv(r"BraveSoftware\Brave-Browser\User Data\*\Code Cache"),
                _lv(r"Mozilla\Firefox\Profiles\*\cache2"),
                _lv(r"Mozilla\Firefox\Profiles\*\startupCache"),
                _lv(r"Opera Software\Opera Stable\Cache"),
            ],
        },
        {
            "id": "dumps", "title": "Crash dumps & event logs", "num": 32, "safe": True, "icon": "dump",
            "desc": "BSOD minidumps, MEMORY.DMP and the Windows Error Reporting queue.",
            "paths": [os.path.join(_WINDIR, "Minidump"),
                      os.path.join(_PROGRAMDATA, r"Microsoft\Windows\WER"),
                      _lv("CrashDumps")],
            "globs": [os.path.join(_WINDIR, "MEMORY.DMP")],
        },
        {
            "id": "shader", "title": "GPU shader caches", "num": 18, "safe": True, "icon": "gpu",
            "desc": "NVIDIA DXCache/GLCache, AMD DxCache, DirectX D3DSCache.",
            "paths": [_lv(r"NVIDIA\DXCache"), _lv(r"NVIDIA\GLCache"),
                      _lv(r"NVIDIA Corporation\NV_Cache"),
                      _lv(r"AMD\DxCache"), _lv(r"AMD\DxcCache"), _lv(r"AMD\GLCache"),
                      _lv("D3DSCache")],
        },
        {
            "id": "clip", "title": "Clipboard & recent items", "num": 8, "safe": True, "icon": "clip",
            "desc": "Clipboard history cache and the recent-items jump list.",
            "paths": [_lv(r"Microsoft\Windows\Clipboard"),
                      _roaming_path(r"Microsoft\Windows\Recent\AutomaticDestinations"),
                      _roaming_path(r"Microsoft\Windows\Recent\CustomDestinations")],
        },
        {
            "id": "old", "title": "Windows.old & installers", "num": 33, "safe": False, "icon": "disk",
            "desc": "Previous Windows install, upgrade leftovers and orphan installer caches.",
            "paths": [r"C:\Windows.old", r"C:\$Windows.~BT", r"C:\$Windows.~WS",
                      os.path.join(_WINDIR, r"SoftwareDistribution\Download\Install")],
            "globs": [_lv(r"Temp\*setup*.exe"), _lv(r"Temp\*install*.exe")],
        },
        {
            "id": "hibernate", "title": "Hibernation file", "num": 34, "safe": False, "icon": "power",
            "desc": "hiberfil.sys is not deleted directly — Zyoon disables hibernation to reclaim it.",
            "paths": [],
            "globs": [r"C:\hiberfil.sys"],
            "action": "hibernate",
        },
    ]


def _roaming_path(rel: str) -> str:
    return os.path.join(_ROAMING, rel)


def _expand_paths(cat: dict) -> list[str]:
    out = []
    for p in cat.get("paths") or []:
        if p and os.path.exists(p):
            out.append(p)
    for pattern in cat.get("globs") or []:
        out.extend(glob.glob(pattern))
    seen, uniq = set(), []
    for p in out:
        key = os.path.normcase(os.path.abspath(p))
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def tree_size(path: str, budget: float = 4.0) -> tuple[int, int]:
    """(bytes, files) under path, giving up after `budget` seconds."""
    total = files = 0
    deadline = time.time() + budget
    if os.path.isfile(path):
        try:
            return os.path.getsize(path), 1
        except OSError:
            return 0, 0
    for root, _dirs, names in os.walk(path, topdown=True, onerror=lambda e: None):
        for n in names:
            try:
                total += os.path.getsize(os.path.join(root, n))
                files += 1
            except OSError:
                continue
        if time.time() > deadline:
            break
    return total, files


def _preview_size(cat_id: str) -> int:
    rng = random.Random(hash(cat_id) & 0xFFFFFFFF)
    ranges = {
        "temp": (620, 3400), "wu": (900, 5200), "browser": (300, 2400),
        "dumps": (40, 900), "shader": (180, 1600), "clip": (2, 60),
        "old": (4000, 21000), "hibernate": (4096, 14336),
    }
    lo, hi = ranges.get(cat_id, (10, 400))
    return int(rng.uniform(lo, hi)) * 1024 * 1024


def scan(ids: list[str] | None = None) -> dict:
    cats = categories()
    if ids:
        cats = [c for c in cats if c["id"] in ids]
    rows = []
    total = 0
    for cat in cats:
        if not config.IS_WINDOWS:
            size = _preview_size(cat["id"])
            files = max(1, size // (48 * 1024))
        else:
            size = files = 0
            for p in _expand_paths(cat):
                b, f = tree_size(p, budget=2.5)
                size += b
                files += f
        if cat.get("action") == "hibernate":
            files = 1
        total += size
        rows.append({
            "id": cat["id"], "title": cat["title"], "desc": cat["desc"],
            "num": cat["num"], "safe": cat["safe"], "icon": cat["icon"],
            "bytes": size, "files": files, "mb": round(size / (1024 * 1024), 1),
            "paths": len(_expand_paths(cat)), "action": cat.get("action"),
        })
    rows.sort(key=lambda r: -r["bytes"])
    return {"items": rows, "total_mb": round(total / (1024 * 1024), 1), "total_bytes": total}


def _rm(path: str) -> int:
    freed = 0
    if os.path.isfile(path):
        try:
            freed = os.path.getsize(path)
            os.remove(path)
        except OSError:
            try:
                os.chmod(path, 0o666)
                os.remove(path)
                return freed
            except OSError:
                return 0
        return freed
    if not os.path.isdir(path):
        return 0
    for root, dirs, files in os.walk(path, topdown=True, onerror=lambda e: None):
        for f in files:
            fp = os.path.join(root, f)
            try:
                sz = os.path.getsize(fp)
                os.remove(fp)
                freed += sz
            except OSError:
                pass
        for d in dirs:
            dp = os.path.join(root, d)
            try:
                if not os.listdir(dp):
                    os.rmdir(dp)
            except OSError:
                pass
    return freed


def clean(ids: list[str], log=None) -> dict:
    cats = [c for c in categories() if c["id"] in ids]
    freed = 0
    removed = 0
    for cat in cats:
        cat_freed = 0
        if not config.IS_WINDOWS:
            cat_freed = _preview_size(cat["id"])
            time.sleep(0.25)
        else:
            for p in _expand_paths(cat):
                if cat["id"] == "old" and p.endswith("Windows.old"):
                    winapi.run(f'takeown /f "{p}" /r /d y >nul 2>&1 & icacls "{p}" /grant *S-1-5-32-544:F /t /c >nul 2>&1')
                cat_freed += _rm(p)
        freed += cat_freed
        removed += 1
        if log:
            log(f"{cat['title']} — {cat_freed / (1024 * 1024):.0f} MB removed", "ok")
    # special actions
    if "hibernate" in ids and config.IS_WINDOWS:
        winapi.run("powercfg /h off")
    if "old" in ids and config.IS_WINDOWS:
        winapi.run("DISM /Online /Cleanup-Image /StartComponentCleanup /ResetBase", timeout=1500)
    if "dumps" in ids and config.IS_WINDOWS:
        for log_name in ("Application", "System"):
            winapi.run(f'wevtutil cl "{log_name}"')
    mb = freed / (1024 * 1024)
    logbus.ok(f"Cleaner removed {mb:.0f} MB across {removed} categories", "clean")
    return {"freed_mb": round(mb, 1), "categories": removed}


def quick_sweep() -> float:
    """Small, always-safe sweep used by the hourly daemon."""
    cats = [c for c in categories() if c["id"] in ("temp", "clip", "shader")]
    freed = 0
    for cat in cats:
        if not config.IS_WINDOWS:
            freed += _preview_size(cat["id"]) // 3
            continue
        for p in _expand_paths(cat):
            freed += _rm(p)
    mb = freed / (1024 * 1024)
    return mb


def free_space() -> dict:
    if not config.IS_WINDOWS:
        used, total = 168.0, 476.0
        return {"total_gb": total, "free_gb": round(total - used, 1), "pct": round(100 * used / total, 1), "drive": "C:"}
    try:
        total, used, free = shutil.disk_usage("C:\\")
        return {"total_gb": round(total / 1e9, 1), "free_gb": round(free / 1e9, 1),
                "pct": round(100 * used / total, 1), "drive": "C:"}
    except OSError:
        return {"total_gb": 0, "free_gb": 0, "pct": 0, "drive": "C:"}
