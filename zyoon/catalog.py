"""The Zyoon feature catalog — all 76 tweaks, tools and daemons in one place.

Every entry is declarative so the executor, the GUI and the revert engine all
read from the same source of truth.

kinds
-----
tweak    registry / service / command steps that can be reverted
tool     a one-shot maintenance or repair job (cleaner, updater, fixer)
setting  a background daemon toggle stored in settings
"""
from __future__ import annotations

# ── sections ────────────────────────────────────────────────────────────────
SECTIONS = [
    {"id": "daemon", "num": 1, "title": "Automation", "sub": "24/7 silent daemon, tray, RAM guard & game detection"},
    {"id": "cpu", "num": 2, "title": "CPU & Power", "sub": "Unpark cores and keep the processor light"},
    {"id": "gpu", "num": 3, "title": "GPU Power", "sub": "Shift load to the GPU and keep frames scheduled"},
    {"id": "latency", "num": 4, "title": "FPS & Latency", "sub": "Timers, fullscreen and visual effects"},
    {"id": "updates", "num": 5, "title": "Updates", "sub": "Drivers, firmware, runtimes and apps"},
    {"id": "cleaner", "num": 6, "title": "Cleaner", "sub": "Junk, caches, privacy and free space"},
    {"id": "network", "num": 7, "title": "Network", "sub": "DNS, Nagle, TCP tuning and adapters"},
    {"id": "repair", "num": 8, "title": "Repair", "sub": "One-click fixes for 30 common Windows errors"},
    {"id": "safety", "num": 9, "title": "Safety", "sub": "Backups, whitelist, rollback and logs"},
]

SECTION_LABEL = {s["id"]: s["title"] for s in SECTIONS}

SP = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
POWER_BASE = r"SYSTEM\CurrentControlSet\Control\Power"
GRAPHICS = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
COREPARK = POWER_BASE + r"\PowerSettings\54533251-82be-4824-96c1-47b60b740d00\0cc5b647-c1df-4637-891a-dec35c318583"
SUB_PROCESSOR = "54533251-82be-4824-96c1-47b60b740d00"

FEATURES: list[dict] = []


def feature(**kw) -> dict:
    base = {
        "kind": "tweak",
        "risk": "low",
        "admin": True,
        "restart": False,
        "danger": False,
        "steps": [],
        "quick": False,
        "tags": [],
    }
    base.update(kw)
    FEATURES.append(base)
    return base


def reg(hive, path, name, value, vtype="REG_DWORD"):
    return {"k": "reg", "hive": hive, "path": path, "name": name, "value": value, "type": vtype}


def cmd(command, undo=None, ps=False):
    return {"k": "cmd", "cmd": command, "undo": undo, "ps": ps}


def svc(name, action="stop", start=None):
    """action: stop|start|pause ; start: disable|manual|auto (persisted startup type)"""
    return {"k": "svc", "name": name, "action": action, "start": start}


