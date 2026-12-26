# Zyon Optimizer — poora kaam ka tareeqa (Roman Urdu)

Yeh document bilkul shuru se samjhata hai ke **app kaise bani hui hai**, kaun si file
kya karti hai, aur aap **koi cheez badalne ke liye kya karein**. Neeche diye gaye
steps copy-paste kar ke aap khud app badal sakte hain.

---

## 1. Ek nazar mein: 4 layers

App chaar hisson se bani hai. Har hissa alag file mein hai, is liye kuch bhi badalna
asaan hai:

```
┌──────────────────────────────────────────────────────────────────────┐
│  release\ZyoonFreeOptimizer.exe        ← C launcher (~466 KB)        │
│  kaam: app ko %LOCALAPPDATA%\ZyoonOptimizer mein kholna aur mshta    │
│        se UI chalana (UAC admin ke sath)                             │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ unpack + start
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  LAYER 1 — SHAKL     app\ZyoonOptimizer.hta      (HTML)              │
│  LAYER 2 — DESIGN    app\ui\theme.css            (CSS)               │
│  LAYER 3 — DIMAAGH   app\ui\app.js               (JavaScript)        │
│  LAYER 4 — KAAM      app\lib\actions.ps1         (PowerShell)        │
│                      app\lib\stats.ps1   ← PC ki maloomat            │
│                      app\lib\live.ps1    ← live CPU/RAM meter        │
└──────────────────────────────────────────────────────────────────────┘
```

**Data ka safar (ek click par):**

```
user click
   → app.js (button handler)
      → runAction('clean', 'temp,thumbs')
         → WScript.Shell.Run("powershell ... actions.ps1 -Action clean ...")
            → actions.ps1 files delete karta hai aur progress likhta hai
               → %TEMP%\zyoon-progress.txt   (STEP|temp|done|500 MB ... DONE|ok)
         ← app.js har 130ms baad woh file parhta hai
      ← UI par tick ✓, size, toast, "What changed" mein entry
```

Isi tarah `stats.ps1` ek `zyoon-stats.json` likhta hai jise UI parh kar hardware,
junk size, network info dikhata hai — aur `live.ps1` har 2 second baad chhota
`zyoon-live.json` (CPU/RAM/disk) likhta hai.

---

## 2. LAYER 1 — Shakl (HTML): screens kaise bante hain

`app\ZyoonOptimizer.hta` mein teen hisse hain:

### (a) Left rail (patli icon patti)
```html
<button class="rail-item active" data-view="smart" title="Smart">
    <span class="ico" data-icon="spark"></span>
</button>
```
`data-view="smart|performance|network|privacy|optional|changed"` — yeh batata hai
kis screen par jana hai.

### (b) Upar ke tabs
```html
<button class="tab active" data-view="smart">
    <span class="ico" data-icon="spark"></span><span data-i18n="tab.smart">Smart</span>
</button>
```

### (c) Views (asli screens)
```html
<section class="view active" id="view-smart">   ... </section>
<section class="view" id="view-performance"> ... </section>
```
`app.js` sirf `active` class idhar-udhar karti hai — baaqi CSS sambhalti hai
(`.view { display:none }`, `.view.active { display:block }`).

### Smart tab ke 3 stages
| Stage | id | Kab |
|---|---|---|
| Landing | `#smartLanding` | Shuru mein — bara heading + particle sphere + "Analyze my PC" |
| Analyzing | `#smartAnalyzing` | Check chalte waqt — left checklist, center ring, right hardware cards |
| Results | `#smartResults` | Check ke baad — jo behtar ho sakta hai |

Teenon ek hi `<section>` ke andar hain, aur `setStage('landing'|'analyzing'|'results')`
ek waqt mein sirf ek dikhata hai.

### Naya tab / naya screen add karna (3 steps)
1. `#tabs` mein ek button:
   ```html
   <button class="tab" data-view="gaming">
       <span class="ico" data-icon="rocket"></span><span data-i18n="tab.gaming">Gaming</span>
   </button>
   ```
2. Rail mein bhi ek item (chahiye to):
   ```html
   <button class="rail-item" data-view="gaming"><span class="ico" data-icon="rocket"></span></button>
   ```
3. Ek naya section:
   ```html
   <section class="view" id="view-gaming">
       <div class="view-head"><h2 data-i18n="gaming.title">Gaming</h2></div>
       <div class="card"> ... jo chahiye ... </div>
   </section>
   ```
