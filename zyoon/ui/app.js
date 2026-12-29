/* ==========================================================================
   Zyoon Optimizer — single page UI
   ========================================================================== */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const icon = (n, cls = '') => `<svg class="${cls}"><use href="#i-${n}"></use></svg>`;

const S = {
  boot: null,
  sections: [],
  flat: {},
  view: 'dashboard',
  metrics: null,
  logs: [],
  logCursor: 0,
  logFilter: 'all',
  cleaner: null,
  sel: new Set(),
  repairFilter: 'all',
  repairSearch: '',
  job: null,
  busy: new Set(),
  searchTimer: null,
  lastStateKey: '',
  dnsProfile: 'cloudflare',
};

/* ── tiny helpers ────────────────────────────────────────────────────── */
const fmtMB = (mb) => {
  mb = Number(mb) || 0;
  if (mb >= 1024) return (mb / 1024).toFixed(mb >= 10240 ? 0 : 1) + ' GB';
  return Math.round(mb) + ' MB';
};
const ago = (ts) => {
  if (!ts) return 'never';
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return 'just now';
  if (s < 3600) return Math.round(s / 60) + 'm ago';
  if (s < 86400) return Math.round(s / 3600) + 'h ago';
  return Math.round(s / 86400) + 'd ago';
};
const cap = (s) => String(s || '').charAt(0).toUpperCase() + String(s || '').slice(1);
const st = () => (S.boot && S.boot.state ? S.boot.state.settings : {});
const section = (id) => S.sections.find((s) => s.id === id) || { features: [] };
const F = (id) => S.flat[id];
const hexA = (hex, a) => {
  const h = hex.replace('#', '');
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

async function api(path, opts = {}) {
  const o = { method: opts.body ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' } };
  if (opts.body) o.body = JSON.stringify(opts.body);
  const res = await fetch(path, o);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

function toast(msg, kind = 'info', ms = 4200) {
  const root = $('#toasts');
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  const ic = { ok: 'check', error: 'alert', warn: 'alert', info: 'info' }[kind] || 'info';
  el.innerHTML = `${icon(ic, 'ti')}<span>${esc(msg)}</span>`;
  root.appendChild(el);
  setTimeout(() => {
    el.style.transition = 'opacity .25s, transform .25s';
    el.style.opacity = '0';
    el.style.transform = 'translateY(6px)';
    setTimeout(() => el.remove(), 260);
  }, ms);
}

function confirmModal({ title, body, confirm = 'Continue', cancel = 'Cancel', danger = false }) {
  return new Promise((resolve) => {
    const root = $('#modalRoot');
    root.innerHTML = `<div class="scrim"><div class="modal">
      <h3>${esc(title)}</h3><p>${body}</p>
      <div class="modal-actions">
        <button class="btn" data-x="cancel">${esc(cancel)}</button>
        <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-x="ok">${esc(confirm)}</button>
      </div></div></div>`;
    const done = (v) => { root.innerHTML = ''; resolve(v); };
    root.querySelector('[data-x="cancel"]').onclick = () => done(false);
    root.querySelector('[data-x="ok"]').onclick = () => done(true);
    root.querySelector('.scrim').onclick = (e) => { if (e.target.classList.contains('scrim')) done(false); };
  });
}

/* ── boot ────────────────────────────────────────────────────────────── */
async function boot() {
  try {
    const data = await api('/api/bootstrap');
    applyBoot(data);
    renderRail();
    nav('dashboard');
    chrome();
    tick();
  } catch (err) {
    $('#view').innerHTML = `<div class="card"><div class="card-title">${icon('alert')} Zyoon backend unreachable</div>
      <div class="card-sub">${esc(err.message)} — the local service may still be starting. Retrying…</div></div>`;
    setTimeout(boot, 1500);
  }
}

function applyBoot(data) {
  S.boot = data;
  // keep the version visible in the window title so any screenshot identifies the build
  if (data && data.app) document.title = `${data.app.name} ${data.app.version}`;
  S.sections = data.sections;
  S.flat = {};
  data.sections.forEach((sec) => sec.features.forEach((f) => { S.flat[f.id] = f; }));
  S.metrics = data.metrics;
  S.logs = data.logs || [];
  S.logCursor = S.logs.length ? S.logs[S.logs.length - 1].i : 0;
  S.dnsProfile = (data.state.settings && data.state.settings.dns_profile) || 'cloudflare';
  S.lastStateKey = stateKey();
}

async function refreshBoot(keepScroll = true) {
  const y = $('#content').scrollTop;
  const data = await api('/api/bootstrap');
  applyBoot(data);
  renderRail();
  render();
  if (keepScroll) $('#content').scrollTop = y;
}

const stateKey = () => {
  const m = S.metrics || {};
  return [m.game_mode, m.paused, m.timer_locked, S.boot ? S.boot.state.applied_count : 0,
    m.paused_services ? m.paused_services.length : 0].join('|');
};

/* ── rail ────────────────────────────────────────────────────────────── */
const NAV = [
  { id: 'dashboard', icon: 'home', label: 'Overview' },
  { id: 'daemon', icon: 'rocket', label: 'Automation daemon' },
  { id: 'cpu', icon: 'cpu', label: 'CPU & power' },
  { id: 'gpu', icon: 'gpu', label: 'GPU power' },
  { id: 'latency', icon: 'timer', label: 'FPS & latency' },
  { id: 'games', icon: 'gamepad', label: 'Games' },
  { id: 'updates', icon: 'download', label: 'Updates' },
  { id: 'cleaner', icon: 'trash', label: 'Cleaner' },
  { id: 'network', icon: 'wifi', label: 'Network' },
  { id: 'repair', icon: 'wrench', label: 'Repair & fix' },
  { id: 'safety', icon: 'shield', label: 'Safety & recovery' },
];

function renderRail() {
  const nav = $('#railNav');
  nav.innerHTML = NAV.map((n) => `
    <button class="rail-btn ${S.view === n.id ? 'active' : ''}" data-act="nav" data-view="${n.id}" data-tip="${esc(n.label)}">
      ${icon(n.icon)}
    </button>`).join('');
  $('#railLogs').classList.toggle('active', S.view === 'logs');
  $('#railPause').classList.toggle('active', !!(S.metrics && S.metrics.paused));
}

/* ── chrome (status bar, pause, pills) ───────────────────────────────── */
function chrome() {
  const m = S.metrics || {};
  const mode = S.boot ? S.boot.mode : 'preview';
  const admin = S.boot ? S.boot.system.admin : false;
  const pulse = $('#pulse');
  const text = $('#statusText');
  pulse.className = 'pulse' + (m.paused ? ' warn' : '');
  if (m.paused) text.textContent = 'Guards paused';
  else if (m.game_mode) text.textContent = 'Game mode';
  else text.textContent = 'Zyoon active';

  const pill = $('#pillAdmin');
  if (mode === 'preview') {
    pill.className = 'pill warn';
    pill.textContent = 'Preview · simulated';
    pill.title = 'Running on the Linux sandbox — tweaks are simulated so you can explore the UI.';
  } else if (!admin) {
    pill.className = 'pill warn';
    pill.textContent = 'Limited · no admin';
    pill.title = 'Restart Zyoon as administrator to apply system tweaks.';
  } else {
    pill.className = 'pill violet';
    pill.textContent = 'Administrator';
    pill.title = 'Zyoon is running elevated.';
  }
  $('#railPause').innerHTML = icon(m.paused ? 'play' : 'pause');
  $('#railPause').dataset.tip = m.paused ? 'Resume guards' : 'Pause guards';
}

/* ── card kit ───────────────────────────────────────────────────────── */
const switchEl = (on, attrs = '') =>
  `<button class="switch" role="switch" aria-checked="${on ? 'true' : 'false'}" ${attrs}></button>`;

function statusBadge(applied, ts) {
  return applied
    ? `<span class="badge ok"><span class="dot"></span>Applied${ts ? ' · ' + ago(ts) : ''}</span>`
    : `<span class="badge"><span class="dot"></span>Not applied</span>`;
}

function featureCard(f) {
  const applied = f.applied || f.setting_on;
  const badges = [];
  if (f.impact === 'High') badges.push('<span class="badge violet">high impact</span>');
  if (f.restart) badges.push('<span class="badge warn">reboot</span>');
  if (f.danger) badges.push('<span class="badge bad">caution</span>');
  if (f.depth) badges.push(`<span class="badge">${esc(f.depth.toLowerCase())} fix</span>`);

  let control = '';
  if (f.kind === 'setting' && f.setting) {
    control = switchEl(f.setting_on, `data-act="toggle" data-set="${f.setting}"`);
  } else if (f.kind === 'tool') {
    const busy = S.busy.has(f.id);
    control = `<button class="btn btn-sm btn-primary" data-act="run" data-id="${f.id}" ${busy ? 'disabled' : ''}>
      ${busy ? '<span class="spin"></span> Running' : esc(f.default_action || 'Run')}</button>`;
  } else {
    control = applied
      ? `<button class="btn btn-sm" data-act="revert" data-id="${f.id}">${icon('refresh')} Revert</button>`
      : `<button class="btn btn-sm btn-primary" data-act="apply" data-id="${f.id}">${icon('bolt')} Apply</button>`;
  }

  const changes = (f.changes && f.changes.length)
    ? `<details><summary class="tiny dim" style="cursor:pointer">What changes · ${f.changes.length} step${f.changes.length > 1 ? 's' : ''}</summary>
        <div class="changes mt-8">${f.changes.map((c) => `<div>${esc(c)}</div>`).join('')}</div></details>`
    : '';

  const last = f.kind === 'tool' && f.last_run
    ? `<span class="tiny dim">last run ${ago(f.last_run)}</span>` : '';

  return `<div class="card hover feat ${applied ? 'applied' : ''}" id="feat-${f.id}">
    <div class="feat-head">
      <span class="feat-num">${String(f.num).padStart(2, '0')}</span>
      <div style="flex:1;min-width:0">
        <div class="feat-title">${esc(f.title)}</div>
        <div class="feat-desc mt-8">${esc(f.desc)}</div>
      </div>
      ${f.kind === 'setting' ? control : ''}
    </div>
    <div class="flex wrap gap-6">${badges.join('')}</div>
    ${changes}
    <div class="feat-foot">
      ${f.kind === 'tool'
        ? `<span class="badge ${f.last_run ? 'ok' : ''}"><span class="dot"></span>${f.last_run ? 'ran' : 'ready'}</span>`
        : f.kind === 'setting' ? statusBadge(f.setting_on) : statusBadge(f.applied, f.applied_ts)}
      ${last}
      <div class="spacer"></div>
      ${f.kind !== 'setting' ? control : ''}
      ${f.action ? `<button class="btn btn-sm btn-ghost" data-act="run" data-id="${f.action.id}">${esc(f.action.label)}</button>` : ''}
    </div>
  </div>`;
}

/* ══════════════════════════════════════════════════════════════════════
   VIEWS
   ══════════════════════════════════════════════════════════════════════ */
function render() {
  const map = {
    dashboard: viewDashboard,
    daemon: viewAutomation,
    cpu: () => viewSection('cpu'),
    gpu: () => viewSection('gpu'),
    latency: () => viewSection('latency'),
    network: () => viewSection('network'),
    updates: () => viewSection('updates'),
    games: viewGames,
    cleaner: viewCleaner,
    repair: viewRepair,
    safety: viewSafety,
    logs: viewLogs,
  };
  const fn = map[S.view] || viewDashboard;
  const viewEl = $('#view');
  viewEl.innerHTML = fn();
  viewEl.classList.remove('reveal');
  void viewEl.offsetWidth;
  viewEl.classList.add('reveal');
  renderRail();
  paintMetrics();
  startOrb();
  if (S.view === 'cleaner' && !S.cleaner) scanCleaner(true);
}

/* ── 3D dotted sphere (mirrors the desktop hero) ──────────────────────── */
const ORB = { dots: [], angle: 0, raf: 0 };

function orbDots() {
  if (ORB.dots.length) return ORB.dots;
  const rings = 22;
  for (let i = 0; i < rings; i += 1) {
    const lat = -Math.PI / 2 + (Math.PI * (i + 0.5)) / rings;
    const y = Math.sin(lat);
    const r = Math.cos(lat);
    const count = Math.max(4, Math.round(7 * r) + 3);
    for (let j = 0; j < count; j += 1) {
      const lon = (2 * Math.PI * j) / count + (i % 2) * 0.5;
      ORB.dots.push({ x: r * Math.cos(lon), y, z: r * Math.sin(lon) });
    }
  }
  return ORB.dots;
}

function drawOrb(ctx, w, h) {
  const m = S.metrics || {};
  const s = st();
  const boosting = !!s.unlimited_boost;
  const cx = w / 2;
  const cy = h / 2 - 4;
  const R = Math.min(w, h) * 0.30;
  const ca = Math.cos(ORB.angle);
  const sa = Math.sin(ORB.angle);
  const tilt = 0.44;
  const ct = Math.cos(tilt);
  const stl = Math.sin(tilt);
  ctx.clearRect(0, 0, w, h);

  const halo = ctx.createRadialGradient(cx, cy, R * 0.2, cx, cy, R * 2.1);
  halo.addColorStop(0, 'rgba(139,92,246,.20)');
  halo.addColorStop(0.55, 'rgba(34,211,238,.05)');
  halo.addColorStop(1, 'rgba(8,8,12,0)');
  ctx.fillStyle = halo;
  ctx.beginPath();
  ctx.arc(cx, cy, R * 2.1, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = 'rgba(139,92,246,.16)';
  ctx.setLineDash([3, 7]);
  ctx.beginPath();
  ctx.ellipse(cx, cy, R * 1.55, R * 1.32, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([]);

  orbDots().forEach((d) => {
    const rx = d.x * ca - d.z * sa;
    const rz = d.x * sa + d.z * ca;
    const ry = d.y * ct - rz * stl;
    const rz2 = d.y * stl + rz * ct;
    const persp = 1 / (1.45 + rz2 * 0.45);
    const px = cx + rx * R * persp * 1.9;
    const py = cy + ry * R * persp * 1.9;
    const depth = (rz2 + 1) / 2;
    const size = Math.max(0.7, 2.1 * persp * 1.1);
    ctx.beginPath();
    ctx.fillStyle = `rgba(${Math.round(120 + 80 * depth)},${Math.round(90 + 40 * depth)},255,${(0.18 + 0.72 * depth).toFixed(3)})`;
    ctx.arc(px, py, size, 0, Math.PI * 2);
    ctx.fill();
  });

  if (boosting) {
    const now = performance.now() / 1000;
    for (let i = 0; i < 30; i += 1) {
      const ang = (i * 2 * Math.PI) / 30;
      const inner = R + 14;
      const len = 5 + 17 * Math.abs(Math.sin(now * 2.4 + i * 0.55));
      ctx.beginPath();
      ctx.strokeStyle = i % 2 ? 'rgba(34,211,238,.62)' : 'rgba(139,92,246,.68)';
      ctx.lineWidth = 2;
      ctx.moveTo(cx + Math.cos(ang) * inner, cy + Math.sin(ang) * inner);
      ctx.lineTo(cx + Math.cos(ang) * (inner + len), cy + Math.sin(ang) * (inner + len));
      ctx.stroke();
    }
  }

  const vals = {
    CPU: `${Math.round(Number(m.cpu) || 0)}%`,
    RAM: `${Math.round(Number((m.ram || {}).pct) || 0)}%`,
    GPU: `${Math.round(Number((m.gpu || {}).util) || 0)}%`,
    PING: `${(Number(m.timer_ms) || 15.6).toFixed(1)}ms`,
  };
  ['CPU', 'RAM', 'GPU', 'PING'].forEach((label, i) => {
    const ang = ORB.angle * 0.55 + (i * Math.PI) / 2;
    const bx = cx + Math.cos(ang) * (R + 44);
    const by = cy + Math.sin(ang) * (R + 44) * 0.86;
    const text = `${label} ${vals[label]}`;
    ctx.font = '600 10px Inter, "Segoe UI", sans-serif';
    const tw = ctx.measureText(text).width + 18;
    ctx.fillStyle = 'rgba(18,18,26,.92)';
    ctx.strokeStyle = 'rgba(32,32,42,.95)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(bx - tw / 2, by - 9, tw, 18, 9);
    else ctx.rect(bx - tw / 2, by - 9, tw, 18);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = 'rgba(180,180,200,.92)';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, bx, by);
  });
}

function startOrb() {
  try {
    startOrbInner();
  } catch (err) {
    console.warn('orb unavailable', err);
  }
}

function startOrbInner() {
  const cv = $('#orb3d');
  if (!cv) {
    if (ORB.raf) cancelAnimationFrame(ORB.raf);
    ORB.raf = 0;
    return;
  }
  if (ORB.raf) cancelAnimationFrame(ORB.raf);
  const ctx = cv.getContext('2d');
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const box = cv.getBoundingClientRect();
  const w = Math.max(240, Math.round(box.width || 300));
  const h = Math.max(220, Math.round(box.height || 250));
  cv.width = w * dpr;
  cv.height = h * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  let last = 0;
  const loop = (ts) => {
    if (!document.body.contains(cv)) return;
    if (ts - last > 26) {
      ORB.angle += 0.042;
      drawOrb(ctx, w, h);
      last = ts;
    }
    ORB.raf = requestAnimationFrame(loop);
  };
  drawOrb(ctx, w, h);
  ORB.raf = requestAnimationFrame(loop);
}

function nav(view) {
  S.view = view;
  $('#searchResults').classList.add('hidden');
  render();
  $('#content').scrollTop = 0;
}

/* ── dashboard ───────────────────────────────────────────────────────── */
function viewDashboard() {
  const m = S.metrics || {};
  const ram = m.ram || {};
  const sys = S.boot.system;
  const s = st();
  const insights = S.boot.insights || [];
  const quick = Object.values(S.flat).filter((f) => f.quick).slice(0, 6);

  const statusRows = [
    ['Unlimited boost', s.unlimited_boost ? 'ACTIVE · 24/7 · no auto-off' : 'Off',
      s.unlimited_boost ? 'ok' : 'dim'],
    ['Game mode', m.game_mode ? (m.game ? esc(m.game.label || m.game.exe) : 'On') : 'Standby',
      m.game_mode ? 'ok' : 'dim'],
    ['RAM guard', s.ram_guard ? `Armed · trims above ${s.ram_threshold}%` : 'Off', s.ram_guard ? 'ok' : 'dim'],
    ['Game detector', s.game_detector ? 'Scanning every 2 s' : 'Off', s.game_detector ? 'ok' : 'dim'],
    ['EcoQoS throttler', s.ecoqos ? `${m.throttled || 0} idle app(s) throttled` : 'Off', s.ecoqos ? 'ok' : 'dim'],
    ['Thermal guard', s.thermal_balancer ? `Balances at ${s.thermal_limit}°C` : 'Off', s.thermal_balancer ? 'ok' : 'dim'],
    ['Timer resolution', m.timer_locked ? `${m.timer_ms} ms locked` : `${m.timer_ms || 15.6} ms default`,
      m.timer_locked ? 'ok' : 'dim'],
    ['Auto-start', s.autostart ? 'Silent scheduled task' : 'Not registered', s.autostart ? 'ok' : 'warn'],
    ['Tray daemon', s.tray_daemon ? `Running · ${m.uptime}s uptime` : 'Off', s.tray_daemon ? 'ok' : 'dim'],
  ];

  return `
  <div class="hero">
    <div style="position:relative;z-index:2">
      <div class="hero-eyebrow">${icon('sparkles')} One-click engine</div>
      <h2>Let Zyoon take care of everything.</h2>
      <p class="lede">RAM, thermals, background apps, GPU scheduling and network — all watched 24/7 from
      the tray. Games get the machine automatically; everything else steps aside.</p>
      <div class="hero-cta">
        <button class="btn btn-primary btn-lg" data-act="boost">${icon('bolt')} Boost now</button>
        <button class="btn btn-lg" data-act="analyze">${icon('gauge')} Analyze my PC</button>
        <button class="btn btn-lg btn-ghost" data-act="nav" data-view="daemon">${icon('rocket')} Automation</button>
      </div>
      <div class="hero-trust">
        <span>${icon('shield-check')} Restore point first</span>
        <span>${icon('history')} Every tweak revertible</span>
        <span>${icon('eye')} Full action log</span>
      </div>
    </div>
    <div class="orb-wrap">
      <div class="orb-stage">
        <canvas id="orb3d" class="orb3d"></canvas>
        <div class="orb-core">${icon('bolt')}</div>
      </div>
      <button class="btn btn-lg unlimited ${s.unlimited_boost ? 'on' : ''}"
              data-act="unlimited">
        ${icon('bolt')}
        <span>${s.unlimited_boost ? 'UNLIMITED BOOST ACTIVE · 24/7' : 'ACTIVATE UNLIMITED BOOST'}</span>
      </button>
    </div>
  </div>

  <div class="grid grid-4 mt-14">
    ${metricCard('cpu', 'Processor', '#8b5cf6', `${m.cpu ?? 0}`, '%', `${sys.cores} threads`)}
    ${metricCard('ram', 'Memory', '#22d3ee', `${ram.pct ?? 0}`, '%',
      `${((ram.used_mb || 0) / 1024).toFixed(1)} of ${((ram.total_mb || 0) / 1024).toFixed(0)} GB`)}
    ${metricCard('gpu', 'Graphics', '#f472b6', `${(m.gpu && m.gpu.util) ?? 0}`, '%',
      `${(m.gpu && m.gpu.name) || 'GPU'}`)}
    ${metricCard('temp', 'Thermals', '#f5a524', `${Math.round(m.temp || 0)}`, '°C',
      s.thermal_balancer ? `limit ${s.thermal_limit}°C` : 'monitor off')}
  </div>

  <div class="grid grid-3 mt-14" style="align-items:start">
    <div class="card">
      <div class="card-title">${icon('gauge')} Live status</div>
      <div class="mt-8">
        ${statusRows.map(([k, v, cls]) => `<div class="row">
          <span class="row-title" style="flex:0 0 132px">${k}</span>
          <span class="row-sub truncate ${cls === 'ok' ? 'green' : cls === 'warn' ? 'amber' : 'dim'}">${v}</span>
        </div>`).join('')}
      </div>
    </div>

    <div class="card">
      <div class="card-title">${icon('sparkles')} What Zyoon noticed</div>
      <div class="mt-8">
        ${insights.length ? insights.slice(0, 3).map((i) => `
          <div style="padding:9px 0;border-bottom:1px solid var(--line)">
            <div class="flex center gap-8">
              <span class="dotmark ${i.level}"></span>
              <div class="row-title">${esc(i.title)}</div>
            </div>
            <div class="row-sub">${esc(i.text)}</div>
            <div class="mt-8">${insightAction(i.action)}</div>
          </div>`).join('') : '<div class="empty">Nothing needs your attention.</div>'}
      </div>
    </div>

    <div class="card">
      <div class="card-title">${icon('cpu')} This machine</div>
      <dl class="kv mt-8">
        <dt>Host</dt><dd class="truncate">${esc(sys.host)} · ${esc(sys.user)}</dd>
        <dt>OS</dt><dd class="truncate">${esc(sys.os)}${sys.in_preview ? '' : ' <span class="dim mono">' + esc(sys.build) + '</span>'}</dd>
        <dt>CPU</dt><dd class="truncate" title="${esc(sys.cpu)}">${esc(sys.cpu)}</dd>
        <dt>GPU</dt><dd class="truncate" title="${esc(sys.gpu)}">${esc(sys.gpu)}</dd>
        <dt>Memory</dt><dd>${sys.ram_gb} GB</dd>
        <dt>Disk C:</dt><dd>${S.boot.disk ? S.boot.disk.free_gb + ' GB free' : '—'}</dd>
        <dt>Tweaks applied</dt><dd>${S.boot.state.applied_count} of 76</dd>
        <dt>RAM reclaimed</dt><dd>${fmtMB((S.boot.state.stats && S.boot.state.stats.ram_freed_mb) || 0)}</dd>
        <dt>Mode</dt><dd>${S.boot.mode === 'live' ? 'Live · elevated' : S.boot.mode === 'user' ? 'Live · not elevated' : 'Preview'}</dd>
      </dl>
      <div class="hr"></div>
      <div class="flex gap-6 wrap">
        <button class="btn btn-sm" data-act="run" data-id="safe_checks">${icon('shield')} Compatibility</button>
        <button class="btn btn-sm" data-act="run" data-id="safe_restore">${icon('download')} Restore point</button>
      </div>
    </div>
  </div>

  <div class="section-label">Biggest wins for this PC</div>
  <div class="grid grid-2">${quick.map(featureCard).join('')}</div>

  <div class="section-label">Recent activity</div>
  <div class="card">
    ${recentLogs(6)}
    <div class="flex mt-14"><button class="btn btn-sm btn-ghost" data-act="nav" data-view="logs">Open full log ${icon('arrow-right')}</button></div>
  </div>`;
}

function insightAction(action) {
  const map = {
    apply_core: ['boost-core', 'Apply core four', 'bolt'],
    autostart: ['autostart-on', 'Register', 'power'],
    enable_ram_guard: ['enable-ram-guard', 'Arm guard', 'shield'],
    cleaner: ['nav-cleaner', 'Open cleaner', 'trash'],
    restore_point: ['run-restore', 'Create', 'download'],
    timer: ['enable-timer', 'Lock timer', 'timer'],
  };
  const cfg = map[action];
  if (!cfg) return '';
  return `<button class="btn btn-sm" data-act="${cfg[0]}">${esc(cfg[1])}</button>`;
}

function metricCard(key, label, color, value, unit, sub) {
  return `<div class="card metric">
    <div class="metric-top">
      <div style="flex:1;min-width:0">
        <div class="metric-label">${label}</div>
        <div class="metric-value"><span data-m="${key}-val">${value}</span><small>${unit}</small></div>
      </div>
      <div class="gauge">
        <svg viewBox="0 0 60 60">
          <circle class="track" cx="30" cy="30" r="25" fill="none"/>
          <circle class="bar" data-ring="${key}" cx="30" cy="30" r="25" fill="none"
            stroke="${color}" stroke-dasharray="157.1" stroke-dashoffset="157.1"/>
        </svg>
        <div class="g-val" data-m="${key}-pct">0%</div>
      </div>
    </div>
    <svg class="spark" viewBox="0 0 100 34" preserveAspectRatio="none">
      <path data-spark="${key}" d="" fill="${hexA(color, .13)}" stroke="${color}" stroke-width="1.3"
        stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
    </svg>
    <div class="metric-foot"><span class="truncate">${esc(sub)}</span><span class="mono" data-m="${key}-foot">—</span></div>
  </div>`;
}

function paintMetrics() {
  const m = S.metrics || {};
  if (!m.ram) return;
  const ram = m.ram;
  const vals = {
    cpu: { v: Math.round(m.cpu || 0), max: 100, foot: `${(m.proc_count || 0) || '—'} procs` },
    ram: { v: Math.round(ram.pct || 0), max: 100, foot: `free ${((ram.avail_mb || 0) / 1024).toFixed(1)} GB` },
    gpu: { v: Math.round((m.gpu && m.gpu.util) || 0), max: 100,
      foot: m.gpu && m.gpu.mem_mb ? `${(m.gpu.mem_mb / 1024).toFixed(1)} GB used` : '—' },
    temp: { v: Math.round(m.temp || 0), max: 100, foot: m.temp >= 80 ? 'hot' : m.temp ? 'normal' : '—' },
  };
  Object.entries(vals).forEach(([k, o]) => {
    const valEl = document.querySelector(`[data-m="${k}-val"]`);
    if (valEl) valEl.textContent = o.v;
    const pctEl = document.querySelector(`[data-m="${k}-pct"]`);
    if (pctEl) pctEl.textContent = o.v + '%';
    const footEl = document.querySelector(`[data-m="${k}-foot"]`);
    if (footEl) footEl.textContent = o.foot;
    const ring = document.querySelector(`[data-ring="${k}"]`);
    if (ring) ring.setAttribute('stroke-dashoffset', String(157.1 * (1 - Math.min(100, o.v) / 100)));
    const spark = document.querySelector(`[data-spark="${k}"]`);
    if (spark && m.history && m.history[k]) spark.setAttribute('d', sparkPath(m.history[k], k));
  });
  const key = stateKey();
  if (key !== S.lastStateKey) {
    S.lastStateKey = key;
    chrome();
    if (S.view === 'dashboard' || S.view === 'daemon') render();
  }
  chrome();
}

function sparkPath(values, key) {
  const w = 100, h = 34;
  const arr = (values || []).slice(-60).map(Number);
  if (arr.length < 2) return '';
  const lo = Math.min(...arr);
  const hi = Math.max(...arr);
  const span = Math.max(6, hi - lo);           // never amplify noise beyond 6 points
  const base = Math.max(0, Math.min(lo, hi - span));
  const step = w / (arr.length - 1);
  const mapY = (v) => {
    const t = (v - base) / span;               // 0..1
    return h - 3 - Math.max(0, Math.min(1, t)) * (h - 8);
  };
  let line = '';
  arr.forEach((v, i) => { line += `${i ? 'L' : 'M'}${(i * step).toFixed(2)},${mapY(v).toFixed(2)} `; });
  return `M0,${h} L${line.slice(1)}L${w},${h} Z`;
}

function recentLogs(n) {
  const rows = (S.logs || []).slice(-n).reverse();
  if (!rows.length) return '<div class="empty">No activity yet.</div>';
  return rows.map((e) => `<div class="flex gap-10 center" style="padding:6px 0;border-bottom:1px solid var(--line)">
    <span class="mono dim" style="flex:0 0 58px">${esc(e.time)}</span>
    <span class="badge ${e.level === 'ok' ? 'ok' : e.level === 'warn' ? 'warn' : e.level === 'error' ? 'bad' : ''}">${esc(e.level)}</span>
    <span class="truncate tiny" style="color:var(--txt-2)">${esc(e.msg)}</span>
  </div>`).join('');
}

/* ── automation (section 1) ──────────────────────────────────────────── */
function viewAutomation() {
  const s = st();
  const m = S.metrics || {};
  const auto = S.boot.autostart || {};
  const events = (m.events || []).map((e) => `<div class="row">
      <span class="mono dim" style="flex:0 0 54px">${new Date(e.ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
      <span class="row-sub" style="color:var(--txt-2)">${esc(e.text)}</span></div>`).join('')
    || '<div class="empty">No guard events yet — they appear here in real time.</div>';

  return `
  <div class="view-head">
    <div>
      <h1>Automation &amp; daemon</h1>
      <p>Everything in this tab runs by itself, 24/7, from the tray. No session limits, no prompts.</p>
    </div>
    <div class="head-actions">
      <button class="btn ${s.paused ? 'btn-violet' : ''}" data-act="pause">
        ${icon(s.paused ? 'play' : 'pause')} ${s.paused ? 'Resume guards' : 'Pause guards'}
      </button>
    </div>
  </div>

  <div class="grid grid-2">
    <div class="card hover">
      <div class="card-head">
        <div class="ico-box">${icon('power')}</div>
        <div style="flex:1;min-width:0">
          <div class="card-title">Silent Windows auto-start <span class="feat-num">01</span></div>
          <div class="card-sub">Task Scheduler entry with <b>highest privileges</b> — Zyoon starts with Windows,
          before the desktop settles, and never shows a UAC prompt.</div>
        </div>
        ${switchEl(!!s.autostart && auto.installed, 'data-act="toggle-autostart"')}
      </div>
      <div class="mt-14 flex gap-6 wrap center">
        <span class="badge ${auto.installed ? 'ok' : 'warn'}"><span class="dot"></span>${esc(auto.state || 'Unknown')}</span>
        <span class="badge">trigger · ${esc(auto.trigger || 'at logon')}</span>
        <div class="right"></div>
        <button class="btn btn-sm" data-act="run" data-id="autostart_status">${icon('refresh')} Verify</button>
      </div>
      <div class="changes mt-8"><div>${esc(auto.command || 'pythonw app.py --daemon --no-browser')}</div></div>
    </div>

    ${settingCard({
      num: '02', iconName: 'eye', title: 'Minimize-to-tray 24/7 daemon',
      desc: 'Closing the window only hides it. The HTTP server, monitor threads and tray icon keep running for as long as Windows is up.',
      on: s.tray_daemon, key: 'tray_daemon',
      extra: `<div class="flex gap-6 mt-14 wrap">
        <span class="badge ${m.uptime ? 'ok' : ''}"><span class="dot"></span>uptime ${fmtUptime(m.uptime || 0)}</span>
        <span class="badge">no session limit</span>
        <div class="right"></div>
        <button class="btn btn-sm" data-act="hide-window">${icon('minus')} Test hide</button></div>
        <div class="hr"></div>
        <div class="card-sub">Guards that keep running while the window is closed:</div>
        <div class="flex gap-6 wrap mt-8">
          <span class="badge">RAM guard</span><span class="badge">game detector</span>
          <span class="badge">EcoQoS</span><span class="badge">thermal</span>
          <span class="badge">hourly sweep</span><span class="badge">tray menu</span>
        </div>`,
    })}

    ${settingCard({
      num: '03', iconName: 'shield', title: 'Unlimited smart RAM guard',
      desc: 'Every few seconds memory is measured. Above your threshold Zyoon trims every working set and purges the standby list — no size cap, no expiry.',
      on: s.ram_guard, key: 'ram_guard',
      controls: `
        <div class="slider-row">
          <span class="tiny dim" style="flex:0 0 96px">Trigger above</span>
          <input class="slider" type="range" min="50" max="96" step="1" value="${s.ram_threshold}" data-set="ram_threshold" data-label="ram-threshold-label">
          <span class="val" id="ram-threshold-label">${s.ram_threshold}%</span>
        </div>
        <div class="slider-row mt-8">
          <span class="tiny dim" style="flex:0 0 96px">Check every</span>
          <input class="slider" type="range" min="2" max="60" step="1" value="${s.ram_interval}" data-set="ram_interval" data-label="ram-interval-label" data-suffix=" s">
          <span class="val" id="ram-interval-label">${s.ram_interval} s</span>
        </div>`,
      extra: `<div class="flex gap-6 mt-14 wrap">
        <span class="badge ok">${fmtMB(m.freed_mb || 0)} reclaimed</span>
        <span class="badge">${m.trimmed || 0} trims</span>
        <div class="right"></div>
        <button class="btn btn-sm" data-act="run" data-id="ram_sweep_now">${icon('bolt')} Sweep now</button></div>`,
    })}

    ${settingCard({
      num: '04', iconName: 'gamepad', title: 'Instant game & heavy app detector',
      desc: 'Processes are scanned every 2 seconds against a 150-game signature list plus launcher paths. Launch a title and gaming mode engages instantly.',
      on: s.game_detector, key: 'game_detector',
      extra: `<div class="flex gap-6 mt-14 wrap">
        <span class="badge ${m.game_mode ? 'ok' : ''}"><span class="dot"></span>${m.game_mode ? 'game mode ON' : 'standby'}</span>
        <span class="badge">${m.game ? esc(m.game.label || m.game.exe) : 'nothing running'}</span>
        <div class="right"></div>
        <button class="btn btn-sm" data-act="run" data-id="detect_games_now">${icon('search')} Scan</button>
        ${S.boot.mode === 'preview' ? `<button class="btn btn-sm btn-ghost" data-act="sim-game">${icon('play')} Simulate launch</button>` : ''}</div>`,
    })}

    ${settingCard({
      num: '05', iconName: 'bolt', title: 'Auto priority & I/O booster',
      desc: 'The detected game instantly gets HIGH CPU priority and HIGH I/O priority, then is returned to normal the moment it exits.',
      on: s.priority_booster, key: 'priority_booster',
      extra: `<div class="hr"></div>
        <div class="card-sub">Priority ladder applied by the booster</div>
        <div class="flex gap-6 wrap mt-8">
          <span class="badge ok"><span class="dot"></span>game · HIGH + I/O HIGH</span>
          <span class="badge">foreground · above normal</span>
          <span class="badge">idle apps · below normal</span>
        </div>`,
    })}

    ${settingCard({
      num: '06', iconName: 'cpu', title: 'Background throttler (EcoQoS)',
      desc: 'Minimised and idle apps go into Windows Efficiency Mode at Below-Normal priority so they stop competing for scheduler time.',
      on: s.ecoqos, key: 'ecoqos',
      controls: `<div class="slider-row">
          <span class="tiny dim" style="flex:0 0 96px">Idle after</span>
          <input class="slider" type="range" min="10" max="300" step="5" value="${s.eco_after_idle}" data-set="eco_after_idle" data-label="eco-label" data-suffix=" s">
          <span class="val" id="eco-label">${s.eco_after_idle} s</span>
        </div>`,
      extra: `<div class="flex gap-6 mt-14 wrap"><span class="badge">${m.throttled || 0} app(s) throttled</span></div>`,
    })}

    ${settingCard({
      num: '07', iconName: 'temp', title: 'Auto thermal & power balancer',
      desc: 'Crossing your limit drops the plan to Balanced to cool the CPU; once it falls back the Ultimate Performance plan returns automatically.',
      on: s.thermal_balancer, key: 'thermal_balancer',
      controls: `
        <div class="slider-row">
          <span class="tiny dim" style="flex:0 0 96px">Cool down at</span>
          <input class="slider" type="range" min="60" max="95" step="1" value="${s.thermal_limit}" data-set="thermal_limit" data-label="thermal-label" data-suffix=" °C">
          <span class="val" id="thermal-label">${s.thermal_limit} °C</span>
        </div>
        <div class="slider-row mt-8">
          <span class="tiny dim" style="flex:0 0 96px">Restore at</span>
          <input class="slider" type="range" min="50" max="90" step="1" value="${s.thermal_restore}" data-set="thermal_restore" data-label="thermal2-label" data-suffix=" °C">
          <span class="val" id="thermal2-label">${s.thermal_restore} °C</span>
        </div>`,
      extra: `<div class="flex gap-6 mt-14 wrap">
        <span class="badge ${m.temp >= s.thermal_limit ? 'warn' : 'ok'}">now ${Math.round(m.temp || 0)} °C</span>
        <span class="badge">plan · ${esc(s.plan_normal)}</span></div>`,
    })}

    ${settingCard({
      num: '08', iconName: 'trash', title: 'Hourly temp & clipboard cleaner',
      desc: 'A silent sweep of temp files, clip cache and shader caches on a timer — the same engine as the Cleaner tab, limited to safe categories.',
      on: s.hourly_cleaner, key: 'hourly_cleaner',
      controls: `<div class="slider-row">
          <span class="tiny dim" style="flex:0 0 96px">Every</span>
          <input class="slider" type="range" min="15" max="240" step="15" value="${s.clean_interval}" data-set="clean_interval" data-label="clean-label" data-suffix=" min">
          <span class="val" id="clean-label">${s.clean_interval} min</span>
        </div>`,
    })}

    ${settingCard({
      num: '09', iconName: 'list', title: 'Tray quick-control menu',
      desc: 'Right-click the tray icon: Boost now, Game mode, Flush network, a live CPU/RAM/temp readout, Pause or Resume and Exit.',
      on: s.tray_daemon, key: 'tray_daemon',
      extra: `<div class="flex gap-6 mt-14 wrap">
        <span class="badge">Boost now</span><span class="badge">Game mode</span><span class="badge">Flush network</span>
        <span class="badge">Pause / Resume</span><span class="badge">Exit</span></div>`,
    })}
  </div>

  <div class="grid grid-2 mt-14">
    <div class="card">
      <div class="card-title">${icon('gauge')} Guard activity</div>
      <div class="card-sub">Live events from the daemon threads.</div>
      <div class="mt-8">${events}</div>
    </div>
    <div class="card">
      <div class="card-title">${icon('pause')} Services paused during gaming</div>
      <div class="card-sub">SysMain, WSearch, DiagTrack and wuauserv are stopped while a game is in focus and
      restored the second it exits.</div>
      <div class="flex gap-6 wrap mt-14">
        ${['SysMain', 'WSearch', 'DiagTrack', 'wuauserv'].map((n) =>
          `<span class="badge ${(m.paused_services || []).includes(n) ? 'warn' : ''}">${n}</span>`).join('')}
      </div>
      <div class="hr"></div>
      <div class="flex gap-8 wrap">
        <button class="btn btn-sm" data-act="run" data-id="pause_services_now">${icon('pause')} Pause now</button>
        <button class="btn btn-sm btn-ghost" data-act="toggle" data-set="game_pause_services">
          ${icon('gamepad')} ${s.game_pause_services ? 'Enabled during games' : 'Enable during games'}
        </button>
      </div>
      <div class="hr"></div>
      <div class="card-sub">Daemon counters</div>
      <dl class="kv mt-8">
        <dt>RAM reclaimed</dt><dd>${fmtMB(m.freed_mb || 0)}</dd>
        <dt>Working sets trimmed</dt><dd>${m.trimmed || 0}</dd>
        <dt>Boosts run</dt><dd>${(S.boot.state.stats && S.boot.state.stats.boosts) || 0}</dd>
        <dt>Guard uptime</dt><dd>${fmtUptime(m.uptime || 0)}</dd>
      </dl>
    </div>
  </div>`;
}

const fmtUptime = (s) => {
  s = Math.max(0, Math.round(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  if (h) return `${h}h ${m}m`;
  if (m) return `${m}m ${s % 60}s`;
  return `${s}s`;
};

function settingCard({ num, iconName, title, desc, on, key, controls = '', extra = '' }) {
  return `<div class="card hover">
    <div class="card-head">
      <div class="ico-box">${icon(iconName)}</div>
      <div style="flex:1;min-width:0">
        <div class="card-title">${esc(title)} <span class="feat-num">${num}</span></div>
        <div class="card-sub">${desc}</div>
      </div>
      ${switchEl(on, `data-act="toggle" data-set="${key}"`)}
    </div>
    ${controls ? `<div class="mt-14">${controls}</div>` : ''}
    ${extra}
  </div>`;
}

/* ── generic section view ────────────────────────────────────────────── */
function viewSection(id) {
  const sec = section(id);
  const s = st();
  const tweakLike = sec.features.filter((f) => f.kind === 'tweak' || f.kind === 'setting');
  const appliedCount = sec.features.filter((f) => f.applied || f.setting_on).length;

  const extras = {
    cpu: `<div class="card">
        <div class="card-title">${icon('cpu')} Processor state</div>
        <dl class="kv mt-8">
          <dt>Logical processors</dt><dd>${S.boot.system.cores}</dd>
          <dt>Current load</dt><dd>${Math.round((S.metrics || {}).cpu || 0)}%</dd>
          <dt>Timer resolution</dt><dd>${(S.metrics || {}).timer_ms} ms</dd>
          <dt>Win32PrioritySeparation</dt><dd>0x26 when applied</dd>
        </dl></div>`,
    gpu: `<div class="card">
        <div class="card-title">${icon('gpu')} Graphics adapter</div>
        <dl class="kv mt-8">
          <dt>Adapter</dt><dd class="truncate">${esc(((S.metrics || {}).gpu || {}).name || S.boot.system.gpu)}</dd>
          <dt>Utilisation</dt><dd>${((S.metrics || {}).gpu || {}).util || 0}%</dd>
          <dt>VRAM in use</dt><dd>${fmtMB(((S.metrics || {}).gpu || {}).mem_mb || 0)}</dd>
          <dt>Temperature</dt><dd>${((S.metrics || {}).gpu || {}).temp || '—'} °C</dd>
        </dl>
        <div class="hr"></div>
        <button class="btn btn-sm btn-block" data-act="run" data-id="detect_games_now">${icon('search')} Rebind detected games</button>
      </div>`,
    latency: `<div class="card">
        <div class="card-title">${icon('timer')} Latency stack</div>
        <dl class="kv mt-8">
          <dt>System timer</dt><dd>${(S.metrics || {}).timer_ms} ms ${(S.metrics || {}).timer_locked ? '(locked)' : ''}</dd>
          <dt>Power plan</dt><dd>${esc(s.plan_normal)}</dd>
          <dt>Game mode</dt><dd>${(S.metrics || {}).game_mode ? 'ON' : 'Off'}</dd>
        </dl>
        <div class="hr"></div>
        <button class="btn btn-sm btn-block" data-act="run" data-id="timer_status">${icon('clock')} Timer report</button>
      </div>`,
    network: netExtras(),
    updates: `<div class="card">
        <div class="card-title">${icon('info')} About these updaters</div>
        <div class="card-sub">Zyoon talks to the Windows Update Agent COM API directly and uses
        <span class="mono">winget</span> for store apps. Nothing is downloaded from anywhere else, so no
        third-party mirror can inject a package.</div>
        <div class="hr"></div>
        <button class="btn btn-sm btn-block" data-act="run" data-id="upd_winget">${icon('download')} Open winget upgrade list</button>
      </div>`,
  }[id] || '';

  return `
  <div class="view-head">
    <div>
      <h1>${esc(sec.title)}</h1>
      <p>${esc(sec.sub)} · ${appliedCount} of ${sec.features.length} active</p>
    </div>
    <div class="head-actions">
      ${tweakLike.length ? `<button class="btn" data-act="apply-all" data-section="${id}">${icon('bolt')} Apply recommended</button>` : ''}
      ${id === 'updates' ? `<button class="btn" data-act="run-all-updates">${icon('download')} Update everything</button>` : ''}
    </div>
  </div>
  <div class="grid grid-2">
    ${sec.features.map(featureCard).join('')}
    ${extras}
  </div>`;
}

function netExtras() {
  const profiles = S.boot.dns_profiles || [];
  return `<div class="card">
    <div class="card-title">${icon('wifi')} DNS switcher</div>
    <div class="card-sub">Applies to every adapter that is up. Rollback to DHCP is one click.</div>
    <div class="flex gap-6 wrap mt-14">
      ${profiles.map((p) => `<button class="btn btn-sm ${S.dnsProfile === p.id ? 'btn-violet' : ''}"
        data-act="dns" data-profile="${p.id}">${esc(p.name)}${p.servers.length ? ` · ${esc(p.servers[0])}` : ''}</button>`).join('')}
    </div>
    <div class="hr"></div>
    <div class="flex gap-8 wrap center">
      <button class="btn btn-sm btn-primary" data-act="dns-apply">${icon('bolt')} Apply DNS</button>
      <button class="btn btn-sm" data-act="run" data-id="net_ping_test">${icon('gauge')} Latency test</button>
      <button class="btn btn-sm btn-ghost" data-act="flush-net">${icon('flush')} Flush</button>
    </div>
  </div>`;
}

/* ── games ───────────────────────────────────────────────────────────── */
function viewGames() {
  const m = S.metrics || {};
  const s = st();
  const rows = S.boot.games || [];
  const gpuFeature = F('gpu_binding');
  const active = m.game;

  return `
  <div class="view-head">
    <div>
      <h1>Games</h1>
      <p>Detected titles, per-game GPU binding and the live gaming profile.</p>
    </div>
    <div class="head-actions">
      <button class="btn" data-act="run" data-id="detect_games_now">${icon('search')} Rescan</button>
      <button class="btn btn-primary" data-act="boost">${icon('bolt')} Boost now</button>
    </div>
  </div>

  <div class="grid grid-2">
    <div class="card">
      <div class="card-title">${icon('gamepad')} ${active ? 'Game in focus' : 'No game running'}</div>
      ${active ? `
        <div class="mt-14">
          <div class="metric-value" style="font-size:20px">${esc(active.label || active.exe)}</div>
          <div class="card-sub mono mt-8">pid ${active.pid} · ${fmtMB(active.mem_mb)} resident</div>
          <div class="flex gap-6 wrap mt-14">
            <span class="badge ok"><span class="dot"></span>HIGH CPU priority</span>
            <span class="badge ok"><span class="dot"></span>HIGH I/O priority</span>
            <span class="badge violet">gaming profile</span>
          </div>
        </div>` : `
        <div class="card-sub mt-8">The detector scans every 2 seconds. Start a game and Zyoon switches
        priority, services, timer and power plan automatically.</div>
        ${S.boot.mode === 'preview' ? `<button class="btn btn-sm mt-14" data-act="sim-game">${icon('play')} Simulate a game launch</button>` : ''}`}
      <div class="hr"></div>
      <dl class="kv">
        <dt>Detector</dt><dd>${s.game_detector ? 'On · 2 s interval' : 'Off'}</dd>
        <dt>Priority booster</dt><dd>${s.priority_booster ? 'On' : 'Off'}</dd>
        <dt>Paused services</dt><dd>${(m.paused_services || []).join(', ') || 'none'}</dd>
        <dt>EcoQoS throttled</dt><dd>${m.throttled || 0} app(s)</dd>
      </dl>
    </div>

    <div class="card">
      <div class="card-title">${icon('gpu')} Per-app GPU binding</div>
      <div class="card-sub">${esc(gpuFeature.desc)}</div>
      <div class="flex gap-8 mt-14">
        <button class="btn btn-sm ${gpuFeature.applied ? '' : 'btn-primary'}" data-act="${gpuFeature.applied ? 'revert' : 'apply'}" data-id="gpu_binding">
          ${icon('bolt')} ${gpuFeature.applied ? 'Re-bind' : 'Bind all games'}
        </button>
        <span class="badge ${gpuFeature.applied ? 'ok' : ''}">${gpuFeature.applied ? 'active' : 'not applied'}</span>
      </div>
      <div class="hr"></div>
      <div class="flex gap-8">
        <input class="inp" id="gamePath" placeholder="D:\\Games\\MyGame\\game.exe" style="flex:1">
        <button class="btn btn-sm" data-act="add-game">${icon('plus')} Add</button>
      </div>
      <div class="card-sub mt-8">GpuPreference=2 is written into DirectX\\UserGpuPreferences for every title.</div>
    </div>
  </div>

  <div class="section-label">Indexed games · ${rows.length}</div>
  <div class="card">
    ${rows.length ? rows.map((g) => `<div class="row">
      <span class="badge violet">${esc(g.source || 'local')}</span>
      <div class="grow"><div class="row-title">${esc(g.name)}</div>
        <div class="row-sub mono truncate">${esc(g.path)}</div></div>
      <button class="btn btn-sm btn-ghost" data-act="remove-game" data-path="${esc(g.path)}">${icon('x')}</button>
    </div>`).join('') : '<div class="empty">No games indexed yet — rescan or add one manually.</div>'}
  </div>`;
}

/* ── cleaner ─────────────────────────────────────────────────────────── */
function viewCleaner() {
  const sec = section('cleaner');
  const tweaks = sec.features.filter((f) => f.kind !== 'tool');
  const disk = S.boot.disk || {};
  const scan = S.cleaner;
  const items = scan ? scan.items : [];
  const total = scan ? scan.total_mb : 0;
  const picked = Array.from(S.sel);
  const pickedMb = items.filter((i) => S.sel.has(i.id)).reduce((a, i) => a + i.mb, 0);

  return `
  <div class="view-head">
    <div>
      <h1>Cleaner &amp; privacy</h1>
      <p>Junk scan, browser caches, shader caches and free-space recovery.</p>
    </div>
    <div class="head-actions">
      <button class="btn" data-act="clean-scan">${icon('search')} Scan</button>
      <button class="btn btn-primary" data-act="clean-run" ${!picked.length ? 'disabled' : ''}>
        ${icon('trash')} Clean ${picked.length} ${picked.length === 1 ? 'category' : 'categories'}</button>
    </div>
  </div>

  <div class="card">
    <div class="disk-meter">
      <div class="gauge" style="width:72px;height:72px">
        <svg viewBox="0 0 60 60" style="width:72px;height:72px">
          <circle class="track" cx="30" cy="30" r="25" fill="none"/>
          <circle class="bar" cx="30" cy="30" r="25" fill="none" stroke="#8b5cf6"
            stroke-dasharray="157.1" stroke-dashoffset="${157.1 * (1 - (disk.pct || 0) / 100)}"/>
        </svg>
        <div class="g-val">${disk.pct || 0}%</div>
      </div>
      <div style="flex:1">
        <div class="flex center gap-10 wrap">
          <div class="metric-value" style="font-size:22px">${disk.free_gb || 0} GB<small> free of ${disk.total_gb || 0} GB</small></div>
          <div class="right"></div>
          <span class="badge ${total > 3000 ? 'warn' : 'ok'}">${scan ? fmtMB(total) + ' reclaimable' : 'not scanned'}</span>
          <span class="badge">${pickedMb ? fmtMB(pickedMb) + ' selected' : 'nothing selected'}</span>
        </div>
        <div class="disk-bar mt-8"><div class="used" style="width:${disk.pct || 0}%"></div><div class="free"></div></div>
        <div class="card-sub mt-8">Cleaning only touches caches, logs and temp — never documents, profiles or save games.</div>
      </div>
    </div>
  </div>

  <div class="grid mt-14" id="cleanList">
    ${items.length ? items.map((i) => cleanRow(i, total)).join('')
      : `<div class="card"><div class="empty">Press <b>Scan</b> to measure what can be reclaimed — usually 8–25 GB.</div></div>`}
  </div>

  <div class="grid grid-2 mt-14">
    <div class="card">
      <div class="card-title">${icon('power')} Hibernation file</div>
      <div class="card-sub">hiberfil.sys is sized at roughly 40% of RAM. Disabling it returns 4–15 GB instantly;
      re-enabling restores Fast Startup whenever you want it.</div>
      <div class="flex gap-8 mt-14 wrap">
        <button class="btn btn-sm btn-primary" data-act="hibernate" data-mode="disable">${icon('trash')} Disable &amp; reclaim</button>
        <button class="btn btn-sm" data-act="hibernate" data-mode="enable">${icon('power')} Re-enable</button>
        ${(scan && scan.items.find((i) => i.id === 'hibernate'))
          ? `<span class="badge warn">hiberfil.sys ≈ ${fmtMB(scan.items.find((i) => i.id === 'hibernate').mb)}</span>` : ''}
      </div>
    </div>
    ${tweaks.length ? tweaks.map(featureCard).join('') : ''}
  </div>`;
}

function cleanRow(i, total) {
  const sel = S.sel.has(i.id);
  const pct = total ? Math.max(2, Math.round((i.mb / total) * 100)) : 0;
  const iconMap = { temp: 'temp', update: 'download', browser: 'browser', dump: 'file',
    gpu: 'gpu', clip: 'clip', disk: 'disk', power: 'power' };
  return `<div class="clean-row ${sel ? 'sel' : ''}" data-act="clean-toggle" data-id="${i.id}">
    <div class="check">${icon('check')}</div>
    <div style="width:26px;height:26px;border-radius:7px;display:grid;place-items:center;background:#15151d;border:1px solid var(--line)">
      ${icon(iconMap[i.icon] || 'file')}</div>
    <div style="flex:1;min-width:0">
      <div class="flex center gap-8">
        <span class="row-title">${esc(i.title)}</span>
        <span class="feat-num">${String(i.num).padStart(2, '0')}</span>
        ${i.safe ? '' : '<span class="badge warn">careful</span>'}
      </div>
      <div class="row-sub">${esc(i.desc)}</div>
      <div class="size-bar"><i style="width:${pct}%"></i></div>
    </div>
    <div style="text-align:right;flex:0 0 96px">
      <div class="row-title">${i.mb >= 1024 ? fmtMB(i.mb) : Math.round(i.mb) + ' MB'}</div>
      <div class="row-sub">${i.files} files</div>
    </div>
  </div>`;
}

function paintCleaner() {
  if (S.view !== 'cleaner') return;
}

/* ── repair ──────────────────────────────────────────────────────────── */
function viewRepair() {
  const sec = section('repair');
  let rows = sec.features;
  if (S.repairFilter !== 'all') rows = rows.filter((f) => (f.depth || '').toLowerCase() === S.repairFilter);
  if (S.repairSearch) {
    const q = S.repairSearch.toLowerCase();
    rows = rows.filter((f) => (f.title + ' ' + f.desc + ' ' + f.num).toLowerCase().includes(q));
  }
  const quick = sec.features.filter((f) => f.depth === 'Quick').length;
  return `
  <div class="view-head">
    <div>
      <h1>Repair &amp; fix</h1>
      <p>${sec.features.length} one-click fixers for the most common Windows errors — quick and deep repairs.</p>
    </div>
    <div class="head-actions">
      <div class="seg">
        ${['all', 'quick', 'deep'].map((k) => `<button data-act="repair-filter" data-filter="${k}"
          class="${S.repairFilter === k ? 'on' : ''}">${cap(k)}${k === 'quick' ? ` · ${quick}` : ''}</button>`).join('')}
      </div>
      <input class="inp" id="repairSearch" placeholder="Search errors…" value="${esc(S.repairSearch)}" style="width:180px">
    </div>
  </div>
  <div class="grid grid-2">
    ${rows.map(featureCard).join('') || '<div class="card"><div class="empty">No fix matches that search.</div></div>'}
  </div>`;
}

/* ── safety ──────────────────────────────────────────────────────────── */
function viewSafety() {
  const s = st();
  const points = S.boot.state.restore_points || [];
  const applied = Object.values(S.flat).filter((f) => f.applied);
  const wl = s.whitelist || [];
  return `
  <div class="view-head">
    <div>
      <h1>Safety &amp; recovery</h1>
      <p>Backups, rollback, the critical-process whitelist and everything Zyoon has changed.</p>
    </div>
    <div class="head-actions">
      <button class="btn" data-act="run" data-id="safe_checks">${icon('shield')} Compatibility check</button>
      <button class="btn btn-danger" data-act="restore-defaults">${icon('refresh')} Restore Windows defaults</button>
    </div>
  </div>

  <div class="grid grid-2">
    <div class="card">
      <div class="card-title">${icon('download')} Backup &amp; restore point</div>
      <div class="card-sub">A System Restore point plus .reg exports of every key Zyoon can touch. Runs automatically
      before the first tweak.</div>
      <div class="flex gap-8 mt-14 wrap">
        <button class="btn btn-sm btn-primary" data-act="run-restore">${icon('download')} Create now</button>
        <span class="badge ${s.restore_point_made ? 'ok' : 'warn'}">${s.restore_point_made ? 'backup exists' : 'no backup yet'}</span>
      </div>
      <div class="hr"></div>
      <div class="section-label" style="margin:0 0 6px">History</div>
      ${points.length ? points.map((p) => `<div class="row">
          <span class="badge ${p.kind === 'restore' ? 'ok' : 'violet'}">${esc(p.kind)}</span>
          <div class="grow"><div class="row-title">${esc(p.name)}</div>
          <div class="row-sub">${new Date(p.ts * 1000).toLocaleString()}</div></div>
        </div>`).join('') : '<div class="empty">No restore points recorded yet.</div>'}
    </div>

    <div class="card">
      <div class="card-title">${icon('key')} Critical process whitelist</div>
      <div class="card-sub">These processes are never trimmed, throttled, paused or closed by any guard.</div>
      <div class="flex gap-6 wrap mt-14">
        ${wl.map((p) => `<span class="badge">${esc(p)}
          <button class="btn btn-ghost btn-sm" style="padding:0 2px;height:auto" data-act="wl-remove" data-p="${esc(p)}">${icon('x')}</button></span>`).join('')}
      </div>
      <div class="flex gap-8 mt-14">
        <input class="inp" id="wlInput" placeholder="process.exe" style="flex:1">
        <button class="btn btn-sm" data-act="wl-add">${icon('plus')} Add</button>
      </div>
    </div>
  </div>

  <div class="section-label">What changed · ${applied.length} tweak(s) applied</div>
  <div class="card">
    ${applied.length ? applied.map((f) => `<div class="row">
      <span class="feat-num">${String(f.num).padStart(2, '0')}</span>
      <div class="grow"><div class="row-title">${esc(f.title)}</div>
        <div class="row-sub">${esc(f.section)} · applied ${ago(f.applied_ts)}</div></div>
      <button class="btn btn-sm" data-act="revert" data-id="${f.id}">${icon('refresh')} Revert</button>
    </div>`).join('') : '<div class="empty">Nothing applied yet — Zyoon has not touched this system.</div>'}
  </div>

  <div class="grid grid-2 mt-14">
    <div class="card">
      <div class="card-title">${icon('shield-check')} Smart safe-guard checks</div>
      <div class="card-sub">OS build, elevation, free space, GPU scheduling support and System Protection are
      verified before anything is applied.</div>
      <div class="flex gap-8 mt-14">
        <button class="btn btn-sm" data-act="run" data-id="safe_checks">${icon('shield')} Run check</button>
        <button class="btn btn-sm btn-ghost" data-act="nav" data-view="logs">${icon('terminal')} View log</button>
      </div>
    </div>
    <div class="card">
      <div class="card-title">${icon('history')} Restore Windows defaults</div>
      <div class="card-sub">Replays every saved original value in reverse: registry, service start types and
      command undo paths. Nothing is left half-applied.</div>
      <div class="flex gap-8 mt-14">
        <button class="btn btn-sm btn-danger" data-act="restore-defaults">${icon('refresh')} Revert everything</button>
      </div>
    </div>
  </div>`;
}

/* ── logs ────────────────────────────────────────────────────────────── */
function viewLogs() {
  const rows = S.logs.filter((e) => S.logFilter === 'all' || e.level === S.logFilter).slice(-300).reverse();
  const counts = S.logs.reduce((a, e) => { a[e.level] = (a[e.level] || 0) + 1; return a; }, {});
  return `
  <div class="view-head">
    <div>
      <h1>Live action &amp; error log</h1>
      <p>Every boost, tweak, guard action and command, with the exact exit code.</p>
    </div>
    <div class="head-actions">
      <div class="seg">
        ${['all', 'ok', 'warn', 'error'].map((k) => `<button data-act="log-filter" data-filter="${k}"
          class="${S.logFilter === k ? 'on' : ''}">${cap(k)}${counts[k] ? ` · ${counts[k]}` : ''}</button>`).join('')}
      </div>
      <button class="btn btn-sm" data-act="log-export">${icon('download')} Export</button>
      <button class="btn btn-sm btn-ghost" data-act="log-clear">${icon('trash')} Clear</button>
    </div>
  </div>
  <div class="card flat" style="padding:8px">
    ${rows.length ? rows.map((e) => `<div class="log-line">
      <span class="t">${esc(e.time)}</span>
      <span class="lv ${esc(e.level)}">${esc(e.level)}</span>
      <span class="m">${esc(e.msg)}</span>
    </div>`).join('') : '<div class="empty">No entries for this filter.</div>'}
  </div>`;
}

/* ══════════════════════════════════════════════════════════════════════
   ACTIONS
   ══════════════════════════════════════════════════════════════════════ */
async function patchSettings(patch) {
  const res = await api('/api/settings', { body: { patch } });
  if (res.settings) {
    S.boot.state.settings = res.settings;
    Object.values(S.flat).forEach((f) => {
      if (f.setting) f.setting_on = !!res.settings[f.setting];
    });
  }
  return res;
}

async function applyFeature(id) {
  const f = F(id);
  if (f && f.danger) {
    const ok = await confirmModal({
      title: f.title, body: esc(f.desc) + '<br><br>This one is harder to undo than the rest. Continue?',
      confirm: 'Apply', danger: true,
    });
    if (!ok) return;
  }
  S.busy.add(id);
  render();
  try {
    const res = await api('/api/feature', { body: { id, action: 'apply' } });
    if (res.job) { openJob(res.job); }
    else if (res.ok) toast(res.message || 'Applied', 'ok');
    else toast(res.error || 'Failed', 'error');
    await refreshBoot();
  } catch (e) {
    toast(e.message, 'error');
  } finally {
    S.busy.delete(id);
    render();
  }
}

async function revertFeature(id) {
  try {
    const res = await api('/api/feature', { body: { id, action: 'revert' } });
    toast(res.message || (res.ok ? 'Reverted' : res.error), res.ok ? 'ok' : 'error');
    await refreshBoot();
  } catch (e) {
    toast(e.message, 'error');
  }
}

async function runTool(id, params = {}) {
  S.busy.add(id);
  render();
  try {
    const res = await api('/api/tool', { body: { id, params } });
    if (res.job) openJob(res.job);
    else toast(res.error || 'Could not start', 'error');
  } catch (e) {
    toast(e.message, 'error');
  } finally {
    S.busy.delete(id);
  }
}

/* ── job drawer ──────────────────────────────────────────────────────── */
function openJob(job) {
  S.job = { ...job, since: job.lines ? job.lines.length : 0 };
  renderDrawer();
  pollJob();
}

function renderDrawer() {
  const root = $('#drawerRoot');
  const j = S.job;
  if (!j) { root.innerHTML = ''; return; }
  const running = j.status === 'running';
  root.innerHTML = `<div class="drawer">
    <div class="drawer-head">
      ${running ? '<span class="spin" style="width:13px;height:13px;border:2px solid rgba(255,255,255,.25);border-top-color:#a78bfa;border-radius:50%;display:inline-block"></span>' : icon(j.status === 'done' ? 'check' : 'alert')}
      <div><div class="t">${esc(j.title)}</div>
        <div class="st">${running ? 'running…' : esc(j.status)} · ${j.elapsed}s</div></div>
      <button class="icon-btn x" data-act="close-job">${icon('x')}</button>
    </div>
    <div class="drawer-body" id="jobBody">
      ${(j.lines || []).map((l) => `<div class="l ${esc(l.level)}"><span class="tm">${l.t}s</span><span class="m">${esc(l.msg)}</span></div>`).join('')}
    </div>
    <div class="drawer-foot">
      <div class="progress"><i style="width:${j.progress || (running ? 6 : 100)}%"></i></div>
      ${j.result && j.result.message ? `<div class="tiny ${j.result.ok ? 'green' : 'red'} mt-8">${esc(j.result.message)}</div>` : ''}
    </div>
  </div>`;
  const body = $('#jobBody');
  if (body) body.scrollTop = body.scrollHeight;
}

async function pollJob() {
  if (!S.job) return;
  try {
    const res = await api(`/api/job?id=${encodeURIComponent(S.job.id)}&since=${S.job.since}`);
    if (!res.ok) { S.job = null; renderDrawer(); return; }
    const j = res.job;
    S.job = { ...j, since: j.line_count, lines: S.job.lines.concat(j.lines || []) };
    renderDrawer();
    if (j.status !== 'running') {
      if (j.result && j.result.message) toast(j.result.message, j.result.ok ? 'ok' : 'error');
      S.job.final = true;
      if (S.view === 'cleaner') scanCleaner(true);
      await refreshBoot();
      return;
    }
    setTimeout(pollJob, 700);
  } catch (e) { /* keep quiet */ }
}

/* ── cleaner ─────────────────────────────────────────────────────────── */
async function scanCleaner(silent = false) {
  if (!silent) toast('Scanning junk…', 'info', 1600);
  try {
    const res = await api('/api/cleaner/scan');
    S.cleaner = res.scan;
    S.boot.disk = res.disk;
    if (!S.sel.size) S.cleaner.items.filter((i) => i.safe).forEach((i) => S.sel.add(i.id));
    if (S.view === 'cleaner') render();
    if (!silent) toast(`Found ${fmtMB(res.scan.total_mb)} reclaimable`, 'ok');
  } catch (e) { toast(e.message, 'error'); }
}

async function runClean() {
  const ids = Array.from(S.sel);
  if (!ids.length) { toast('Select at least one category', 'warn'); return; }
  const risky = ids.filter((id) => ['old', 'hibernate'].includes(id));
  if (risky.length) {
    const ok = await confirmModal({
      title: 'Confirm deep clean',
      body: 'Windows.old and the hibernation file are irreversible. Reclaiming them removes your rollback to the previous Windows build and disables Fast Startup. Continue?',
      confirm: 'Clean anyway', danger: true,
    });
    if (!ok) return;
  }
  try {
    const res = await api('/api/cleaner/clean', { body: { ids } });
    if (res.job) openJob(res.job);
  } catch (e) { toast(e.message, 'error'); }
}

/* ── events ──────────────────────────────────────────────────────────── */
document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) {
    if (!e.target.closest('.search')) $('#searchResults').classList.add('hidden');
    return;
  }
  const act = el.dataset.act;
  const id = el.dataset.id;

  switch (act) {
    case 'nav': nav(el.dataset.view); break;
    case 'apply': applyFeature(id); break;
    case 'revert': revertFeature(id); break;
    case 'run': runTool(id); break;
    case 'toggle': {
      const key = el.dataset.set;
      const next = el.classList.contains('switch')
        ? el.getAttribute('aria-checked') !== 'true'
        : !(st()[key]);
      el.setAttribute('aria-checked', next ? 'true' : 'false');
      await patchSettings({ [key]: next });
      toast(`${key.replace(/_/g, ' ')} ${next ? 'enabled' : 'disabled'}`, next ? 'ok' : 'info', 2200);
      render();
      break;
    }
    case 'toggle-autostart': {
      const on = !(S.boot.state.settings.autostart && S.boot.autostart.installed);
      const res = await api('/api/autostart', { body: { action: on ? 'install' : 'remove' } });
      S.boot.autostart = res.status;
      await patchSettings({ autostart: on });
      toast(res.ok ? (on ? 'Silent auto-start registered' : 'Auto-start removed') : (res.error || 'Failed'),
        res.ok ? 'ok' : 'error');
      await refreshBoot();
      break;
    }
    case 'unlimited': {
      try {
        const res = await api('/api/unlimited', { body: {} });
        if (res.metrics) S.metrics = res.metrics;
        if (S.boot && S.boot.state) S.boot.state.settings.unlimited_boost = !!res.unlimited;
        toast(res.unlimited
          ? 'Unlimited Boost is on — priority and the 0.5 ms timer stay pinned 24/7'
          : 'Unlimited Boost is off', res.unlimited ? 'ok' : 'warn');
        render();
      } catch (err) { toast(err.message, 'error'); }
      break;
    }
    case 'boost': {
      try {
        const res = await api('/api/boost', { body: {} });
        if (res.job) openJob(res.job);
      } catch (err) { toast(err.message, 'error'); }
      break;
    }
    case 'pause': {
      const res = await api('/api/pause', { body: {} });
      toast(res.paused ? 'Guards paused' : 'Guards resumed', res.paused ? 'warn' : 'ok');
      break;
    }
    case 'analyze': {
      nav('safety');
      setTimeout(() => runTool('safe_checks'), 260);
      break;
    }
    case 'apply-all': {
      const secId = el.dataset.section;
      const ids = section(secId).features.filter((f) => (f.kind === 'tweak' || f.kind === 'setting') && !f.applied)
        .map((f) => f.id);
      if (!ids.length) { toast('Everything here is already applied', 'info'); return; }
      const ok = await confirmModal({
        title: 'Apply recommended tweaks',
        body: `${ids.length} tweak(s) in ${esc(section(secId).title)} will be applied. Zyoon saves the original value
               of everything it changes so you can revert in one click.`,
        confirm: 'Apply all',
      });
      if (!ok) return;
      const res = await api('/api/features', { body: { ids } });
      const good = (res.results || []).filter((r) => r.ok).length;
      toast(`${good} of ${ids.length} tweaks applied`, good ? 'ok' : 'error');
      await refreshBoot();
      break;
    }
    case 'boost-core': {
      const ids = ['cpu_unpark', 'hags', 'ultimate_plan', 'mmcss'];
      const res = await api('/api/features', { body: { ids } });
      toast(`${(res.results || []).filter((r) => r.ok).length} core tweaks applied`, 'ok');
      await refreshBoot();
      break;
    }
    case 'autostart-on': {
      const res = await api('/api/autostart', { body: { action: 'install' } });
      S.boot.autostart = res.status;
      await patchSettings({ autostart: true });
      toast(res.ok ? 'Silent auto-start registered' : res.error, res.ok ? 'ok' : 'error');
      await refreshBoot();
      break;
    }
    case 'enable-ram-guard':
      await patchSettings({ ram_guard: true });
      toast('RAM guard armed', 'ok');
      await refreshBoot();
      break;
    case 'enable-timer':
      await api('/api/feature', { body: { id: 'timer_resolution', action: 'apply' } });
      toast('Timer locked at 0.5 ms', 'ok');
      await refreshBoot();
      break;
    case 'nav-cleaner': nav('cleaner'); break;
    case 'run-restore': runTool('safe_restore'); break;
    case 'restore-defaults': {
      const ok = await confirmModal({
        title: 'Restore Windows defaults',
        body: `Every tweak Zyoon applied will be reverted to its saved original value, services return to their
               previous start type and undo commands run in reverse.<br><br>Continue?`,
        confirm: 'Revert everything', danger: true,
      });
      if (!ok) return;
      const res = await api('/api/restore-defaults', { body: {} });
      if (res.job) openJob(res.job);
      break;
    }
    case 'sim-game': {
      const on = !(st().sim_game_running);
      await api('/api/game', { body: { action: 'simulate', on } });
      toast(on ? 'Simulated game launched' : 'Simulated game closed', 'info');
      setTimeout(async () => { await refreshBoot(); }, 2600);
      break;
    }
    case 'add-game': {
      const path = ($('#gamePath') || {}).value || '';
      if (!path.trim()) { toast('Paste the full path to a game .exe', 'warn'); return; }
      const res = await api('/api/games/add', { body: { path } });
      S.boot.games = res.games || S.boot.games;
      toast('Game added to the index', 'ok');
      render();
      break;
    }
    case 'remove-game': {
      const res = await api('/api/games/remove', { body: { path: el.dataset.path } });
      S.boot.games = res.games || S.boot.games;
      render();
      break;
    }
    case 'repair-filter':
      S.repairFilter = el.dataset.filter;
      render();
      break;
    case 'log-filter':
      S.logFilter = el.dataset.filter;
      render();
      break;
    case 'log-export': {
      const a = document.createElement('a');
      a.href = '/api/logs/export';
      a.download = 'zyoon-activity.log';
      a.click();
      break;
    }
    case 'log-clear': {
      await api('/api/logs/clear', { body: {} });
      S.logs = [];
      render();
      break;
    }
    case 'clean-scan': scanCleaner(); break;
    case 'clean-run': runClean(); break;
    case 'clean-toggle': {
      const cid = el.dataset.id;
      if (S.sel.has(cid)) S.sel.delete(cid); else S.sel.add(cid);
      render();
      break;
    }
    case 'hibernate': {
      const mode = el.dataset.mode;
      const ok = await confirmModal({
        title: mode === 'disable' ? 'Disable hibernation' : 'Re-enable hibernation',
        body: mode === 'disable'
          ? 'hiberfil.sys will be deleted, reclaiming 4–15 GB. Fast Startup and hibernate will stop working until you re-enable it.'
          : 'Windows will recreate hiberfil.sys (about 40% of your RAM) and Fast Startup will return.',
        confirm: mode === 'disable' ? 'Disable' : 'Enable', danger: mode === 'disable',
      });
      if (!ok) return;
      const res = await api('/api/tool', { body: { id: 'cl_hibernate', params: { action: mode } } });
      if (res.job) openJob(res.job);
      break;
    }
    case 'dns': {
      S.dnsProfile = el.dataset.profile;
      render();
      break;
    }
    case 'dns-apply': {
      const res = await api('/api/tool', { body: { id: 'net_dns', params: { profile: S.dnsProfile } } });
      if (res.job) openJob(res.job);
      await patchSettings({ dns_profile: S.dnsProfile });
      break;
    }
    case 'flush-net': {
      const res = await api('/api/flush-net', { body: {} });
      if (res.job) openJob(res.job);
      break;
    }
    case 'run-all-updates': {
      const ok = await confirmModal({
        title: 'Update everything',
        body: `Zyoon will run chipset/driver, Defender, Windows Update, runtime and winget passes one after
               another. That can take 20+ minutes and may require a reboot.`,
        confirm: 'Start updating',
      });
      if (!ok) return;
      for (const id of ['upd_defender', 'upd_firmware', 'upd_drivers', 'upd_windows', 'upd_runtimes', 'upd_winget']) {
        const res = await api('/api/tool', { body: { id, params: {} } });
        if (res.job) openJob(res.job);
      }
      break;
    }
    case 'wl-add': {
      const v = ($('#wlInput') || {}).value || '';
      if (!v.trim()) return;
      const list = [...(st().whitelist || []), v.trim().toLowerCase()];
      await patchSettings({ whitelist: list });
      await refreshBoot();
      break;
    }
    case 'wl-remove': {
      const p = el.dataset.p;
      const list = (st().whitelist || []).filter((x) => x !== p);
      await patchSettings({ whitelist: list });
      await refreshBoot();
      break;
    }
    case 'hide-window':
    case 'close-window': {
      await api('/api/window', { body: { action: act === 'hide-window' ? 'minimize' : 'close' } });
      toast('Zyoon keeps running in the tray', 'info');
      if (act === 'close-window') setTimeout(() => { try { window.close(); } catch (err) {} }, 400);
      break;
    }
    case 'close-job':
      S.job = null;
      renderDrawer();
      break;
    case 'open-job':
      if (S.boot.jobs && S.boot.jobs.length) openJob(S.boot.jobs[0]);
      break;
    default: break;
  }
});

/* settings sliders + repair search */
document.addEventListener('input', (e) => {
  const t = e.target;
  if (t.dataset && t.dataset.set && t.dataset.label) {
    const lbl = document.getElementById(t.dataset.label);
    if (lbl) lbl.textContent = t.value + (t.dataset.suffix || (t.dataset.set.startsWith('ram_threshold') || t.dataset.set === 'thermal_limit' || t.dataset.set === 'thermal_restore' ? '%' : ''));
  }
  if (t.id === 'repairSearch') {
    S.repairSearch = t.value;
    clearTimeout(S.searchTimer);
    S.searchTimer = setTimeout(() => {
      const pos = t.selectionStart;
      render();
      const again = $('#repairSearch');
      if (again) { again.focus(); again.setSelectionRange(pos, pos); }
    }, 220);
  }
});

document.addEventListener('change', async (e) => {
  const t = e.target;
  if (t.dataset && t.dataset.set) {
    const val = Number(t.value);
    await patchSettings({ [t.dataset.set]: val });
    toast(`${t.dataset.set.replace(/_/g, ' ')} → ${val}${t.dataset.suffix || ''}`, 'info', 1600);
  }
});

/* search */
const searchInput = () => $('#searchInput');
document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    searchInput().focus();
    searchInput().select();
  }
  if (e.key === 'Escape') {
    $('#searchResults').classList.add('hidden');
    $('#modalRoot').innerHTML = '';
  }
});

