<p align="center">
  <img src="app/assets/logo.png" width="120" alt="Zyon Optimizer">
</p>

<h1 align="center">Zyon Optimizer 3.2 <sub><sup>(ZYOON Free Optimizer)</sup></sup></h1>

<p align="center">
  <img src="docs/preview-scanner.png" width="620" alt="Zyon Optimizer home scanner"><br>
  <b>100% free · no ads · no sign-up · open source · created by Hammad</b><br>
  <sub>Roman Urdu neeche, English version further down.<br>
  Kaam kaise hota hai (code ke sath): <a href="docs/KAAM-KA-TAREEQA.md"><b>docs/KAAM-KA-TAREEQA.md</b></a></sub>
</p>

---

## Roman Urdu

### Yeh kya hai?
**Zyon Optimizer** ek tez Windows optimizer hai jo aap ke PC ka kachra saaf
karta hai, memory free karta hai, DNS cache flush karta hai, privacy tweaks
lagata hai aur benchmark chala kar score dikhata hai. Sab kuch aap ke PC par
hota hai — kuch bhi internet par upload nahi hota. **Sab ke liye hamesha free.**
Banane wala: **Hammad**.

UI original Zyon Optimizer jaisi hai: left icon rail, custom (frameless)
titlebar, hover par glow, **mouse ke sath chalne wali halki roshni (spotlight)**,
aur wohi **64-tick clock gauge** jis mein number 0 se target tak count hota hai
aur gauge ke sire par breathing glow chalti hai.

Chhe screens: **Home** (health gauge + live meters), **Cleanup**,
**Unlimited Booster**, **Diagnosis**, **Benchmark**, **What changed**.

### Setup EXE kaise chalayein (asaan 5 qadam)
1. **Download** karein: [`release/ZyonSetup.exe`](release/ZyonSetup.exe)
   (branch raw link neeche diya hai).
2. File par **double click** karein.
3. Windows poochhega *"Do you want to allow this app to make changes?"* —
   **Yes** dabaiye. (Yeh installer ki **install permission** hai. Alag se
   "Run as administrator" karne ki zaroorat **nahi**.)
4. Setup window mein **install location** chunein (default
   `C:\Users\<aap>\AppData\Local\ZyonOptimizer`) — *Browse...* se koi bhi
   folder chun sakte hain — phir **Install** dabaiye.
5. Bas! App khud khul jayegi aur neeche clock ke paas **tray icon** mein
   rehne lagegi. Aage se Desktop / Start Menu shortcut se kholein.

> **Tray (notification area)**: icon par **left click** = app kholein,
> **right click** = menu: *Open*, *Open install folder*, **Boost now**,
> **Stop background booster**, *About*, *Exit*.
> App **taskbar mein nahi** dikhti — sirf tray mein rehti hai.
> Exit karna ho to tray icon par right click → *Exit Zyon Optimizer*
> (booster chalta rehta hai; band karna ho to pehle *Stop background booster*).

### Agar kuch kaam na kare (troubleshooting)
1. Titlebar par **Administrator** / **Limited** chip dekhein. *Limited* ka
   matlab app admin ke baghair chal rahi hai — kuch fixes (power plan,
   telemetry) reject ho sakte hain.
2. About modal → **Open error log** — `%TEMP%\zyon-log.txt` mein har nakaam
   step likha hota hai.
3. Booster band na ho raha ho: tray → *Stop background booster*, ya Task
   Manager mein `powershell.exe` ka process khatam karein.
4. Screen khaali lagti hai to app band karke dobara kholein; pehla scan 5–10
   second leta hai (asli disk sizes parh raha hota hai).

### Kya kya karta hai?
- **Driver updater** — naya rail tab: GPU, chipset, audio, network, storage aur
  USB drivers ka **live scan** (asli version, vendor, date, signature, Windows
  error code), counts (Up to date / Update available / Critical), aur ek hi
  click **Update & verify all**: restore point → `pnputil /scan-devices` →
  Windows Update se driver packages silently download + install → verify
  (signatures, registry, device status code) → jo fail ho us par **auto
  troubleshooter** (staging cache clear, INF re-register, device re-enumerate,
  retry) — sab kuch live console mein log hota hai.
