"""Silent auto-start through Task Scheduler (highest privileges, no UAC popup)."""
from __future__ import annotations

import os
import sys
import tempfile

from . import config, logbus, winapi

TASK = config.AUTOSTART_TASK


def _launch_command() -> tuple[str, str]:
    """(executable, arguments) used by the scheduled task."""
    if getattr(sys, "frozen", False):          # PyInstaller build
        return sys.executable, "--daemon --no-browser"
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    entry = os.path.join(config.ROOT, "app.py")
    return exe, f'"{entry}" --daemon --no-browser'


def task_xml() -> str:
    exe, args = _launch_command()
    user = winapi.current_user()
    domain = os.environ.get("USERDOMAIN") or "."
    user_id = f"{domain}\\{user}" if domain not in (None, "") else user
    esc_args = args.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Author>Zyoon Optimizer</Author>
    <Description>Zyoon Optimizer background daemon - silent start, highest privileges, no UAC prompt.</Description>
    <URI>\\{TASK}</URI>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{user_id}</UserId>
      <Delay>PT10S</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{user_id}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>HighestAvailable</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>false</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>true</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>4</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>3</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{exe}</Command>
      <Arguments>{esc_args}</Arguments>
      <WorkingDirectory>{config.ROOT}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def install() -> dict:
    if not config.IS_WINDOWS:
        logbus.ok("Auto-start task registered (preview)", "autostart")
        return {"ok": True, "message": "Scheduled task created (preview mode)", "simulated": True}
    xml = task_xml()
    fd, path = tempfile.mkstemp(suffix=".xml", prefix="zyoon-task-")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-16") as fh:
            fh.write(xml)
        res = winapi.run(f'schtasks /Create /TN "{TASK}" /XML "{path}" /F', timeout=120)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if res.get("ok"):
        logbus.ok("Silent auto-start registered · Task Scheduler (highest privileges)", "autostart")
        return {"ok": True, "message": "Auto-start task created — no UAC prompt at boot"}
    logbus.error(f"Auto-start registration failed: {res.get('out')}", "autostart")
    return {"ok": False, "error": (res.get("out") or "schtasks failed").strip()[:300]}


def remove() -> dict:
    if not config.IS_WINDOWS:
        return {"ok": True, "message": "Scheduled task removed (preview)", "simulated": True}
    res = winapi.run(f'schtasks /Delete /TN "{TASK}" /F', timeout=60)
    if res.get("ok"):
        logbus.info("Auto-start task removed", "autostart")
        return {"ok": True, "message": "Auto-start removed"}
    return {"ok": False, "error": (res.get("out") or "task not found")[:200]}


def status() -> dict:
    if not config.IS_WINDOWS:
        installed = bool(__import__("zyoon.store", fromlist=["STORE"]).STORE.settings.get("autostart"))
        exe, args = _launch_command()
        return {
            "installed": installed,
            "state": "Registered · runs at logon, highest privileges" if installed else "Not registered",
            "run_level": "HighestAvailable",
            "command": f"{exe} {args}",
            "trigger": "At log on (+10 s delay), hidden",
            "simulated": True,
        }
    res = winapi.run(f'schtasks /Query /TN "{TASK}" /FO LIST /V', timeout=60)
    out = res.get("out") or ""
    installed = res.get("ok") and "TaskName" in out
    state = "Not registered"
    run_level = "—"
    command = ""
    if installed:
        state = "Registered · runs at logon, highest privileges"
        for line in out.splitlines():
            low = line.lower()
            if low.startswith("run as user"):
                run_level = line.split(":", 1)[-1].strip()
            if low.startswith("task to run"):
                command = line.split(":", 1)[-1].strip()
    exe, args = _launch_command()
    return {
        "installed": installed,
        "state": state,
        "run_level": run_level,
        "command": command or f"{exe} {args}",
        "trigger": "At log on (+10 s delay), hidden",
        "raw": out[-800:] if installed else "",
    }
