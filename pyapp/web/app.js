/* ==========================================================================
   Zyon PC Optimizer - frontend
   --------------------------------------------------------------------------
   The canvas is locked to these values (no sliders, no config in the UI):

     rings           68 px / 94 px / 122 px, rgba(255,255,255,0.08)
     sphere radius   50 px, X tilt 0.42 rad, 22 latitude/longitude rings
     sphere speed    0.0225 rad/frame   (1.5x)
     badge orbit     94 px, 0.012 rad/frame (1.5x), badges 26 x 26
     scan rays       84 rays, 56 px -> 80 px, pulsing
     areas           6

   Colours are monochrome only: #0A0A0D / #111115 / #FFFFFF / #7E7E8A.
   ========================================================================== */

'use strict';

const LOCKED = {
    RINGS: [68, 94, 122],
    RING_ALPHA: 0.08,
    SPHERE_R: 50,
    TILT: 0.42,
    SPHERE_SPEED: 0.0225,
    BADGE_R: 94,
    BADGE_SPEED: 0.012,
    BADGE_SIZE: 26,
    RAY_COUNT: 84,
    RAY_MIN: 56,
    RAY_MAX: 80,
    AREAS: 6
};

const TAU = Math.PI * 2;

/* ======================================================================= dom */
const $ = (id) => document.getElementById(id);
const $$ = (sel) => Array.prototype.slice.call(document.querySelectorAll(sel));

/* ====================================================================== api */
const bridge = {
    api: null,
    ready: false,

    async call(name, ...args) {
        if (!this.api || typeof this.api[name] !== 'function') { return null; }
        try {
            return await this.api[name](...args);
        } catch (err) {
            console.warn('bridge.' + name + ' failed', err);
            return null;
        }
    }
};

/* demo fallback so the UI can be looked at in a plain browser */
const demoApi = {
    async stats() {
        return {
            cpu: 'Intel Core i7-4790', cores: 4, load: 12,
            ram_total: 12884901888, ram_used_pct: 68,
            gpu: 'NVIDIA GeForce GTX 970',
            disk: 'SSD 476 GB', disk_free: 180107862016,
            os: 'Windows 11 Pro 23H2', processes: 148,
            junk: 1291845632, platform: 'demo'
        };
    },
    async booster_state() {
        return { on: false, seconds: 0, ram_freed: 0, ram_free: 0, cycles: 0,
                 priority: 'normal', plan: 'Balanced', platform: 'demo' };
    },
    async booster_toggle() { return { on: true, seconds: 0, ram_freed: 0, ram_free: 0,
        cycles: 0, priority: 'normal', plan: 'Ultimate Performance', platform: 'demo' }; },
    async drivers_state() {
        return { running: false, action: '', items: [], logs: [], platform: 'demo' };
    },
    async drivers_scan() { return { started: true }; },
    async drivers_update() { return { started: true }; },
    async driver_logs() { return { lines: [], next: 0 }; },
    async window_minimize() { },
    async window_hide() { },
    async quit_app() { },
    async move_window() { }
};

/* ================================================================== scanner */
const sphere = { dots: buildSphere(), yaw: 0, orbit: 0, badges: 0 };

function buildSphere() {
    const dots = [];
    let lat, lon, i, j;

    /* 11 latitude rings (dot count follows the ring circumference) */
    for (lat = -75; lat <= 75; lat += 15) {
        const rad = lat * Math.PI / 180;
        const ring = Math.cos(rad);
        const y = Math.sin(rad);
        const count = Math.max(6, Math.round(19 * ring));
        for (i = 0; i < count; i++) {
            const a = (i / count) * TAU;
            dots.push([Math.cos(a) * ring, y, Math.sin(a) * ring]);
        }
    }

    /* 11 meridians -> 22 latitude/longitude rings in total.
       They stop 58 degrees short of the poles so the dots never clump. */
    const span = 58 * Math.PI / 180;
    for (lon = 0; lon < 11; lon++) {
        const rl = (lon / 11) * Math.PI;
        for (j = 0; j < 8; j++) {
            const b = -span + (2 * span * j) / 7;
            dots.push([Math.cos(rl) * Math.cos(b), Math.sin(b), Math.sin(rl) * Math.cos(b)]);
        }
    }
    return dots;
}

