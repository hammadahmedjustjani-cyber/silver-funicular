#!/usr/bin/env node
/*
 * Zyon Optimizer - smoke test.
 *
 * Parses the real ZyoonOptimizer.hta into a tiny fake DOM, runs ui/app.js
 * inside it and clicks through the whole app (every rail screen, cleanup,
 * booster, diagnosis, benchmark, the ask box and the modal). Catches typos,
 * missing ids, missing translations and broken handlers on any OS - no Windows
 * needed:
 *
 *     node tools/smoke-test.js
 */

'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.dirname(__dirname);
const HTA_FILE = path.join(ROOT, 'app', 'ZyoonOptimizer.hta');
const APP_JS = path.join(ROOT, 'app', 'ui', 'app.js');

const htaSource = fs.readFileSync(HTA_FILE, 'utf8');
const appSource = fs.readFileSync(APP_JS, 'utf8');

const failures = [];
const shellCalls = [];
const clicks = [];

/* ------------------------------------------------------------------ fake dom */
const VOID_TAGS = ['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
    'link', 'meta', 'param', 'source', 'track', 'wbr', 'circle', 'path', 'rect'];

let documentRef = null;

function El(tag, attrs) {
    this.tagName = String(tag || 'div').toUpperCase();
    this.attrs = attrs || {};
    this.className = this.attrs['class'] || '';
    this.id = this.attrs.id || '';
    this.style = {};
    this.children = [];
    this.parentNode = null;
    this.handlers = {};
    this.checked = this.attrs.checked === '' || this.attrs.checked === 'checked';
    this.disabled = false;
    this.scrollTop = 0;
    this.scrollHeight = 100;
    this.scrollLeft = 0;
    this.value = this.attrs.value || '';
    this.placeholder = '';
    this._html = '';
    this._text = '';
}

El.prototype.getAttribute = function (name) {
    if (name === 'class') { return this.className; }
    if (name === 'id') { return this.id; }
    const value = this.attrs[name];
    return value === undefined ? null : String(value);
};
El.prototype.setAttribute = function (name, value) {
    if (name === 'class') { this.className = String(value); return; }
    this.attrs[name] = String(value);
};
El.prototype.appendChild = function (child) {
    child.parentNode = this;
    this.children.push(child);
    return child;
};
El.prototype.removeChild = function (child) {
    const i = this.children.indexOf(child);
    if (i >= 0) { this.children.splice(i, 1); }
    child.parentNode = null;
    return child;
};
Object.defineProperty(El.prototype, 'firstChild', {
    get: function () { return this.children.length ? this.children[0] : null; }
});
Object.defineProperty(El.prototype, 'childNodes', {
    get: function () { return this.children; }
});
Object.defineProperty(El.prototype, 'innerHTML', {
    get: function () { return this._html; },
    set: function (value) {
        this._html = String(value);
        this.children = [];
        if (this._html && this._html.indexOf('<') >= 0) {
            buildTree(this._html, this);
        }
    }
});
Object.defineProperty(El.prototype, 'innerText', {
    get: function () { return this._text; },
    set: function (value) {
        this._text = String(value);
        this.children = [];
        this._html = '';
    }
});
Object.defineProperty(El.prototype, 'textContent', {
    get: function () { return this._text; },
    set: function (value) { this._text = String(value); }
});
El.prototype.addEventListener = function (type, fn) {
    (this.handlers[type] = this.handlers[type] || []).push(fn);
};
El.prototype.attachEvent = function (type, fn) {
    this.addEventListener(String(type).replace(/^on/, ''), fn);
};
El.prototype.fire = function (type, extra) {
    const list = this.handlers[type] || [];
    const ev = Object.assign({ type: type, keyCode: 0, clientX: 0, clientY: 0,
        preventDefault: function () { }, target: this }, extra || {});
    for (const fn of list) { fn.call(this, ev); }
};
El.prototype.click = function () { this.fire('click'); };
El.prototype.focus = function () { this.fire('focus'); };
El.prototype.blur = function () { this.fire('blur'); };
El.prototype.querySelectorAll = function (sel) { return select(this, sel); };
El.prototype.querySelector = function (sel) { return select(this, sel)[0] || null; };
El.prototype.getContext = function () {
    const noop = function () { };
    return {
        fillStyle: '', strokeStyle: '', lineWidth: 1, lineCap: '',
        font: '', globalAlpha: 1, shadowBlur: 0, shadowColor: '',
        clearRect: noop, fillRect: noop, strokeRect: noop,
        beginPath: noop, moveTo: noop, lineTo: noop, arc: noop, ellipse: noop,
        quadraticCurveTo: noop, bezierCurveTo: noop, roundRect: noop,
        closePath: noop, fill: noop, stroke: noop, save: noop, restore: noop,
        translate: noop, rotate: noop, scale: noop, setTransform: noop,
        fillText: noop, strokeText: noop,
        measureText: function () { return { width: 10 }; },
        createLinearGradient: function () { return { addColorStop: noop }; },
        createRadialGradient: function () { return { addColorStop: noop }; }
    };
};

