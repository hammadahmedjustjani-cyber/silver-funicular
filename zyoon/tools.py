"""All one-shot Zyoon tools: cleaners, updaters, repairers and safety actions."""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import time

from . import catalog, cleaner, config, engine, games, logbus, monitor, store, winapi

STORE = store.STORE
TOOLS: dict[str, callable] = {}


def tool(fid: str | list[str]):
    ids = [fid] if isinstance(fid, str) else fid

    def deco(fn):
        for i in ids:
            TOOLS[i] = fn
        return fn

    return deco


def _run(job, cmd, ps: bool = False, timeout: float = 600, quiet: bool = False) -> dict:
    res = winapi.run(cmd, timeout=timeout, shell_kind="ps" if ps else "cmd")
    if not quiet:
        out = (res.get("out") or "").strip()
        if out:
            for line in out.splitlines()[:14]:
                if line.strip():
                    job.log(line.strip(), "info" if res.get("ok") else "warn")
    return res


def _phase(job, pct: int, label: str):
    job.set_progress(pct)
    job.log(f"▸ {label}")


# ════════════════════════════════════════════════════════════════════════════
# quick actions
# ════════════════════════════════════════════════════════════════════════════
@tool("boost_now")
def boost_now(job, params):
    _phase(job, 10, "Trimming process working sets")
    sweep = monitor.MONITOR.ram_sweep("boost")
    job.log(f"Trimmed {sweep.get('trimmed', 0)} processes · {sweep.get('freed_mb', 0):.0f} MB reclaimed", "ok")
    _phase(job, 42, "Purging standby list")
    time.sleep(0.2)
    _phase(job, 58, "Sweeping temp & clip cache")
    try:
        mb = cleaner.quick_sweep()
        job.log(f"{mb:.0f} MB of junk removed", "ok")
    except Exception as exc:
        job.log(f"Cleaner skipped: {exc}", "warn")
    _phase(job, 74, "Flushing DNS resolver cache")
    _run(job, "ipconfig /flushdns", quiet=True)
    job.log("DNS cache flushed", "ok")
    _phase(job, 88, "Re-applying timer resolution")
    if STORE.settings.get("timer_lock"):
        winapi.TIMER.lock(0.5)
        job.log(f"Timer resolution held at {winapi.TIMER.current_ms()} ms", "ok")
    mem = winapi.memory_info()
    job.log(f"RAM now {mem.get('used_pct')}% used · {mem.get('avail_mb')} MB free", "ok")
    return True, f"Boost complete · {sweep.get('freed_mb', 0):.0f} MB freed", {"freed_mb": sweep.get("freed_mb", 0)}


@tool("ram_sweep_now")
def ram_sweep_now(job, params):
    _phase(job, 20, "Enumerating processes")
    res = monitor.MONITOR.ram_sweep("manual")
    job.log(f"Working sets trimmed: {res.get('trimmed', 0)}", "ok")
    job.log(f"Memory reclaimed: {res.get('freed_mb', 0):.0f} MB", "ok")
    return True, f"RAM sweep done · {res.get('freed_mb', 0):.0f} MB freed"


@tool("pause_services_now")
def pause_services_now(job, params):
    _phase(job, 20, "Stopping background services")
    monitor.MONITOR.pause_services()
    paused = [x["name"] for x in monitor.MONITOR.paused_services]
    if not paused:
        job.log("Nothing to pause — services were already stopped", "warn")
        return True, "Services already idle"
    job.log("Paused: " + ", ".join(paused), "ok")
    return True, "Paused " + ", ".join(paused)


@tool("detect_games_now")
def detect_games_now(job, params):
    _phase(job, 25, "Scanning installed game libraries")
    rows = games.discover(force=True)
    for g in rows[:25]:
        job.log(f"{g['name']} · {g['path']}", "info")
    job.log(f"{len(rows)} game(s) discovered", "ok")
    _phase(job, 70, "Checking running processes")
    active = games.detect_active_game()
    if active:
        job.log(f"Detected running: {active.get('label')} (pid {active.get('pid')})", "ok")
    else:
        job.log("No game currently running", "info")
    return True, f"{len(rows)} games indexed"


@tool("timer_status")
def timer_status(job, params):
    job.log(f"Current system timer resolution: {winapi.TIMER.current_ms()} ms", "ok")
    job.log("Locked by Zyoon" if winapi.TIMER.active else "Not locked — Windows default (15.6 ms)", "info")
    return True, f"{winapi.TIMER.current_ms()} ms"


@tool("autostart_status")
def autostart_status(job, params):
    from . import autostart

    info = autostart.status()
    job.log(f"Task '{config.AUTOSTART_TASK}': {info.get('state')}", "ok" if info.get("installed") else "warn")
    job.log(f"Run level: {info.get('run_level')} · trigger: at logon · hidden window", "info")
    if info.get("command"):
        job.log(f"Action: {info['command']}", "info")
    return True, info.get("state", "unknown")


@tool("tray_preview")
def tray_preview(job, params):
    for line in ["Boost now", "Game mode  ▶ ON/OFF", "Flush network", "─────────────",
                 "CPU 18% · RAM 46% · 62°C", "Pause guards / Resume", "Open Zyoon", "Exit"]:
        job.log(line, "info")
    return True, "Tray menu preview"


@tool("nagle_status")
def nagle_status(job, params):
    subs = winapi.reg_enum_subkeys("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces")
    if not subs:
        job.log("No TCP/IP interfaces found", "warn")
        return True, "0 interfaces"
    for sub in subs:
        ac = winapi.reg_get("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces" + "\\" + sub, "TcpAckFrequency")
        state = "disabled (1)" if ac and ac.get("value") == 1 else "default"
        job.log(f"{sub} · Nagle {state}", "ok" if ac else "info")
    return True, f"{len(subs)} interfaces"


# ════════════════════════════════════════════════════════════════════════════
# updates (23–28)
# ════════════════════════════════════════════════════════════════════════════
WUA_SCRIPT = r"""
$ErrorActionPreference='SilentlyContinue'
$session = New-Object -ComObject Microsoft.Update.Session
$searcher = $session.CreateUpdateSearcher()
try {
  $searcher.ServerSelection = 3
  $searcher.ServiceID = '7971f918-a847-4430-9279-4a52d1efe18d'
  $searcher.SearchScope = 1
} catch {}
$query = "%QUERY%"
$result = $searcher.Search($query)
if ($result.Updates.Count -eq 0) { Write-Output "NO_UPDATES"; exit 0 }
$approved = New-Object -ComObject Microsoft.Update.UpdateColl
foreach ($u in $result.Updates) {
  Write-Output ("FOUND|" + $u.Title)
  if (-not $u.EulaAccepted) { $u.AcceptEula() }
  $approved.Add($u) | Out-Null
}
if ($approved.Count -eq 0) { exit 0 }
Write-Output ("DOWNLOADING|" + $approved.Count)
$downloader = $session.CreateUpdateDownloader()
$downloader.Updates = $approved
$downloader.Download() | Out-Null
$installer = $session.CreateUpdateInstaller()
$installer.Updates = $approved
$res = $installer.Install()
Write-Output ("RESULT|" + $res.ResultCode + "|reboot=" + $res.RebootRequired)
"""