- **Home** — futuristic **scanner wheel**: halka grid + crosshair background,
  **locked** settings: 32px grid (3.5% white) + radial vignette, **22 rings**
  ka 3D dotted sphere (tilt 0.42 rad, aage ke dots `#FFFFFF` 1.9px, peeche wale
  `#2A2A35` 0.8px, orbit 0.012 aur sphere 0.022 rad/frame), **4 rounded-square
  badges** (28×28, `#141419`, border rgba(255,255,255,0.18)) 86px orbit par —
  CPU / RAM / Storage / GPU, aur **6-segment progress ring** 112px par.
  Analyze dabate hi rotation smoothly tez, segments 0→100% bhartay hain aur
  neeche **live % + "X of 6 areas checked"** chalta hai. 6 health rows, *Optimize now*, live CPU / RAM / disk meters +
  sparkline, CPU / RAM / GPU cards, 7-day history, aur *Creator: Hammad* card.
- **Cleanup** — 9 tiles do groups mein: **System** (Cache, Temporary Files,
  Logs, Recycle Bin, Old Windows) aur **Games and apps** (Browser cache,
  Discord cache, Steam and Epic logs, Crash reports). Har tile par **asli size**
  (jab kuch na ho to *Nothing to clean*), tick box, aur neeche **Clean**
  button. Jo select hai uska total upar dikhta hai.
- **Unlimited Booster** — toggle switch + **Boost now**. ON karte hi booster
  alag process mein **hamesha** chalta hai (koi timer/expiry nahi): foreground
  game/app ko **High CPU priority**, power plan **Ultimate Performance** par
  lock, **Nagle off** (low latency), non-essential telemetry services band, RAM
  purge + temp sweep + DNS flush har 45 second. Panel par live telemetry: RAM
  freed, high priority status, power plan, low-latency, **uptime counter** aur
  **tray badge**. App band karo to tray mein rehta hai aur tray tooltip
  ("booster ON – N boosts") bhi update hota hai. Stop karne par power plan,
  Nagle aur services **wapas** restore ho jate hain.
- **Diagnosis** — PC grade (A–F), *Important / Heads up / Up to date* counts,
  PC strip (CPU, RAM, Windows disk), aur cards: Memory/disk/power,
  Windows/power, Graphics card, Network, Right now. Har issue par **Fix**
  button (reversible) aur upar **Fix all**.
- **Benchmark** — asli CPU + memory + disk test (sqrt loop, 320 MB memory
  copy, 64 MB disk write/read) — score, 5 metric cells, waveform.
- **What changed** — har kaam ka record + **Undo** (60 entries).
- **Ask Zyon** — Ctrl+K ya titlebar ka search: "clean", "boost", "ram",
  "dns", "benchmark", "diagnosis", "history", "admin", "undo"…
- **Do zubaan** — English aur Roman Urdu (About modal se switch), setting save
  rehti hai.
- **Koi dead button nahi** — har button kuch karta hai; jo abhi nahi ho sakta
  (jaise non-admin mode), woh saaf message deta hai.

### Mehfooz?
Haan. App sirf woh files hataata hai jo Windows khud dobara bana leta hai
(thumbnails, prefetch, update cache, temp). Documents, downloads, photos aur
installed programs ko **kabhi** nahi chhua jata. Jo bhi Windows setting badalti
hai, *What changed* se **Undo** ho sakti hai. Pehle **restore point** bhi banta
hai (administrator mode mein).

### Uninstall kaise karein?
- Windows **Settings → Apps → Zyon Optimizer → Uninstall**, **ya**
- tray icon → right click → **Exit**, phir install folder mein
  `ZyonOptimizer.exe --uninstall` chalayein.

Uninstaller shortcut, startup entry, registry entry aur folder — sab hata deta
hai.

### Free hai?
Haan — **sab ke liye hamesha**. MIT license. Koi trial nahi, koi premium tier
nahi, koi ad nahi, koi account nahi, koi data collection nahi.

### Khud build karna hai?
```bash
pip3 install ziglang          # ek dafa (Windows EXE cross-compile)
./build-exe.sh                # release/ZyonSetup.exe ban jayegi
```
Windows par: `build-exe.bat` (python + zig chahiye).
Poora app `app/` folder mein hai aur EXE ke andar embed hota hai; icon
`tools/make-icon.py` se banta hai (Pillow chahiye).

---

## English

### What is it?
**Zyon Optimizer** is a small, fast Windows optimizer: junk cleaning, memory
trimming, DNS flush, safe privacy tweaks, power plan, startup overview and a
real benchmark. Everything runs locally — nothing is uploaded. **Free for
everyone, forever.** Created by **Hammad**.

