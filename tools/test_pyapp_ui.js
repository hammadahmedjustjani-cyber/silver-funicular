#!/usr/bin/env node
/*
 * Headless check for pyapp/web/app.js (the canvas + UI logic).
 *
 *     node tools/test_pyapp_ui.js
 *
 * There is no browser in this sandbox, so the page is simulated: a tiny DOM
 * (ids taken from index.html), a no-op canvas context and a virtual clock that
 * drives requestAnimationFrame. The scan state machine, the counter, the badge
 * order, view switching and the booster pill are all asserted.
 */

'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..');
const APP = path.join(ROOT, 'pyapp', 'web');
const html = fs.readFileSync(path.join(APP, 'index.html'), 'utf8');
const code = fs.readFileSync(path.join(APP, 'app.js'), 'utf8');

let failures = 0;
const check = (label, condition, extra) => {
    if (condition) {
        console.log('  ok   ' + label);
    } else {
        failures++;
        console.log('  FAIL ' + label + (extra ? '  (' + extra + ')' : ''));
    }
};

/* ------------------------------------------------------------------ clock */
let now = 0;
let timers = [];
let timerId = 1;
let rafQueue = [];
let canvasCalls = 0;

function addTimer(fn, delay, interval) {
    const id = timerId++;
    timers.push({ id, fn, at: now + (delay || 0), every: interval ? Math.max(16, interval) : 0 });
    return id;
}

async function advance(ms) {
    const end = now + ms;
    while (now < end) {
        now += 16;
        timers.filter((t) => t.at <= now).forEach((t) => {
            if (t.every) { t.at = now + t.every; }
        });
        const due = timers.filter((t) => t.at <= now && !t.every);
        timers = timers.filter((t) => t.every || t.at > now);
        due.forEach((t) => { try { t.fn(); } catch (err) { failures++; console.log('  timer threw: ' + err.message); } });

        const frame = rafQueue;
        rafQueue = [];
        frame.forEach((cb) => { try { cb(now); } catch (err) { failures++; console.log('  raf threw: ' + err.message); } });

        await Promise.resolve();
        await Promise.resolve();
    }
}

/* -------------------------------------------------------------------- dom */
class ClassList {
    constructor(initial) { this.set = new Set(initial || []); }
    add(c) { this.set.add(c); }
    remove(c) { this.set.delete(c); }
    contains(c) { return this.set.has(c); }
    toggle(c, on) {
        const next = on === undefined ? !this.set.has(c) : !!on;
        if (next) { this.set.add(c); } else { this.set.delete(c); }
        return next;
    }
}

class El {
    constructor(id, classes) {
        this.id = id || '';
        this.dataset = {};
        this.classList = new ClassList(classes);
        this.style = {};
        this.children = [];
        this.childNodes = this.children;
        this.handlers = {};
        this.attrs = {};
        this.disabled = false;
        this.scrollTop = 0;
        this.scrollHeight = 0;
        this._text = '';
        this._html = '';
    }

    get textContent() { return this._text; }
    set textContent(value) { this._text = String(value); }
    get innerHTML() { return this._html; }
    set innerHTML(value) { this._html = String(value); }

    addEventListener(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); }
    removeEventListener() { }
    setAttribute(key, value) { this.attrs[key] = String(value); }
    getAttribute(key) { return this.attrs[key]; }
    appendChild(child) { this.children.push(child); return child; }
    removeChild(child) {
        const index = this.children.indexOf(child);
        if (index >= 0) { this.children.splice(index, 1); }
        return child;
    }
    closest() { return null; }
    querySelectorAll() { return []; }
    getBoundingClientRect() { return { width: 300, height: 300, left: 0, top: 0 }; }
    getContext() { return makeCtx(); }

    fire(type, event) {
        (this.handlers[type] || []).forEach((fn) => fn(event || { target: this, screenX: 0, screenY: 0 }));
    }
}

function makeCtx() {
    const target = {};
    return new Proxy(target, {
        get(obj, prop) {
            if (prop in obj) { return obj[prop]; }
            return function () { canvasCalls++; return undefined; };
        },
        set(obj, prop, value) { obj[prop] = value; return true; }
    });
}

const ids = {};
for (const match of html.matchAll(/id="([A-Za-z0-9_-]+)"/g)) {
    ids[match[1]] = new El(match[1]);
}

/* class lists that app.js queries */
const views = ['view-smart', 'view-drivers', 'view-booster'].map((id) => ids[id]);
views.forEach((view, index) => { if (index === 0) { view.classList.add('active'); } });

const tabs = ['smart', 'drivers', 'booster'].map((name) => {
    const el = new El('tab-' + name, ['tab']);
    el.dataset.view = name;
    return el;
});
const rails = ['smart', 'drivers', 'booster'].map((name) => {
    const el = new El('rail-' + name, ['rail']);
    el.dataset.view = name;
    return el;
});

const checkRows = ['System', 'Processor', 'Memory', 'Storage', 'Graphics card', 'Processes'].map((name) => {
    const el = new El('check-' + name, ['check-row']);
    el.dataset.area = name;
    return el;
});