/* ------------------------------------------------------------ html -> tree */
function parseAttributes(text) {
    const attrs = {};
    const re = /([\w:-]+)(?:\s*=\s*("([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g;
    let m;
    while ((m = re.exec(text))) {
        const name = m[1];
        let value = '';
        if (m[3] !== undefined) { value = m[3]; }
        else if (m[4] !== undefined) { value = m[4]; }
        else if (m[5] !== undefined) { value = m[5]; }
        attrs[name] = value;
    }
    return attrs;
}

function buildTree(html, parent) {
    const stack = [parent];
    const re = /<!--[\s\S]*?-->|<![^>]*>|<(\/?)([a-zA-Z][\w:-]*)((?:"[^"]*"|'[^']*'|[^>"'])*?)(\/?)>/g;
    let m;

    while ((m = re.exec(html))) {
        if (!m[2]) { continue; }
        const closing = m[1] === '/';
        const tag = m[2].toLowerCase();
        const rawAttrs = m[3] || '';
        const selfClose = m[4] === '/' || VOID_TAGS.indexOf(tag) >= 0;

        if (closing) {
            for (let i = stack.length - 1; i > 0; i--) {
                if (stack[i].tagName === tag.toUpperCase()) {
                    stack.length = i;
                    break;
                }
            }
            continue;
        }

        const el = new El(tag, parseAttributes(rawAttrs));
        stack[stack.length - 1].appendChild(el);
        if (el.id && documentRef) { documentRef._byId[el.id] = el; }
        if (!selfClose) { stack.push(el); }
    }
}

/* ------------------------------------------------------- selector matching */
function matchSimple(el, part) {
    let rest = part.trim();
    if (!rest) { return false; }

    for (;;) {
        rest = rest.replace(/^\s+/, '');
        if (!rest) { return true; }

        const tagMatch = /^[a-zA-Z][\w-]*/.exec(rest);
        if (tagMatch) {
            if (el.tagName !== tagMatch[0].toUpperCase()) { return false; }
            rest = rest.slice(tagMatch[0].length);
            continue;
        }
        const idMatch = /^#([\w-]+)/.exec(rest);
        if (idMatch) {
            if (el.id !== idMatch[1]) { return false; }
            rest = rest.slice(idMatch[0].length);
            continue;
        }
        const attrMatch = /^\[([\w:-]+)(?:=(?:"([^"]*)"|'([^']*)'))?\]/.exec(rest);
        if (attrMatch) {
            const value = el.getAttribute(attrMatch[1]);
            if (value === null) { return false; }
            const wanted = attrMatch[2] !== undefined ? attrMatch[2] : attrMatch[3];
            if (wanted !== undefined && value !== wanted) { return false; }
            rest = rest.slice(attrMatch[0].length);
            continue;
        }
        const classMatch = /^\.([\w-]+)/.exec(rest);
        if (classMatch) {
            if ((' ' + el.className + ' ').indexOf(' ' + classMatch[1] + ' ') < 0) { return false; }
            rest = rest.slice(classMatch[0].length);
            continue;
        }
        return false;
    }
}

function descendants(root, out) {
    for (const child of root.children) {
        out.push(child);
        descendants(child, out);
    }
    return out;
}

function select(root, selector) {
    const parts = selector.trim().split(/\s+/);
    let pool = [root === documentRef ? documentRef.documentElement : root];

    for (const part of parts) {
        const next = [];
        pool.forEach(function (base) {
            descendants(base, []).forEach(function (el) {
                if (matchSimple(el, part)) { next.push(el); }
            });
        });
        pool = next;
    }
    return pool;
}

/* ------------------------------------------------------------ document/body */
const document = new El('#document', {});
document._byId = {};
document.documentElement = new El('html', {});
document.body = new El('body', {});
document.documentElement.appendChild(document.body);
documentRef = document;

buildTree(htaSource, document.documentElement);

document.getElementById = function (id) { return document._byId[id] || null; };
document.createElement = function (tag) { return new El(tag, {}); };
document.querySelectorAll = function (sel) { return select(document, sel); };
document.querySelector = function (sel) { return select(document, sel)[0] || null; };

/* ------------------------------------------------------------------ shell */
const STATS_JSON = JSON.stringify({
    time: '2026-12-26T01:04:00',
    os: 'Windows 11 Pro',
    build: '22631 / 10.0.22631',
    winVer: '23H2',
    cpu: 'Intel Core i7-4790',
    cores: 4,
    cpuLoad: 12,
    ramTotal: 12884901888,
    ramFree: 3221225472,
    ramUsedPct: 75,
    ramSpeed: 1333,
    ramModules: 2,
    uptimeHours: 6.4,
    admin: true,
    hostname: 'DESKTOP-ZYON',
    user: 'Administrator',
    sysDrive: 'C:',
    powerPlan: 'Balanced',
    hibernate: true,
    telemetryOff: false,
    adIdOff: false,
    visualFx: 0,
    startupCount: 9,
    startup: [
        { name: 'Steam', command: 'C:\\Steam\\steam.exe -silent', location: 'HKCU:\\...\\Run' },
        { name: 'OneDrive', command: 'C:\\OneDrive\\OneDrive.exe /background', location: 'HKCU:\\...\\Run' }
    ],
    gpu: 'NVIDIA GeForce GTX 970',
    mediaType: 'HDD',
    processes: 148,
    services: 96,
    disks: [{ letter: 'C:', total: 500107862016, free: 180107862016, usedPct: 64 }],
    junk: {
        cache: 524288000,
        temp: 120000000,
        logs: 4200000,
        recycle: 250000000,
        browser: 325000000,
        discord: 0,
        steamlogs: 0,
        crash: 12000000,
        oldwindows: 0
    },
    net: {
        name: 'Ethernet', ipv4: '192.168.1.24', gateway: '192.168.1.1',
        dns: '1.1.1.1, 8.8.8.8', link: '1 Gbps'
    }
});

const LIVE_JSON = JSON.stringify({
    time: '2026-12-26T01:04:02',
    cpuLoad: 18, cpu: 'Intel Core i7-4790',
    ramTotal: 12884901888, ramFree: 3221225472, ramUsedPct: 75,
    uptimeHours: 6.4,
    disks: [{ letter: 'C:', total: 500107862016, free: 180107862016, usedPct: 64 }]
});

const DRIVERS_JSON = JSON.stringify({
    time: '2026-12-26T01:10:00',
    wuOk: true,
    items: [
        { name: 'NVIDIA GeForce GTX 970', vendor: 'NVIDIA', class: 'Display',
          version: '31.0.15.3623', date: '2024-06-05', signed: true,
          problem: 0, latest: '32.0.15.6070', status: 'update' },
        { name: 'Realtek High Definition Audio', vendor: 'Realtek', class: 'MEDIA',
          version: '6.0.1.8186', date: '2023-03-01', signed: true,
          problem: 0, latest: '', status: 'ok' },
        { name: 'Intel USB 3.0 Host Controller', vendor: 'Intel', class: 'USB',
          version: '5.0.4.43', date: '2021-01-01', signed: true,
          problem: 28, latest: '', status: 'critical' }
    ]
});

const BOOST_JSON = JSON.stringify({
    on: true, pid: 4321, startedAt: Date.now() - 125000, cycles: 7,
    freed: 734003200, lastRun: Date.now() - 15000,
    ramFree: 5368709120, ramTotal: 12884901888, version: '3.1'
});

const PROGRESS_TEXT = [
    'LOG|action: mock',
    'STEP|temp|run|',
    'STEP|temp|done|500 MB',
    'PCT|50',
    'BENCH|cpu|4820',
    'BENCH|memory|9140',
    'BENCH|writing|486',
    'BENCH|reading|912',
    'BENCH|processes|148',
    'BENCH|score|1152',
    'STEP|dns|done|',
    'TOTAL|524288000',
    'DONE|ok',
    ''
].join('\r\n');

const FILES = {
    'zyon-stats.json': STATS_JSON,
    'zyon-live.json': LIVE_JSON,
    'zyon-booster.json': BOOST_JSON,
    'zyon-drivers.json': DRIVERS_JSON,
    'zyon-progress.txt': PROGRESS_TEXT
};

function mockFileFor(filePath) {
    for (const name in FILES) {
        if (filePath && filePath.indexOf(name) >= 0) { return FILES[name]; }
    }
    return null;
}

const shellMock = {
    Run: function (cmd) { shellCalls.push(cmd); return 0; },
    ExpandEnvironmentStrings: function (s) {
        return s.replace('%TEMP%', 'C:\\Users\\Test\\AppData\\Local\\Temp')
            .replace('%APPDATA%', 'C:\\Users\\Test\\AppData\\Roaming');
    }
};

const fsoMock = {
    FileExists: function (filePath) { return mockFileFor(filePath) !== null; },
    DeleteFile: function () { },
    CreateTextFile: function () {
        return { Write: function () { }, WriteLine: function () { }, Close: function () { } };
    },
    OpenTextFile: function (filePath) {
        const text = mockFileFor(filePath) || '';
        return {
            AtEndOfStream: false,
            ReadAll: function () { return text; },
            Close: function () { }
        };
    }
};

const shellAppMock = {
    ShellExecute: function (file, args) { shellCalls.push('ShellExecute:' + file + ' ' + (args || '')); }
};

/* --------------------------------------------------------------- sandbox */
const sandbox = {
    document: document,
    location: { href: 'file:///C:/Users/Test/AppData/Local/ZyonOptimizer/ZyoonOptimizer.hta' },
    console: console,
    Date: Date, Math: Math, JSON: JSON, Number: Number, String: String,
    parseInt: parseInt, parseFloat: parseFloat, isNaN: isNaN,
    screen: { availWidth: 1920, availHeight: 1080, width: 1920, height: 1080 },
    ActiveXObject: function (name) {
        if (name === 'WScript.Shell') { return shellMock; }
        if (name === 'Scripting.FileSystemObject') { return fsoMock; }
        if (name === 'Shell.Application') { return shellAppMock; }
        if (name === 'ADODB.Stream') {
            let current = null;
            return {
                Type: 0, Charset: '', Open: function () { }, Close: function () { },
                LoadFromFile: function (filePath) { current = mockFileFor(filePath); },
                ReadText: function () {
                    if (current === null) { throw new Error('no file'); }
                    return current;
                }
            };
        }
        throw new Error('unexpected ActiveXObject: ' + name);
    }
};

sandbox.window = sandbox;
sandbox.setTimeout = function (fn, ms) { return setTimeout(fn, ms || 0); };
sandbox.setInterval = function (fn, ms) { return setInterval(fn, ms || 1); };
sandbox.clearInterval = function (id) { clearInterval(id); };
sandbox.clearTimeout = function (id) { clearTimeout(id); };
sandbox.close = function () { };
sandbox.moveTo = function () { };
sandbox.resizeTo = function () { };
sandbox.screenLeft = 120;
sandbox.screenTop = 90;

/* --------------------------------------------------------- i18n coverage */
function checkTranslations() {
    const htmlKeys = new Set();
    const reKey = /data-i18n(?:-ph)?="([^"]+)"/g;
    let m;
    while ((m = reKey.exec(htaSource))) { htmlKeys.add(m[1]); }

    const tKeys = new Set();
    const reT = /\bt\('([^']+)'/g;
    while ((m = reT.exec(appSource))) { tKeys.add(m[1]); }

    const enBlock = appSource.split('en: {')[1].split('\n        },\n        ur: {')[0];
    const urBlock = appSource.split('ur: {')[1].split('\n        }\n    };')[0];
    const keysOf = block => new Set(Array.from(block.matchAll(/'([^']+)':/g), x => x[1]));
    const en = keysOf(enBlock);
    const ur = keysOf(urBlock);

    const missing = [];
    htmlKeys.forEach(k => { if (!en.has(k)) { missing.push('html/en ' + k); } });
    htmlKeys.forEach(k => { if (!ur.has(k)) { missing.push('html/ur ' + k); } });
    tKeys.forEach(k => {
        if (k.endsWith('.')) { return; }
        if (!en.has(k) && !k.startsWith('act.')) { missing.push('js/en ' + k); }
        if (!ur.has(k) && !k.startsWith('act.')) { missing.push('js/ur ' + k); }
    });
    missing.slice(0, 12).forEach(x => failures.push('missing translation: ' + x));
    console.log('  translations      : en=' + en.size + ' ur=' + ur.size +
        ' html keys=' + htmlKeys.size);
}

/* ------------------------------------------------------------------ run */
const context = vm.createContext(sandbox);
vm.runInContext(appSource, context, { filename: 'app.js' });

console.log('SMOKE TEST');
checkTranslations();

if (typeof sandbox.onload !== 'function') {
    failures.push('app.js did not register window.onload');
    report();
} else {
    try {
        sandbox.onload();
    } catch (err) {
        failures.push('boot threw: ' + err.message);
        console.error(err.stack);
    }
    drive();
}

function clickAll(selector) {
    const list = document.querySelectorAll(selector);
    if (!list.length) {
        failures.push('nothing matched ' + selector);
        return;
    }
    list.forEach(function (el) {
        try {
            clicks.push(selector);
            el.fire('click');
        } catch (err) {
            failures.push('click ' + selector + ' threw: ' + err.message);
        }
    });
}

function drive() {
    /* ---------------- home / dial ---------------- */
    setTimeout(function () {
        const value = document.getElementById('healthValue');
        if (!value || !/%$/.test(value.innerText)) {
            failures.push('health dial value was not rendered (' +
                (value ? value.innerText : 'no element') + ')');
        }
        const rows = document.querySelectorAll('#healthRows .hrow');
        if (rows.length !== 5) {
            failures.push('expected 5 health rows, found ' + rows.length);
        }
        const grade = document.getElementById('gradeLetter');
        if (!grade || grade.innerText === '–') {
            failures.push('diagnosis grade was not set');
        }
        const strip = document.getElementById('diagStrip');
        if (!strip || strip.innerText.indexOf('Your PC') < 0) {
            failures.push('diagnosis strip was not filled');
        }
        const cards = document.querySelectorAll('#diagCards .card');
        if (cards.length < 2) {
            failures.push('expected at least 2 diagnosis cards, found ' + cards.length);
        }

        /* ---------------- cleanup ---------------- */
        const items = document.querySelectorAll('.clean-item');
        if (items.length !== 9) {
            failures.push('expected 9 cleanup items, found ' + items.length);
        }
        const total = document.getElementById('cleanTotal');
        if (!total || !/(B|KB|MB|GB)$/.test(total.innerText)) {
            failures.push('cleanup total was not rendered (' +
                (total ? total.innerText : 'no element') + ')');
        }
        const bath = document.querySelectorAll('#cleanSystem .clean-item');
        if (bath.length !== 4) {
            failures.push('expected 4 system cleanup items, found ' + bath.length);
        }

        /* ---------------- booster ---------------- */
        const cycles = document.getElementById('boostCycles');
        if (!cycles || cycles.innerText !== '7') {
            failures.push('booster status was not read (' +
                (cycles ? cycles.innerText : 'no element') + ')');
        }
        const toggle = document.getElementById('btnBoostToggle');
        if (!toggle || toggle.innerText.indexOf('Stop') < 0) {
            failures.push('booster toggle label is wrong (' +
                (toggle ? toggle.innerText : 'no element') + ')');
        }

        /* driver updater */
        const drvRows = document.querySelectorAll('#drvRows .drv-row');
        if (drvRows.length < 3) {
            failures.push('driver rows missing (' + drvRows.length + ')');
        }
        const drvCrit = document.getElementById('drvCritical');
        if (!drvCrit || drvCrit.innerText !== '1') {
            failures.push('driver critical count wrong (' +
                (drvCrit ? drvCrit.innerText : 'no element') + ')');
        }

        /* every rail screen must be reachable */
        clickAll('.rail-item[data-view]');
        clickAll('[data-goto]');

        /* interactions */
        clickAll('#cleanSystem .clean-item');
        clickAll('#btnCleanAll');
        clickAll('[data-cleaninfo]');

        setTimeout(function () {
            const hist = document.querySelectorAll('#historyList .hist-item');
            if (!hist.length) { failures.push('history stayed empty after cleaning'); }

            clickAll('#btnBoostNow');
            clickAll('#btnBoostToggle');

            setTimeout(function () {
                clickAll('#btnAnalyze');

                setTimeout(function () {
                    clickAll('button[data-fix]');
                    clickAll('#modalCancel');

                    clickAll('#btnBench');

                    setTimeout(function () {
                        const score = document.getElementById('benchScore');
                        if (!score || score.innerText === '--') {
                            failures.push('benchmark score was not filled in');
                        }
                        const cells = document.querySelectorAll('#benchGrid .bench-cell');
                        if (cells.length !== 5) {
                            failures.push('expected 5 benchmark cells, found ' + cells.length);
                        }

                        /* ask box */
                        const input = document.getElementById('askInputMain');
                        const top = document.getElementById('askInput');
                        if (input) {
                            input.value = 'boost';
                            input.focus();
                            const results = document.querySelectorAll('#askResults .ask-row[data-ask]');
                            if (!results.length) { failures.push('ask box found nothing for "boost"'); }
                            if (results.length) { results[0].fire('click'); }
                            input.value = '';
                            input.fire('keyup', { keyCode: 0 });
                            input.blur();
                        } else {
                            failures.push('ask box input missing');
                        }
                        if (top) { top.fire('focus'); top.value = 'bench'; top.fire('keyup', { keyCode: 0 }); }

                        /* modal + about + language */
                        clickAll('#btnOptimizeNow');
                        clickAll('#modalOk');

                        setTimeout(function () {
                            clickAll('#railHelp');
                            const lang = document.getElementById('langSwitch');
                            if (!lang) { failures.push('about modal has no language switch'); }
                            if (lang) { lang.fire('click'); }
                            clickAll('#modalCancel');
                            clickAll('#btnDrvScan');
                            clickAll('#btnDrvUpdate');
                            clickAll('#modalOk');
                            clickAll('#railCrown');
                            clickAll('#railSettings');
                            clickAll('#addGame');
                            clickAll('#btnDeepClean');
                            clickAll('#modalCancel');
                            clickAll('#btnClearHistory');
                            clickAll('.rail-item[data-view]');
                            setTimeout(report, 900);
                        }, 600);
                    }, 2000);
                }, 2200);
            }, 1400);
        }, 1200);
    }, 1100);
}

function report() {
    const psCalls = shellCalls.filter(c => c.indexOf('powershell') === 0);
    if (!psCalls.length) { failures.push('no PowerShell command was launched'); }
    if (!psCalls.some(c => c.indexOf('drivers.ps1') >= 0)) {
        failures.push('drivers.ps1 was never launched');
    }
    if (!psCalls.some(c => c.indexOf('booster.ps1') >= 0)) {
        failures.push('booster.ps1 was never launched');
    }

    if (failures.length) {
        console.error('  clicks            : ' + clicks.length);
        console.error('  shell calls       : ' + shellCalls.length);
        console.error('SMOKE TEST FAILED');
        failures.slice(0, 20).forEach(f => console.error('  - ' + f));
        process.exit(1);
    }

    console.log('  clicks fired      : ' + clicks.length);
    console.log('  shell calls       : ' + shellCalls.length);
    console.log('  powershell calls  : ' + psCalls.length);
    const unique = [];
    psCalls.forEach(c => { if (unique.indexOf(c) < 0) { unique.push(c); } });
    unique.slice(0, 3).forEach(c => console.log('  cmd: ' + c.slice(0, 150)));
    console.log('SMOKE TEST OK');
    process.exit(0);
}