const stage = {
    canvas: null,
    ctx: null,
    dpr: 1,
    size: 300,
    mode: 'idle',          // idle | scanning | done
    pct: 0,
    target: 0,
    phase: 0,
    badges: 0,
    frame: 0
};

function initCanvas() {
    const canvas = $('radar');
    if (!canvas) { return; }
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = stage.size * dpr;
    canvas.height = stage.size * dpr;
    canvas.style.width = stage.size + 'px';
    canvas.style.height = stage.size + 'px';

    stage.canvas = canvas;
    stage.ctx = canvas.getContext('2d');
    stage.dpr = dpr;
}

function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.arcTo(x + w, y, x + w, y + r, r);
    ctx.lineTo(x + w, y + h - r);
    ctx.arcTo(x + w, y + h, x + w - r, y + h, r);
    ctx.lineTo(x + r, y + h);
    ctx.arcTo(x, y + h, x, y + h - r, r);
    ctx.lineTo(x, y + r);
    ctx.arcTo(x, y, x + r, y, r);
    ctx.closePath();
}

function badgeGlyph(ctx, kind, cx, cy, light) {
    const ink = light ? '#0A0A0D' : '#FFFFFF';
    ctx.strokeStyle = ink;
    ctx.fillStyle = ink;
    ctx.lineWidth = 1.2;

    if (kind === 'cpu') {
        ctx.strokeRect(cx - 4, cy - 4, 8, 8);
        ctx.fillRect(cx - 1.3, cy - 1.3, 2.6, 2.6);
        for (let p = -2; p <= 2; p += 2) {
            ctx.beginPath();
            ctx.moveTo(cx + p, cy - 7); ctx.lineTo(cx + p, cy - 4);
            ctx.moveTo(cx + p, cy + 4); ctx.lineTo(cx + p, cy + 7);
            ctx.moveTo(cx - 7, cy + p); ctx.lineTo(cx - 4, cy + p);
            ctx.moveTo(cx + 4, cy + p); ctx.lineTo(cx + 7, cy + p);
            ctx.stroke();
        }
        return;
    }
    if (kind === 'ram') {
        ctx.strokeRect(cx - 6, cy - 3, 12, 6);
        for (let k = -3; k <= 3; k += 2) {
            ctx.beginPath();
            ctx.moveTo(cx + k, cy - 3); ctx.lineTo(cx + k, cy + 3);
            ctx.stroke();
        }
        return;
    }
    if (kind === 'storage') {
        ctx.beginPath();
        ctx.ellipse(cx, cy - 4, 5, 2, 0, 0, TAU);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(cx - 5, cy - 4); ctx.lineTo(cx - 5, cy + 4);
        ctx.moveTo(cx + 5, cy - 4); ctx.lineTo(cx + 5, cy + 4);
        ctx.stroke();
        ctx.beginPath();
        ctx.ellipse(cx, cy + 4, 5, 2, 0, 0, Math.PI);
        ctx.stroke();
        return;
    }
    /* gpu */
    ctx.strokeRect(cx - 6, cy - 4, 12, 8);
    ctx.beginPath();
    ctx.arc(cx - 2, cy, 2.1, 0, TAU);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(cx + 2, cy - 2); ctx.lineTo(cx + 4.5, cy - 2);
    ctx.moveTo(cx + 2, cy); ctx.lineTo(cx + 4.5, cy);
    ctx.moveTo(cx + 2, cy + 2); ctx.lineTo(cx + 4.5, cy + 2);
    ctx.stroke();
}