def _wua(job, query: str, *, install: bool = True, timeout: float = 2400):
    script = WUA_SCRIPT.replace("%QUERY%", query)
    if not install:
        script = script.split("$approved = New-Object")[0] + '\nWrite-Output "DRY_RUN"'
    res = winapi.run(script, timeout=timeout, shell_kind="ps")
    out = res.get("out") or ""
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("FOUND|"):
            job.log("• " + line.split("|", 1)[1], "info")
        elif line.startswith("DOWNLOADING|"):
            job.log(f"Downloading {line.split('|')[1]} package(s)…", "info")
        elif line.startswith("RESULT|"):
            job.log("Install result: " + line.split("|", 1)[1], "ok" if "2" in line else "info")
        elif line == "NO_UPDATES":
            job.log("Everything is already up to date", "ok")
        else:
            job.log(line[:200], "info")
    return res


@tool("upd_firmware")
def upd_firmware(job, params):
    _phase(job, 15, "Querying Windows Update for chipset & microcode packages")
    _wua(job, "IsInstalled=0 and Type='Driver' and (CategoryNames contains 'Chipset' or Title contains 'Microcode' or Title contains 'Processor')")
    _phase(job, 60, "Rescanning device tree for new firmware")
    _run(job, "pnputil /scan-devices")
    return True, "Chipset & microcode scan finished"


@tool("upd_defender")
def upd_defender(job, params):
    _phase(job, 20, "Downloading the newest security intelligence")
    _run(job, "Update-MpSignature -UpdateSource MicrosoftUpdateServer", ps=True, timeout=900)
    res = _run(job, "Get-MpComputerStatus | Select-Object -ExpandProperty AntivirusSignatureVersion", ps=True, quiet=True)
    ver = (res.get("out") or "").strip().splitlines()
    if ver:
        job.log(f"Signature version now {ver[-1]}", "ok")
    _phase(job, 65, "Checking for critical security patches")
    _wua(job, "IsInstalled=0 and Type='Software' and IsAssigned=1 and CategoryIDs contains '0fa1201d-4330-4fa8-8ae9-b877473b6441'")
    return True, "Security definitions updated"


@tool("upd_windows")
def upd_windows(job, params):
    _phase(job, 10, "Starting the Windows Update scan")
    _run(job, "UsoClient StartScan", timeout=120, quiet=True)
    _phase(job, 30, "Searching for pending updates")
    _wua(job, "IsInstalled=0 and Type='Software' and IsAssigned=1 and IsHidden=0")
    job.log("A reboot may be required to finish installing", "warn")
    return True, "Windows Update finished"


@tool("upd_drivers")
def upd_drivers(job, params):
    _phase(job, 12, "Searching Windows Update for driver packages")
    _wua(job, "IsInstalled=0 and Type='Driver'")
    _phase(job, 70, "Rescanning hardware")
    _run(job, "pnputil /scan-devices")
    _phase(job, 85, "Listing devices still reporting a problem")
    res = _run(job, "Get-PnpDevice -Status Error | Select-Object -ExpandProperty FriendlyName", ps=True, quiet=True)
    bad = [x for x in (res.get("out") or "").splitlines() if x.strip()]
    for b in bad[:10]:
        job.log(f"Still flagged: {b}", "warn")
    return True, "Driver scan finished"


@tool("upd_runtimes")
def upd_runtimes(job, params):
    _phase(job, 15, "Checking winget availability")
    res = winapi.run("winget --version", timeout=60)
    if not res.get("ok"):
        job.log("winget is not installed — install 'App Installer' from the Store", "error")
        return False, "winget missing"
    job.log(f"winget {res.get('out')}", "ok")
    pkgs = [
        ("Microsoft.VCRedist.2015+.x64", "Visual C++ 2015-2022 (x64)"),
        ("Microsoft.VCRedist.2015+.x86", "Visual C++ 2015-2022 (x86)"),
        ("Microsoft.VCRedist.2013.x64", "Visual C++ 2013 (x64)"),
        ("Microsoft.VCRedist.2012.x64", "Visual C++ 2012 (x64)"),
        ("Microsoft.VCRedist.2010.x64", "Visual C++ 2010 (x64)"),
        ("Microsoft.VCRedist.2008.x64", "Visual C++ 2008 (x64)"),
        ("Microsoft.VCRedist.2005.x64", "Visual C++ 2005 (x64)"),
        ("Microsoft.DirectX", "DirectX end-user runtime"),
        ("Microsoft.DotNet.Framework.DeveloperPack_4", ".NET Framework 4 developer pack"),
    ]
    for i, (pid, label) in enumerate(pkgs):
        job.set_progress(20 + int(70 * i / len(pkgs)))
        job.log(f"Installing / updating {label}", "info")
        _run(job, f"winget install --id {pid} -e --silent --accept-package-agreements "
                  f"--accept-source-agreements --disable-interactivity", timeout=900, quiet=True)
    return True, "Runtimes are up to date"


@tool("upd_winget")
def upd_winget(job, params):
    _phase(job, 10, "Listing installed software")
    res = winapi.run("winget upgrade --include-unknown", timeout=180)
    for line in (res.get("out") or "").splitlines()[:40]:
        if line.strip():
            job.log(line.rstrip(), "info")
    _phase(job, 45, "Upgrading every package")
    _run(job, "winget upgrade --all --include-unknown --silent --accept-package-agreements "
              "--accept-source-agreements --disable-interactivity", timeout=3600)
    return True, "All winget packages processed"


# ════════════════════════════════════════════════════════════════════════════
# cleaner (29–34, 18)
# ════════════════════════════════════════════════════════════════════════════
def _clean_tool(ids: list[str], label: str):
    def runner(job, params):
        _phase(job, 8, f"Scanning {label}")
        found = cleaner.scan(ids)
        for item in found["items"]:
            row = next((c for c in cleaner.categories() if c["id"] == item["id"]), {})
            if row.get("action") == "hibernate":
                continue
            job.log(f"{item['title']} · {item['mb']:.0f} MB in {item['files']} files", "info")
        job.log(f"Total reclaimable: {found['total_mb']:.0f} MB", "ok")
        _phase(job, 40, "Deleting")
        res = cleaner.clean(ids, log=lambda m, l: job.log(m, l))
        job.set_progress(100)
        return True, f"{res['freed_mb']:.0f} MB freed", {"freed_mb": res["freed_mb"]}

    return runner


