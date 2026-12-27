# Zyon Optimizer 3.2 / Python build 3.3 — Kaam ka tareeqa (step by step)

Yeh document bilkul shuru se aakhir tak batata hai ke **setup EXE kaise chalana
hai**, app **kaise kaam karti hai**, aur andar **code kya karta hai**. Section 0
naya **Python build (`pyapp/`)** samjhata hai — usme circle animation ka poora
hisaab bhi likha hai.
Banane wala: **Hammad**. License: MIT — **sab ke liye free**.

---

## 0. Naya Python build (`pyapp/`) — 3.3

3.2 wala HTA build jaisa hai waisa hi `release/` mein mojood hai. Saath hi ab
**Python build** hai jo aage chal kar uski jagah le raha hai:
**pywebview** window + **psutil** (asli hardware data) + **pystray** (tray) +
**Pillow** (icon), aur UI **HTML5 Canvas + CSS3 + JS** mein.

### Chalana (do tareeqe)

1. **Seedha Python se** — Python 3.10+ install hona chahiye:
   ```bat
   cd pyapp
   run.bat
   ```
   `run.bat` pehle check karta hai ke `pywebview, psutil, pystray, Pillow` hain
   ya nahi; na hon to `pip install -r requirements.txt` khud chala deta hai,
   phir `python main.py`.
2. **Single EXE** banana:
   ```bat
   cd pyapp
   build_exe.bat
   ```
   Ban jati hai `pyapp\dist\ZyonPCOptimizer.exe`. Ismein `--uac-admin` manifest
   hai, is liye Windows **sirf ek normal UAC prompt** dikhata hai — kisi ko
   manually *Run as administrator* nahi karna parta.

### Window band karne par kya hota hai

`btnClose` (X) par click → `Api.window_hide()` → window **tray mein chali jati
hai**, booster **chalpta rehta hai** (koi timer nahi, koi auto-shutoff nahi).
Wapas kholne ke liye tray icon par click. **Quit** sirf tray menu se:
*Quit* → `Api.quit_app()` → booster stop → power plan wapas → `os._exit`.

---

## 0b. Circle animation (canvas) — step by step

Yeh hissa sab se ahem hai, is liye poora calculate kiya gaya hai (koi slider
nahi, koi setting nahi — values `web/app.js` ke `LOCKED` object mein fix hain):

1. **Canvas** 300 × 300 (DPR ke hisaab se 2x sharp), centre `(150,150)`.
2. **Teen ultra-thin rings** — radius `68`, `94`, `122`, stroke `1px`,
   colour `rgba(255,255,255,0.08)`. Yeh scanner ke "orbit" hain.
3. **3D dotted sphere** — radius `50`. `22` rings (11 latitude + 11 longitude)
   par dots bichhaye jate hain; har frame `0.0225 rad` (1.5x) Y-rotation aur
   `0.42 rad` X-tilt. `cos/sin` se projection hoti hai, `persp = 1/(1+z*0.3)`
   se depth ka ehsaas. Aage wale dots **bright white (1.5px)**, peeche wale
   **dim (0.9px)** — pehle back dots draw hote hain, phir front, is liye
   sorting ki zaroorat nahi.
4. **4 orbiting badges** — `26 × 26px`, radius `8`, `#111115` fill +
   `rgba(255,255,255,0.18)` border, `94px` orbit par `0.012 rad/frame` ghoomte
   hain. Andar CPU / RAM / Storage / GPU ke chhote vector icons hain (canvas se
   draw, koi image nahi).
5. **Analysis start** → `ANALYSIS IN PROGRESS` pill, heading
   "Analyzing your PC", aur **84 spiky rays** radius `56 → 80` ke darmiyan
   pulse karti hain (har ray ka length `sin(phase + i*0.42)` se).
6. Saath saath har `25%` par ek badge **bright white** ho jata hai (0-25 pehla,
   25-50 doosra…) — yani badges **sequentially** light hote hain.
7. Neeche **0% → 100%** (bold white) aur **"X of 6 areas checked"** update hota
   hai; 6 areas: System, Processor, Memory, Storage, Graphics card, Processes
   and services. Left card ke 6 ticks usi waqt bharte hain.
8. Scan ke baad right card mein **asli specs** (`psutil` + WMI) bharte hain:
   CPU, RAM, GPU, system disk, Windows, processes.
9. 3.2 second baad circle wapas idle ho jata hai (`0%`, "Ready to analyze") aur
   sphere/badges be-rukawat ghoomte rehte hain.

Har frame `requestAnimationFrame` se aata hai, is liye 60fps smooth hai.

---

## 1. Download