4. `app.js` mein `TEXT.en` aur `TEXT.ur` mein `'tab.gaming'` aur `'gaming.title'` add karein.

Bas — `switchView()` khud hi naye `data-view` ko pehchan leta hai (koi if/else nahi
likhna parta).

---

## 3. LAYER 2 — Design (CSS): rang, shape, animation

`app\ui\theme.css` poora look control karta hai. Palette (screenshots jaisi
monochrome theme):

| Cheez | Value | Kahan |
|---|---|---|
| App background | `#08080a` | `body` |
| Rail background | `#0a0a0c` | `.rail` |
| Card / row | `rgba(255,255,255,0.03)` + border `rgba(255,255,255,0.07)` | `.card`, `.row-item` |
| Highlight (white) | `#ffffff` | `.tab.active`, `.btn-white`, `.switch.on` |
| Text | `#f1f1f4` / muted `#8a8a93` | `body`, `.lead` |

**Badalne ke tareeqe:**
- Theme ka rang (monochrome → neon) chahiye? `theme.css` mein `#ffffff` ko apne accent
  se replace karein (jaise `#22d3ee`) aur `.btn-white` ka `color` dark rakhein.
- Corner rounding: har jagah `border-radius: 12px` / `14px` likha hai — kam/ziyada kar dein.
- Animations: neeche wali keyframes hi saara movement banati hain —
  `stageIn` (screen aana), `dotPulse` (live dot), `nodeFloat` (orbit icons ka hilna),
  `markSpin` (analysis tick ghoomna), `toastIn/Out`.

**Particle sphere** CSS ka nahi, canvas ka kaam hai (dekhein section 4).

### ⚠️ IE11 ki hadd (HTA isi engine par chalta hai)
| Mat karein | Kyun | Karein |
|---|---|---|
| `var(--x)` | CSS variables support nahi | seedha value likhein |
| `display:grid` | adhoora support | flexbox (`display:-ms-flexbox; display:flex`) |
| `backdrop-filter` | nahi hai | normal rgba background |
| `gap` | flex gap nahi | `margin` |
| `let/const`, `=>`, `` `template` `` | ES6 nahi | `var`, `function`, string jor |
| `filter: blur()` | nahi hai | radial-gradient "glow" |

---

## 4. LAYER 3 — Dimaagh (JavaScript): sab logic yahan hai

`app\ui\app.js` (ek hi file, koi framework nahi). Sab se ahem functions:

| Function | Kaam |
|---|---|
| `switchView(name)` | tabs/rail ko sync kar ke view dikhana |
| `setStage(stage)` | smart tab ke 3 stages badalna |
| `startAnalysis()` | 6 areas ka animation chalana (System → Processor → Memory → Storage → Graphics → Processes) |
| `buildFindings()` | jo mila us se "kya behtar ho sakta hai" list banana |
| `showResults()` | results screen render karna |
| `runOptimize()` | chune hue kaam ek ke baad ek chalana (pehle restore point) |
| `runAction(action, arg, opts)` | PowerShell chalana + progress parhna + `onDone` |
| `pushHistory()` / `renderHistory()` | "What changed" list + Undo button |
| `t('key')` | translation (English / Roman Urdu) |
| `makeSphere(canvas)` | particle sphere ki drawing (520 dots + rotation) |

### Analysis animation kaise chalti hai
```js
var AREAS = [
    { id:'system',    icon:'windows', key:'an.lbl.system',    sub:'an.sub.system' },
    { id:'processor', icon:'cpu',     key:'an.lbl.processor', sub:'an.sub.processor' },
    ...
];
```
`startAnalysis()` har area par: left row ko `active` → data aa gaya to `done`,
ring par node ko highlight, right card mein value, percentage barhna — phir
~600ms ke baad agla area. Sab khatam hone par `showResults()`.

### Ek naya check (area) add karna
1. `AREAS` array mein naya object daalein (id, icon, label key, sub key).
2. `areaValue()` mein us id ke liye value return karein (data `state.stats` se aata hai).
3. `stats.ps1` mein woh field add karein (agar naya data chahiye).

Bas — checklist, ring ke nodes, right cards aur percentage khud 7 ho jayenge.