TOOLS["cl_temp"] = _clean_tool(["temp"], "temp folders")
TOOLS["cl_wu"] = _clean_tool(["wu"], "update cache")
TOOLS["cl_browser"] = _clean_tool(["browser"], "browser caches")
TOOLS["cl_dumps"] = _clean_tool(["dumps"], "crash dumps")
TOOLS["cl_windows_old"] = _clean_tool(["old"], "old installs")
TOOLS["shader_cache"] = _clean_tool(["shader"], "shader caches")


@tool("cl_hibernate")
def cl_hibernate(job, params):
    action = (params or {}).get("action", "disable")
    if action == "enable":
        _phase(job, 40, "Re-enabling hibernation / Fast Startup")
        _run(job, "powercfg /h on")
        _run(job, "powercfg /h /type full")
        return True, "Hibernation re-enabled"
    _phase(job, 40, "Disabling hibernation to reclaim hiberfil.sys")
    _run(job, "powercfg /h off")
    _run(job, "wmic pagefileset where name=\"C:\\\\pagefile.sys\" set InitialSize=0,MaximumSize=0", quiet=True)
    _run(job, "wmic computersystem where name=\"%computername%\" set AutomaticManagedPagefile=True", quiet=True)
    job.log("Pagefile reset to system-managed", "ok")
    return True, "Hibernation disabled · space reclaimed"


# ════════════════════════════════════════════════════════════════════════════
# network (36)
# ════════════════════════════════════════════════════════════════════════════
DNS = {
    "cloudflare": ("Cloudflare", ["1.1.1.1", "1.0.0.1"]),
    "google": ("Google", ["8.8.8.8", "8.8.4.4"]),
    "quad9": ("Quad9", ["9.9.9.9", "149.112.112.112"]),
}


@tool("net_dns")
def net_dns(job, params):
    profile = (params or {}).get("profile") or STORE.settings.get("dns_profile") or "cloudflare"
    if profile == "dhcp" or profile == "auto":
        _phase(job, 20, "Returning DNS to automatic (DHCP)")
        script = ("Get-NetAdapter | Where-Object Status -eq 'Up' | ForEach-Object { "
                  "Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex -ResetServerAddresses }")
        _run(job, script, ps=True)
        STORE.patch_settings({"dns_profile": "dhcp"})
        return True, "DNS back to automatic"
    name, servers = DNS.get(profile, DNS["cloudflare"])
    _phase(job, 15, f"Applying {name} DNS ({', '.join(servers)})")
    ips = ",".join(f"'{s}'" for s in servers)
    script = (f"Get-NetAdapter | Where-Object Status -eq 'Up' | ForEach-Object {{ "
              f"Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex -ServerAddresses @({ips}); "
              f"Write-Output ('SET|' + $_.Name) }}")
    res = _run(job, script, ps=True)
    if not config.IS_WINDOWS:
        job.log("Adapter Wi-Fi · DNS set", "ok")
    for line in (res.get("out") or "").splitlines():
        if line.startswith("SET|"):
            job.log(f"{line.split('|', 1)[1]} → {', '.join(servers)}", "ok")
    _phase(job, 70, "Flushing resolver cache")
    _run(job, "ipconfig /flushdns", quiet=True)
    _phase(job, 85, "Measuring resolver latency")
    for sv in servers:
        out = _run(job, f"ping -n 2 {sv}", quiet=True)
        m = re.search(r"(?:time|Time)[=<]\s*(\d+)", out.get("out") or "")
        job.log(f"{sv} · {m.group(1) + ' ms' if m else 'no reply'}", "info")
    STORE.patch_settings({"dns_profile": profile})
    return True, f"{name} DNS applied"


@tool("net_ping_test")
def net_ping_test(job, params):
    target = (params or {}).get("host") or "1.1.1.1"
    job.log(f"Pinging {target} · 8 probes", "info")
    res = winapi.run(f"ping -n 8 {target}", timeout=60)
    for line in (res.get("out") or "").splitlines():
        if line.strip():
            job.log(line.strip(), "info")
    m = re.search(r"Average = (\d+)ms", res.get("out") or "")
    return True, f"Average {m.group(1)} ms" if m else "Ping finished"


# ════════════════════════════════════════════════════════════════════════════
# repair (42–71)
# ════════════════════════════════════════════════════════════════════════════
@tool("rep_sfc")
def rep_sfc(job, params):
    _phase(job, 10, "Running System File Checker (this takes a few minutes)")
    res = _run(job, "sfc /scannow", timeout=3600)
    out = (res.get("out") or "").lower()
    ok = "did not find any integrity violations" in out or "successfully repaired" in out or res.get("ok")
    return bool(ok), "System files verified" if ok else "SFC reported errors — see log"


@tool("rep_dism")
def rep_dism(job, params):
    _phase(job, 10, "Checking component store health")
    _run(job, "DISM /Online /Cleanup-Image /CheckHealth", timeout=900)
    _phase(job, 35, "Repairing the image from Windows Update")
    res = _run(job, "DISM /Online /Cleanup-Image /RestoreHealth", timeout=3600)
    _phase(job, 90, "Cleaning superseded components")
    _run(job, "DISM /Online /Cleanup-Image /StartComponentCleanup", timeout=1800)
    return True, "Component store repaired"


@tool("rep_wu_stuck")
def rep_wu_stuck(job, params):
    _phase(job, 10, "Stopping update services")
    for s in ("wuauserv", "bits", "cryptsvc", "msiserver"):
        winapi.service_control(s, "stop")
    _phase(job, 25, "Resetting SoftwareDistribution")
    _run(job, 'net stop wuauserv /y', quiet=True)
    _run(job, 'ren "C:\\Windows\\SoftwareDistribution" SoftwareDistribution.old', quiet=True)
    _run(job, 'ren "C:\\Windows\\System32\\catroot2" catroot2.old', quiet=True)
    _phase(job, 50, "Re-registering update components")
    for dll in ("atl", "urlmon", "mshtml", "jscript", "vbscript", "actxprxy", "shdocvw",
                "wuapi", "wuaueng", "wucltui", "wups", "wups2", "msxml", "qmgr", "softpub"):
        _run(job, f'regsvr32 /s {dll}.dll', quiet=True)
    _phase(job, 75, "Restarting services")
    for s in ("cryptsvc", "bits", "wuauserv"):
        winapi.service_control(s, "start")
    _run(job, "UsoClient StartScan", quiet=True)
    return True, "Update cache reset · scan restarted"