The interface follows the original Zyon Optimizer: icon rail, custom
frameless titlebar, hover glow, a **soft spotlight that follows the mouse** and
the same **64-tick clock gauge** (the number counts up and the head breathes).

Six screens: **Home**, **Cleanup**, **Unlimited Booster**, **Diagnosis**,
**Benchmark**, **What changed**.

### Install (5 steps)
1. Download [`release/ZyonSetup.exe`](release/ZyonSetup.exe).
2. Double-click it.
3. Windows asks *"Do you want to allow this app to make changes?"* → **Yes**
   (this is the install permission prompt — no right-click *Run as
   administrator* needed).
4. Choose the **install location** (default
   `%LOCALAPPDATA%\ZyonOptimizer`; *Browse...* for another folder) and press
   **Install**.
5. Done. The app opens and then lives in the **notification area** only.

> **Tray**: left click opens the app; right click gives *Open*, *Open install
> folder*, **Boost now**, **Stop background booster**, *About*, *Exit*. The app
> never shows a taskbar button.

### Troubleshooting
- Titlebar chip shows **Administrator** or **Limited**; limited mode cannot
  change power plan / telemetry and says so.
- About → **Open error log** (`%TEMP%\zyon-log.txt`) records every failed step.
- The first scan takes 5–10 s because real disk sizes are being measured.

### Portable / no-install
| Method | What to do | For |
|---|---|---|
| **Setup EXE** | download and run `release/ZyonSetup.exe` | normal users |
| **BAT file** | double-click `ZyoonFreeOptimizer.bat` | portable folder, no install |
| **Direct app** | double-click `app/ZyoonOptimizer.hta` | development / testing |

The BAT launcher elevates itself and opens the same interface; it has no tray
icon (that is the installed build).

### Features
- **Home** — **locked** radar + 3D sphere animation: 32 px grid (3.5 % white)
  with a radial vignette, a **22-ring dotted sphere** (0.42 rad tilt, front dots
  `#FFFFFF` @1.9 px, back dots `#2A2A35` @0.8 px), **4 rounded-square badges**
  (28×28, `#141419`, 1 px rgba(255,255,255,0.18)) at 86 px orbit for CPU / RAM /
  Storage / GPU, and a **6-segment progress ring** at 112 px. Idle speeds are
  fixed at 0.012 rad/frame (orbit) and 0.022 rad/frame (sphere). While
  analysing the rotation eases up, the arcs fill 0→100 % and a bold live % plus
  "X of 6 areas checked" runs underneath. Six health rows,
  *Optimize now*, live CPU / RAM / disk meters + sparkline, hardware cards,
  7-day history and the *Creator: Hammad* card.
- **Cleanup** — nine cards in two groups (System: cache, temp, logs, recycle
  bin, old Windows / Games and apps: browser cache, Discord, Steam+Epic logs,
  crash reports) with **real sizes**, tick boxes, live selected total and one
  **Clean** button.
- **Unlimited Booster** — toggle switch + **Boost now**. Once ON it never
  expires (separate worker process): foreground app on **high CPU priority**,
  power plan locked to **Ultimate Performance**, **Nagle disabled** (low
  latency), non-essential telemetry services stopped, RAM purge + temp sweep +
  DNS flush every 45 s. The panel shows live telemetry (RAM freed, priority
  status, power plan, low latency, uptime counter, tray badge) and the tray
  tooltip follows the booster state. Stopping restores power plan, Nagle and
  services.
