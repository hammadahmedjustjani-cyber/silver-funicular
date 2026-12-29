# Zyoon Optimizer 3.0

**Silent, always-on Windows optimizer with a 24/7 tray daemon and a modern local GUI.**
Sab kuch ek jagah: RAM guard, game detection, GPU scheduling, thermal balancing, cleaners,
network tweaks, 30 one-click Windows fixes — aur har cheez revertible.

![Zyoon Optimizer dashboard](docs/preview-dashboard.jpg)

---

### Screenshots

| | |
|---|---|
| **Overview** — live gauges + guard status<br>![dashboard](docs/preview-dashboard.jpg) | **Automation** — the 9 daemon features<br>![automation](docs/automation.jpg) |
| **FPS & latency** — applied state + revert<br>![latency](docs/fps-latency.jpg) | **Cleaner** — measured categories<br>![cleaner](docs/cleaner.jpg) |
| **Repair & fix** — 30 one-click fixers<br>![repair](docs/repair.jpg) | **Safety** — whitelist + what changed<br>![safety](docs/safety.jpg) |
| **Games** — live game mode<br>![games](docs/games.jpg) | **Live job output** — streaming boost log<br>![job drawer](docs/job-drawer.jpg) |

---

## 0. Install (Windows 10/11, no Python needed)

![Zyoon Optimizer desktop window](docs/ui-preview.png)

_The real window, rendered by the Windows build in CI — native Tk, no browser._

Zyoon 4 is a **real desktop window** (tkinter) — it does not open Chrome or Edge.

| Download | Use it for |
|---|---|
| **`Zyoon-Setup.exe`** | Recommended. Standard installer: folder, Desktop shortcut, optional start-with-Windows, uninstaller in *Apps & features*. |
| `Zyoon.exe` | Portable single file. Inside the app: **Install → Install on this PC**. |
| `Zyoon-4.2.1-folder.zip` | Portable folder, if antivirus blocks the single exe. |
| `Check-Zyoon.bat` | Diagnostic report: put it next to the exe and double-click. |