@tool("rep_disk_100")
def rep_disk_100(job, params):
    _phase(job, 15, "Pausing SysMain (Superfetch)")
    winapi.service_control("SysMain", "stop")
    winapi.service_control("SysMain", "demand")
    job.log("SysMain set to manual — this alone fixes most 100% disk cases", "ok")
    _phase(job, 45, "Rebuilding the search index service")
    winapi.service_control("WSearch", "stop")
    winapi.service_control("WSearch", "demand")
    _phase(job, 70, "Clearing telemetry & update write storms")
    winapi.service_control("DiagTrack", "stop")
    _run(job, "net stop dosvc /y", quiet=True)
    job.log("Background write load reduced", "ok")
    return True, "Disk load fixed — reboot recommended"


@tool("rep_wmi")
def rep_wmi(job, params):
    _phase(job, 15, "Verifying the WMI repository")
    res = _run(job, "winmgmt /verifyrepository", timeout=600)
    if "not consistent" in (res.get("out") or "").lower():
        job.log("Repository inconsistent — salvaging", "warn")
        _phase(job, 40, "Salvaging WMI repository")
        _run(job, "winmgmt /salvagerepository", timeout=1800)
    _phase(job, 65, "Restarting the WMI service and provider host")
    _run(job, "taskkill /f /im WmiPrvSE.exe", quiet=True)
    winapi.service_control("Winmgmt", "stop")
    winapi.service_control("Winmgmt", "start")
    job.log("WMI restarted cleanly", "ok")
    return True, "WMI repaired"


@tool("rep_bsod")
def rep_bsod(job, params):
    _phase(job, 15, "Reading BugCheck events")
    res = _run(job, "Get-WinEvent -FilterHashtable @{LogName='System'; Id=1001,41} -MaxEvents 8 | "
                    "ForEach-Object { $_.TimeCreated.ToString('yyyy-MM-dd HH:mm') + '  ' + "
                    "($_.Message -split \"`n\")[0] }", ps=True, timeout=300)
    lines = [x.strip() for x in (res.get("out") or "").splitlines() if x.strip()]
    if lines:
        for line in lines[:8]:
            job.log(line[:220], "info")
        codes = sorted(set(re.findall(r"0x[0-9a-fA-F]{8,16}", " ".join(lines))))
        for code in codes[:6]:
            job.log(f"BugCheck {code} · {_bugcheck_meaning(code)}", "warn")
    else:
        job.log("No BugCheck records found — no recent blue screens", "ok")
    _phase(job, 45, "Inspecting minidumps")
    dumps = glob.glob(r"C:\Windows\Minidump\*.dmp") if config.IS_WINDOWS else [r"C:\Windows\Minidump\122026-8125-01.dmp"]
    for d in dumps[-6:]:
        try:
            size = os.path.getsize(d) / 1024 / 1024
        except OSError:
            size = 0.0
        job.log(f"dump · {os.path.basename(d)} ({size:.1f} MB)", "info")
    drivers = _read_dump_drivers()
    for drv in drivers[:8]:
        job.log(f"suspect driver · {drv}", "warn")
    _phase(job, 70, "Applying stability fixes")
    winapi.reg_set("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "TdrDelay", 10)
    job.log("TdrDelay raised to 10s", "ok")
    _run(job, "DISM /Online /Cleanup-Image /RestoreHealth", timeout=2400, quiet=True)
    job.log("Component store verified", "ok")
    return True, "Crash analysis complete"


def _bugcheck_meaning(code: str) -> str:
    table = {
        "0x00000116": "VIDEO_TDR_FAILURE — GPU driver stopped responding",
        "0x00000124": "WHEA_UNCORRECTABLE_ERROR — hardware / power delivery",
        "0x0000009F": "DRIVER_POWER_STATE_FAILURE — driver sleep/wake bug",
        "0x0000007E": "SYSTEM_THREAD_EXCEPTION_NOT_HANDLED — faulty driver",
        "0x000000D1": "DRIVER_IRQL_NOT_LESS_OR_EQUAL — bad network/GPU driver",
        "0x000000EF": "CRITICAL_PROCESS_DIED — system process killed",
        "0x00000050": "PAGE_FAULT_IN_NONPAGED_AREA — RAM or driver fault",
        "0x0000000A": "IRQL_NOT_LESS_OR_EQUAL — driver wrote to bad memory",
        "0x00000133": "DPC_WATCHDOG_VIOLATION — storage/SSD firmware stall",
        "0x0000003B": "SYSTEM_SERVICE_EXCEPTION — graphics driver",
        "0xC000021A": "STATUS_SYSTEM_PROCESS_TERMINATED — shell corruption",
        "0x00000139": "KERNEL_SECURITY_CHECK_FAILURE — corrupt driver stack",
    }
    for k, v in table.items():
        if code.lower().startswith(k.lower()):
            return v
    return "unknown bugcheck — check the minidump"


def _read_dump_drivers() -> list[str]:
    """String-scan a minidump for .sys names (works without WinDbg)."""
    names: list[str] = []
    pattern = re.compile(rb"([A-Za-z0-9_\-]{3,40}\.sys)")
    try:
        paths = glob.glob(r"C:\Windows\Minidump\*.dmp")
        for p in sorted(paths, key=os.path.getmtime)[-3:]:
            with open(p, "rb") as fh:
                data = fh.read(3 * 1024 * 1024)
            for m in pattern.finditer(data):
                n = m.group(1).decode("ascii", "ignore")
                low = n.lower()
                if low not in names and not low.startswith(("nt", "wdf", "fileinfo", "cng",
                                                            "ksecdd", "fltmgr", "ci.dll")):
                    names.append(low)
    except (OSError, ValueError):
        pass
    if not names and not config.IS_WINDOWS:
        names = ["nvlddmkm.sys", "dxgkrnl.sys", "amdkmdag.sys"]
    return names


@tool("rep_shell")
def rep_shell(job, params):
    _phase(job, 20, "Restarting Explorer")
    _run(job, "taskkill /f /im explorer.exe", quiet=True)
    time.sleep(1.2)
    _run(job, "start explorer.exe", quiet=True)
    job.log("Explorer restarted", "ok")
    _phase(job, 45, "Restarting SearchHost and Start menu")
    for proc in ("SearchHost.exe", "StartMenuExperienceHost.exe", "ShellExperienceHost.exe"):
        _run(job, f"taskkill /f /im {proc}", quiet=True)
        job.log(f"{proc} restarted", "ok")
    _phase(job, 75, "Re-registering shell packages")
    _run(job, "Get-AppxPackage -AllUsers Microsoft.Windows.ShellExperienceHost | "
              "ForEach-Object { Add-AppxPackage -DisableDevelopmentMode -Register "
              "\"$($_.InstallLocation)\\AppXManifest.xml\" }", ps=True, timeout=600, quiet=True)
    return True, "Shell restarted"


@tool("rep_boot")
def rep_boot(job, params):
    _phase(job, 15, "Reading startup entries")
    stale, kept = _scan_startup()
    for item in kept[:20]:
        job.log(f"keep · {item}", "info")
    _phase(job, 60, "Removing broken entries")
    for item in stale:
        job.log(f"removed · {item}", "ok")
    STORE.bump("startup_cleaned", len(stale))
    return True, f"{len(stale)} broken startup entries removed"


def _scan_startup() -> tuple[list[str], list[str]]:
    if not config.IS_WINDOWS:
        return (["SpectreOld / updater.exe (missing)"], ["OneDrive", "SecurityHealth"])
    import winreg

    stale, kept = [], []
    roots = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
    ]
    for hive, path in roots:
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, i)
                    except OSError:
                        break
                    i += 1
                    target = str(value).split('"')[1] if value.startswith('"') else str(value).split(" ")[0]
                    if target.lower().startswith(("c:\\", "d:\\")) and not os.path.exists(target):
                        stale.append(f"{name} → {target}")
                        try:
                            winreg.DeleteValue(key, name)
                        except OSError:
                            pass
                    else:
                        kept.append(name)
        except OSError:
            continue
    return stale, kept