### Result suggestion add karna
`buildFindings(s)` ke andar ek aur block:
```js
if (s.startupCount > 8) {
    out.push({
        id:'startup', key:'find.startup', sub:'find.startupSub',
        size:0, checked:true,
        steps:[{ action:'clean', arg:'prefetch' }]   // jo action chalana ho
    });
}
```
Aur `TEXT.en`/`TEXT.ur` mein `find.startup` + `find.startupSub` likh dein.

### Progress parhne ka protocol
`actions.ps1` ek text file mein line-by-line likhta hai:

| Line | Matlab |
|---|---|
| `LOG|text` | chhoti log line (Activity box mein dikhti hai) |
| `STEP|temp|run` / `STEP|temp|done|500 MB` | step shuru / khatam + detail |
| `PCT|45` | progress bar 45% |
| `TOTAL|524288000` | kitne bytes free hue |
| `DONE|ok` ya `DONE|err|message` | kaam mukammal |

`app.js` har 130 ms baad file parhta hai (is liye UI kabhi freeze nahi hoti —
30 minute ki DISM repair bhi). Agar 25 second tak koi line na aaye to
`patience` timeout us kaam ko fail kar deta hai.

### Translation (English + Roman Urdu)
```js
var TEXT = {
  en: { 'tab.smart': 'Smart', ... },
  ur: { 'tab.smart': 'Smart', ... }
};
```
HTML mein sirf `data-i18n="key"` likhna hota hai (text JS bhar deti hai), aur
`data-i18n-ph` placeholder ke liye. Naya text = dono languages mein key add karein.
Agar key missing ho to smoke test pakar leta hai.

---

## 5. LAYER 4 — Kaam (PowerShell): asli safai yahan hoti hai

### `app\lib\actions.ps1` — ek action, ek kaam
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File actions.ps1 `
           -Action clean -Arg "temp,thumbs" -Progress "C:\...\zyoon-progress.txt"
```

| Action | Arg | Kya karta hai | Admin? |
|---|---|---|---|
| `quickboost` | — | poora pipeline: temp, update cache, thumbnails, recycle bin, dumps, DNS, memory | halka |
| `clean` | `temp,temp-win,updates,delivery,thumbs,recycle,dumps,inetcache,prefetch` | chuni hui cheezein | kuch ke liye haan |
| `ramtrim` | — | har process ka working set trim (`EmptyWorkingSet`) + GC | haan |
| `dnsflush` | — | `ipconfig /flushdns` | nahi |
| `powerplan` | `high` / `balanced` | `powercfg /setactive` | haan |
| `hibernate` | `off` / `on` | `powercfg /hibernate` (hiberfil.sys) | haan |
| `telemetry` | `off` / `on` | DiagTrack service + `AllowTelemetry` policy | haan |
| `adid` | `off` / `on` | Advertising ID registry | nahi |
| `visualfx` | `performance` / `default` | Windows visual effects | nahi |
| `restorepoint` | — | `Checkpoint-Computer` (optimize se pehle) | haan |
| `ping` | — | `Test-Connection 1.1.1.1` average latency | nahi |
| `repair` | `sfc` / `dism` / `both` | `sfc /scannow`, `DISM /RestoreHealth` | haan |
| `diskopt` | — | `Optimize-Volume` (SSD: TRIM, HDD: defrag) | haan |
| `uninstall` | — | app folder 3 second baad delete | — |

### Naya action add karna (4 steps)
1. `actions.ps1` mein function likhein:
   ```powershell
   function Set-GameMode {
       param([string]$Mode)
       Step 'gamemode' 'run' ''
       # ... kaam ...
       Step 'gamemode' 'done' $Mode
   }
   ```
2. `switch ($act)` mein case:
   ```powershell
   'gamemode' { Set-GameMode $argval }
   ```
3. `app.js` → `TEXT` mein label: `'act.gamemode': 'Game mode'` (dono languages).
4. UI mein button: `<button class="btn-white small" data-action="gamemode" data-arg="on" data-log="perfLog">…</button>`
   — `[data-action]` wale sab buttons khud chal jate hain.

### `app\lib\stats.ps1` — PC ki maloomat
Yeh `zyoon-stats.json` likhta hai: `os`, `winVer`, `cpu`, `cores`, `ramTotal`,
`ramSpeed`, `ramUsedPct`, `gpu`, `mediaType` (SSD/HDD), `processes`, `services`,
`disks[]`, `junk{temp,updates,thumbs,recycle,...}`, `startupCount`, `powerPlan`,
`hibernate`, `telemetryOff`, `adIdOff`, `visualFx`, `net{name,ipv4,gateway,dns,link}`, `admin`.

