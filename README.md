<p align="center">
  <img src="app/assets/logo.png" width="120" alt="ZYOON">
</p>

<h1 align="center">Zyon Optimizer <sub><sup>(ZYOON Free Optimizer)</sup></sub></h1>

<p align="center">
  <b>100% free · no ads · no sign-up · open source</b><br>
  <sub>Roman Urdu neeche, English version further down.<br>
  Kaam kaise hota hai (code ke sath): <a href="docs/KAAM-KA-TAREEQA.md"><b>docs/KAAM-KA-TAREEQA.md</b></a></sub>
</p>

---

## Roman Urdu

### Yeh kya hai?
**ZYOON Free Optimizer** ek chhota, tez Windows optimizer hai jo aap ke PC ka
kachra saaf karta hai, memory free karta hai, DNS cache flush karta hai aur
boot ko halka banata hai. Sab kuch aap ke PC par hota hai — kuch bhi internet
par upload nahi hota. Yeh **sab ke liye hamesha free** hai.

### Kaise chalayein?

| Tareeqa | Kya karein | Kis ke liye |
|---|---|---|
| **EXE** (sab se asaan) | `release\ZyoonFreeOptimizer.exe` par double click | Normal users — kuch install nahi karna parta |
| **BAT file** | `ZyoonFreeOptimizer.bat` par double click | Jab EXE na chale / portable folder |
| **Direct app** | `app\ZyoonOptimizer.hta` par double click | Developers / testing |

EXE aur BAT dono khud **administrator** ke ijaazat maangte hain (Windows ka
UAC popup). Ijaazat dein — gehri safai ke liye zaroori hai. "No" karne par app
phir bhi chalega, sirf *Limited mode* mein (us waqt sidebar mein peela chip
dikhega, us par click karke elevate kar sakte hain).

### Kya kya karta hai?
UI original Zyon Optimizer jaisi hai: left icon rail, upar tabs, particle sphere aur
"sab kuch check karo" wala AI-style flow.

- **Smart tab** — bara button *Analyze my PC*. 6 cheezein check hoti hain (System,
  Processor, Memory, Storage, Graphics card, Processes and services), ring par
  nodes bharte hain aur right side "found on your PC" cards (Windows build, CPU,
  RAM + MHz, SSD/HDD + size, GPU) real data se bhartay hain.
- **Results** — jo behtar ho sakta hai list ban jati hai (junk files, busy RAM,
  purana DNS cache, telemetry, hibernation, power plan) — tick karein aur
  *Optimize now*. Pehle **restore point** banta hai, phir kaam hota hai.
- **Performance** — live CPU/RAM/disk bars + sparkline, memory trim, power plan,
  startup apps.
- **Network** — adapter / IPv4 / gateway / DNS / link speed, DNS flush,
  latency test.
- **Privacy** — telemetry & diagnostics off, advertising ID off.
- **Optional** — hibernation file (kai GB), visual effects for speed,
  delivery-optimization cache, prefetch.
- **What changed** — har tabdeeli ki list + **Undo** button.
- **Ask Zyon…** box — Ctrl+K se search: "clean", "memory", "dns" likh kar seedha action.
- **Do zubaan** — English aur Roman Urdu (har text translated).

### Mehfooz?
Haan. App sirf woh files hataata hai jo Windows khud dobara bana leta hai
(thumbnails, prefetch, update cache, temp). Aap ke documents, downloads,
photos aur installed programs ko **kabhi** nahi chhua jata. Koi registry
"cleaner" jaisa risky kaam nahi hota.

### Free hai?
Haan — **sab ke liye hamesha**. MIT license: istemal karein, badlein, share
karein, apne naam se bhi (credit rakhna behtar hai). Koi trial nahi, koi
premium tier nahi, koi ad nahi, koi data collection nahi.

### Khud build karna hai?
```bash
pip3 install ziglang          # ek dafa
./build-exe.sh                # release/ZyoonFreeOptimizer.exe ban jayegi
```
Windows par: `build-exe.bat` (python + zig chahiye).
Poora app `app/` folder mein hai aur EXE ke andar embed hota hai.

---

## English

### What is it?
**ZYOON Free Optimizer** is a small, fast Windows optimizer: it removes junk
files, frees RAM, flushes the DNS cache and makes boot a little lighter.
Everything runs locally with PowerShell — nothing is uploaded anywhere, ever.
It is **free for everyone, forever**.

### Run it

| Way | Do this | Best for |
|---|---|---|
| **EXE** | double click `release\ZyoonFreeOptimizer.exe` | nothing to install, just works |
| **BAT** | double click `ZyoonFreeOptimizer.bat` | portable folder / no EXE |
| **HTA** | double click `app\ZyoonOptimizer.hta` | hacking on the UI |

The EXE and the BAT both request administrator rights (Windows UAC prompt).
Say yes for the deepest clean; if you say no, the app still runs in
*limited mode* and the sidebar chip lets you elevate later.