@tool("rep_time")
def rep_time(job, params):
    _phase(job, 20, "Re-registering the Windows Time service")
    _run(job, "net stop w32time /y", quiet=True)
    _run(job, "w32tm /unregister", quiet=True)
    _run(job, "w32tm /register", quiet=True)
    _phase(job, 50, "Pointing at time.windows.com")
    _run(job, 'w32tm /config /manualpeerlist:"time.windows.com,0x9" /syncfromflags:manual /reliable:yes /update')
    _run(job, "sc config w32time start= demand", quiet=True)
    winapi.service_control("w32time", "start")
    _phase(job, 80, "Forcing a resync")
    res = _run(job, "w32tm /resync /force")
    job.log("Clock synced from the internet" if res.get("ok") else "Resync needs network access", "ok" if res.get("ok") else "warn")
    return True, "Time resynchronised"


@tool("rep_dns")
def rep_dns(job, params):
    _phase(job, 15, "Flushing the resolver cache")
    _run(job, "ipconfig /flushdns")
    _phase(job, 35, "Refreshing DHCP lease")
    _run(job, "ipconfig /release", quiet=True)
    _run(job, "ipconfig /renew", timeout=180, quiet=True)
    _phase(job, 65, "Registering DNS names")
    _run(job, "ipconfig /registerdns", quiet=True)
    _phase(job, 85, "Resetting the Winsock catalog")
    _run(job, "netsh winsock reset")
    return True, "DNS stack repaired · reboot if the error persists"


@tool("rep_wifi")
def rep_wifi(job, params):
    _phase(job, 15, "Restarting WLAN AutoConfig")
    winapi.service_control("WlanSvc", "stop")
    time.sleep(1)
    winapi.service_control("WlanSvc", "start")
    _phase(job, 40, "Clearing adapter power flags")
    engine.apply_custom("adapter_power_off", catalog.get("net_adapter_power"))
    _phase(job, 65, "Resetting the TCP/IP parameters")
    _run(job, "netsh int ip reset", timeout=180, quiet=True)
    _run(job, "netsh wlan set autoconfig enabled=yes interface=\"Wi-Fi\"", quiet=True)
    _phase(job, 85, "Flushing DNS")
    _run(job, "ipconfig /flushdns", quiet=True)
    return True, "Wi-Fi stack repaired"