- **Driver updater** — live scan of GPU, chipset, audio, network, storage and
  USB drivers (real version, vendor, signature, Windows status code) with
  Up to date / Update available / Critical counts, then **Update & verify all**:
  restore point → \`pnputil /scan-devices\` → Windows Update driver packages
  downloaded and installed silently → verification (signatures, registry,
  device status) → automatic troubleshooter (clear staging cache, re-register
  INF, re-enumerate device, retry) with a live console. It uses the Windows
  driver servicing stack only — nothing from third-party sites.
- **Diagnosis** — grade card (A–F), Important / Heads up / Up to date counts,
  PC strip, and cards for memory/disk/power, Windows/power, graphics card,
  network and *Right now*. Every issue has a reversible **Fix**; **Fix all**
  runs the safe bundle.
- **Benchmark** — real CPU, memory and disk measurement with score, five metric
  cells and a waveform.
- **What changed** — history (60 entries) with **Undo**.
- **Ask Zyon** — Ctrl+K palette.
- **Two languages** — English and Roman Urdu.
- **No dead buttons** — every control either works or explains why not.

### Is it safe?
Yes. Only files Windows regenerates are removed (temp, thumbnails, prefetch,
update cache). Documents, downloads and installed programs are never touched.
Windows settings are reversible from *What changed*, and a restore point is
created before an optimization.

### Uninstall
Settings → Apps → Zyon Optimizer → Uninstall (or run
`ZyonOptimizer.exe --uninstall`). Shortcuts, startup entry, registry entry and
the install folder are removed.

### Build the EXE yourself
```bash
pip3 install ziglang
./build-exe.sh                  # -> release/ZyonSetup.exe
```
On Windows use `build-exe.bat`. The build needs `python3` and `zig`; the icon is
regenerated with `python3 tools/make-icon.py` (needs Pillow).

### Checks that run on any OS
```bash
node --check app/ui/app.js        # JS syntax
node tools/smoke-test.js          # fake DOM: boots the HTA, clicks every screen / button
python3 tools/check_ps.py         # parses all PowerShell files (needs tree-sitter)
./build-exe.sh                    # cross-compiles the real Windows EXE
```

---

## Project layout

```
app/                     the app itself (embedded inside the EXE)
  ZyoonOptimizer.hta     UI markup (HTA = HTML app, runs on mshta.exe)
  assets/zyoon.ico       app icon (generated by tools/make-icon.py)
  ui/theme.css           dark UI, IE11-safe (no CSS variables, no grid)
  ui/app.js              all UI logic (ES5, no build step)
  lib/stats.ps1          reads the PC, writes JSON
  lib/live.ps1           quick CPU/RAM/disk sample for the live meters
  lib/actions.ps1        every optimization task + benchmark, progress protocol
launcher/
  zyon.c                 ONE Windows EXE: setup mode + tray/app mode
  app.rc                 icon, version info, manifest reference
  app.manifest           requireAdministrator (auto elevation, no right click)
  payload.h              generated: the whole app/ folder as C arrays
tools/
  gen_payload.py         app/  ->  payload.h
  make-icon.py           draws zyoon.ico / logo.png with Pillow
  smoke-test.js          fake-DOM click-through test
  check_ps.py            PowerShell parser check
build-exe.sh             Linux/macOS/WSL build (zig cross compile)
build-exe.bat            Windows build
ZyoonFreeOptimizer.bat   portable launcher (no install)
release/ZyonSetup.exe    the setup + tray launcher people download
docs/KAAM-KA-TAREEQA.md  step-by-step explanation in Roman Urdu
```

## How it works

1. The EXE is a Win32 program (no .NET, no runtime). It embeds `app/` as raw
   byte arrays in `launcher/payload.h`.
2. **Setup mode** (no `ZyoonOptimizer.hta` next to the EXE): shows the window,
   asks for the install folder, copies the payload, copies itself as
   `ZyoonOptimizer.exe`, creates shortcuts, writes the uninstall registry key.
3. **App mode** (HTA present): creates a hidden window + `NOTIFYICONDATA` tray
   icon, then launches `mshta.exe` with the HTA. The HTA has
   `showintaskbar="no"`, so no taskbar button. Closing the window keeps the tray
   icon; *Exit* from the tray menu quits the process.
4. `app.js` talks to PowerShell through `WScript.Shell.Run` and reads progress
   from `%TEMP%\zyon-progress.txt` (line protocol `LOG|`, `STEP|`, `PCT|`,
   `BENCH|`, `TOTAL|`, `DONE|`).
5. The manifest requests `requireAdministrator`, so Windows elevates the app the
   moment it starts — no manual *Run as administrator*.

## FAQ

**Kya yeh PC slow kar dega?** Nahi. Yeh sirf kachra hataata hai aur reversible
settings badalta hai; koi background service nahi chalti.

**Taskbar mein icon kyun nahi?** Design hi aisa hai — app tray mein rehti hai.
Taskbar se chhupana aap ki request thi.

**Antivirus flag kar raha hai?** Naya, unsigned EXE hai — VirusTotal par
check karein ya khud code padhein/build karein.

**Internet chahiye?** Nahi. Sirf optional *latency test* network use karta hai.

## License

MIT — free for everyone. Created by **Hammad**.