1. GitHub par is branch ka page kholein.
2. `release` folder mein jayein aur **`ZyonSetup.exe`** par click karein.
3. Upar right side **Download** (ya *Raw*) dabaiye — file aap ke Downloads
   folder mein aa jayegi (~365 KB).

Direct link (isi branch ka):

```
https://github.com/hammadahmedjustjani-cyber/silver-funicular/raw/arena/e9f9ea72-silver-funicular/release/ZyonSetup.exe
```

> File chhoti hai kyunki yeh asli native program hai — koi Electron, koi .NET
> runtime nahi.

---

## 2. Install (5 qadam)

| Qadam | Kya hota hai | Aap kya karein |
|---|---|---|
| 1 | `ZyonSetup.exe` par double click | sirf double click |
| 2 | Windows UAC poochhta hai: *"Do you want to allow this app to make changes?"* | **Yes** — yehi **install permission** hai |
| 3 | Setup window khulti hai: title, version 3.0.0, "created by Hammad", **Install location** box | default path theek hai, ya **Browse...** se apni jagah chunein |
| 4 | Checkbox: Desktop shortcut / Windows ke sath start / install ke baad kholein | jo chahiye wo tick rakhein |
| 5 | **Install** dabaiye | progress: "Creating the install folder… Unpacking the app… Creating the shortcuts… Done." |

Default install folder:

```
C:\Users\<aap ka naam>\AppData\Local\ZyonOptimizer
```

Aap chaahein to `D:\Zyon` jaisa koi bhi folder de sakte hain.

Install ke baad:
* Zyon ki window khul jati hai,
* **clock ke paas tray icon** (Z) aa jata hai,
* Desktop aur Start Menu mein **Zyon Optimizer** shortcut ban jata hai,
* Windows Settings → Apps mein uninstall entry ban jati hai.

> **"Run as administrator" ki zaroorat nahi.** EXE ke andar manifest likha hai
> `requireAdministrator` — Windows khud hi permission maangta hai (bas Yes
> dabana hai). Yeh **self-elevation** hai.

---

## 3. Rozana istemal

* **Kholna**: Desktop shortcut, Start Menu, ya tray icon par **left click**.
* **Chhupana**: window band karein (X) — app band **nahi** hoti, tray mein
  rehti hai.
* **Taskbar**: app **taskbar mein nahi** aati (HTA mein
  `showintaskbar="no"`). Sirf tray mein rehti hai.
* **Tray menu** (right click):
  * Open Zyon Optimizer
  * Open install folder
  * **Boost now (unlimited booster)**
  * **Stop background booster**
  * About
  * **Exit Zyon Optimizer** ← app poori band karne ka tareeqa
    (booster chalta rehta hai — pehle *Stop* dabaiye).

---

## 4. Har screen kya karta hai

### Home
* **Scanner (Home)** — `ui/app.js` ka `scanner` module, 260×260 canvas, values
  **locked** (spec ke mutabiq):
  * `#0A0A0E` background + 32px grid (3.5% white) + radial edge vignette;
  * **22 rings** ka 3D dotted sphere (11 latitude + 11 longitude), X tilt
    **0.42 rad** (fixed), aage ke dots `#FFFFFF` **1.9px**, peeche wale
    `#2A2A35` **0.8px**;
  * **4 rounded-square badges** 28×28 (`#141419`, 1px rgba(255,255,255,0.18))
    86px orbit par — CPU, RAM, Storage, GPU icons canvas par draw hote hain;
  * horni speed **locked**: orbit `0.012 rad/frame`, sphere Y `0.022 rad/frame`
    (idle); analyze par cubic-ease se ~2.6× tez;
  * **6-segment progress ring** radius 112px — Analyze par 0→100% sequential
    white fill + glow;
  * canvas ke neeche **bold % counter** aur "**X of 6 areas checked**" subtext;
  * idle par caption health score dikhata hai.

### Driver updater
* **Scan** (`lib/drivers.ps1 -Action scan`): `Win32_PnPSignedDriver` se GPU,
  chipset, audio, network, storage, USB drivers — version, vendor, date,
  signature, aur `Win32_PnPEntity.ConfigManagerErrorCode` (asli error code).
  Latest version Windows Update ke driver search (`Microsoft.Update.Session`,
  `IsInstalled=0 AND Type='Driver'`) se match hota hai; warna `--`.
* **Status**: error code → **Critical**, WU driver available → **Update
  available**, warna **Up to date**.