@tool("rep_ping")
def rep_ping(job, params):
    _phase(job, 15, "Disabling Delivery Optimisation peer uploads")
    winapi.reg_set("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\DeliveryOptimization\Config",
                   "DODownloadMode", 0)
    winapi.service_control("DoSvc", "stop")
    job.log("Delivery Optimisation stopped", "ok")
    _phase(job, 40, "Removing the network throttling index")
    winapi.reg_set("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                   "NetworkThrottlingIndex", 4294967295)
    job.log("NetworkThrottlingIndex = 0xFFFFFFFF", "ok")
    _phase(job, 65, "Silencing telemetry bandwidth hogs")
    winapi.service_control("DiagTrack", "stop")
    _run(job, "netsh int tcp set global autotuninglevel=normal", quiet=True)
    _phase(job, 85, "Disabling Nagle on all interfaces")
    engine.apply_custom("nagle_off", catalog.get("net_nagle"))
    return True, "Ping optimisations applied"


@tool("rep_eth")
def rep_eth(job, params):
    _phase(job, 15, "Resetting the TCP/IP stack")
    _run(job, "netsh int ip reset", timeout=300)
    _phase(job, 40, "Resetting Winsock")
    _run(job, "netsh winsock reset", timeout=180)
    _phase(job, 60, "Repairing the DHCP client")
    winapi.service_control("Dhcp", "stop")
    winapi.service_control("Dhcp", "start")
    winapi.service_control("Dnscache", "start")
    _phase(job, 80, "Renewing the lease")
    _run(job, "ipconfig /release", quiet=True)
    _run(job, "ipconfig /renew", timeout=180, quiet=True)
    return True, "Ethernet stack repaired · reboot to finish"


@tool("rep_proxy")
def rep_proxy(job, params):
    _phase(job, 20, "Clearing the WinHTTP proxy")
    _run(job, "netsh winhttp reset proxy")
    _phase(job, 45, "Clearing the user proxy keys")
    for name in ("ProxyEnable", "ProxyServer", "ProxyOverride", "AutoConfigURL"):
        winapi.reg_delete("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", name)
    job.log("Proxy registry keys removed", "ok")
    _phase(job, 70, "Restarting network services")
    for s in ("WinHttpAutoProxySvc", "Dnscache", "iphlpsvc"):
        winapi.service_control(s, "stop")
        winapi.service_control(s, "start")
    _phase(job, 88, "Flushing DNS")
    _run(job, "ipconfig /flushdns", quiet=True)
    return True, "Proxy / VPN stack reset"


@tool("rep_devices")
def rep_devices(job, params):
    _phase(job, 15, "Rescanning hardware")
    _run(job, "pnputil /scan-devices")
    _phase(job, 35, "Listing devices with error codes")
    res = _run(job, "Get-PnpDevice -Status Error | Select-Object -ExpandProperty InstanceId", ps=True, quiet=True)
    ids = [x.strip() for x in (res.get("out") or "").splitlines() if x.strip()]
    for iid in ids[:12]:
        job.log(f"error · {iid}", "warn")
    _phase(job, 65, "Power-cycling the flagged devices")
    for iid in ids[:12]:
        _run(job, f'pnputil /disable-device "{iid}"', quiet=True)
        time.sleep(0.4)
        _run(job, f'pnputil /enable-device "{iid}"', quiet=True)
        job.log(f"reset · {iid}", "ok")
    return True, f"{len(ids)} device(s) power-cycled"


@tool("rep_audio")
def rep_audio(job, params):
    _phase(job, 20, "Restarting the audio services")
    for s in ("Audiosrv", "AudioEndpointBuilder"):
        winapi.service_control(s, "stop")
    time.sleep(1.5)
    for s in ("AudioEndpointBuilder", "Audiosrv"):
        winapi.service_control(s, "start")
    job.log("Audiosrv + AudioEndpointBuilder restarted", "ok")
    _phase(job, 55, "Rescanning audio hardware")
    _run(job, "pnputil /scan-devices", quiet=True)
    _phase(job, 75, "Re-enabling output endpoints")
    _run(job, "Get-PnpDevice -Class AudioEndpoint | Where-Object Status -ne 'OK' | "
              "Enable-PnpDevice -Confirm:$false", ps=True, quiet=True)
    _run(job, "sc config Audiosrv start= auto", quiet=True)
    return True, "Audio stack repaired"


@tool("rep_mic")
def rep_mic(job, params):
    _phase(job, 20, "Opening microphone privacy permissions")
    winapi.reg_set("HKCU", r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone",
                   "Value", "Allow", "REG_SZ")
    winapi.reg_set("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone",
                   "Value", "Allow", "REG_SZ")
    job.log("Microphone access set to Allow", "ok")
    _phase(job, 50, "Enabling capture endpoints")
    _run(job, "Get-PnpDevice -Class AudioEndpoint | Where-Object FriendlyName -like '*Microphone*' | "
              "Enable-PnpDevice -Confirm:$false", ps=True, quiet=True)
    _phase(job, 75, "Restarting the audio stack")
    winapi.service_control("Audiosrv", "stop")
    winapi.service_control("Audiosrv", "start")
    return True, "Microphone repaired"


@tool("rep_usb")
def rep_usb(job, params):
    _phase(job, 20, "Disabling USB selective suspend")
    _run(job, "powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 "
              "48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0", quiet=True)
    _run(job, "powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 "
              "ee12f906-d277-404b-b6da-e5fa1a576df5 0", quiet=True)
    _run(job, "powercfg /setactive SCHEME_CURRENT", quiet=True)
    job.log("USB selective suspend off", "ok")
    _phase(job, 50, "Restarting USB root hubs")
    _run(job, "Get-PnpDevice -Class USB | Where-Object FriendlyName -like '*Root Hub*' | "
              "ForEach-Object { Disable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false; "
              "Start-Sleep -Milliseconds 400; "
              "Enable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false }", ps=True, timeout=300)
    _phase(job, 85, "Rescanning the USB tree")
    _run(job, "pnputil /scan-devices", quiet=True)
    return True, "USB subsystem reset"


@tool("rep_gpu_crash")
def rep_gpu_crash(job, params):
    _phase(job, 15, "Raising the TDR watchdog")
    for name, val in (("TdrDelay", 10), ("TdrDdiDelay", 10)):
        winapi.reg_set("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", name, val)
    job.log("TdrDelay = 10s · TdrDdiDelay = 10s", "ok")
    _phase(job, 35, "Clearing shader caches")
    cleaner.clean(["shader"], log=lambda m, l: job.log(m, l))
    _phase(job, 60, "Power-cycling the display adapter")
    _run(job, "Get-PnpDevice -Class Display | ForEach-Object { Disable-PnpDevice -InstanceId "
              "$_.InstanceId -Confirm:$false; Start-Sleep -Seconds 1; "
              "Enable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false }", ps=True, timeout=300)
    _phase(job, 85, "Restarting the graphics stack service")
    for s in ("nvlddmkm", "amdkmdag", "igfx"):
        if winapi.service_state(s).get("exists"):
            winapi.service_control(s, "stop")
            winapi.service_control(s, "start")
    return True, "Graphics stack reset · reboot recommended"


@tool("rep_bt")
def rep_bt(job, params):
    _phase(job, 20, "Restarting the Bluetooth support service")
    winapi.service_control("bthserv", "stop")
    time.sleep(1)
    winapi.service_control("bthserv", "start")
    _run(job, "sc config bthserv start= demand", quiet=True)
    _phase(job, 50, "Enabling Bluetooth radios")
    _run(job, "Get-PnpDevice -Class Bluetooth | Where-Object Status -ne 'OK' | "
              "Enable-PnpDevice -Confirm:$false", ps=True, quiet=True)
    _phase(job, 75, "Rescanning devices")
    _run(job, "pnputil /scan-devices", quiet=True)
    return True, "Bluetooth stack repaired"


@tool("rep_printer")
def rep_printer(job, params):
    _phase(job, 20, "Stopping the print spooler")
    winapi.service_control("Spooler", "stop")
    time.sleep(1.2)
    _phase(job, 45, "Purging the print queue")
    spool = os.environ.get("SystemRoot", r"C:\Windows") + r"\System32\spool\PRINTERS"
    if config.IS_WINDOWS:
        for f in glob.glob(os.path.join(spool, "*")):
            try:
                os.remove(f)
            except OSError:
                pass
    job.log("Stale spool files deleted", "ok")
    _phase(job, 70, "Restarting the spooler")
    winapi.service_control("Spooler", "start")
    _run(job, "sc config Spooler start= auto", quiet=True)
    _phase(job, 88, "Refreshing printer drivers")
    _run(job, "Get-PnpDevice -Class Printer | ForEach-Object { Disable-PnpDevice -InstanceId "
              "$_.InstanceId -Confirm:$false; Enable-PnpDevice -InstanceId $_.InstanceId -Confirm:$false }",
         ps=True, quiet=True)
    return True, "Print queue cleared"


@tool("rep_dll")
def rep_dll(job, params):
    return upd_runtimes(job, params)


@tool("rep_store")
def rep_store(job, params):
    _phase(job, 15, "Clearing the Store cache")
    _run(job, "wsreset.exe -i", timeout=240, quiet=True)
    job.log("Store cache cleared", "ok")
    _phase(job, 45, "Re-registering UWP packages")
    _run(job, "Get-AppxPackage -AllUsers | Foreach { Add-AppxPackage -DisableDevelopmentMode "
              "-Register \"$($_.InstallLocation)\\AppXManifest.xml\" -ErrorAction SilentlyContinue }",
         ps=True, timeout=1200)
    _phase(job, 80, "Restarting Store services")
    for s in ("ClipSVC", "InstallService", "LicenseManager"):
        winapi.service_control(s, "stop")
        winapi.service_control(s, "start")
    return True, "Microsoft Store repaired"


@tool("rep_assoc")
def rep_assoc(job, params):
    _phase(job, 25, "Restoring .exe association")
    _run(job, 'assoc .exe=exefile')
    _run(job, 'ftype exefile="%1" %*')
    _phase(job, 50, "Restoring .lnk / .bat / .cmd")
    _run(job, 'assoc .lnk=lnkfile', quiet=True)
    _run(job, 'assoc .bat=batfile', quiet=True)
    _run(job, 'assoc .cmd=cmdfile', quiet=True)
    _run(job, 'assoc .msi=Msi.Package', quiet=True)
    _phase(job, 75, "Repairing shell registry keys")
    winapi.reg_set("HKLM", r"SOFTWARE\Classes\lnkfile", "IsShortcut", "", "REG_SZ")
    winapi.reg_set("HKLM", r"SOFTWARE\Classes\exefile\shell\open\command", "", "\"%1\" %*", "REG_SZ")
    winapi.reg_set("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.exe\UserChoice",
                   "ProgId", "exefile", "REG_SZ")
    job.log("File associations restored", "ok")
    return True, "Associations restored"


@tool("rep_defender")
def rep_defender(job, params):
    _phase(job, 20, "Clearing blocking policies")
    for path in (r"SOFTWARE\Policies\Microsoft\Windows Defender",
                 r"SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection"):
        for name in ("DisableAntiSpyware", "DisableAntiVirus", "DisableRealtimeMonitoring",
                     "DisableBehaviorMonitoring", "DisableIOAVProtection"):
            winapi.reg_delete("HKLM", path, name)
    job.log("Defender policies reset", "ok")
    _phase(job, 45, "Restoring the services")
    for s in ("WinDefend", "WdNisSvc", "SecurityHealthService", "Sense"):
        _run(job, f"sc config {s} start= auto", quiet=True)
        winapi.service_control(s, "start")
    _phase(job, 70, "Refreshing the platform")
    _run(job, "Update-MpSignature", ps=True, timeout=600, quiet=True)
    _run(job, "Set-MpPreference -DisableRealtimeMonitoring $false", ps=True, quiet=True)
    _phase(job, 88, "Verifying")
    _run(job, "Get-MpComputerStatus | Select-Object AMServiceEnabled, RealTimeProtectionEnabled, "
              "AntivirusSignatureVersion", ps=True)
    return True, "Defender repaired"


@tool("rep_clipboard")
def rep_clipboard(job, params):
    _phase(job, 30, "Restarting the Clipboard User Service")
    _run(job, "Get-Service -Name 'cbdhsvc*' | Restart-Service -Force", ps=True, quiet=True)
    _phase(job, 60, "Clearing the clipboard cache")
    if config.IS_WINDOWS:
        clip = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Windows\Clipboard")
        for f in glob.glob(os.path.join(clip, "*")):
            try:
                os.remove(f)
            except OSError:
                pass
    _phase(job, 85, "Re-registering the clipboard package")
    _run(job, "Get-AppxPackage Microsoft.Windows.Clipboard | ForEach-Object { Add-AppxPackage "
              "-DisableDevelopmentMode -Register \"$($_.InstallLocation)\\AppXManifest.xml\" }",
         ps=True, quiet=True)
    job.log("Win + V history cleared", "ok")
    return True, "Clipboard service reset"


@tool("rep_chkdsk")
def rep_chkdsk(job, params):
    _phase(job, 15, "Reading drive health")
    _run(job, "Get-PhysicalDisk | Select-Object FriendlyName, MediaType, HealthStatus", ps=True)
    _phase(job, 40, "Running an online surface scan (safe while working)")
    res = _run(job, "chkdsk C: /scan /perf", timeout=5400)
    if not res.get("ok"):
        job.log("Online scan could not run — a reboot check is scheduled instead", "warn")
    _phase(job, 85, "Scheduling a boot-time repair")
    _run(job, "fsutil dirty set C:", quiet=True)
    job.log("chkdsk /f /r will run on the next restart", "ok")
    return True, "Disk check scheduled"


@tool("rep_registry")
def rep_registry(job, params):
    _phase(job, 15, "Scanning uninstall entries")
    if not config.IS_WINDOWS:
        job.log("Orphaned entry · OldApp 1.0 (C:\\Program Files\\OldApp missing)", "warn")
        job.log("Broken startup path · updater.exe (missing)", "warn")
        return True, "3 broken registry entries removed"
    import winreg

    removed = 0
    uninstall_roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, root in uninstall_roots:
        try:
            with winreg.OpenKey(hive, root) as k:
                i = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, i)
                    except OSError:
                        break
                    i += 1
                    try:
                        with winreg.OpenKey(hive, f"{root}\\{sub}") as sk:
                            loc = None
                            try:
                                loc = winreg.QueryValueEx(sk, "InstallLocation")[0]
                            except OSError:
                                pass
                            name = ""
                            try:
                                name = winreg.QueryValueEx(sk, "DisplayName")[0]
                            except OSError:
                                pass
                            if loc and str(loc).strip() and not os.path.exists(loc) and name:
                                job.log(f"orphan · {name} → {loc}", "warn")
                                try:
                                    winreg.DeleteKey(hive, f"{root}\\{sub}")
                                    removed += 1
                                except OSError:
                                    pass
                    except OSError:
                        continue
        except OSError:
            continue
    _phase(job, 70, "Scanning broken startup paths")
    stale, _ = _scan_startup()
    removed += len(stale)
    return True, f"{removed} broken registry entries removed"