function drawRings(ctx, c) {
    ctx.lineWidth = 1;
    ctx.strokeStyle = 'rgba(255,255,255,' + LOCKED.RING_ALPHA + ')';
    for (let i = 0; i < LOCKED.RINGS.length; i++) {
        ctx.beginPath();
        ctx.arc(c, c, LOCKED.RINGS[i], 0, TAU);
        ctx.stroke();
    }
}

function drawSphere(ctx, c) {
    const cosY = Math.cos(sphere.yaw);
    const sinY = Math.sin(sphere.yaw);
    const cosX = Math.cos(LOCKED.TILT);
    const sinX = Math.sin(LOCKED.TILT);
    const R = LOCKED.SPHERE_R;

    /* back half first, front half on top: no depth sorting needed */
    const back = [];
    const front = [];
    for (let i = 0; i < sphere.dots.length; i++) {
        const d = sphere.dots[i];
        const x1 = d[0] * cosY + d[2] * sinY;
        const z1 = -d[0] * sinY + d[2] * cosY;
        const y1 = d[1] * cosX - z1 * sinX;
        const z2 = d[1] * sinX + z1 * cosX;
        const depth = (z2 + 1) / 2;
        const persp = 1 / (1 + z2 * 0.30);
        const point = [c + x1 * R * persp, c + y1 * R * persp, depth];
        if (depth >= 0.5) { front.push(point); } else { back.push(point); }
    }

    for (let i = 0; i < back.length; i++) {
        ctx.fillStyle = 'rgba(255,255,255,' + (0.10 + 0.10 * back[i][2]).toFixed(3) + ')';
        ctx.beginPath();
        ctx.arc(back[i][0], back[i][1], 0.9, 0, TAU);
        ctx.fill();
    }

    for (let i = 0; i < front.length; i++) {
        ctx.fillStyle = 'rgba(255,255,255,' + (0.55 + 0.45 * front[i][2]).toFixed(3) + ')';
        ctx.beginPath();
        ctx.arc(front[i][0], front[i][1], 1.5, 0, TAU);
        ctx.fill();
    }
}

function drawRays(ctx, c) {
    const phase = stage.phase;
    for (let i = 0; i < LOCKED.RAY_COUNT; i++) {
        const a = (i / LOCKED.RAY_COUNT) * TAU + sphere.orbit * 0.35;
        const wave = 0.5 + 0.5 * Math.sin(phase * 2.2 + i * 0.42);
        const outer = LOCKED.RAY_MIN + (LOCKED.RAY_MAX - LOCKED.RAY_MIN) * wave;
        const alpha = 0.26 + 0.62 * wave;

        ctx.beginPath();
        ctx.moveTo(c + Math.cos(a) * LOCKED.RAY_MIN, c + Math.sin(a) * LOCKED.RAY_MIN);
        ctx.lineTo(c + Math.cos(a) * outer, c + Math.sin(a) * outer);
        ctx.lineWidth = 1.15;
        ctx.strokeStyle = 'rgba(255,255,255,' + alpha.toFixed(3) + ')';
        ctx.stroke();
    }
}

function drawBadges(ctx, c) {
    const kinds = ['cpu', 'ram', 'storage', 'gpu'];
    const half = LOCKED.BADGE_SIZE / 2;

    /* which badge is lit: sequential while scanning */
    let lit = -1;
    if (stage.mode === 'scanning') {
        lit = Math.min(3, Math.floor((stage.pct / 100) * 4));
    } else if (stage.mode === 'done') {
        lit = 3;
    }

    for (let i = 0; i < 4; i++) {
        const a = sphere.badges + (i / 4) * TAU - Math.PI / 2;
        const bx = c + Math.cos(a) * LOCKED.BADGE_R;
        const by = c + Math.sin(a) * LOCKED.BADGE_R;
        const isLit = (lit >= 0 && i <= lit);

        roundRect(ctx, bx - half, by - half, LOCKED.BADGE_SIZE, LOCKED.BADGE_SIZE, 8);
        ctx.fillStyle = isLit ? '#FFFFFF' : '#111115';
        ctx.fill();
        ctx.lineWidth = 1;
        ctx.strokeStyle = isLit ? '#FFFFFF' : 'rgba(255,255,255,0.18)';
        ctx.stroke();

        badgeGlyph(ctx, kinds[i], bx, by, isLit);
    }
}