### Features
| Tab | What it does |
|---|---|
| Smart | One-click analysis of 6 areas (system, CPU, memory, storage, GPU, processes) with an animated ring, then a results list and *Optimize now* (which creates a restore point first) |
| Performance | Live CPU / RAM / disk bars + sparkline, memory trim, power plan, startup app count |
| Network | Adapter, IPv4, gateway, DNS, link speed, DNS cache flush, latency test |
| Privacy | Telemetry & diagnostics off, advertising ID off - both reversible |
| Optional | Hibernation file, visual effects for speed, delivery-optimization cache, prefetch |
| What changed | History of every change with a one-click Undo |
| Everywhere | English + Roman Urdu, `Ctrl+K` command box, admin elevation, no console windows |

### Is it safe?
Only files Windows rebuilds by itself are removed (thumbnails, prefetch,
update/download caches, temp). Documents, downloads, photos and installed
programs are never touched, and there is no risky registry "cleaning".

### Build the EXE yourself
```bash
pip3 install ziglang      # once
./build-exe.sh            # -> release/ZyoonFreeOptimizer.exe
```
The build cross-compiles a tiny native Win32 launcher with Zig, then embeds
`app/` (HTML/CSS/JS UI + PowerShell engine + icons) into a single EXE.
On Windows use `build-exe.bat`. The EXE is ~460 KB and needs no runtime:
the UI opens with `mshta.exe`, which ships with every Windows install.

Or skip the EXE entirely — `ZyoonFreeOptimizer.bat` starts the same app.

### Checks that run on any OS
```bash
node --check app/ui/app.js        # UI script syntax
node tools/smoke-test.js          # boots the UI against a fake DOM, clicks every button
python3 tools/check_ps.py         # PowerShell scripts must parse cleanly
```
`tools/check_ps.py` uses `pip install tree-sitter tree-sitter-powershell` (optional).
The EXE itself is verified for PE32+ x86_64, GUI subsystem and embedded resources
by `build-exe.sh`.

---

## Project layout

```
ZyonFreeOptimizer.bat       portable launcher (double click, no EXE)
build-exe.sh / .bat         rebuild the EXE (Linux/CI or Windows)
release/
  ZyoonFreeOptimizer.exe    ready-to-run build (GUI subsystem, admin manifest)
app/
  ZyoonOptimizer.hta        rail + tabs + the three Smart stages (HTML)
  ui/theme.css              monochrome studio theme + every animation (CSS)
  ui/app.js                 view state machine, particle sphere, analysis flow,
                            findings, history/undo, i18n (EN + Roman Urdu)
  lib/actions.ps1           the engine: clean / trim / flush / tweaks / repair
  lib/stats.ps1             full system report (hardware, junk sizes, network)
  lib/live.ps1              lightweight 2-second live meter
  assets/logo*.png          brand marks used inside the app
  assets/zyoon.ico          multi-size Windows icon (EXE + window)
launcher/
  launcher.c                native launcher: unpacks app/ to %LOCALAPPDATA%, starts it
  app.manifest              requireAdministrator + DPI aware
  app.rc                    icon, version info, manifest resources
tools/
  gen_icon.py               draws the logo and the .ico (pure python, no deps)
  gen_payload.py            turns app/ into launcher/payload.h
  smoke-test.js             runs app.js against a fake DOM and clicks everything
  check_ps.py               parses every PowerShell script (tree-sitter)
docs/
  KAAM-KA-TAREEQA.md        full "how everything works" guide (Roman Urdu)
.github/workflows/build.yml builds the EXE on every push
```

## How it works

1. `ZyoonFreeOptimizer.exe` (Win32, ~466 KB) unpacks the embedded `app/` files
   to `%LOCALAPPDATA%\ZyoonOptimizer` and launches `mshta.exe` on the HTA.
2. The HTA is the whole UI: icon rail, tabs, particle sphere (canvas, 520 dots),
   analysis animation, results and history.
3. Buttons spawn `powershell.exe` (hidden) with `lib\actions.ps1`. Progress is
   streamed through a small UTF-8 text file (`LOG|`, `STEP|`, `PCT|`, `TOTAL|`,
   `DONE|`) that the UI polls - so the window never freezes, even during a
   30-minute DISM repair.
4. `lib\stats.ps1` writes the full hardware/junk report, `lib\live.ps1` writes a
   tiny JSON every 2 seconds for the meters.
5. Every change is recorded in `zyoon-history.txt` next to the app with the
   reverse action, which is what powers the *What changed → Undo* tab.

Read the full walk-through (with code) in [docs/KAAM-KA-TAREEQA.md](docs/KAAM-KA-TAREEQA.md).

## FAQ

**Windows blocked the EXE / "unknown publisher"?**
The EXE is not code-signed (signing certificates cost money and this project is
free). Click *More info → Run anyway*, or use `ZyoonFreeOptimizer.bat`, or run
`app\ZyoonOptimizer.hta` directly — all three start the same app.

**Does it need .NET, Python or an installer?**
No. Only Windows itself (`mshta.exe` + PowerShell 5.1, both built in).

**Where do I uninstall it?**
*About → Remove from this PC*, or just delete `%LOCALAPPDATA%\ZyoonOptimizer`.
Nothing else is created (no services, no scheduled tasks, no browser extensions).

**Why does it ask for admin?**
Clearing the Windows update cache, disabling telemetry and `SFC`/`DISM` need it.
Everything that does not need admin also works in limited mode.

## License

MIT — see [LICENSE](LICENSE). Free for everyone, commercial use included.
