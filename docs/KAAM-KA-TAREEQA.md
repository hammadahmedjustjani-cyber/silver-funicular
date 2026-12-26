# Zyon Optimizer 3 — Kaam ka tareeqa (step by step)

Yeh document bilkul shuru se aakhir tak batata hai ke **setup EXE kaise chalana
hai**, app **kaise kaam karti hai**, aur andar **code kya karta hai**.
Banane wala: **Hammad**. License: MIT — **sab ke liye free**.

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
  * About
  * **Exit Zyon Optimizer** ← app poori band karne ka tareeqa

---

## 4. Har tab kya karta hai

### My PC
* Bara **arc gauge** — PC health percentage (ticks + pointer dot).
* Neeche **What affects your health score**: 6 rows (junk files, memory
  pressure, startup apps, telemetry, power plan, hibernation). Har row par
  **Fix** link us tab par le jata hai.
* **Optimize now** — seedha analysis shuru.
* Right card: **live** CPU / RAM / disk meters + sparkline (har 2 second).
* **Ask Zyon** box (Ctrl+K) — "clean", "memory", "dns", "benchmark" likh kar
  seedha action.
* **Creator: Hammad** card — FREE FOREVER.

### Optimize (analysis)
1. **Analyze my PC** dabaiye.
2. Sphere ghoomta hai, gird 6 nodes (System, Processor, Memory, Storage,
   Graphics card, Processes) bhartay hain, **percentage** 0 → 100 jata hai.
3. Right side **FOUND ON YOUR PC** cards real data se bharte hain: Windows
   build + version, CPU + cores, RAM + MHz, SSD/HDD + size, GPU, processes +
   services.
4. **Results**: jo behtar ho sakta hai (junk, RAM, DNS, telemetry, hibernation,
   power plan) — tick karein → **Optimize now**. Pehle restore point, phir kaam,
   progress bar ke sath.

### Cleaner
9 categories, har ek ka **asli size** aur upar **TOTAL JUNK FOUND**:

| Category | Kya saaf hota hai |
|---|---|
| User temp files | `%TEMP%` |
| Windows temp | `C:\Windows\Temp` |
| Windows update cache | `SoftwareDistribution\Download` |
| Delivery optimization | update chunks cache |
| Thumbnail cache | `thumbcache_*.db` |
| Recycle bin | delete ki hui cheezein |
| Crash dumps | `CrashDumps`, `Minidump` |
| Browser & web cache | `INetCache` |
| Prefetch | launch hints (default off) |

Tick se category on/off, phir **Clean now**.

### Speed
* Live meters + sparkline.
* **Trim** — free memory abhi.
* Startup apps list (registry Run keys).
* **Power plan**: Balanced / High — ek click.

### Privacy
4 switches (telemetry, advertising ID, hibernation file, visual effects).
Har switch ek confirmation maangta hai aur **Undo** ho sakta hai.

### Benchmark
* **Start benchmark** — asli test: CPU (sqrt loop, ~1.1 s), memory
  (`Array.Copy` 10 × 32 MB), disk (write + read 64 MB).
* Score + 5 cells (CPU ops/ms, memory MB/s, disk write/read MB/s, processes) +
  **waveform** chart. Optimize se pehle aur baad mein chala kar compare karein.

### What changed
Har tabdeeli ka record (60 tak) — time, kaam, kitna free hua, aur **Undo**
button (telemetry/adid/hibernate/visualfx/powerplan reversible hain).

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

**4. `app/lib/actions.ps1`** — har kaam (clean, ramtrim, dnsflush, powerplan,
telemetry, adid, hibernate, visualfx, restorepoint, diskopt, repair, benchmark,
uninstall). Progress line protocol:

```
LOG|free text
STEP|<id>|<run|done|skip|err>|<detail>
PCT|0-100
BENCH|<metric>|<value>
TOTAL|<bytes>
DONE|ok|err
```

**5. `app/lib/stats.ps1` / `live.ps1`** — CIM/WMI se data, JSON file mein.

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