function render() {
    const ctx = stage.ctx;
    if (!ctx) { return; }
    const size = stage.size;
    const c = size / 2;

    ctx.setTransform(stage.dpr, 0, 0, stage.dpr, 0, 0);
    ctx.clearRect(0, 0, size, size);

    drawRings(ctx, c);
    if (stage.mode === 'scanning') { drawRays(ctx, c); }
    drawSphere(ctx, c);
    drawBadges(ctx, c);
}

function tick() {
    stage.frame++;

    /* locked speeds, per frame */
    sphere.yaw += LOCKED.SPHERE_SPEED;
    sphere.badges = (sphere.badges || 0) + LOCKED.BADGE_SPEED;
    if (sphere.yaw > TAU) { sphere.yaw -= TAU; }
    if (sphere.badges > TAU) { sphere.badges -= TAU; }

    stage.phase += 0.05;
    if (stage.phase > TAU) { stage.phase -= TAU; }

    /* eased progress */
    if (Math.abs(stage.target - stage.pct) > 0.2) {
        stage.pct += (stage.target - stage.pct) * 0.10;
    } else {
        stage.pct = stage.target;
    }

    render();
    requestAnimationFrame(tick);
}

/* ================================================================ scanning */
const AREAS = [
    { name: 'System', sub: 'Checking your Windows build, services and updates…' },
    { name: 'Processor', sub: 'Reading cores, clocks and load from the CPU…' },
    { name: 'Memory', sub: 'Measuring installed memory and current pressure…' },
    { name: 'Storage', sub: 'Looking at disk health, free space and junk…' },
    { name: 'Graphics card', sub: 'Detecting the GPU and its driver…' },
    { name: 'Processes', sub: 'Counting processes and background services…' }
];

const ui = {
    scanning: false,
    done: 0,
    timer: null
};

function setHeader(mode) {
    const pill = $('smartPill');
    const title = $('smartTitle');
    const sub = $('smartSub');

    if (mode === 'scanning') {
        pill.textContent = 'ANALYSIS IN PROGRESS';
        title.textContent = 'Analyzing your PC';
        sub.textContent = AREAS[0].sub;
    } else if (mode === 'done') {
        pill.textContent = 'ANALYSIS COMPLETE';
        title.textContent = 'Everything has been checked.';
        sub.textContent = 'Your hardware is listed on the right. Zyon keeps watching it.';
    } else {
        pill.textContent = 'SMART OPTIMIZATION';
        title.textContent = 'Let Zyon take care of everything.';
        sub.textContent = 'One click and Zyon checks six areas of your PC, then shows you exactly what can be improved.';
    }
}

function markChecks(count) {
    $$('#checkList .check-row').forEach((row, index) => {
        row.classList.toggle('done', index < count);
    });
}