* **Update & verify all** (`-Action update`):
  1. `Checkpoint-Computer` (restore point)
  2. `pnputil /scan-devices`
  3. WU driver packages: download + **silent install**
  4. Verify: `oem*.inf` signatures (`Get-AuthenticodeSignature`), driver class
     registry keys, device status codes
  5. Fail hone par **auto-troubleshooter**: staging cache clear, INF
     re-register (`pnputil /add-driver /install`), device disable/enable se
     re-enumerate, retry — har step live console mein.
* Koi third-party download nahi — sirf Windows ka apna driver servicing stack.
* Neeche **What affects your health score**: 6 rows, har row par asli value aur
  **Fix** link.
* **Optimize now** — confirmation ke baad cleanup + RAM + DNS + fixes ek sath
  (Diagnosis screen par progress bar), phir dobara scan.
* Right side: **live** CPU / RAM / disk meters + sparkline (har 2 second).
* CPU / RAM / GPU cards, 7 din ka **history** chart, aur *Creator: Hammad*.
* **Ask Zyon** — Ctrl+K ya titlebar ka search box.

### Cleanup
Do groups, 9 tiles, har tile par asli size (kuch na ho to *Nothing to clean*):

| Group | Tile | Kya saaf hota hai |
|---|---|---|
| System | Cache | `INetCache`, thumbnails, `Windows\Caches` |
| System | Temporary Files | `%TEMP%` + `C:\Windows\Temp` |
| System | Logs | `C:\Windows\Logs`, `WER`, `Panther`, `*.log` |
| System | Recycle Bin | delete ki hui cheezein (**permanent**) |
| System | Old Windows | `C:\Windows.old` (**permanent**, admin) |
| Games and apps | Browser cache | Chrome / Edge / Opera GX / Firefox / Brave caches |
| Games and apps | Discord cache | `%APPDATA%\discord` cache, code cache, GPU cache |
| Games and apps | Steam and Epic logs | `Steam\logs`, `EpicGamesLauncher\Saved\Logs` + webcache |
| Games and apps | Crash reports | `CrashDumps`, `Minidump`, `LiveKernelReports` |

* Tile par click = tick on/off (video jaisa white rounded tick).
* Upar **Can free (selected)** total; **Clean** dabane par wohi items saaf hote
  hain, progress bar chalta hai, aur asli farq (pehle/baad ka size) toast mein.
* Neeche **Deep clean** card — `DISM /StartComponentCleanup /ResetBase`
  (Windows update history dobara uninstall nahi ho sakti — warning di jati hai).

### Unlimited Booster
1. **Boost now** — ek dafa ka boost: RAM free (`EmptyWorkingSet`), temp sweep,
   DNS flush. Kitna free hua woh asli number hai.
2. **Turn on** — booster background worker start hota hai
   (`lib/booster.ps1 -Loop`), alag `powershell.exe` process mein.
   * Har **45 second**: RAM trim → 1 ghante se purani temp files → har 4th
     cycle DNS flush.
   * Status `%TEMP%\zyon-booster.json` mein likha jata hai; UI har 3 second
     parh kar cycles / freed / uptime / last run dikhati hai.
   * App band karne ke baad bhi chalta rehta hai (koi time limit nahi).
   * Band karne ke liye **Turn off**, ya tray → *Stop background booster*
     (stop flag file), ya Task Manager.
   * Single instance: pehle se chal raha ho to dobara start nahi hota.

### Diagnosis
1. **Analyze again** — asli scan (stats.ps1) chalta hai, progress bar, phir:
   * **Grade** card (A–F + "Needs attention" + kitni cheezein behtar ho sakti
     hain), columns **Important / Heads up / Up to date**, aur **PC strip**
     (CPU, RAM + speed + sticks, Windows disk type).
   * **Cards**: Memory, disk and power / Windows and power / Graphics card /
     Network / Right now. Har issue row par reason + **Fix** button
     (Windows/power rows par *Requires restart* tag).
2. **Fix all** — safe bundle (cleanup + RAM + DNS + telemetry + power plan).
   Har fix original value save karta hai → **What changed** se Undo.

### Benchmark
* **Run benchmark** — asli test: CPU (sqrt loop), memory (`Array.Copy`
  10 × 32 MB), disk (write + read 64 MB).
* Score + 5 cells + **waveform**. Pehle aur baad mein chala kar farq dekhein.

### What changed
Har kaam ka record (60 tak) — waqt, kaam, kitna free hua, aur **Undo**
(telemetry / adid / hibernate / visualfx / powerplan reversible).

---

## 5. Andar kaam kaise hota hai (code)

