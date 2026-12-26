<p align="center">
  <img src="app/assets/logo.png" width="120" alt="ZYOON">
</p>

<h1 align="center">ZYOON Free Optimizer</h1>

<p align="center">
  <b>100% free · no ads · no sign-up · open source</b><br>
  <sub>Roman Urdu neeche, English version further down.</sub>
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
- **One-click boost** — temp files, Windows update cache, delivery optimization,
  thumbnails, recycle bin, crash dumps, browser cache saaf + DNS flush + memory trim.
- **Cleaner** — har cheez alag se chun kar saaf karein, pehle size bata deta hai.
- **Booster** — memory trim, DNS flush, power plan (Balanced / High performance),
  startup apps ka count aur shortcut.
- **Tweaks** — telemetry band, hibernation band (kai GB free), visual effects
  performance mode par. **Har tweak reversible hai.**
- **Repair** — `SFC /scannow` + `DISM /RestoreHealth`, aur system drive optimize
  (SSD par TRIM, HDD par defrag).
- **Live meters** — CPU, RAM aur disk ka live graph, system health ring.
- **Do zubaan** — English aur Roman Urdu (sidebar ke neeche switch).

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
| Area | What it does |
|---|---|
| One-click boost | temp + update cache + delivery optimization + thumbnails + recycle bin + crash dumps + browser cache + DNS flush + memory trim |
| Cleaner | pick individual cleaners, sizes are measured before anything is deleted |
| Booster | memory trim, DNS flush, power plan, startup app count + shortcuts |
| Tweaks | telemetry off, hibernation off, visual effects for performance — all reversible |
| Repair | `SFC /scannow`, `DISM /RestoreHealth`, system drive TRIM/defrag |
| Live meters | CPU / RAM / disk bars with a live sparkline and a health ring |
| Languages | English + Roman Urdu, switchable in the sidebar |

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
ZyoonFreeOptimizer.bat      portable launcher (double click, no EXE)
build-exe.sh / .bat         rebuild the EXE (Linux/CI or Windows)
release/
  ZyoonFreeOptimizer.exe    ready-to-run build (GUI subsystem, admin manifest)
app/
  ZyoonOptimizer.hta        window, layout, copy (HTA = HTML Application host)
  ui/theme.css              dark neon glass theme + all animations
  ui/app.js                 UI logic, i18n (EN + Roman Urdu), progress reader
  lib/actions.ps1           the actual cleaning/boosting engine
  lib/stats.ps1             full system report (sizes, hardware, state)
  lib/live.ps1              lightweight 2-second live meter
  assets/logo*.png          brand marks used inside the app
  assets/zyoon.ico          multi-size Windows icon (EXE + window)
launcher/
  launcher.c                native launcher: unpacks app/ to %LOCALAPPDATA% and starts it
  app.manifest              requireAdministrator + DPI aware
  app.rc                    icon, version info, manifest resources
tools/
  gen_icon.py               draws the logo and the .ico (pure python, no deps)
  gen_payload.py            turns app/ into launcher/payload.h
.github/workflows/build.yml builds the EXE on every push
```

## How it works

1. `ZyoonFreeOptimizer.exe` (Win32, ~460 KB) unpacks the embedded `app/` files
   to `%LOCALAPPDATA%\ZyoonOptimizer` and launches `mshta.exe` on the HTA.
2. The HTA window is the whole UI: animated theme, icons, live meters.
3. Button presses spawn `powershell.exe` (hidden) with `lib\actions.ps1`.
   Progress is streamed through a small UTF-8 text file that the UI polls, so
   the interface never freezes — even during a 30-minute DISM repair.
4. `lib\live.ps1` writes a tiny JSON file every 2 seconds for the CPU/RAM/disk
   meters; `lib\stats.ps1` does the slower full scan every 45 seconds.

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