document.addEventListener('input', async (e) => {
  if (e.target.id !== 'searchInput') return;
  const q = e.target.value.trim();
  const box = $('#searchResults');
  if (q.length < 2) { box.classList.add('hidden'); return; }
  try {
    const res = await api(`/api/search?q=${encodeURIComponent(q)}`);
    const rows = res.results || [];
    box.innerHTML = rows.length ? rows.map((f) => `<div class="sr" data-act="goto" data-id="${f.id}" data-view="${f.section}">
      <span class="sr-num">${String(f.num).padStart(2, '0')}</span>
      <span class="sr-title">${esc(f.title)}</span>
      <span class="sr-sec">${esc(f.section)}</span></div>`).join('')
      : '<div class="empty">No match</div>';
    box.classList.remove('hidden');
  } catch (err) { /* ignore */ }
});

document.addEventListener('click', (e) => {
  const hit = e.target.closest('[data-act="goto"]');
  if (!hit) return;
  const { id, view } = hit.dataset;
  $('#searchResults').classList.add('hidden');
  nav(view);
  setTimeout(() => {
    const card = document.getElementById(`feat-${id}`);
    if (card) {
      card.scrollIntoView({ block: 'center', behavior: 'smooth' });
      card.style.borderColor = 'rgba(139,92,246,.8)';
      setTimeout(() => { card.style.borderColor = ''; }, 1800);
    }
  }, 180);
});