```
ZyonSetup.exe
 ├─ setup mode: app/ payload unpack + shortcuts + registry
 └─ app mode  : tray icon + mshta.exe app\ZyoonOptimizer.hta
                   │
                   ├─ ui/app.js  ──► lib/*.ps1 (PowerShell)
                   │      ▲                │
                   │      └─ %TEMP%\zyon-progress.txt (LOG|STEP|PCT|BENCH|TOTAL|DONE)
                   │                       └─ stats.ps1 → zyon-stats.json
                   │                       └─ live.ps1  → zyon-live.json
                   └─ ui/theme.css (dark UI, IE11 safe)
```

**1. `launcher/zyon.c`** — ek hi binary, do kaam:
* agar EXE ke saath `ZyoonOptimizer.hta` **nahi** hai → **setup mode**
  (install window);
* agar hai → **app mode**: chhupa hua window + `Shell_NotifyIcon` tray icon,
  phir `mshta.exe` se HTA kholta hai.

**2. `app/ZyoonOptimizer.hta`** — UI markup. `showintaskbar="no"` ki wajah se
taskbar button nahi banta.

**3. `app/ui/app.js`** — poora logic (ES5, koi framework nahi):
`WScript.Shell.Run` se PowerShell chalta hai, progress file poll hoti hai,
canvas gauge / sphere / waveform / sparkline draw hotay hain.

**4. `app/lib/actions.ps1`** — har kaam (`quickboost, clean, boost, deepclean,
ramtrim, dnsflush, recycle, powerplan, hibernate, telemetry, adid, visualfx,
repair, diskopt, restorepoint, ping, uninstall, benchmark`). Cleaning helpers:
`Clear-Cache`, `Clear-TempAll`, `Clear-Logs`, `Clear-BrowserCache`,
`Clear-Discord`, `Clear-SteamLogs`, `Clear-CrashReports`, `Clear-OldWindows`,
`Invoke-DeepClean`, `Remove-Glob` (size pehle naapta hai, phir delete karta hai,
phir baad ka size — farq hi asli freed hai). Progress line protocol:

```
LOG|free text
STEP|<id>|<run|done|skip|err>|<detail>
PCT|0-100
BENCH|<metric>|<value>
TOTAL|<bytes>
DONE|ok|err
```

**5. `app/lib/stats.ps1` / `live.ps1`** — CIM/WMI se data, JSON file mein.
`stats.ps1` junk sizes `.NET Directory.EnumerateFiles` se naapta hai (tez) aur
browser/Discord/Steam caches glob patterns se.

**5b. `app/lib/booster.ps1`** — background booster worker:
`-Loop` (45 s cycle), `-Once`, `-Stop`, `-Status`; state
`%TEMP%\zyon-booster.json`, stop flag `%TEMP%\zyon-booster.stop`.

**6. `launcher/payload.h`** — `python3 tools/gen_payload.py` se banta hai:
`app/` ka har file C array ban kar EXE ke andar chala jata hai.

**7. Icon** — `python3 tools/make-icon.py` (Pillow) se `app/assets/zyoon.ico`
(16–256 px, PNG frames) + `logo.png`.

---

## 6. Build (agar khud banana ho)

```bash
pip3 install ziglang        # ek dafa
pip3 install pillow         # icon regenerate karna ho to
./build-exe.sh              # → release/ZyonSetup.exe
```

Windows par: `build-exe.bat`.

Checks:

```bash
node --check app/ui/app.js
node tools/smoke-test.js
python3 tools/check_ps.py
```

`smoke-test.js` asli HTA ko fake DOM mein load karta hai, `app.js` chalata hai,
har tab/button/switch click karta hai aur missing id / missing translation
pakadta hai — bina Windows ke.

---

## 7. Uninstall

* Windows **Settings → Apps → Zyon Optimizer → Uninstall**, ya
* `"C:\...\ZyoonOptimizer.exe" --uninstall`

Yeh tray app band karta hai, shortcuts, Run entry, registry key aur install
folder hata deta hai.

---

## 8. Masla ho to

| Masla | Hal |
|---|---|
| UAC "No" kar diya | dobara EXE chalayein, **Yes** dabaiye (admin ke bagair sirf limited mode chalta hai) |
| Tray icon nazar nahi aa raha | tray ke **^** (hidden icons) arrow mein dekhein, Zyon ko drag kar ke pin kar dein |
| App khulti nahi | install folder mein `ZyoonOptimizer.hta` maujood hai? na ho to setup dobara chalayein |
| Bohat zyada junk? | Cleaner tab khol kar **TOTAL** dekhein, phir **Clean now** |
| Benchmark score kam | pehle Optimize chalayein (power plan, memory, junk) phir dobara benchmark |
| Sab kuch wapas chahiye | *What changed* → har row par **Undo** |

---

**Hammad** ne banaya. **Free for everyone.** MIT license.