const created = [];
const document = {
    getElementById(id) { return ids[id] || (ids[id] = new El(id)); },
    querySelectorAll(selector) {
        if (selector === '.view') { return views; }
        if (selector === '.tab') { return tabs; }
        if (selector === '.rail') { return rails.concat([ids.railQuit]); }
        if (selector === '.rail[data-view]') { return rails; }
        if (selector === '#checkList .check-row') { return checkRows; }
        return [];
    },
    createElement() { const el = new El(''); created.push(el); return el; },
    addEventListener() { }
};

const windowStub = {
    devicePixelRatio: 1,
    addEventListener(type, fn) { (windowStub.handlers[type] = windowStub.handlers[type] || []).push(fn); },
    handlers: {},
    setTimeout: (fn, ms) => addTimer(fn, ms, 0),
    clearTimeout: () => { },
    setInterval: (fn, ms) => addTimer(fn, ms, ms),
    clearInterval: () => { }
};

const sandbox = {
    window: windowStub,
    document,
    console,
    Math,
    Date,
    JSON,
    Number,
    String,
    Array,
    Object,
    parseInt,
    parseFloat,
    isNaN,
    Promise,
    performance: { now: () => now },
    requestAnimationFrame: (cb) => { rafQueue.push(cb); return rafQueue.length; },
    setTimeout: windowStub.setTimeout,
    setInterval: windowStub.setInterval,
    clearTimeout: windowStub.clearTimeout,
    clearInterval: windowStub.clearInterval
};
sandbox.window.document = document;
sandbox.window.performance = sandbox.performance;
sandbox.window.requestAnimationFrame = sandbox.requestAnimationFrame;

vm.createContext(sandbox);

(async () => {
    console.log('PYAPP UI TEST');
    vm.runInContext(code, sandbox, { filename: 'app.js' });

    await advance(400);            /* boot() runs on a 60 ms timer + await chain */
    check('boot read the hardware specs', ids.specCpu.textContent === 'Intel Core i7-4790', ids.specCpu.textContent);
    check('idle caption is 0%', ids.scanPercent.textContent === '0%', ids.scanPercent.textContent);
    check('idle pill is SMART OPTIMIZATION', ids.smartPill.textContent === 'SMART OPTIMIZATION', ids.smartPill.textContent);
    check('canvas is drawing', canvasCalls > 50, String(canvasCalls));

    /* ---- scan ---- */
    ids.btnAnalyze.fire('click');
    await advance(1200);
    const mid = parseInt(ids.scanPercent.textContent, 10);
    check('counter is climbing mid-scan', mid > 5 && mid < 100, ids.scanPercent.textContent);
    check('areas line updates', /of 6 areas checked/.test(ids.scanAreas.textContent), ids.scanAreas.textContent);
    check('header switched to analysis', ids.smartTitle.textContent === 'Analyzing your PC', ids.smartTitle.textContent);
    check('button disabled while scanning', ids.btnAnalyze.disabled === true);

    await advance(4200);
    check('counter reached 100%', ids.scanPercent.textContent === '100%', ids.scanPercent.textContent);
    check('6 of 6 areas checked', ids.scanAreas.textContent === '6 of 6 areas checked', ids.scanAreas.textContent);
    check('all six tick rows are done', checkRows.every((row) => row.classList.contains('done')));
    check('button enabled again', ids.btnAnalyze.disabled === false);
    check('specs still filled', ids.specRam.textContent.indexOf('GB') > 0, ids.specRam.textContent);

    await advance(3600);
    check('returns to idle after the result', ids.scanPercent.textContent === '0%', ids.scanPercent.textContent);
    check('pill back to SMART OPTIMIZATION', ids.smartPill.textContent === 'SMART OPTIMIZATION', ids.smartPill.textContent);
    check('ticks cleared', checkRows.every((row) => !row.classList.contains('done')));

    /* ---- views ---- */
    tabs[1].fire('click');
    await advance(200);
    check('driver view is active', views[1].classList.contains('active') && !views[0].classList.contains('active'));
    check('driver table shows the empty state', /No driver scan yet/.test(ids.drvRows.innerHTML));
    check('driver console logs a scan line', ids.drvConsole.children.length >= 1, String(ids.drvConsole.children.length));

    tabs[2].fire('click');
    check('booster view is active', views[2].classList.contains('active'));

    /* ---- booster ---- */
    await ids.boostSwitch.fire('click');
    await advance(1200);
    check('pill shows UNLIMITED ON', ids.boostPillText.textContent === 'Booster: UNLIMITED ON', ids.boostPillText.textContent);
    check('pill is lit', ids.boostPill.classList.contains('on'));
    check('switch flipped on', ids.boostSwitch.classList.contains('on'));
    check('timer is counting up', /^00:00:0[0-9]$/.test(ids.boostTimer.textContent), ids.boostTimer.textContent);
    check('power plan reported', ids.boostPlan.textContent === 'Ultimate Performance', ids.boostPlan.textContent);

    console.log(failures ? 'PYAPP UI TEST FAILED' : 'PYAPP UI TEST OK');
    process.exit(failures ? 1 : 0);
})();