# ════════════════════════════════════════════════════════════════════════════
# SECTION 1 · Silent daemon
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="silent_autostart", num=1, section="daemon", kind="setting", setting="autostart",
    title="Silent Windows auto-start (no UAC popup)",
    desc="Registers a Task Scheduler entry with highest privileges so Zyoon boots with Windows "
         "before the desktop appears, with zero administrator prompts.",
    why="A scheduled task with RunLevel=HighestAvailable starts elevated without a UAC dialog. "
        "Trigger is 'At log on' with a 30s delay, hidden window, battery-proof.",
    impact="High", risk="low",
    action={"id": "autostart_status", "label": "Verify task"},
    tags=["boot", "uac", "tray"],
)
feature(
    id="tray_daemon", num=2, section="daemon", kind="setting", setting="tray_daemon",
    title="Minimize-to-tray 24/7 daemon",
    desc="Closing the window never quits: Zyoon drops to the system tray and keeps every guard "
         "running indefinitely — no timer, no session limit.",
    why="The HTTP server, monitor threads and tray icon share one process. Closing the WebView "
        "window only hides it; the daemon keeps ticking until you pick Exit from the tray.",
    impact="High",
    action={"id": "hide_window", "label": "Test hide to tray"},
    tags=["tray"],
)
feature(
    id="ram_guard", num=3, section="daemon", kind="setting", setting="ram_guard",
    title="Unlimited smart RAM guard",
    desc="Checks memory every few seconds. Above your threshold it trims every process working set "
         "(EmptyWorkingSet) and flushes the standby list — no size limit, no expiry.",
    why="EmptyWorkingSet pushes private pages to the standby list; NtSetSystemInformation "
        "(SystemMemoryListInformation) then purges it. Nothing is closed, so no app loses state.",
    impact="High",
    action={"id": "ram_sweep_now", "label": "Sweep RAM now"},
    tags=["ram", "monitor"],
)
feature(
    id="game_detector", num=4, section="daemon", kind="setting", setting="game_detector",
    title="Instant game & heavy app detector",
    desc="Scans running processes every 2 seconds. The moment a game launches, gaming tweaks switch "
         "on; when it exits, everything returns to normal mode automatically.",
    why="Detection combines an executable signature list (steam, epic, riot, battlenet, EA, "
        "Xbox), known engine names (Unity, Unreal, dx11/dx12 renderers) and a GPU/CPU load heuristic.",
    impact="High",
    action={"id": "detect_games_now", "label": "Scan now"},
    tags=["game", "monitor"],
)
feature(
    id="priority_booster", num=5, section="daemon", kind="setting", setting="priority_booster",
    title="Auto process priority & I/O booster",
    desc="The detected game instantly receives HIGH CPU priority and HIGH I/O priority, then is "
         "returned to normal when it closes.",
    why="SetPriorityClass(HIGH_PRIORITY_CLASS) plus NtSetInformationProcess(ProcessIoPriority=3) "
        "gives the render thread disk and scheduler precedence.",
    impact="Medium",
    tags=["game", "priority"],
)
feature(
    id="ecoqos", num=6, section="daemon", kind="setting", setting="ecoqos",
    title="Background process throttler (EcoQoS)",
    desc="Minimised and idle apps are pushed into Windows Efficiency Mode at Below-Normal priority "
         "so they stop stealing CPU time and cache from your game.",
    why="PROCESS_POWER_THROTTLING_EXECUTION_SPEED via NtSetInformationProcess, i.e. the same switch "
        "Task Manager exposes as 'Efficiency mode'.",
    impact="Medium",
    tags=["eco", "monitor"],
)
feature(
    id="thermal_balancer", num=7, section="daemon", kind="setting", setting="thermal_balancer",
    title="Auto thermal & power balancer",
    desc="Watches CPU temperature. Crossing your limit drops the power plan to Balanced to cool "
         "down; once it falls back the Ultimate Performance plan is restored.",
    why="Thermal zones are read from the ACPI WMI namespace (MSAcpi_ThermalZoneTemperature); the "
        "plan is switched with powercfg /setactive.",
    impact="Medium",
    tags=["thermal", "monitor"],
)
feature(
    id="hourly_cleaner", num=8, section="daemon", kind="setting", setting="hourly_cleaner",
    title="Auto clipboard & temp cleaner",
    desc="Every hour in the background: hidden temp files, stale clip-cache, prefetch overflow and "
         "the clipboard history are swept without a single prompt.",
    why="Runs the same engine as the Cleaner tab, limited to safe categories, on a timer inside "
        "the daemon process.",
    impact="Low",
    tags=["clean", "monitor"],
)
feature(
    id="tray_menu", num=9, section="daemon", kind="setting", setting="tray_daemon",
    title="Tray quick-control menu",
    desc="Right-click the tray icon for Boost now, Game Mode, Flush network, live CPU/RAM/temp "
         "readout and Pause / Resume.",
    why="A native Win32 popup menu (Shell_NotifyIcon + TrackPopupMenu) owned by the daemon thread.",
    impact="Low",
    action={"id": "tray_preview", "label": "What's in the menu?"},
    tags=["tray"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 2 · CPU
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="cpu_unpark", num=10, section="cpu",
    title="100% CPU core unparking",
    desc="Every parked core is forced awake (ProcessorPerformanceCoreParkingMinCores = 100) so "
         "frame spikes never wait for a core to spin up.",
    why="Core parking parks idle cores and adds 1–15 ms of wake-up latency. Unparking trades a "
        "little idle power for perfectly even frame times.",
    impact="High", quick=True,
    steps=[
        reg("HKLM", COREPARK, "Attributes", 2),
        cmd(f"powercfg /setacvalueindex SCHEME_CURRENT {SUB_PROCESSOR} CPMINCORES 100",
            undo=f"powercfg /setacvalueindex SCHEME_CURRENT {SUB_PROCESSOR} CPMINCORES 10"),
        cmd(f"powercfg /setdcvalueindex SCHEME_CURRENT {SUB_PROCESSOR} CPMINCORES 100",
            undo=f"powercfg /setdcvalueindex SCHEME_CURRENT {SUB_PROCESSOR} CPMINCORES 10"),
        cmd(f"powercfg /setacvalueindex SCHEME_CURRENT {SUB_PROCESSOR} CPMAXCORES 100"),
        cmd("powercfg /setactive SCHEME_CURRENT"),
    ],
    tags=["cpu", "registry"],
)
feature(
    id="win32_priority", num=11, section="cpu",
    title="Win32PrioritySeparation = 26h",
    desc="Sets the quantum profile to 0x26 so the foreground game receives long, fixed CPU time "
         "slices instead of short variable ones.",
    why="0x26 = short quanta, fixed length, foreground boosted — the classic gaming profile used "
        "by every competitive tweak guide.",
    impact="Medium", quick=True,
    steps=[reg("HKLM", r"SYSTEM\CurrentControlSet\Control\PriorityControl", "Win32PrioritySeparation", 38)],
    tags=["cpu", "registry", "restart"],
)
feature(
    id="power_throttling_off", num=12, section="cpu",
    title="Power throttling disabled",
    desc="Turns off PowerThrottlingOff=1 so Windows can never quietly lower your CPU clock in the "
         "middle of a fight.",
    why="Power throttling parks threads from background/efficiency processes into low-clock states. "
        "Disabling it keeps every core at full request.",
    impact="Medium", quick=True,
    steps=[reg("HKLM", POWER_BASE + r"\PowerThrottling", "PowerThrottlingOff", 1)],
    tags=["cpu", "registry"],
)
feature(
    id="svc_pause", num=13, section="cpu", kind="setting", setting="game_pause_services",
    title="Non-essential services pauser (during gaming)",
    desc="While a game is in focus, SysMain, WSearch, DiagTrack and wuauserv are stopped; they are "
         "restored the second you exit.",
    why="Superfetch, search indexing, telemetry and Windows Update are the four biggest silent "
        "disk/CPU consumers during a match.",
    impact="High",
    action={"id": "pause_services_now", "label": "Pause them now"},
    tags=["services", "monitor"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 3 · GPU
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="hags", num=14, section="gpu",
    title="HAGS · hardware-accelerated GPU scheduling",
    desc="HwSchMode = 2 moves frame scheduling from the CPU driver queue onto the GPU, cutting "
         "CPU overhead and input latency.",
    why="Requires a WDDM 2.7+ driver. A reboot is needed for Windows to hand scheduling to the GPU.",
    impact="High", restart=True, quick=True,
    steps=[reg("HKLM", GRAPHICS, "HwSchMode", 2)],
    tags=["gpu", "registry"],
)
feature(
    id="gpu_binding", num=15, section="gpu", kind="tweak", custom="gpu_bind_games",
    title="Per-app high-performance GPU binding",
    desc="Writes GpuPreference=2 for every game you own into DirectX\\UserGpuPreferences so "
         "hybrid laptops always use the dedicated GPU.",
    why="Windows 10/11 reads DirectX\\UserGpuPreferences to decide which adapter renders a title. "
        "GpuPreference=2 = High performance.",
    impact="High",
    steps=[],
    action={"id": "detect_games_now", "label": "Rebuild from detected games"},
    tags=["gpu", "registry"],
)
feature(
    id="mmcss", num=16, section="gpu",
    title="MMCSS gaming profile",
    desc="Multimedia Class Scheduler: GPU Priority 8, Priority 6, Scheduling Category High and "
         "SystemResponsiveness 0 for the Games task.",
    why="MMCSS reserves CPU/GPU time for multimedia. Tuning the Games profile stops the scheduler "
        "from throttling the render thread.",
    impact="Medium", quick=True,
    steps=[
        reg("HKLM", SP, "SystemResponsiveness", 0),
        reg("HKLM", SP + r"\Games", "GPU Priority", 8),
        reg("HKLM", SP + r"\Games", "Priority", 6),
        reg("HKLM", SP + r"\Games", "Scheduling Category", "High", "REG_SZ"),
        reg("HKLM", SP + r"\Games", "SFIO Priority", "High", "REG_SZ"),
        reg("HKLM", SP + r"\Games", "Clock Rate", 10000),
    ],
    tags=["gpu", "registry"],
)
feature(
    id="tdr_fix", num=17, section="gpu",
    title="TDR stability fix (TdrDelay)",
    desc="Raises the GPU watchdog timeout to 10 seconds so heavy shader compiles and 4K textures "
         "no longer crash the driver into a black screen.",
    why="A TDR fires when the GPU has not responded for 2 s. Long compute/spikes exceed that, "
        "producing nvlddmkm / amdkmdag errors. 10 s is the safe recommended ceiling.",
    impact="Medium",
    steps=[
        reg("HKLM", GRAPHICS, "TdrDelay", 10),
        reg("HKLM", GRAPHICS, "TdrDdiDelay", 10),
    ],
    tags=["gpu", "registry", "restart"],
)
feature(
    id="shader_cache", num=18, section="gpu", kind="tool",
    title="GPU shader cache cleaner & optimizer",
    desc="Removes corrupt or stale NVIDIA DXCache/GLCache, AMD DxcCache and the DirectX shader "
         "cache, then lets the driver rebuild them compressed.",
    why="A bloated shader cache is the #1 cause of stutter right after a driver update.",
    impact="Medium", default_action="Shader cache clean",
    tags=["gpu", "clean"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 4 · FPS & latency
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="ultimate_plan", num=19, section="latency",
    title="Hidden Ultimate Performance plan",
    desc="Unlocks and activates Windows' secret Ultimate Performance scheme with PCI Express link "
         "state power management switched off.",
    why="The scheme ships hidden; duplicating guid e9a42b02-d5df-448d-aa00-03f14749eb61 exposes it. "
        "ASPM off removes PCIe wake latency.",
    impact="High", quick=True,
    steps=[
        cmd("powercfg -duplicatescheme e9a42b02-d5df-448d-aa00-03f14749eb61"),
        cmd("powercfg /setacvalueindex SCHEME_CURRENT SUB_PCIEXPRESS ASPM 0",
            undo="powercfg /setacvalueindex SCHEME_CURRENT SUB_PCIEXPRESS ASPM 2"),
        cmd("powercfg /setactive SCHEME_CURRENT"),
    ],
    tags=["power", "latency"],
)
feature(
    id="timer_resolution", num=20, section="latency", kind="setting", setting="timer_lock",
    title="0.5 ms high-precision system timer",
    desc="Locks the system timer at 0.5 ms with NtSetTimerResolution, then holds it for as long as "
         "the daemon runs — buttery frame pacing and lower input lag.",
    why="Default timer resolution is 15.6 ms; games often ask for 1 ms. Holding 0.5 ms keeps the "
        "scheduler granular. Zyoon releases it cleanly on exit to protect battery life.",
    impact="High", quick=True,
    action={"id": "timer_status", "label": "Show current resolution"},
    tags=["latency", "timer"],
)
feature(
    id="fso_gamebar", num=21, section="latency",
    title="Fullscreen optimisations & Game Bar off",
    desc="Kills GameDVR background recording, the Xbox Game Bar overlay and FSO's forced borderless "
         "composition so DWM stops adding a frame of delay.",
    why="GameDVR_Enabled=0 plus GameDVR_FSEBehaviorMode=2 removes the extra composition pass and the "
        "capture hooks.",
    impact="Medium", quick=True,
    steps=[
        reg("HKCU", r"System\GameConfigStore", "GameDVR_Enabled", 0),
        reg("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode", 2),
        reg("HKCU", r"System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode", 1),
        reg("HKCU", r"System\GameConfigStore", "GameDVR_DXGIHonorFSEWindowsCompatible", 1),
        reg("HKCU", r"System\GameConfigStore", "GameDVR_EFSEFeatureFlags", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "HistoricalCaptureEnabled", 0),
        reg("HKCU", r"Software\Microsoft\GameBar", "ShowStartupPanel", 0),
    ],
    tags=["latency", "registry"],
)
feature(
    id="visual_effects", num=22, section="latency",
    title="Visual effects & transparency off",
    desc="Shadows, animations, menu fade and acrylic blur are disabled — the desktop stops "
         "competing with your game for GPU and RAM.",
    why="DWM blur and per-window animations cost GPU time every frame. VisualFXSetting=2 is the "
        "'best performance' preset.",
    impact="Medium",
    steps=[
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects", "VisualFXSetting", 2),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarAnimations", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "ListviewAlphaSelect", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "ListviewShadow", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "EnableTransparency", 0),
        reg("HKCU", r"Control Panel\Desktop", "MenuShowDelay", "0", "REG_SZ"),
        reg("HKCU", r"Control Panel\Desktop", "DragFullWindows", "0", "REG_SZ"),
    ],
    tags=["registry", "desktop"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 5 · Updates
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="upd_firmware", num=23, section="updates", kind="tool",
    title="Processor & chipset microcode updates",
    desc="Scans Windows Update for Intel/AMD chipset, power-management firmware and microcode "
         "driver packages, then installs what is available.",
    why="Microcode arrives as a driver-class update through WUA; chipset INF packages come from "
        "Microsoft Update.",
    impact="High", default_action="Scan & install",
    tags=["updates"],
)
feature(
    id="upd_defender", num=24, section="updates", kind="tool",
    title="Security & Defender definitions",
    desc="Pulls the newest antivirus signatures, security intelligence and critical patches.",
    why="Update-MpSignature + WUA security-only search. Definitions shrink the attack window "
        "between malware waves.",
    impact="High", default_action="Update now",
    tags=["updates", "security"],
)
feature(
    id="upd_windows", num=25, section="updates", kind="tool",
    title="Windows OS & cumulative updates",
    desc="Checks every pending Windows 10/11 update, downloads and installs the ones that are safe "
         "to apply automatically.",
    why="Uses the Windows Update Agent COM API directly, so no third-party module is required.",
    impact="High", default_action="Check & install",
    tags=["updates"],
)
feature(
    id="upd_drivers", num=26, section="updates", kind="tool",
    title="Full hardware driver updater",
    desc="GPU, audio, Wi-Fi, LAN, Bluetooth and USB drivers — scanned, matched and installed from "
         "Windows Update plus pnputil device rescan.",
    why="Driver-class WUA search plus pnputil /scan-devices. Manufacturer blobs stay optional.",
    impact="High", default_action="Update drivers",
    tags=["updates", "drivers"],
)
feature(
    id="upd_runtimes", num=27, section="updates", kind="tool",
    title="Runtime & gaming libraries",
    desc="DirectX, .NET Framework and every Visual C++ redistributable (2005–2022) kept at the "
         "latest build.",
    why="Missing runtimes cause 0xc000007b and DLL errors. Installed through winget, silently.",
    impact="Medium", default_action="Update runtimes",
    tags=["updates", "runtime"],
)
feature(
    id="upd_winget", num=28, section="updates", kind="tool",
    title="Installed software updater (winget)",
    desc="One click updates every third-party app winget knows about — Chrome, VLC, WinRAR, "
         "Discord, 7-Zip and the rest.",
    why="winget upgrade --all with silent agreements and unknown-version handling.",
    impact="Medium", default_action="Update all apps",
    tags=["updates", "apps"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 6 · Cleaner
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="cl_temp", num=29, section="cleaner", kind="tool",
    title="System temp & prefetch cleaner",
    desc="Empties %temp%, C:\\Windows\\Temp, the prefetch overflow and thumbnail caches.",
    why="Temp folders collect gigabytes of abandoned installers and crash logs.",
    impact="Medium", quick=True, default_action="Clean temp", tags=["clean"],
)
feature(
    id="cl_wu", num=30, section="cleaner", kind="tool",
    title="Windows Update & delivery cache",
    desc="Deletes SoftwareDistribution\\Download and the peer-to-peer delivery cache.",
    why="After a few patch cycles this holds 4–12 GB of dead packages.",
    impact="Medium", default_action="Clean update cache", tags=["clean"],
)
feature(
    id="cl_browser", num=31, section="cleaner", kind="tool",
    title="Browser deep cleaner",
    desc="Chrome, Edge, Firefox, Brave and Opera: cache, crash reports, GPUCache and session logs.",
    why="Browser GPUCache and code cache bloat cause slow first loads and stutter in web apps.",
    impact="Medium", default_action="Clean browsers", tags=["clean", "privacy"],
)
feature(
    id="cl_dumps", num=32, section="cleaner", kind="tool",
    title="Crash dumps & event logs",
    desc="Removes BSOD minidumps, WER report queues and rotates out old event logs.",
    why="Dumps are 200 MB–2 GB each and are pure forensic garbage after you have read them.",
    impact="Low", default_action="Clean dumps", tags=["clean"],
)
feature(
    id="cl_windows_old", num=33, section="cleaner", kind="tool",
    title="Windows.old & installer cleanup",
    desc="Removes the previous Windows install folder, orphan installer caches and DISM components.",
    why="Windows.old alone is 10–30 GB after an upgrade.",
    impact="Medium", danger=True, default_action="Reclaim space", tags=["clean", "disk"],
)
feature(
    id="cl_hibernate", num=34, section="cleaner", kind="tool",
    title="Hibernation & pagefile optimiser",
    desc="Toggles hiberfil.sys off to recover 4–15 GB and resets the pagefile to system-managed.",
    why="hiberfil.sys is sized at ~40% of RAM. Disabling it is instant free space; re-enabling "
        "restores Fast Startup whenever you want it.",
    impact="Medium", danger=True, default_action="Disable hibernation", tags=["disk"],
)
feature(
    id="cl_telemetry", num=35, section="cleaner",
    title="Privacy & telemetry blocker",
    desc="DiagTrack, advertising ID, activity history and the WAP push service are disabled; "
         "diagnostic data is set to minimum.",
    why="Telemetry uploads cost CPU, disk and bandwidth during play — and they never stop.",
    impact="Medium",
    steps=[
        svc("DiagTrack", "stop", start="disable"),
        svc("dmwappushservice", "stop", start="disable"),
        reg("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 0),
        reg("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\DataCollection", "AllowTelemetry", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Privacy", "PublishUserActivities", 0),
        reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "Start_TrackDoc", 0),
        reg("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\System", "EnableActivityFeed", 0),
        reg("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\System", "PublishUserActivities", 0),
    ],
    tags=["privacy", "telemetry"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 7 · Network
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="net_dns", num=36, section="network", kind="tool",
    title="One-click gaming DNS switcher",
    desc="Cloudflare 1.1.1.1, Google 8.8.8.8 or Quad9 9.9.9.9 applied to every active adapter in "
         "one click — with automatic DHCP rollback.",
    why="Faster resolver = shorter lobby and storefront lookups, and far fewer "
        "DNS_PROBE_FINISHED_NXDOMAIN errors.",
    impact="Medium", quick=True, default_action="Apply DNS", tags=["network", "dns"],
)
feature(
    id="net_nagle", num=37, section="network", kind="setting", setting="nagle_off_apply",
    title="Nagle's algorithm disabled (TCPNoDelay)",
    desc="Sets TcpAckFrequency=1 and TCPNoDelay=1 on every interface so small game packets leave "
         "immediately.",
    why="Nagle batches tiny packets for up to 200 ms. For FPS titles that is a direct lag spike.",
    impact="High", quick=True,
    action={"id": "nagle_status", "label": "Show interfaces"},
    tags=["network", "latency"],
)
feature(
    id="net_throttling", num=38, section="network",
    title="Network throttling index removed",
    desc="NetworkThrottlingIndex = 0xFFFFFFFF lifts Windows' 10-packet multimedia bandwidth "
         "cap so full upload/download speed is available in-game.",
    why="The default value 10 deliberately throttles non-multimedia traffic to ~1 Gbps/10 packets "
        "while audio/video plays.",
    impact="Medium",
    steps=[reg("HKLM", SP, "NetworkThrottlingIndex", 4294967295)],
    tags=["network", "registry"],
)
feature(
    id="net_autotune", num=39, section="network",
    title="TCP/IP auto-tuning & receive window",
    desc="Enables receive-window auto-tuning, RSS, and modern congestion provider for multi-threaded "
         "downloads and large uploads.",
    why="netsh int tcp global tuning is the supported way to widen the receive window.",
    impact="Medium",
    steps=[
        cmd("netsh int tcp set global autotuninglevel=normal",
            undo="netsh int tcp set global autotuninglevel=normal"),
        cmd("netsh int tcp set global rss=enabled"),
        cmd("netsh int tcp set global ecncapability=enabled",
            undo="netsh int tcp set global ecncapability=disabled"),
        cmd("netsh int tcp set supplemental Internet congestionprovider=ctcp",
            undo="netsh int tcp set supplemental Internet congestionprovider=default"),
    ],
    tags=["network"],
)
feature(
    id="net_adapter_power", num=40, section="network", kind="tweak", custom="adapter_power_off",
    title="Adapter power saving disabled",
    desc="Stops Wi-Fi and Ethernet cards from sleeping or throttling to save power — no more "
         "'limited access' drops mid-match.",
    why="PnPCapabilities=24 plus Disable-NetAdapterPowerManagement keeps the NIC at full power.",
    impact="Medium",
    tags=["network", "power"],
)
feature(
    id="net_qos", num=41, section="network",
    title="QoS bandwidth reserve unlocked",
    desc="Sets NonBestEffortLimit=0 so the 20% bandwidth Windows reserves for QoS becomes usable.",
    why="The reserve is real on many consumer installs; releasing it lifts peak throughput.",
    impact="Low",
    steps=[reg("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\Psched", "NonBestEffortLimit", 0)],
    tags=["network", "registry"],
)

# ════════════════════════════════════════════════════════════════════════════
# SECTION 8 · Repair (42–71)
# ════════════════════════════════════════════════════════════════════════════
REPAIR = [
    (42, "rep_sfc", "Corrupt system files (sfc /scannow)",
     "Runs System File Checker and repairs damaged DLLs, drivers and System32 components.",
     "Run SFC scan", "Deep"),
    (43, "rep_dism", "Component store corruption (DISM)",
     "DISM /RestoreHealth rebuilds the Windows image and the servicing stack.",
     "Repair image", "Deep"),
    (44, "rep_wu_stuck", "Windows Update stuck (0x80070002 · 0x800f081f · 0x80070422)",
     "Stops the update services, resets SoftwareDistribution + catroot2, re-registers the "
     "components and restarts the services.", "Update cache reset", "Deep"),
    (45, "rep_disk_100", "100% disk usage bug",
     "Fixes SysMain and Search indexer write storms by resetting their caches and switching them "
     "to manual start.", "Fix disk load", "Deep"),
    (46, "rep_wmi", "100% CPU by System Interrupts / WMI",
     "Restarts the WMI Provider Host and rebuilds the WMI repository when WmiPrvSE.exe misbehaves.",
     "Restart WMI", "Deep"),
    (47, "rep_bsod", "Blue screen (BSOD) crash analyzer",
     "Reads the last BugCheck records and minidumps, names the faulty driver and applies the "
     "stability fixes (TDR delay, SFC, driver reset).", "Analyze crashes", "Deep"),
    (48, "rep_shell", "Start menu, search bar & taskbar freeze",
     "Restarts Explorer, SearchHost and StartMenuExperienceHost, then re-registers the shell "
     "packages.", "Restart shell", "Quick"),
    (49, "rep_boot", "Slow boot / startup delay",
     "Removes broken Run entries whose target no longer exists and reports slow boot services.",
     "Clean startup", "Deep"),
    (50, "rep_time", "Clock / time sync error",
     "Restarts w32time, re-points it at time.windows.com and forces a resync.", "Resync clock", "Quick"),
    (51, "rep_dns", "No internet / DNS_PROBE_FINISHED_NXDOMAIN",
     "Flushes the resolver cache, renews the lease and resets the Winsock catalog.",
     "Repair DNS", "Quick"),
    (52, "rep_wifi", "Wi-Fi keeps disconnecting / limited access",
     "Resets the WLAN stack, clears adapter power flags and restarts WLAN AutoConfig.",
     "Repair Wi-Fi", "Quick"),
    (53, "rep_ping", "High ping spikes & packet loss",
     "Disables Delivery Optimisation peer uploads, telemetry bandwidth hogs and the throttling index.",
     "Lower ping", "Quick"),
    (54, "rep_eth", "Ethernet not recognised / unidentified network",
     "Reinstalls the TCP/IP stack and repairs the DHCP client and its dependencies.",
     "Repair Ethernet", "Deep"),
    (55, "rep_proxy", "VPN / proxy stuck connection error",
     "Clears the system proxy keys, WinHTTP proxy and stale VPN miniports.", "Reset proxy", "Quick"),
    (56, "rep_devices", "Device Manager yellow triangle (Code 43 · 10 · 28)",
     "Rescans hardware, reinstalls missing drivers and power-cycles devices with error codes.",
     "Fix devices", "Deep"),
    (57, "rep_audio", "No sound / red cross on the speaker icon",
     "Restarts Audiosrv and AudioEndpointBuilder, rebuilds the endpoint cache and resets the "
     "default device.", "Fix audio", "Quick"),
    (58, "rep_mic", "Microphone not working / muted by system",
     "Opens microphone privacy permissions, enables the input endpoints and restarts the audio stack.",
     "Fix microphone", "Quick"),
    (59, "rep_usb", "USB device not recognised / power surge",
     "Clears USB selective suspend, restarts the root hubs and rescans the USB tree.",
     "Fix USB", "Deep"),
    (60, "rep_gpu_crash", "GPU driver crash / black screen (nvlddmkm · amdkmdag)",
     "Resets the graphics stack, raises TDR limits, clears shader caches and power-cycles the "
     "display adapter.", "Fix graphics", "Deep"),
    (61, "rep_bt", "Bluetooth missing / not connecting",
     "Restarts bthserv and the radios, clears the pairing cache and rescans.", "Fix Bluetooth", "Quick"),
    (62, "rep_printer", "Printer stuck in queue / offline",
     "Stops the spooler, purges the PRINTERS queue, restarts it and re-registers the driver host.",
     "Fix printing", "Quick"),
    (63, "rep_dll", "Missing DLL errors (vcruntime140 · msvcp140 · d3dx9_43)",
     "Installs the full Visual C++ 2005–2022 redistributable set plus DirectX end-user runtimes.",
     "Install runtimes", "Quick"),
    (64, "rep_store", "Microsoft Store / Xbox app not opening (0x80073CF9)",
     "Runs wsreset and re-registers every UWP package for the current user.", "Repair Store", "Deep"),
    (65, "rep_assoc", "EXE files not opening / file associations broken",
     "Restores the .exe, .lnk, .bat and .cmd registry associations to Windows defaults.",
     "Restore associations", "Quick"),
    (66, "rep_defender", "Antivirus / Windows Defender disabled or stuck",
     "Repairs the Defender services, removes blocking policies and refreshes the platform.",
     "Repair Defender", "Deep"),
    (67, "rep_clipboard", "Clipboard (Win+V) not working",
     "Restarts the Clipboard User Service and re-registers its package.", "Fix clipboard", "Quick"),
    (68, "rep_chkdsk", "Drive file-system corruption / bad sectors",
     "Schedules a chkdsk /f /r surface scan at the next boot and reads SMART health now.",
     "Schedule check", "Deep"),
    (69, "rep_registry", "Broken registry keys & orphaned app paths",
     "Finds uninstall entries and Run keys pointing at deleted folders and removes them safely.",
     "Clean registry", "Deep"),
    (70, "rep_permissions", "Access denied / folder permission errors",
     "Takes ownership of stuck temp and user folders and restores inherited permissions.",
     "Fix permissions", "Deep"),
    (71, "rep_low_disk", "Low C: drive space critical warning",
     "Cleans dumps, logs, update leftovers, WinSxS superseded components and shadow copies in one pass.",
     "Free up space", "Deep"),
]

for num, fid, title, desc, action_label, depth in REPAIR:
    feature(
        id=fid, num=num, section="repair", kind="tool",
        title=title, desc=desc,
        impact="High" if depth == "Deep" else "Medium",
        depth=depth,
        danger=(fid in ("rep_chkdsk", "rep_wu_stuck")),
        default_action=action_label,
        tags=["repair"],
    )
del REPAIR

# ════════════════════════════════════════════════════════════════════════════
# SECTION 9 · Safety
# ════════════════════════════════════════════════════════════════════════════
feature(
    id="safe_restore", num=72, section="safety", kind="tool",
    title="One-click backup & restore point",
    desc="Before the first tweak — and any time you ask — Zyoon creates a System Restore point and "
         "exports the registry keys it is about to touch.",
    why="SystemRestorePoint + reg export of HKLM\\SYSTEM and HKLM\\SOFTWARE restore-critical trees. "
        "Requires System Protection to be on; Zyoon enables it for C: if it is off.",
    impact="High", default_action="Create restore point", tags=["safety", "backup"],
)
feature(
    id="safe_whitelist", num=73, section="safety", kind="setting", setting="whitelist_enabled",
    title="Critical process whitelist",
    desc="csrss, dwm, explorer, the audio engine and every network driver are never throttled, "
         "trimmed or closed — no matter what the guards decide.",
    why="The whitelist is enforced inside the RAM guard, EcoQoS throttler and service pauser.",
    impact="High",
    action={"id": "whitelist_edit", "label": "Edit list"},
    tags=["safety"],
)
feature(
    id="safe_checks", num=74, section="safety", kind="tool",
    title="Smart safe-guard checks",
    desc="Before any tweak: verifies OS build, WDDM/driver support, laptop battery mode, free disk "
         "space and System Protection — and blocks anything unsafe.",
    why="Compatibility matrix per tweak (e.g. HAGS needs WDDM 2.7+ and a reboot).",
    impact="High", default_action="Run compatibility check", tags=["safety"],
)
feature(
    id="safe_restore_defaults", num=75, section="safety", kind="tool",
    title="Restore Windows defaults",
    desc="One button reverts every applied tweak: registry values go back to their saved originals, "
         "services return to their previous start type, commands run their undo path.",
    why="Each apply stores a per-value backup in the state file, which is exactly what this button "
        "replays in reverse.",
    impact="High", danger=True, default_action="Revert everything", tags=["safety", "rollback"],
)
feature(
    id="safe_logs", num=76, section="safety", kind="link",
    title="Live action & error log viewer",
    desc="Every boost, tweak, guard action and error is streamed into the Logs tab with filters, "
         "timings and the exact command that ran.",
    why="Forensic transparency: if a tweak misbehaves you can see precisely which value changed.",
    impact="Low", action={"id": "open_logs", "label": "Open logs"}, tags=["logs"],
)


# ── indexes ─────────────────────────────────────────────────────────────────
BY_ID = {f["id"]: f for f in FEATURES}


def by_section() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {s["id"]: [] for s in SECTIONS}
    for f in FEATURES:
        out.setdefault(f["section"], []).append(f)
    for rows in out.values():
        rows.sort(key=lambda x: x["num"])
    return out


def get(fid: str) -> dict | None:
    return BY_ID.get(fid)


def all_tools() -> list[dict]:
    return [f for f in FEATURES if f["kind"] == "tool"]


def search(term: str) -> list[dict]:
    term = (term or "").lower().strip()
    if not term:
        return []
    hits = []
    for f in FEATURES:
        hay = " ".join([f["title"], f["desc"], str(f["num"]), f["section"],
                        " ".join(f.get("tags") or [])]).lower()
        if term in hay:
            hits.append(f)
    return hits[:24]