async function analyze() {
    if (ui.scanning) { return; }
    ui.scanning = true;
    stage.mode = 'scanning';
    stage.pct = 0;
    stage.target = 0;
    markChecks(0);
    setHeader('scanning');
    $('btnAnalyze').disabled = true;
    $('scanPercent').classList.remove('idle');

    const started = performance.now();
    const duration = 4600;

    const statsPromise = bridge.call('stats');

    await new Promise((resolve) => {
        function step(now) {
            const t = Math.min(1, (now - started) / duration);
            /* easeInOutCubic so the counter never looks linear */
            const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
            stage.target = eased * 100;
            stage.pct = stage.target;

            const areas = Math.min(LOCKED.AREAS, Math.floor(stage.target / (100 / LOCKED.AREAS) + 0.0001));
            $('scanPercent').textContent = Math.round(stage.target) + '%';
            $('scanAreas').textContent = areas + ' of 6 areas checked';
            markChecks(areas);

            const area = AREAS[Math.min(AREAS.length - 1, areas)];
            $('smartSub').textContent = area.sub;

            if (t < 1) { requestAnimationFrame(step); } else { resolve(); }
        }
        requestAnimationFrame(step);
    });

    const stats = await statsPromise;
    applyStats(stats);

    stage.mode = 'done';
    setHeader('done');
    ui.scanning = false;
    $('btnAnalyze').disabled = false;

    window.setTimeout(() => {
        if (ui.scanning) { return; }
        stage.mode = 'idle';
        stage.target = 0;
        stage.pct = 0;
        $('scanPercent').textContent = '0%';
        $('scanPercent').classList.add('idle');
        $('scanAreas').textContent = 'Ready to analyze';
        markChecks(0);
        setHeader('idle');
    }, 3200);
}

/* =================================================================== stats */
function bytes(value) {
    const n = Number(value) || 0;
    if (n >= 1073741824) { return (n / 1073741824).toFixed(n >= 10737418240 ? 0 : 1) + ' GB'; }
    if (n >= 1048576) { return Math.round(n / 1048576) + ' MB'; }
    return Math.round(n / 1024) + ' KB';
}

function applyStats(stats) {
    if (!stats) { return; }
    $('specCpu').textContent = stats.cpu || '--';
    $('specRam').textContent = stats.ram_total
        ? (Number(stats.ram_total) / 1073741824).toFixed(0) + ' GB · ' + (stats.ram_used_pct || 0) + '% used'
        : '--';
    $('specGpu').textContent = stats.gpu || '--';
    $('specDisk').textContent = stats.disk
        ? stats.disk + (stats.disk_free ? ' · ' + bytes(stats.disk_free) + ' free' : '')
        : '--';
    $('specOs').textContent = stats.os || '--';
    $('specProc').textContent = stats.processes ? String(stats.processes) : '--';
}

/* ================================================================= booster */
let boosterTimerBase = 0;
let boosterTimerAt = 0;

function formatClock(totalSeconds) {
    const s = Math.max(0, Math.floor(totalSeconds));
    const h = String(Math.floor(s / 3600)).padStart(2, '0');
    const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
    const sec = String(s % 60).padStart(2, '0');
    return h + ':' + m + ':' + sec;
}

function applyBooster(state) {
    if (!state) { return; }
    const on = !!state.on;

    boosterTimerBase = Number(state.seconds) || 0;
    boosterTimerAt = performance.now();

    $('boostPill').classList.toggle('on', on);
    $('boostPillText').textContent = on ? 'Booster: UNLIMITED ON' : 'Booster: OFF';
    $('boostSwitch').classList.toggle('on', on);
    $('boostSwitch').setAttribute('aria-checked', on ? 'true' : 'false');
    $('btnBoostToggle').textContent = on ? 'Turn off background booster' : 'Turn on background booster';

    $('boostFreed').textContent = bytes(state.ram_freed);
    $('boostRamNow').textContent = state.ram_free ? bytes(state.ram_free) : '--';
    $('boostPrio').textContent = state.priority || '--';
    $('boostPlan').textContent = state.plan || '--';
    $('boostCycles').textContent = String(state.cycles || 0);
    $('boostTray').textContent = on ? 'Active in tray' : 'Hidden when closed';
    $('boostTimerSub').textContent = on ? 'Running — no time limit' : 'Runs until you turn it off';
    if (!on) { $('boostTimer').textContent = formatClock(0); }
    else { $('boostTimer').textContent = formatClock(boosterTimerBase); }
}

