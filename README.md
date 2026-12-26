<p align="center">
  <img src="app/assets/logo.png" width="120" alt="Zyon Optimizer">
</p>

<h1 align="center">Zyon Optimizer 3 <sub><sup>(ZYOON Free Optimizer)</sup></sup></h1>

<p align="center">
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

UI bilkul original Zyon Optimizer jaisi hai: left icon rail, upar tabs,
*My PC* health gauge, particle sphere wala analysis, Cleaner, Speed, Privacy,
Benchmark aur *What changed*.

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
> **right click** = menu (Open / Open install folder / About / **Exit**).
> App **taskbar mein nahi** dikhti — sirf tray mein rehti hai.
> Exit karna ho to tray icon par right click → *Exit Zyon Optimizer*.

### Kya kya karta hai?
- **My PC** — PC health score (arc gauge), 6 health rows (junk, memory,
  startup apps, telemetry, power plan, hibernation) + *Fix* links, live CPU /
  RAM / disk meters aur sparkline, "Creator: Hammad" card.
- **Optimize** — *Analyze my PC*: 6 cheezein check hoti hain (System,
  Processor, Memory, Storage, Graphics card, Processes and services), sphere ke
  gird 6 nodes bharte hain, percentage 0 se 100 tak jata hai aur right side
  *found on your PC* cards real data se bharte hain. Phir results list.
- **Cleaner** — 9 categories (User temp, Windows temp, update cache, delivery
  optimization, thumbnails, recycle bin, crash dumps, web cache, prefetch).
  Har category ka size dikhta hai, tick se on/off, total upar.
- **Speed** — live meters, **Trim** memory, startup apps list, **Power plan**
  (Balanced / High) — ek click.
- **Privacy** — telemetry, advertising ID, hibernation file, visual effects.
  Har switch reversible hai.
- **Benchmark** — asli CPU + memory + disk test, score, 5 metric cells aur
  waveform. Optimize ke baad dobara chala kar farq dekhein.
- **What changed** — har tabdeeli ki list + **Undo** button.
- **Ask Zyon** box — Ctrl+K: "clean", "memory", "dns", "benchmark" likh kar
  seedha action.
- **Do zubaan** — English aur Roman Urdu (settings install folder mein save
  hoti hain).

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

The interface follows the original Zyon Optimizer: icon rail, top tabs, *My PC*
health gauge, particle-sphere analysis flow, Cleaner, Speed, Privacy, Benchmark
and *What changed*.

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

> **Tray**: left click opens the app, right click gives Open / Open install
> folder / About / **Exit**. The app never shows a taskbar button.

### Portable / no-install
| Method | What to do | For |
|---|---|---|
| **Setup EXE** | download and run `release/ZyonSetup.exe` | normal users |
| **BAT file** | double-click `ZyoonFreeOptimizer.bat` | portable folder, no install |
| **Direct app** | double-click `app/ZyoonOptimizer.hta` | development / testing |

The BAT launcher elevates itself and opens the same interface; it has no tray
icon (that is the installed build).

### Features
- **My PC** — health score gauge with tick arc, six health rows with *Fix*
  links, live CPU / RAM / disk meters + sparkline, free-forever card.
- **Optimize** — one click analysis (six areas), animated sphere with orbiting
  nodes, per-area percentages, hardware cards, then a suggestion list with
  checkboxes; a restore point is created first.
- **Cleaner** — nine junk categories with real sizes and a live total.
- **Speed** — memory trim, power plan (Balanced/High), startup app list, live
  load meters.
- **Privacy** — telemetry, advertising ID, hibernation file, visual effects;
  every switch can be reverted.
- **Benchmark** — real CPU/memory/disk measurement with score, metrics and a
  waveform chart.
- **What changed** — append-only history (60 entries) with **Undo**.
- **Ask Zyon** — Ctrl+K command palette.
- **Two languages** — English and Roman Urdu.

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
node tools/smoke-test.js          # fake DOM: boots the HTA, clicks every tab / button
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