/* ── polling ─────────────────────────────────────────────────────────── */
async function tick() {
  try {
    const res = await api('/api/metrics');
    S.metrics = res.metrics;
    if (S.boot) S.boot.state.applied_count = res.applied_count;
    paintMetrics();
    if (S.job && S.job.status === 'running') pollJob();
    if (S.view === 'logs') {
      const lg = await api(`/api/logs?since=${S.logCursor}&level=all`);
      if (lg.entries && lg.entries.length) {
        S.logs = S.logs.concat(lg.entries).slice(-500);
        S.logCursor = lg.entries[lg.entries.length - 1].i;
        render();
      }
    } else if (S.logs.length) {
      const lg = await api(`/api/logs?since=${S.logCursor}&level=all`);
      if (lg.entries && lg.entries.length) {
        S.logs = S.logs.concat(lg.entries).slice(-500);
        S.logCursor = lg.entries[lg.entries.length - 1].i;
      }
    }
  } catch (err) { /* backend restarting */ }
  setTimeout(tick, 1400);
}

/* quick css helpers injected for inputs / icon boxes */
const styleTag = document.createElement('style');
styleTag.textContent = `
  svg { fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
  .ico-box { width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center;
    background: #15151d; border: 1px solid var(--line); color: var(--mut); flex: 0 0 auto; }
  .ico-box svg { width: 15px; height: 15px; }
  .inp { height: 32px; border-radius: 9px; border: 1px solid var(--line-2); background: #0f0f15;
    color: var(--txt); padding: 0 11px; font-size: 12.5px; outline: none; }
  .inp:focus { border-color: rgba(139,92,246,.6); box-shadow: 0 0 0 3px rgba(139,92,246,.12); }
  .spark path { transition: d .4s linear; }
`;
document.head.appendChild(styleTag);

boot();