function tickBoosterTimer() {
    if (!boosterTimerAt) { return; }
    const now = performance.now();
    const elapsed = boosterTimerBase + (now - boosterTimerAt) / 1000;
    const text = formatClock(elapsed);
    if ($('boostTimer').textContent !== text) { $('boostTimer').textContent = text; }
}

async function toggleBooster() {
    const state = await bridge.call('booster_toggle');
    if (state) { applyBooster(state); }
    $('boostStatus').textContent = state && state.on
        ? 'Booster is on. Closing this window keeps it running in the tray.'
        : 'Booster is off. Nothing is running in the background.';
}

/* ================================================================= drivers */
const drv = { items: [], logIndex: 0, autoScanned: false, confirmUntil: 0 };

function tagFor(status) {
    if (status === 'critical') { return '<span class="tag critical">Critical</span>'; }
    if (status === 'update') { return '<span class="tag update">Update available</span>'; }
    return '<span class="tag ok">Up to date</span>';
}

function esc(text) {
    return String(text === undefined || text === null ? '' : text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function renderDrivers(state) {
    if (!state) { return; }
    const items = state.items || [];
    let ok = 0, upd = 0, crit = 0;
    let html = '';

    items.forEach((it) => {
        if (it.status === 'critical') { crit++; }
        else if (it.status === 'update') { upd++; }
        else { ok++; }

        const meta = [it.vendor || '--', it.class || '--'];
        if (it.problem) { meta.push('code ' + it.problem); }

        html += '<div class="drv-row">' +
            '<div class="drv-name"><b>' + esc(it.name) + '</b><small>' + esc(meta.join(' · ')) + '</small></div>' +
            '<div class="drv-ver">' + esc(it.version || '--') + '</div>' +
            '<div class="drv-ver">' + esc(it.latest || '--') + '</div>' +
            '<div class="drv-status">' + tagFor(it.status) + '</div>' +
            '</div>';
    });

    if (!html) {
        html = '<div class="drv-row"><div class="drv-name"><b>No driver scan yet</b>' +
            '<small>Press "Scan again" to read the Windows driver database.</small></div>' +
            '<div class="drv-ver"></div><div class="drv-ver"></div><div class="drv-status"></div></div>';
    }

    $('drvRows').innerHTML = html;
    $('drvOk').textContent = String(ok);
    $('drvUpdate').textContent = String(upd);
    $('drvCritical').textContent = String(crit);
}

function appendConsole(text, good) {
    const box = $('drvConsole');
    if (!box) { return; }
    const line = document.createElement('div');
    line.className = 'ln' + (good ? ' good' : '');
    line.textContent = text;
    box.appendChild(line);
    while (box.childNodes.length > 400) { box.removeChild(box.firstChild); }
    box.scrollTop = box.scrollHeight;
}

async function pollDriverLogs() {
    const res = await bridge.call('driver_logs', drv.logIndex);
    if (!res) { return; }
    (res.lines || []).forEach((line) => {
        appendConsole(line, /verified|fixed|success|ok|code 0/i.test(line));
    });
    if (typeof res.next === 'number') { drv.logIndex = res.next; }
    if (res.items) { drv.items = res.items; renderDrivers(res); }
}

async function scanDrivers(force) {
    if (drv.busy) { return; }
    drv.busy = true;
    drv.logIndex = 0;
    $('drvConsole').innerHTML = '';
    appendConsole('$ scanning signed PnP drivers (GPU, chipset, audio, network)…');
    await bridge.call('drivers_scan');
    drv.busy = false;
}

async function updateDrivers() {
    const now = Date.now();
    if (now < drv.confirmUntil) {
        drv.confirmUntil = 0;
        drv.logIndex = 0;
        $('drvConsole').innerHTML = '';
        appendConsole('$ restore point → pnputil /scan-devices → verify code 0 → repair');
        await bridge.call('drivers_update');
        return;
    }
    drv.confirmUntil = now + 4000;
    const btn = $('btnDrvUpdate');
    const label = btn.textContent;
    btn.textContent = 'Click again to confirm';
    window.setTimeout(() => { btn.textContent = label; }, 4000);
}

/* ==================================================================== views */
function switchView(name) {
    $$('.view').forEach((view) => {
        view.classList.toggle('active', view.id === 'view-' + name);
    });
    $$('.tab').forEach((tab) => {
        tab.classList.toggle('active', tab.dataset.view === name);
    });
    $$('.rail').forEach((rail) => {
        rail.classList.toggle('active', rail.dataset.view === name);
    });

    if (name === 'drivers' && !drv.autoScanned) {
        drv.autoScanned = true;
        scanDrivers();
    }
    if (name === 'smart') {
        /* keep the canvas animation alive only while it is visible */
        stage.visible = true;
    }
}

/* ===================================================================== boot */
async function refreshLoop() {
    const state = await bridge.call('booster_state');
    if (state) { applyBooster(state); }

    const drivers = await bridge.call('drivers_state');
    if (drivers && drivers.items) { renderDrivers(drivers); }
    await pollDriverLogs();
}

async function boot() {
    initCanvas();
    setHeader('idle');
    $('scanPercent').textContent = '0%';
    $('scanPercent').classList.add('idle');
    $('scanAreas').textContent = 'Ready to analyze';
    requestAnimationFrame(tick);

    const stats = await bridge.call('stats');
    applyStats(stats);

    const state = await bridge.call('booster_state');
    if (state) { applyBooster(state); }

    const drivers = await bridge.call('drivers_state');
    renderDrivers(drivers);

    window.setInterval(refreshLoop, 1200);
    window.setInterval(tickBoosterTimer, 250);

    /* ---- events ---- */
    $('btnAnalyze').addEventListener('click', analyze);
    $('boostSwitch').addEventListener('click', toggleBooster);
    $('btnBoostToggle').addEventListener('click', toggleBooster);
    $('btnDrvScan').addEventListener('click', () => scanDrivers(true));
    $('btnDrvUpdate').addEventListener('click', updateDrivers);

    $$('.tab').forEach((tab) => {
        tab.addEventListener('click', () => switchView(tab.dataset.view));
    });
    $$('.rail[data-view]').forEach((rail) => {
        rail.addEventListener('click', () => switchView(rail.dataset.view));
    });

    $('btnMin').addEventListener('click', () => bridge.call('window_minimize'));
    $('btnClose').addEventListener('click', () => bridge.call('window_hide'));
    $('railQuit').addEventListener('click', () => bridge.call('quit_app'));

    /* drag the frameless window by its title bar */
    const bar = $('titlebar');
    let dragging = false;
    let lastX = 0;
    let lastY = 0;

    bar.addEventListener('mousedown', (e) => {
        if (e.target.closest('button, .tab, .status-pill')) { return; }
        dragging = true;
        lastX = e.screenX;
        lastY = e.screenY;
    });
    window.addEventListener('mousemove', (e) => {
        if (!dragging) { return; }
        const dx = e.screenX - lastX;
        const dy = e.screenY - lastY;
        if (dx === 0 && dy === 0) { return; }
        lastX = e.screenX;
        lastY = e.screenY;
        bridge.call('move_window', dx, dy);
    });
    window.addEventListener('mouseup', () => { dragging = false; });
}

/* pywebview injects window.pywebview.api once the bridge is up */
window.addEventListener('pywebviewready', () => {
    bridge.api = window.pywebview.api;
    bridge.ready = true;
    boot();
});

if (window.pywebview && window.pywebview.api) {
    bridge.api = window.pywebview.api;
    bridge.ready = true;
    boot();
} else {
    /* plain browser preview - no system access, layout only */
    bridge.api = demoApi;
    window.setTimeout(boot, 60);
}