Yahan se jo field add karein, `areaValue()` / `renderStats()` mein usay dikhayein.

### `app\lib\live.ps1` — 2 second wala chhota meter
Sirf CPU load, RAM aur disks. Isi se live bars aur sparkline banti hai.

---

## 6. EXE kaise banti hai (Windows ke baghair bhi)

```
tools/gen_icon.py     → app/assets/zyoon.ico + logo.png  (pure python, koi library nahi)
tools/gen_payload.py  → app/** ki har file ko byte-array bana kar launcher/payload.h
launcher/app.rc       → icon + version info + manifest (requireAdministrator)
launcher/launcher.c   → chhota Win32 program
build-exe.sh          → zig rc + zig cc -target x86_64-windows-gnu → release/*.exe
```

`launcher.c` ka kaam (sirf itna):
1. Agar pehle se khuli hai (`FindWindowW("Zyon Optimizer")`) to usi ko focus karo.
2. `%LOCALAPPDATA%\ZyoonOptimizer` banao.
3. `payload.h` ki saari files wahan likho (HTA, CSS, JS, PS, icons).
4. `C:\Windows\System32\mshta.exe "<app>\ZyoonOptimizer.hta"` chalao aur khud band ho jao.

`build-exe.sh` chalane par:
```bash
pip3 install ziglang      # ek dafa
./build-exe.sh            # 4 steps, ~15 second
# → release/ZyoonFreeOptimizer.exe  (PE32+ x86_64, GUI subsystem)
```
Windows par `build-exe.bat` (python + zig chahiye). EXE ~466 KB ki hai aur uske
andar poora app embedded hota hai — koi installer, .NET ya Python nahi chahiye.

---

## 7. Roz-marra ka kaam: change → test → build → push

```bash
# 1) UI badla? syntax check
node --check app/ui/app.js

# 2) poora flow test (DOM stub par: tabs, analysis, optimize, undo)
node tools/smoke-test.js

# 3) PowerShell ki syntax check (optional, ek dafa pip install)
PYTHONPATH=.cache/tsp python3 tools/check_ps.py

# 4) nayi EXE banao
./build-exe.sh

# 5) git par bhej dein
git add -A && git commit -m "UI: results screen polish" && git push
```

**Fast testing tip:** EXE banane ki zaroorat nahi — `app\ZyoonOptimizer.hta` par
double click kar lein. HTA seedha chalta hai (bas admin ke baghair "Limited mode").

---

## 8. Debugging: jab kuch kaam na kare

| Cheez | Kahan dekhein |
|---|---|
| PowerShell ne kya kaha | `%TEMP%\zyoon-progress.txt` (raw lines) |
| PC ki maloomat thi ya nahi | `%TEMP%\zyoon-stats.json` |
| Kya kya change hua | `<app folder>\zyoon-history.txt` |
| Zubaan / settings | `<app folder>\zyoon-settings.ini` |
| JS error | `app.js` ke shuru mein temporarily: `window.onerror = function(m,u,l){ alert(m + ' line ' + l); };` |

PowerShell ko alag se test karna:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File app\lib\actions.ps1 `
           -Action dnsflush -Progress "$env:TEMP\p.txt"
type "$env:TEMP\p.txt"
```

---

## 9. Aage kya bana sakte hain

- **Startup manager**: registry ke Run keys list karna + disable/enable (reversible).
- **Uninstall helper**: installed programs ki list + silent uninstall.
- **Game mode**: background processes kam karna + high power plan + notifications off.
- **Tray icon + scheduler**: hafte mein ek dafa khud safai.
- **Auto-update**: GitHub releases se naya version check.
- **Code signing**: SmartScreen warning khatam karne ke liye (paid certificate).

---

## 10. Zaroori yaad-dehani

- App **as administrator** chalti hai (update cache, telemetry, SFC ke liye zaroori).
- "Optimize now" se pehle `restorepoint` action chalta hai (`Checkpoint-Computer`).
  System Protection off ho to woh skip ho jata hai (log mein likha aata hai).
- Har tweak ka ulta action `undoFor()` mein likha hai — "What changed" se Undo ho jata hai.
- Naya code likhne se pehle `node tools/smoke-test.js` chalayein: yeh 42 clicks,
  analysis, results, history aur undo — sab khud test karta hai.
