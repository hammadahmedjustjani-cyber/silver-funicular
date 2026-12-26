#!/usr/bin/env node
/*
 * ZYOON Free Optimizer - static smoke test.
 *
 * Runs app/ui/app.js inside a tiny fake browser (no dependencies) so that
 * typos, undefined functions and broken handlers are caught on any OS:
 *
 *     node tools/smoke-test.js
 *
 * It does not test PowerShell or the real HTA host - only the UI script.
 */

'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.dirname(__dirname);
const appJs = path.join(ROOT, 'app', 'ui', 'app.js');
const hta = fs.readFileSync(path.join(ROOT, 'app', 'ZyoonOptimizer.hta'), 'utf8');
const source = fs.readFileSync(appJs, 'utf8');

const failures = [];
const clicks = [];

/* --------------------------------------------------------------- fake DOM */
function El(tag, attrs) {
    this.tagName = (tag || 'div').toUpperCase();
    this.attrs = attrs || {};
    this.className = this.attrs.class || '';
    this.id = this.attrs.id || '';
    this.style = {};
    this.children = [];
    this.parentNode = null;
    this.innerHTML = '';
    this.innerText = '';
    this.checked = this.attrs.checked === true;
    this.disabled = false;
    this.scrollTop = 0;
    this.scrollHeight = 100;
    this.handlers = {};
    this.textContent = '';
}

El.prototype.getAttribute = function (name) {
    if (name === 'class') { return this.className; }
    if (name === 'id') { return this.id; }
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
};
El.prototype.setAttribute = function (name, value) {
    if (name === 'class') { this.className = String(value); return; }
    this.attrs[name] = String(value);
};
El.prototype.appendChild = function (child) { child.parentNode = this; this.children.push(child); return child; };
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
El.prototype.addEventListener = function (type, fn) {
    (this.handlers[type] = this.handlers[type] || []).push(fn);
};
El.prototype.attachEvent = function (type, fn) {
    this.addEventListener(type.replace(/^on/, ''), fn);
};
El.prototype.querySelectorAll = function (sel) { return select(this, sel); };
El.prototype.querySelector = function (sel) { return select(this, sel)[0] || null; };
El.prototype.fire = function (type) {
    const list = this.handlers[type] || [];
    for (const fn of list) { fn.call(this, { type: type, keyCode: 0 }); }
};