[Latest release](https://github.com/hammadahmedjustjani-cyber/silver-funicular/releases/latest) ·
[`Zyoon-Setup.exe`](https://github.com/hammadahmedjustjani-cyber/silver-funicular/releases/download/v4.2.1/Zyoon-Setup.exe) ·
[`Zyoon.exe`](https://github.com/hammadahmedjustjani-cyber/silver-funicular/releases/download/v4.2.1/Zyoon.exe)

1. `Zyoon-Setup.exe` chalayein → *Next* → *Install* (per-user install, admin ki zaroorat nahi).
2. Desktop ya Start Menu se **Zyoon Optimizer** kholein — window foran khulti hai.
3. App ke andar **Overview → Start with Windows** ON kar dein (silent task, koi UAC popup nahi).

`Zyoon.exe` (portable) mein: **Install → Install on this PC** → Desktop shortcut + Apps entry ban jati hai.

### App ke andar kya hai

| Panel | Kya milta hai |
|---|---|
| Overview | Live CPU / RAM / temperature / disk cards, 8 guard switches, quick actions (Boost, Game mode, Flush network, Pause, restore point) |
| 9 sections | 76 feature cards — har card par *Apply / Revert / Details* (kya badlega aur kyun kaam karta hai) |
| Games | Detected titles, game mode on/off, launcher scan |
| Install | Install / Repair shortcuts / Uninstall, aur autostart checkbox |
| Settings | RAM threshold, thermal limit, intervals, behaviour toggles |
| Activity log | Har action aur error, streaming, export ke sath |

### Agar kuch ghalat ho

| Step | Kya karein |
|---|---|
| 1 | `Zyoon-debug.exe --ui-selftest` — har screen bana kar batata hai kaun si fail hui |
| 2 | `Zyoon-debug.exe --selftest` — backend + API report (`RESULT: PASS/FAIL`) |
| 3 | `Zyoon-debug.exe --diag` — ports, listener, HTTP, proxy, UI paths (`diag.txt`) |
| 4 | Logs: `%LOCALAPPDATA%\Zyoon\logs\` → `startup.log`, `crash.log`, `selftest.txt`, `ui-selftest.txt` |
| 5 | Purani copy band karein: Task Manager → `Zyoon.exe` → End task (tray icon se bhi *Exit*) |
| 6 | Browser UI chahiye (optional): `Zyoon.exe --web --no-browser` → `http://127.0.0.1:8090` |

## 1. Quick start from source (2 minutes)

**Zaroori:** Windows 10/11 (x64) + Python 3.10 ya newer (python.org se, "Add to PATH" tick karke).

1. Folder ko kisi bhi jagah rakhein (e.g. `C:\Zyoon`).
2. **`Start Zyoon.bat`** par double-click karein.
   - Pehli baar Windows UAC poochhega → **Yes** (egine ko admin chahiye).
   - App ek clean window mein khul jayegi (Edge/Chrome app-mode, koi browser tabs nahi).
3. **Automation** tab mein *Silent Windows auto-start* ka switch **ON** kar dein.
   - Bas ek baar. Iske baad PC on hote hi Zyoon background mein chalu ho jayegi —
     **koi UAC popup nahi**, kyunki Task Scheduler entry `HighestAvailable` run level ke sath
     register hoti hai.
4. Window ka **X** dabane se app band nahi hoti: system tray mein chalti rehti hai.
   Wapas kholne ke liye tray icon par double-click.

Windows Defender SmartScreen ya antivirus alert de to "More info → Run anyway" — sab kuch
local Python code hai, koi network download nahi (updaters sirf Windows Update API aur winget use karte hain).

### Shortcuts

| File | Kaam |
|---|---|
| `Start Zyoon.bat` | Normal launch (no console, one UAC prompt) |
| `Start Zyoon (debug console).bat` | Console ke sath — log dekhne ke liye |
| `Register autostart.bat` | Task Scheduler entry add/remove (`remove` argument) |
| `Build EXE.bat` | PyInstaller se single `Zyoon.exe` banata hai (target PC par Python ki zarurat nahi) |

---

## 2. GUI tour

| Tab | Kya hai andar |
|---|---|
| **Overview** | Hero + live CPU/RAM/GPU/temp gauges, sparklines, guard status, "what Zyoon noticed", quick wins |
| **Automation** | Saare 9 daemon features (auto-start, tray, RAM guard, detector, priority, EcoQoS, thermal, hourly cleaner, tray menu) — sliders ke sath |
| **CPU & power** | Core unparking, Win32PrioritySeparation, power throttling, service pauser |
| **GPU power** | HAGS, per-app GPU binding, MMCSS, TDR fix, shader cache |
| **FPS & latency** | Ultimate Performance plan, 0.5 ms timer, FSO/Game Bar off, visual effects |
| **Games** | Active game card, per-game GPU binding, indexed game library |
| **Updates** | Microcode, Defender, Windows Update, drivers, runtimes, winget |
| **Cleaner** | Disk meter, 8 categories with sizes, hibernation toggle, telemetry blocker |
| **Network** | DNS switcher (+ latency test), Nagle, throttling index, TCP tuning, adapter power, QoS |
| **Repair & fix** | 30 fixers (42–71) with quick/deep filter and search |
| **Safety** | Restore point, rollback, whitelist editor, "what changed", revert everything |
| **Logs** | Live action/error log with filters + export |

Top bar: `Ctrl+K` search (76 features ke andar), boost button, **hide to tray**, close.

---

## 3. Feature map (76 / 76 implemented)

**Section 1 · Silent daemon**

| # | Feature | Implementation |
|---|---|---|
| 1 | Silent auto-start, no UAC | `schtasks /Create /XML` with `RunLevel=HighestAvailable`, hidden window, at-logon trigger |
| 2 | Minimize-to-tray 24/7 | One process: HTTP server + monitor threads + tray icon; closing the window only hides it |
| 3 | Unlimited smart RAM guard | `EmptyWorkingSet` on every process + `NtSetSystemInformation(SystemMemoryListInformation)` standby purge |
| 4 | Instant game detector | 2-second Toolhelp scan vs. 150-game signature list + launcher paths + heavy-app list |
| 5 | Auto priority & I/O boost | `SetPriorityClass(HIGH)` + `NtSetInformationProcess(ProcessIoPriority=High)` |
| 6 | EcoQoS throttler | `PROCESS_POWER_THROTTLING_EXECUTION_SPEED` + Below-Normal; auto-lifted when used again |
| 7 | Thermal balancer | ACPI thermal zones via CIM → `powercfg /setactive` Balanced / Ultimate |
| 8 | Hourly cleaner | Temp, clip cache, shader caches on a configurable timer |
| 9 | Tray quick menu | Native `Shell_NotifyIcon` + `TrackPopupMenu` (Boost, Game mode, **Unlimited Boost · 24/7**, Flush, Pause, Exit) |
| 10 | **Unlimited Boost · 24/7** | One switch pins the 0.5 ms timer + HIGH priority every 5 s and sweeps standby RAM every 25 s — no timeout, no auto shut-off, keeps running after the window is closed |

**Interface (4.2.1)** — obsidian / carbon-glass theme: `#08080c` base, radial ambient glow, film grain,
hairline borders, drop-shadowed SVG icons, 3D dotted telemetry sphere with CPU/RAM/GPU/PING orbit badges,
equalizer rays while boosting, and a big **ACTIVATE UNLIMITED BOOST** button under the hero.

**Section 2 · CPU** — 10 core unparking (`CPMINCORES=100`), 11 `Win32PrioritySeparation=38 (0x26)`,
12 `PowerThrottlingOff=1`, 13 SysMain/WSearch/DiagTrack/wuauserv paused during games.

**Section 3 · GPU** — 14 `HwSchMode=2`, 15 `DirectX\UserGpuPreferences GpuPreference=2` per game,
16 MMCSS Games profile (GPU Priority 8, Priority 6, High, SystemResponsiveness 0),
17 `TdrDelay=10`, 18 NVIDIA/AMD/DirectX shader cache cleaner.

**Section 4 · Latency** — 19 hidden Ultimate Performance plan + PCIe ASPM off,
20 `NtSetTimerResolution(0.5 ms)`, 21 GameDVR/FSO registry set, 22 visual effects + transparency off.

**Section 5 · Updates** — 23 chipset/microcode (WUA driver search), 24 Defender signatures,
25 Windows Update via WUA COM, 26 full driver updater + `pnputil`, 27 VC++ 2005–2022 / DirectX / .NET via winget,
28 `winget upgrade --all`.

**Section 6 · Cleaner** — 29 temp/prefetch, 30 SoftwareDistribution + Delivery Optimization,
31 Chrome/Edge/Brave/Firefox/Opera caches, 32 minidumps + WER + event logs, 33 Windows.old + DISM,
34 hiberfil.sys toggle + pagefile reset, 35 telemetry/advertising ID/activity history off.

**Section 7 · Network** — 36 Cloudflare/Google/Quad9 DNS (DHCP rollback), 37 `TcpAckFrequency`/`TCPNoDelay`,
38 `NetworkThrottlingIndex=0xFFFFFFFF`, 39 `netsh int tcp` auto-tuning + RSS + CTCP, 40 adapter power save off,
41 `NonBestEffortLimit=0`.

**Section 8 · Repair (42–71)** — SFC, DISM, WU-cache reset, 100% disk fix, WMI rebuild, **BSOD analyzer**
(Event 1001/41 + minidump driver scan), shell restart, startup cleanup, time resync, DNS repair,
Wi-Fi repair, ping fixes, Ethernet stack, proxy reset, device error codes, audio, microphone, USB,
GPU crash, Bluetooth, printer queue, missing DLLs, Store reset, file associations, Defender repair,
clipboard, chkdsk schedule, orphan registry keys, permissions, low-disk rescue.

**Section 9 · Safety** — 72 restore point + `.reg` export, 73 critical-process whitelist,
74 compatibility checks, 75 revert everything, 76 live log viewer.

---

## 4. How the reversibility works

* Every registry write stores the **previous type + value** in `%LOCALAPPDATA%\Zyoon\state.json`.
* Every service change stores its **previous start type** and running state.
* Every command tweak carries an explicit **undo command**.
* **Revert** (per card) replays only that feature's backups; **Restore Windows defaults** replays all.
* `safe_restore` additionally creates a Windows System Restore point and exports the touched
  registry hives to `%LOCALAPPDATA%\Zyoon\backups\*.reg`.

Whitelisted processes (`csrss.exe`, `dwm.exe`, `explorer.exe`, `audiodg.exe`, network drivers, Zyoon itself)
are never trimmed, throttled or paused.

---

## 5. Preview mode (Linux / non-admin sandbox)

Agar app kisi aise system par chale jahan Windows APIs nahi hain, to Zyoon **Preview mode**
mein chalta hai: poora GUI, saare buttons, jobs, logs — lekin system changes *simulated* hote hain
(registry ek in-memory fake mein likhi jati hai, taake Apply/Revert status sahi dikhe).
Us window mein top bar par **"Preview · simulated"** pill dikhti hai. Windows par yeh pill
**"Administrator"** ban jati hai.

```bash
python3 app.py --no-browser --port 8090   # sirf server (browser mein khol lein)
```

---

## 6. Architecture

```
app.py                launcher: single instance, elevation, server + daemon + tray
zyoon/
  config.py           paths, version, runtime mode (live / user / preview)
  catalog.py          all 76 features as declarative step lists  ← single source of truth
  engine.py           apply / revert with automatic backups
  actions.py          custom handlers (GPU binding, Nagle, adapter power, timer)
  tools.py            jobs: cleaners, updaters, 30 repairs, restore point
  monitor.py          the daemon: sampling, game mode, RAM guard, EcoQoS, thermal, hourly sweep
  winapi.py           ctypes + registry + service layer (with preview simulation)
  games.py            process scan, game signature list, Steam/Epic discovery
  cleaner.py          category scan / delete engine
  store.py            settings, applied state, backups, stats
  logbus.py           activity log (memory + jsonl on disk)
  autostart.py        Task Scheduler XML with HighestAvailable
  tray.py             native tray icon + popup menu (ctypes)
  server.py           stdlib HTTP API
  ui/                 index.html · app.css · app.js (no framework, no CDN)
```

Zero third-party Python packages. Only the standard library + Windows APIs.

---

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| "Python 3 was not found" | python.org se install karein, **Add to PATH** tick karein |
| Tweaks apply nahi ho rahe | Zyoon ko **Run as administrator** chalayein (pill "Limited · no admin" dikhega) |
| Tray icon nazar nahi aata | Taskbar settings → "Show hidden icons" — ya `Start Zyoon (debug console).bat` se error dekhein |
| Auto-start nahi ho raha | Automation tab → **Verify**; ya `Register autostart.bat`. Corporate policy Task Scheduler block karti ho to manually bhi add kar sakte hain |
| winget missing | Microsoft Store se "App Installer" install karein |
| Voice/audio ke baad kuch toota | **Safety → Restore Windows defaults** ek click |
| Port 8090 busy | `python app.py --port 8091` (exe: `Zyoon.exe --port 8091`) |
| **Exe kuch nahi karta / turant band** | `Zyoon-debug.exe --selftest` chalayein — exact step batata hai. Logs: `%LOCALAPPDATA%\Zyoon\logs\startup.log` · `crash.log` · `selftest.txt` |

---

## 8. Safety notes (parh lein)

* Tweaks elevated system changes hain. Pehli baar **Safety → Create restore point** zaroor chalayein.
* HAGS, TDR delay aur association repairs ke baad reboot chahiye hota hai.
* `Windows.old` aur hibernation delete karna irreversible hai — app pehle confirm karta hai.
* Kisi bhi waqt **Restore Windows defaults** sab kuch wapas le aata hai.