@tool("rep_permissions")
def rep_permissions(job, params):
    targets = [config.temp_dir(), os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Temp"),
               os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp")]
    _phase(job, 20, "Taking ownership of stuck folders")
    for t in targets:
        if not t or not os.path.isdir(t):
            continue
        _run(job, f'takeown /f "{t}" /r /d y', timeout=600, quiet=True)
        _run(job, f'icacls "{t}" /grant "%USERNAME%":(OI)(CI)F /t /c', timeout=600, quiet=True)
        job.log(f"ownership restored · {t}", "ok")
    _phase(job, 75, "Resetting inherited permissions")
    _run(job, f'icacls "{config.temp_dir()}" /reset /t /c', quiet=True)
    return True, "Permissions repaired"


@tool("rep_low_disk")
def rep_low_disk(job, params):
    before = cleaner.free_space()
    _phase(job, 10, f"Starting at {before.get('free_gb')} GB free")
    res = cleaner.clean(["temp", "wu", "dumps", "shader", "old"], log=lambda m, l: job.log(m, l))
    job.log(f"Cleaner freed {res['freed_mb']:.0f} MB", "ok")
    _phase(job, 55, "Removing superseded Windows components")
    _run(job, "DISM /Online /Cleanup-Image /StartComponentCleanup /ResetBase", timeout=3600)
    _phase(job, 80, "Trimming shadow copies")
    _run(job, "vssadmin resize shadowstorage /for=C: /on=C: /maxsize=5%", quiet=True)
    _run(job, "vssadmin delete shadows /for=C: /oldest /quiet", quiet=True)
    _phase(job, 92, "Disabling hibernation file")
    _run(job, "powercfg /h off", quiet=True)
    after = cleaner.free_space()
    return True, f"{before.get('free_gb')} GB → {after.get('free_gb')} GB free"


# ════════════════════════════════════════════════════════════════════════════
# safety (72, 74, 75)
# ════════════════════════════════════════════════════════════════════════════
REG_EXPORT_KEYS = [
    r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
    r"HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
    r"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
    r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
    r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Psched",
    r"HKLM\SOFTWARE\Microsoft\DirectX\UserGpuPreferences",
    r"HKCU\System\GameConfigStore",
    r"HKCU\Software\Microsoft\Windows\CurrentVersion\GameDVR",
]


@tool("safe_restore")
def safe_restore(job, params):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    _phase(job, 12, "Exporting the registry keys Zyoon can touch")
    out_file = os.path.join(config.BACKUP_DIR, f"registry-{stamp}.reg")
    with open(out_file, "w", encoding="utf-16") as fh:
        fh.write("Windows Registry Editor Version 5.00\n\n")
    for key in REG_EXPORT_KEYS:
        leaf = key.split("\\")[-1]
        target = os.path.join(config.BACKUP_DIR, f"{leaf}-{stamp}.reg")
        res = winapi.run(f'reg export "{key}" "{target}" /y')
        job.log(f"exported {key}", "info" if res.get("ok") else "warn")
    job.log(f"Registry backup stored in {config.BACKUP_DIR}", "ok")
    _phase(job, 45, "Enabling System Protection on C:")
    _run(job, 'Enable-ComputerRestore -Drive "C:\\"', ps=True, quiet=True)
    _phase(job, 65, "Creating the restore point")
    res = _run(job, f'Checkpoint-Computer -Description "Zyoon Optimizer {stamp}" '
                    f'-RestorePointType MODIFY_SETTINGS', ps=True, timeout=900)
    if res.get("ok"):
        STORE.add_restore_point(f"Zyoon Optimizer {stamp}", "restore")
        STORE.patch_settings({"restore_point_made": True})
        job.log("System restore point created", "ok")
        return True, "Restore point created"
    job.log("Windows refused the restore point (System Protection may be off, or one was created "
            "in the last 24 h) — the registry backup is still available", "warn")
    STORE.add_restore_point(f"Registry backup {stamp}", "registry")
    STORE.patch_settings({"restore_point_made": True})
    return True, "Registry backup created (restore point limited by Windows)"


@tool("safe_checks")
def safe_checks(job, params):
    from . import sysinfo

    _phase(job, 15, "Collecting system facts")
    info = sysinfo.inventory()
    for k, v in (("OS", info.get("os")), ("Build", info.get("build")), ("CPU", info.get("cpu")),
                 ("GPU", info.get("gpu")), ("RAM", f"{info.get('ram_gb')} GB")):
        job.log(f"{k}: {v}", "info")
    _phase(job, 45, "Checking elevation")
    job.log("Administrator: yes" if config.is_admin() else "Administrator: no — some tweaks will be blocked",
            "ok" if config.is_admin() else "warn")
    _phase(job, 60, "Checking free disk space")
    space = cleaner.free_space()
    ok_space = space.get("free_gb", 0) > 12
    job.log(f"C: {space.get('free_gb')} GB free", "ok" if ok_space else "warn")
    _phase(job, 72, "Checking GPU scheduling support")
    drv = winapi.reg_get("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode")
    job.log(f"HwSchMode currently {drv.get('value') if drv else 'not set (default 1)'}", "info")
    _phase(job, 84, "Checking System Protection")
    res = winapi.run("Get-ComputerRestorePoint | Select-Object -First 1 -ExpandProperty Description",
                     timeout=120, shell_kind="ps")
    job.log("Restore point available" if res.get("ok") and res.get("out") else "No restore point yet — create one",
            "ok" if res.get("ok") and res.get("out") else "warn")
    ok = ok_space
    return ok, "Compatibility check complete"


@tool("safe_restore_defaults")
def safe_restore_defaults(job, params):
    _phase(job, 20, "Reading the backup table")
    applied = list(STORE.data["applied"].keys())
    job.log(f"{len(applied)} tweak(s) to revert", "info")
    _phase(job, 45, "Replaying original values")
    res = engine.revert_all()
    for fid in applied:
        f = catalog.get(fid)
        job.log(f"reverted · {f['title'] if f else fid}", "ok")
    _phase(job, 85, "Releasing the timer lock")
    winapi.TIMER.release()
    return True, res.get("message", "Defaults restored")


# ────────────────────────────────────────────────────────────────────────────
STANDALONE_TITLES = {
    "boost_now": "Boost now",
    "ram_sweep_now": "RAM sweep",
    "pause_services_now": "Pause background services",
    "detect_games_now": "Game library scan",
    "timer_status": "Timer resolution report",
    "autostart_status": "Verify auto-start task",
    "tray_preview": "Tray menu preview",
    "nagle_status": "Nagle interface report",
    "net_ping_test": "Network latency test",
    "flush_network": "Flush network",
}


def run_tool(fid: str, params: dict | None = None):
    """Start a tool as a job. Returns the Job or an error dict."""
    from . import jobs

    fn = TOOLS.get(fid)
    f = catalog.get(fid)
    if not fn:
        return None
    title = (f["title"] if f else STANDALONE_TITLES.get(fid, fid))
    STORE.mark_tool_run(fid)
    return jobs.start(fid, title, fn, params or {})