/* ------------------------------------------------------- tiny selector kit */
function matchSimple(el, part) {
    let rest = part.trim();
    if (!rest) { return false; }

    const tagMatch = /^[a-zA-Z][a-zA-Z0-9]*/.exec(rest);
    if (tagMatch) {
        if (el.tagName !== tagMatch[0].toUpperCase()) { return false; }
        rest = rest.slice(tagMatch[0].length);
    }
    const idMatch = /^#([\w-]+)/.exec(rest);
    if (idMatch) {
        if (el.id !== idMatch[1]) { return false; }
        rest = rest.slice(idMatch[0].length);
    }
    const attrMatch = /^\[([\w-]+)(?:="([^"]*)")?\]/.exec(rest);
    if (attrMatch) {
        const value = el.getAttribute(attrMatch[1]);
        if (value === null) { return false; }
        if (attrMatch[2] !== undefined && value !== attrMatch[2]) { return false; }
        rest = rest.slice(attrMatch[0].length);
    }
    const classMatch = /^\.([\w-]+)/.exec(rest);
    if (classMatch) {
        if ((' ' + el.className + ' ').indexOf(' ' + classMatch[1] + ' ') < 0) { return false; }
        rest = rest.slice(classMatch[0].length);
    }
    return rest.length === 0 || rest.charAt(0) === ' ';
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
    let pool = [root === document ? document.documentElement : root];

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

/* ------------------------------------------------------------- fake document */
const document = new El('#document');
document.documentElement = new El('html');
document.documentElement.parentNode = null;
document.body = new El('body');
document.documentElement.appendChild(document.body);

const registry = {};

function node(tag, attrs, parent) {
    const el = new El(tag, attrs);
    if (attrs && attrs.id) { registry[attrs.id] = el; }
    if (parent) { parent.appendChild(el); }
    return el;
}

document.getElementById = function (id) { return registry[id] || null; };
document.createElement = function (tag) { return new El(tag, {}); };
document.querySelectorAll = function (sel) { return select(document, sel); };
document.querySelector = function (sel) { return select(document, sel)[0] || null; };

/* ---- build just enough of the real markup to exercise the script ---- */
const root = node('div', { id: 'app' }, document.body);
const sidebar = node('aside', { id: 'sidebar' }, root);
node('span', { 'data-icon': 'gauge' }, sidebar);
node('div', { 'data-i18n': 'brand.sub' }, sidebar);

const nav = node('nav', { id: 'nav' }, sidebar);
['overview', 'clean', 'boost', 'tweaks', 'repair', 'about'].forEach(function (page) {
    node('div', { class: 'nav-item', 'data-page': page, 'data-i18n': 'nav.' + page }, nav);
});

const langWrap = node('div', { class: 'lang-switch' }, sidebar);
node('div', { class: 'lang active', 'data-lang': 'en' }, langWrap);
node('div', { class: 'lang', 'data-lang': 'ur' }, langWrap);
node('div', { id: 'adminChip' }, sidebar);
node('span', { id: 'adminText', 'data-i18n': 'chip.adminOn' }, sidebar);

const main = node('main', { id: 'main' }, root);
node('h1', { id: 'pageTitle' }, main);
node('div', { id: 'pageSub' }, main);
const pages = node('div', { id: 'pages' }, main);

const overview = node('section', { class: 'page active', id: 'page-overview' }, pages);
['ringFg', 'ringValue', 'ringUnit', 'ringLabel', 'pillJunk', 'pillRam', 'pillStartup',
    'boostBar', 'boostStatus', 'valCpu', 'valRam', 'valDisk', 'barCpu', 'barRam',
    'barDisk', 'spark', 'liveNote', 'kvOs', 'kvCpu', 'kvRam', 'kvDisk', 'kvUptime',
    'kvPower'].forEach(function (id) { node('div', { id: id }, overview); });
node('button', { id: 'btnBoost' }, overview);
node('ul', { id: 'boostSteps' }, overview);
node('canvas', { id: 'spark' }, overview);

const clean = node('section', { class: 'page', id: 'page-clean' }, pages);
const cleanList = node('div', { id: 'cleanList' }, clean);
['temp', 'temp-win', 'updates', 'delivery', 'thumbs', 'recycle', 'dumps', 'inetcache', 'prefetch']
    .forEach(function (key) {
        node('input', { class: 'cb', 'data-clean': key, checked: true }, cleanList);
    });
['sizeTemp', 'sizeTempWin', 'sizeUpdates', 'sizeDelivery', 'sizeThumbs', 'sizeRecycle',
    'sizeDumps', 'sizeInetcache', 'sizePrefetch', 'cleanBar', 'cleanStatus', 'cleanSize']
    .forEach(function (id) { node('div', { id: id }, clean); });
node('button', { id: 'btnClean' }, clean);
node('button', { id: 'btnScan' }, clean);

const boost = node('section', { class: 'page', id: 'page-boost' }, pages);
['ramFree', 'startupCount', 'boostLog', 'boostStatus'].forEach(function (id) {
    node('div', { id: id }, boost);
});
const seg = node('div', { id: 'powerSeg' }, boost);
node('div', { class: 'seg', 'data-plan': 'balanced' }, seg);
node('div', { class: 'seg', 'data-plan': 'high' }, seg);
node('button', { 'data-action': 'ramtrim', 'data-arg': '' }, boost);
node('button', { 'data-action': 'dnsflush', 'data-arg': '' }, boost);
node('button', { 'data-action': 'repair', 'data-arg': 'both' }, boost);
node('button', { 'data-action': 'diskopt', 'data-arg': '' }, boost);
node('button', { id: 'btnStartupTask' }, boost);
node('button', { id: 'btnStartupFolder' }, boost);

const tweaks = node('section', { class: 'page', id: 'page-tweaks' }, pages);
node('span', { class: 'switch', id: 'swTelemetry' }, tweaks);
node('span', { class: 'switch', id: 'swHibernate' }, tweaks);
node('span', { class: 'switch', id: 'swVisualFx' }, tweaks);
node('button', { id: 'btnTweaksRefresh' }, tweaks);
node('div', { id: 'tweaksStatus' }, tweaks);

const repair = node('section', { class: 'page', id: 'page-repair' }, pages);
node('div', { id: 'repairLog' }, repair);

const about = node('section', { class: 'page', id: 'page-about' }, pages);
['kvVersion', 'kvMode', 'kvHost'].forEach(function (id) { node('div', { id: id }, about); });
node('button', { id: 'btnAboutFolder' }, about);
node('button', { id: 'btnAboutGithub' }, about);
node('button', { id: 'btnUninstall' }, about);

node('div', { id: 'toasts' }, document.body);
const modal = node('div', { class: 'modal hidden', id: 'modal' }, document.body);
node('h3', { id: 'modalTitle' }, modal);
node('p', { id: 'modalBody' }, modal);
node('button', { id: 'modalCancel' }, modal);
node('button', { id: 'modalOk' }, modal);

['btnRefresh', 'btnFolder'].forEach(function (id) { node('button', { id: id }, main); });

/* -------------------------------------------------------------- fake shell */
function stream() {
    return {
        Type: 0, Charset: '', Open: function () { }, Close: function () { },
        LoadFromFile: function () { throw new Error('no file'); },
        ReadText: function () { return ''; }
    };
}

const shellMock = {
    Run: function (cmd, style, wait) {
        shellCalls.push(cmd);
        return wait ? 0 : 0;
    },
    ExpandEnvironmentStrings: function (s) {
        return s.replace('%TEMP%', 'C:\\Users\\Test\\AppData\\Local\\Temp')
            .replace('%APPDATA%', 'C:\\Users\\Test\\AppData\\Roaming');
    }
};

const fsoMock = {
    FileExists: function () { return false; },
    DeleteFile: function () { },
    CreateTextFile: function () {
        return { WriteLine: function () { }, Close: function () { } };
    },
    OpenTextFile: function () {
        return { AtEndOfStream: true, ReadAll: function () { return ''; }, Close: function () { } };
    }
};

const shellAppMock = {
    ShellExecute: function (file, args, dir, verb, show) {
        shellCalls.push('ShellExecute:' + file + ' ' + args);
    }
};

const shellCalls = [];

/* ----------------------------------------------------------------- context */
const sandbox = {
    document: document,
    window: null,
    location: { href: 'file:///C:/Users/Test/AppData/Local/ZyoonOptimizer/ZyoonOptimizer.hta' },
    navigator: { userAgent: 'MSIE 11' },
    console: console,
    Date: Date,
    Math: Math,
    JSON: JSON,
    Number: Number,
    String: String,
    parseInt: parseInt,
    isNaN: isNaN,
    ActiveXObject: function (name) {
        if (name === 'WScript.Shell') { return shellMock; }
        if (name === 'Scripting.FileSystemObject') { return fsoMock; }
        if (name === 'Shell.Application') { return shellAppMock; }
        if (name === 'ADODB.Stream') { return stream(); }
        throw new Error('unexpected ActiveXObject: ' + name);
    }
};

sandbox.window = sandbox;
sandbox.setTimeout = function (fn, ms) { return setTimeout(fn, 0); };
sandbox.setInterval = function (fn, ms) { return setInterval(fn, 1); };
sandbox.clearInterval = function (id) { clearInterval(id); };
sandbox.clearTimeout = function (id) { clearTimeout(id); };
sandbox.close = function () { };
sandbox.alert = function () { };
sandbox.onerror = null;

const context = vm.createContext(sandbox);
vm.runInContext(source, context, { filename: 'app.js' });

if (typeof sandbox.onload !== 'function') {
    failures.push('app.js did not register window.onload');
} else {
    try {
        sandbox.onload();
    } catch (err) {
        failures.push('boot threw: ' + err.message);
    }
}

/* ------------------------------------------------------------- click sweep */
const clickable = [
    '#btnBoost', '#btnClean', '#btnScan', '#btnRefresh', '#btnFolder', '#modalOk',
    '#modalCancel', '#btnTweaksRefresh', '#btnAboutFolder', '#btnAboutGithub',
    '#btnStartupTask', '#btnStartupFolder', '#swTelemetry', '#swHibernate', '#swVisualFx',
    '#powerSeg .seg', '[data-action]', '.nav-item', '.lang-switch .lang'
];

clickable.forEach(function (sel) {
    let list = [];
    try { list = document.querySelectorAll(sel); } catch (err) { failures.push(sel + ': ' + err.message); }
    if (!list.length) { failures.push('nothing matched ' + sel); return; }
    list.forEach(function (el) {
        try {
            clicks.push(sel);
            el.fire('click');
        } catch (err) {
            failures.push('click ' + sel + ' threw: ' + err.message);
        }
    });
});

/* let the polling timers spin a little, then judge */
setTimeout(function () {
    if (!shellCalls.length) {
        failures.push('no PowerShell/WScript calls were made');
    }
    const psCalls = shellCalls.filter(function (c) { return c.indexOf('powershell') === 0; });
    if (!psCalls.length) {
        failures.push('no PowerShell command was launched');
    }

    if (failures.length) {
        console.error('SMOKE TEST FAILED');
        failures.forEach(function (f) { console.error('  - ' + f); });
        process.exit(1);
    }
    console.log('SMOKE TEST OK');
    console.log('  clicks fired      : ' + clicks.length);
    console.log('  shell calls       : ' + shellCalls.length);
    console.log('  powershell calls  : ' + psCalls.length);
    const unique = [];
    psCalls.forEach(function (c) { if (unique.indexOf(c) < 0) { unique.push(c); } });
    unique.slice(0, 4).forEach(function (c) { console.log('  cmd: ' + c); });
    process.exit(0);
}, 1200);
