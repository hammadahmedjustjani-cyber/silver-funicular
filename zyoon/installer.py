"""Install / uninstall Zyoon like a normal Windows program.

`Zyoon.exe --install` copies the running exe into the user's programs folder,
creates Desktop and Start-Menu shortcuts, registers an entry under
"Apps & features" (HKCU) and — optionally — the silent auto-start task.

`Zyoon.exe --uninstall` reverses all of it and removes the folder, even while the
app is still running (a detached cmd.exe finishes the delete a second later).

Nothing here needs an external installer: one exe is enough, but a classic
`Setup.exe` (Inno Setup) uses the very same steps.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

from . import config, logbus

APP_KEY = "Zyoon"


# ── paths ───────────────────────────────────────────────────────────────────
def install_root() -> str:
    """Where the program lives after installation."""
    if config.IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Programs", APP_KEY)
    return os.path.join(os.path.expanduser("~"), ".local", "share", APP_KEY)


def installed_exe() -> str:
    return os.path.join(install_root(), "Zyoon.exe")


def is_installed() -> bool:
    return os.path.isfile(installed_exe())


def running_from_install() -> bool:
    """True when this process already lives in the install folder."""
    if not getattr(sys, "frozen", False):
        return False
    try:
        return os.path.normcase(os.path.abspath(sys.executable)).startswith(
            os.path.normcase(os.path.abspath(install_root())))
    except OSError:
        return False


def _start_menu_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")


def _desktop_dir() -> str:
    """Desktop of the current user (OneDrive-safe)."""
    try:
        import winreg

        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        value, _ = winreg.QueryValueEx(key, "Desktop")
        winreg.CloseKey(key)
        return os.path.expandvars(value)
    except Exception:  # noqa: BLE001
        return os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), "Desktop")


def shortcuts() -> list[str]:
    return [os.path.join(_desktop_dir(), "Zyoon Optimizer.lnk"),
            os.path.join(_start_menu_dir(), "Zyoon Optimizer.lnk")]


# ── shortcuts ───────────────────────────────────────────────────────────────
def _make_shortcut(link: str, target: str, icon: str | None = None,
                   args: str = "", desc: str = "Zyoon Optimizer") -> bool:
    """Creates a .lnk through the built-in WScript.Shell COM object."""
    if not config.IS_WINDOWS:
        return False
    script = (
        "$w = New-Object -ComObject WScript.Shell;"
        f"$s = $w.CreateShortcut({link!r});"
        f"$s.TargetPath = {target!r};"
        f"$s.Arguments = {args!r};"
        f"$s.Description = {desc!r};"
        f"$s.WorkingDirectory = {os.path.dirname(target)!r};"
        f"$s.IconLocation = {(icon or target)!r};"
        "$s.Save()"
    )
    try:
        os.makedirs(os.path.dirname(link), exist_ok=True)
        res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                             capture_output=True, text=True, timeout=45,
                             stdin=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return res.returncode == 0 and os.path.isfile(link)
    except Exception:  # noqa: BLE001
        return False


def create_shortcuts(icon_target: str | None = None) -> dict:
    target = icon_target or installed_exe()
    made = []
    for link in shortcuts():
        if _make_shortcut(link, target):
            made.append(link)
    return {"ok": bool(made), "created": made, "wanted": shortcuts()}


# ── Apps & features entry ───────────────────────────────────────────────────
def _uninstall_command() -> str:
    return f'"{installed_exe()}" --uninstall'


def write_uninstall_entry() -> bool:
    if not config.IS_WINDOWS:
        return False
    try:
        import winreg

        path = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_KEY}"
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, path)
        exe = installed_exe()
        size_kb = 0
        try:
            size_kb = max(1, int(os.path.getsize(exe) / 1024))
        except OSError:
            pass
        values = [
            ("DisplayName", "Zyoon Optimizer"),
            ("DisplayVersion", config.VERSION),
            ("Publisher", "Zyoon"),
            ("DisplayIcon", exe),
            ("InstallLocation", install_root()),
            ("UninstallString", _uninstall_command()),
            ("QuietUninstallString", _uninstall_command() + " --silent"),
            ("NoModify", 1),
            ("NoRepair", 1),
            ("EstimatedSize", size_kb),
        ]
        for name, value in values:
            kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
            winreg.SetValueEx(key, name, 0, kind, value)
        winreg.CloseKey(key)
        return True
    except Exception as exc:  # noqa: BLE001
        logbus.warn(f"Could not register the uninstall entry: {exc}", "install")
        return False


def remove_uninstall_entry() -> bool:
    if not config.IS_WINDOWS:
        return False
    try:
        import winreg

        winreg.DeleteKey(winreg.HKEY_CURRENT_USER,
                         rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_KEY}")
        return True
    except Exception:  # noqa: BLE001
        return False


# ── install / uninstall ─────────────────────────────────────────────────────
def _say(steps: list[str], msg: str) -> None:
    """Records a step, prints it at once and mirrors it to the activity log."""
    steps.append(msg)
    try:
        print(f"· {msg}", flush=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import logbus

        logbus.info(msg, "install")
    except Exception:  # noqa: BLE001
        pass


def install(source: str | None = None, desktop: bool = True, start_menu: bool = True,
            autostart: bool = False) -> dict:
    """Copies the app into the user profile and wires up the shortcuts."""
    steps: list[str] = []
    if not getattr(sys, "frozen", False):
        return {"ok": False, "error": "installation needs the built Zyoon.exe "
                                      "(run it from the release, not from source)",
                "steps": steps}
    source = source or sys.executable
    root = install_root()
    try:
        os.makedirs(root, exist_ok=True)
        target = installed_exe()
        if os.path.normcase(os.path.abspath(source)) != os.path.normcase(os.path.abspath(target)):
            shutil.copy2(source, target)
            _say(steps, f"copied the program to {target}")
        else:
            _say(steps, "already running from the install folder")
    except OSError as exc:
        return {"ok": False, "error": f"could not copy the program: {exc}", "steps": steps}

    links = []
    if config.IS_WINDOWS:
        wanted = ([os.path.join(_desktop_dir(), "Zyoon Optimizer.lnk")] if desktop else []) + \
                 ([os.path.join(_start_menu_dir(), "Zyoon Optimizer.lnk")] if start_menu else [])
        for link in wanted:
            if _make_shortcut(link, installed_exe()):
                links.append(link)
                _say(steps, f"shortcut {os.path.basename(link)} → {os.path.dirname(link)}")
            else:
                _say(steps, f"shortcut failed: {link}")
    if write_uninstall_entry():
        _say(steps, "registered in Apps & features (uninstall)")
    if autostart:
        try:
            from . import autostart as autostart_mod

            res = autostart_mod.install()
            _say(steps, "silent auto-start task registered" if res.get("ok")
                 else f"auto-start failed: {res.get('error', 'unknown')}")
        except Exception as exc:  # noqa: BLE001
            _say(steps, f"auto-start failed: {exc}")

    logbus.ok(f"Installed to {root}", "install")
    return {"ok": True, "path": installed_exe(), "root": root, "shortcuts": links,
            "steps": steps, "version": config.VERSION}


def uninstall(remove_data: bool = False, keep_files: bool = False) -> dict:
    steps: list[str] = []
    try:
        from . import autostart as autostart_mod

        autostart_mod.remove()
        steps.append("auto-start task removed")
    except Exception:  # noqa: BLE001
        pass

    for link in shortcuts():
        try:
            if os.path.isfile(link):
                os.remove(link)
                steps.append(f"removed {os.path.basename(link)}")
        except OSError:
            pass

    if remove_uninstall_entry():
        steps.append("Apps & features entry removed")

    if remove_data:
        try:
            shutil.rmtree(config.DATA_DIR, ignore_errors=True)
            steps.append("settings and logs deleted")
        except OSError:
            pass

    root = install_root()
    if keep_files:
        return {"ok": True, "steps": steps, "root": root}

    exe = installed_exe()
    running = getattr(sys, "frozen", False) and os.path.normcase(
        os.path.abspath(sys.executable)) == os.path.normcase(os.path.abspath(exe))
    if config.IS_WINDOWS and os.path.isdir(root):
        # A running exe cannot delete itself: hand the job to a detached shell.
        cmd = f'timeout /t 2 /nobreak >nul & rmdir /s /q "{root}"'
        try:
            subprocess.Popen(["cmd", "/c", cmd], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                             close_fds=True)
            steps.append("install folder will be removed in a moment")
        except Exception as exc:  # noqa: BLE001
            steps.append(f"could not schedule the folder removal: {exc}")
    elif os.path.isdir(root):
        shutil.rmtree(root, ignore_errors=True)
        steps.append("install folder removed")

    logbus.warn("Zyoon uninstalled", "install")
    return {"ok": True, "steps": steps, "was_running_from_install": running, "root": root}


def repair() -> dict:
    """Re-creates shortcuts and the registry entry for an existing install."""
    if not is_installed():
        return install()
    res = create_shortcuts()
    entry = write_uninstall_entry()
    return {"ok": res["ok"] or entry, "steps": ["shortcuts refreshed" if res["ok"] else "shortcuts failed",
                                                "uninstall entry refreshed" if entry else "uninstall entry failed"],
            "path": installed_exe()}


def summary() -> dict:
    return {
        "installed": is_installed(),
        "path": installed_exe(),
        "root": install_root(),
        "running_installed": running_from_install(),
        "version": config.VERSION,
        "frozen": bool(getattr(sys, "frozen", False)),
        "shortcuts": [{"path": p, "exists": os.path.isfile(p)} for p in shortcuts()],
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
