/* ==========================================================================
   Zyon Optimizer 3 - app.js
   Runs inside the HTA (MSHTML / IE11): plain ES5, no build step, no frameworks.
   Creator: Hammad.  Free for everyone.
   ========================================================================== */

(function () {
    'use strict';

    /* ------------------------------------------------------------ host objects */
    var sh = new ActiveXObject('WScript.Shell');
    var fso = new ActiveXObject('Scripting.FileSystemObject');
    var shellApp = new ActiveXObject('Shell.Application');

    var APP_VERSION = '3.0.0';
    var CREATOR = 'Hammad';
    var REPO_URL = 'https://github.com/hammadahmedjustjani-cyber/silver-funicular';

    function htaPath() {
        var raw = decodeURI(window.location.href);
        raw = raw.replace(/^file:\/{2,3}/i, '');
        return raw.replace(/\//g, '\\');
    }

    var HTA_FILE = htaPath();
    var APP_DIR = HTA_FILE.substring(0, HTA_FILE.lastIndexOf('\\'));
    var LIB_DIR = APP_DIR + '\\lib';
    var TMP_DIR = sh.ExpandEnvironmentStrings('%TEMP%');
    var PROGRESS_FILE = TMP_DIR + '\\zyon-progress.txt';
    var STATS_FILE = TMP_DIR + '\\zyon-stats.json';
    var LIVE_FILE = TMP_DIR + '\\zyon-live.json';
    var SETTINGS_FILE = APP_DIR + '\\zyon-settings.ini';
    var HISTORY_FILE = APP_DIR + '\\zyon-history.txt';
    var BENCH_FILE = APP_DIR + '\\zyon-benchmark.txt';

    var state = {
        lang: 'en',
        admin: false,
        view: 'mypc',
        stage: 'landing',
        stats: null,
        live: null,
        busy: false,
        statsBusy: false,
        statsPending: false,
        liveBusy: false,
        cpuHistory: [],
        history: [],
        findings: [],
        cleaner: {},
        askMatches: [],
        bench: null,
        benchValues: []
    };

    /* ------------------------------------------------------------ icons */
    var ICONS = {
        spark: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>',
        home: '<path d="M4 10.5L12 4l8 6.5V20a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"/>',
        gauge: '<path d="M12 13.5l4-4"/><path d="M3.8 18a9 9 0 1 1 16.4 0"/>',
        chart: '<path d="M4 19.5h16"/><path d="M6.5 16V9"/><path d="M11 16V5.5"/><path d="M15.5 16v-5"/><path d="M20 16v-9"/>',
        wifi: '<path d="M4 9a13 13 0 0 1 16 0"/><path d="M7 12.5a8.5 8.5 0 0 1 10 0"/><path d="M10 16a4 4 0 0 1 4 0"/><circle cx="12" cy="19.4" r="0.9"/>',
        shield: '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
        sliders: '<path d="M4 7h6"/><path d="M15 7h5"/><circle cx="12.5" cy="7" r="2"/><path d="M4 17h5"/><path d="M14 17h6"/><circle cx="11.5" cy="17" r="2"/>',
        history: '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3 4v5h5"/><path d="M12 8v4.4l3 1.8"/>',
        crown: '<path d="M3 17l1.6-9 4.7 4L12 6l2.7 6 4.7-4L21 17z"/><path d="M3 20h18"/>',
        gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5l1.4 2.2 2.6-.6 1 2.5 2.6.9-.6 2.6 1.8 1.9-1.8 1.9.6 2.6-2.6.9-1 2.5-2.6-.6L12 21.5l-1.4-2.2-2.6.6-1-2.5-2.6-.9.6-2.6L3.2 12 5 10.1l-.6-2.6 2.6-.9 1-2.5 2.6.6z"/>',
        bolt: '<path d="M13 2L4.5 13.5H11l-1 8.5 8.5-11.5H12z"/>',
        monitor: '<rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M8.5 20h7"/><path d="M12 16.5V20"/>',
        refresh: '<path d="M20.5 4.5v5.5H15"/><path d="M3.5 19.5V14H9"/><path d="M4.6 9A8 8 0 0 1 17.4 6l3.1 3"/><path d="M19.4 15A8 8 0 0 1 6.6 18l-3.1-3"/>',
        target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.6"/>',
        undo: '<path d="M4 9h9a5.5 5.5 0 1 1 0 11H8"/><path d="M7.5 4.5L3.5 9l4 4.5"/>',
        clock: '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.4V12l3.2 2"/>',
        arrow: '<path d="M4 12h15"/><path d="M13.5 6.5L20 12l-6.5 5.5"/>',
        check: '<path d="M4.5 12.5l5 5L20 7"/>',
        close: '<path d="M6 6l12 12"/><path d="M18 6L6 18"/>',
        minimize: '<path d="M5 12h14"/>',
        cpu: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/><rect x="9.8" y="9.8" width="4.4" height="4.4" rx="1"/><path d="M10 3v3.5"/><path d="M14 3v3.5"/><path d="M10 17.5V21"/><path d="M14 17.5V21"/><path d="M3 10h3.5"/><path d="M3 14h3.5"/><path d="M17.5 10H21"/><path d="M17.5 14H21"/>',
        ram: '<rect x="2.5" y="8" width="19" height="8" rx="2"/><path d="M6.5 16v3"/><path d="M12 16v3"/><path d="M17.5 16v3"/><path d="M6.5 11h3"/>',
        disk: '<circle cx="12" cy="12" r="8.6"/><circle cx="12" cy="12" r="2.4"/><path d="M14.6 14.6L19 19"/>',
        gpu: '<rect x="2.5" y="6.5" width="19" height="11" rx="2"/><circle cx="9" cy="12" r="2.3"/><path d="M15 10.5h3.5"/><path d="M15 13.5h3.5"/>',
        windows: '<rect x="3.5" y="3.5" width="7" height="7" rx="1"/><rect x="13.5" y="3.5" width="7" height="7" rx="1"/><rect x="3.5" y="13.5" width="7" height="7" rx="1"/><rect x="13.5" y="13.5" width="7" height="7" rx="1"/>',
        process: '<circle cx="6" cy="6" r="2.4"/><circle cx="18" cy="6" r="2.4"/><circle cx="12" cy="18" r="2.4"/><path d="M8.4 6h7.2"/><path d="M7.4 8.2L11 15.8"/><path d="M16.6 8.2L13 15.8"/>',
        broom: '<path d="M20 4l-9 9"/><path d="M16 8l2 2"/><path d="M11 12l5 5-6 4-4-9z"/>',
        trash: '<path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 12.5h9L17.5 7"/><path d="M10.5 10.5v6"/><path d="M13.5 10.5v6"/>',
        download: '<path d="M12 4v10"/><path d="M8 11l4 4 4-4"/><path d="M4 18.5h16"/>',
        cloud: '<path d="M7 18a4 4 0 0 1-.5-7.97A5 5 0 0 1 16 9.5a3.5 3.5 0 0 1 1 6.9z"/>',
        image: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="10" r="1.5"/><path d="M21 16l-5-5-9 8"/>',
        alert: '<path d="M12 3.2l9 16.6H3z"/><path d="M12 9.5v4.6"/><circle cx="12" cy="17" r="0.9"/>',
        globe: '<circle cx="12" cy="12" r="8.6"/><path d="M3.4 12h17.2"/><path d="M12 3.4c4 4 4 13.2 0 17.2"/><path d="M12 3.4c-4 4-4 13.2 0 17.2"/>',
        zap: '<path d="M13 2.5L5.5 13H11l-1 8.5L18.5 11H13z"/>',
        list: '<path d="M8.5 6.5h12"/><path d="M8.5 12h12"/><path d="M8.5 17.5h12"/><circle cx="4.4" cy="6.5" r="1"/><circle cx="4.4" cy="12" r="1"/><circle cx="4.4" cy="17.5" r="1"/>',
        terminal: '<rect x="3" y="4.5" width="18" height="15" rx="2"/><path d="M7.5 9.5l3 2.8-3 2.8"/><path d="M13 15.2h4"/>',
        eye: '<path d="M2.5 12S6 6.5 12 6.5 21.5 12 21.5 12 18 17.5 12 17.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.6"/>',
        moon: '<path d="M20 14.5A8.6 8.6 0 0 1 9.5 4a8.4 8.4 0 1 0 10.5 10.5z"/>',
        rocket: '<path d="M5 15c-1 3-1 5-1 5s2 0 5-1"/><path d="M14 4c4 0 6 2 6 6-2 5-6 9-9 10l-3-3c1-3 5-7 10-9z"/><circle cx="15" cy="9" r="1.4"/>',
        folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
        info: '<circle cx="12" cy="12" r="8.6"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r="0.9"/>',
        search: '<circle cx="11" cy="11" r="6.5"/><path d="M15.8 15.8L21 21"/>',
        power: '<path d="M12 3v8"/><path d="M6.6 6.4a8 8 0 1 0 10.8 0"/>'
    };

    function iconSvg(name, size) {
        var body = ICONS[name] || ICONS.info;
        var s = size || 18;
        return '<svg width="' + s + '" height="' + s + '" viewBox="0 0 24 24" fill="none" ' +
            'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" ' +
            'stroke-linejoin="round">' + body + '</svg>';
    }

    function paintIcons(root) {
        var nodes = (root || document).querySelectorAll('[data-icon]');
        for (var i = 0; i < nodes.length; i++) {
            nodes[i].innerHTML = iconSvg(nodes[i].getAttribute('data-icon'));
        }
    }

    /* ------------------------------------------------------------ text */
    var TEXT = {
        en: {
            'app.name': 'Zyon active',
            'pill.admin': 'Administrator',
            'pill.limited': 'Limited mode',
            'ask.placeholder': 'Ask Zyon: why does my FPS drop mid-game?',
            'ask.free': 'FREE',
            'ask.go': 'Ask',
            'ask.none': 'Nothing matched. Try "clean", "memory" or "dns".',
            'tab.mypc': 'My PC',
            'tab.optimize': 'Optimize',
            'tab.cleaner': 'Cleaner',
            'tab.speed': 'Speed',
            'tab.privacy': 'Privacy',
            'tab.benchmark': 'Benchmark',
            'tab.changed': 'What changed',
            'mypc.health': 'PC health',
            'mypc.goOptimize': 'Go to Optimize \u203a',
            'mypc.healthLabel': 'Health',
            'mypc.smartOpt': 'Smart Optimization',
            'mypc.smartOptSub': 'One button and Zyon analyses, improves and applies everything safely - and you can undo it all.',
            'mypc.bad': 'Bad',
            'mypc.good': 'Good',
            'mypc.great': 'Great',
            'mypc.excellent': 'Excellent',
            'mypc.optimizeNow': 'Optimize now',
            'mypc.whatAffects': 'What affects your health score',
            'mypc.foryou': 'For you',
            'mypc.freeLabel': 'FREE FOREVER',
            'mypc.freeTitle': 'Everything is included',
            'mypc.freeText': 'No trial, no premium, no ads, no account. Built by Hammad and free for everyone.',
            'mypc.creator': 'Creator: Hammad',
            'mypc.liveTitle': 'Right now on your PC',
            'mypc.goMonitor': 'Go to Monitor \u203a',
            'mypc.liveNote': 'Live - updates every 2 seconds',
            'mypc.points': '{0} pts to Excellent',
            'mypc.upToDate': '{0} of {1} up to date',
            'mypc.couldBeBetter': 'Could be better',
            'mypc.looksGood': 'Looks good',
            'mypc.fix': 'Fix',
            'health.ok': 'Healthy',
            'health.warn': 'Needs fix',
            'health.junk': 'Junk files',
            'health.ram': 'Memory pressure',
            'health.startup': 'Lean startup',
            'health.telemetry': 'Telemetry',
            'health.power': 'Power plan',
            'health.hibernate': 'Hibernation',
            'smart.feature': 'MAIN FEATURE',
            'smart.title': 'Let Zyon take care of everything.',
            'smart.lead': 'One click: we analyze your PC, show what can be improved and apply only safe, reversible optimizations.',
            'smart.cta': 'Analyze my PC',
            'smart.r1': 'Creates a restore point first',
            'smart.r2': 'Everything can be undone',
            'smart.r3': 'Takes a few seconds',
            'an.pill': 'ANALYSIS IN PROGRESS',
            'an.title': 'Analyzing your PC',
            'an.sub': 'Checking processes and services\u2026',
            'an.checking': 'WHAT WE ARE CHECKING',
            'an.found': 'FOUND ON YOUR PC',
            'an.count': '{0} of {1} areas checked',
            'an.lbl.system': 'System',
            'an.lbl.processor': 'Processor',
            'an.lbl.memory': 'Memory',
            'an.lbl.storage': 'Storage',
            'an.lbl.graphics': 'Graphics card',
            'an.lbl.processes': 'Processes and services',
            'an.sub.system': 'Reading the Windows build and uptime\u2026',
            'an.sub.processor': 'Measuring processor load and cores\u2026',
            'an.sub.memory': 'Checking installed memory modules\u2026',
            'an.sub.storage': 'Sizing up the system drive\u2026',
            'an.sub.graphics': 'Detecting the graphics adapter\u2026',
            'an.sub.processes': 'Checking processes and services\u2026',
            'res.pill': 'ANALYSIS COMPLETE',
            'res.titleMany': 'We found {0} things to improve',
            'res.titleNone': 'Your PC is already in great shape',
            'res.lead': 'Tick what you want, then press Optimize now.',
            'res.leadNone': 'Nothing needs fixing right now. You can still run the cleaners from the Cleaner tab.',
            'res.optimize': 'Optimize now',
            'res.again': 'Analyze again',
            'res.running': 'Working on',
            'res.done': 'Done. Freed {0}.',
            'find.junk': 'Junk files',
            'find.junkSub': 'Temp folders, update cache, thumbnails, recycle bin',
            'find.ram': 'Memory is busy',
            'find.ramSub': 'RAM usage is {0}% - trimming working sets helps',
            'find.dns': 'Stale DNS cache',
            'find.dnsSub': 'Flush it so websites and game servers resolve fresh',
            'find.telemetry': 'Telemetry is on',
            'find.telemetrySub': 'Windows keeps reporting diagnostics data',
            'find.hibernate': 'Hibernation file',
            'find.hibernateSub': 'hiberfil.sys uses disk space on the system drive',
            'find.power': 'Power plan is balanced',
            'find.powerSub': 'High performance stops Windows from slowing the CPU',
            'clean.title': 'Cleaner',
            'clean.lead': 'Everything Windows rebuilds by itself - nothing personal is touched.',
            'clean.total': 'TOTAL JUNK FOUND',
            'clean.cleanNow': 'Clean now',
            'clean.temp': 'User temp files',
            'clean.tempSub': '%TEMP% leftovers from apps and installers',
            'clean.temp-win': 'Windows temp',
            'clean.temp-winSub': 'C:\\Windows\\Temp build leftovers',
            'clean.updates': 'Windows update cache',
            'clean.updatesSub': 'Already installed update packages',
            'clean.delivery': 'Delivery optimization',
            'clean.deliverySub': 'Cached update chunks shared between PCs',
            'clean.thumbs': 'Thumbnail cache',
            'clean.thumbsSub': 'Rebuilt automatically when needed',
            'clean.recycle': 'Recycle bin',
            'clean.recycleSub': 'Everything you already deleted',
            'clean.dumps': 'Crash dumps',
            'clean.dumpsSub': 'Diagnostic files from crashed apps',
            'clean.inetcache': 'Browser &amp; web cache',
            'clean.inetcacheSub': 'INetCache from Windows apps',
            'clean.prefetch': 'Prefetch data',
            'clean.prefetchSub': 'App launch hints, Windows relearns them',
            'speed.title': 'Speed',
            'speed.lead': 'Memory, power, startup and the visual effects Windows wastes time on.',
            'speed.live': 'LIVE LOAD',
            'speed.quick': 'QUICK ACTIONS',
            'speed.freeRam': 'free memory right now',
            'speed.trim': 'Trim',
            'speed.startup': 'programs start with Windows',
            'speed.manage': 'Manage',
            'speed.power': 'POWER PLAN',
            'speed.balanced': 'Balanced',
            'speed.high': 'High',
            'speed.startupTitle': 'STARTUP APPS',
            'speed.noStartup': 'No startup entries were found.',
            'stat.cpu': 'Processor',
            'stat.ram': 'Memory',
            'stat.disk': 'System drive',
            'priv.title': 'Privacy',
            'priv.lead': 'Turn off what Windows reports back. Every switch is reversible.',
            'priv.telemetry': 'Telemetry & diagnostics',
            'priv.telemetrySub': 'Stops the DiagTrack service and sets the telemetry policy to off.',
            'priv.adid': 'Advertising ID',
            'priv.adidSub': 'Apps can no longer use your advertising ID to profile you.',
            'priv.hibernate': 'Hibernation file',
            'priv.hibernateSub': 'Removes hiberfil.sys and frees several GB. Sleep still works.',
            'priv.visual': 'Visual effects for speed',
            'priv.visualSub': 'Turns off heavy animations and shadows inside Windows.',
            'priv.note': 'These are the only Windows settings Zyon touches - and every one of them can be switched back off here or from "What changed".',
            'bench.title': 'Benchmark',
            'bench.lead': 'A real test of your CPU, memory and disk. Run it again after optimizing to compare.',
            'bench.score': 'SCORE',
            'bench.note': 'Not measured yet',
            'bench.start': 'Start benchmark',
            'bench.running': 'Benchmarking\u2026',
            'bench.done': 'Finished - run it again after optimizing to compare',
            'bench.best': 'Best score so far: {0}',
            'bench.cpu': 'CPU',
            'bench.memory': 'Memory',
            'bench.write': 'Disk write',
            'bench.read': 'Disk read',
            'bench.proc': 'Processes',
            'bench.ops': 'ops/ms',
            'bench.mbps': 'MB/s',
            'chg.title': 'What changed',
            'chg.lead': 'Every change Zyon makes is listed here - and can be undone.',
            'chg.clear': 'Clear list',
            'chg.empty': 'Nothing yet. Run an optimization and it will show up here.',
            'chg.undo': 'Undo',
            'chg.freed': 'freed {0}',
            'common.cancel': 'Cancel',
            'common.ok': 'Continue',
            'common.clean': 'Clean',
            'log.empty': 'Nothing to show yet.',
            'log.wait': 'Waiting for the engine\u2026',
            'act.quickboost': 'Smart optimize',
            'act.clean': 'Junk cleaned',
            'act.ramtrim': 'Memory trimmed',
            'act.dnsflush': 'DNS cache flushed',
            'act.powerplan.high': 'Power plan set to high performance',
            'act.powerplan.balanced': 'Power plan set to balanced',
            'act.hibernate.off': 'Hibernation disabled',
            'act.hibernate.on': 'Hibernation enabled',
            'act.telemetry.off': 'Telemetry disabled',
            'act.telemetry.on': 'Telemetry restored',
            'act.adid.off': 'Advertising ID disabled',
            'act.adid.on': 'Advertising ID restored',
            'act.visualfx.performance': 'Visual effects set to performance',
            'act.visualfx.default': 'Visual effects restored',
            'act.restorepoint': 'Restore point created',
            'act.ping': 'Latency tested',
            'act.benchmark': 'Benchmark run',
            'act.diskopt': 'System drive optimised',
            'act.repair': 'System files repaired',
            'msg.error': 'That did not work. Run as administrator and try again.',
            'msg.busy': 'Another task is still running. Give it a second.',
            'msg.done': 'Done.',
            'msg.scanning': 'Scanning your PC\u2026',
            'msg.elevate': 'Restart as administrator?',
            'msg.elevateBody': 'Windows will ask for permission. Deep cleaning and tweaks need it.',
            'msg.confirm': 'Apply this change?',
            'msg.confirmBody': 'It can be undone from the What changed tab.',
            'msg.undo': 'Undo this change?',
            'msg.undoBody': 'Windows will be set back the way it was before.',
            'msg.undoDone': 'Change undone.',
            'msg.cleared': 'List cleared.',
            'msg.notAdmin': 'Limited mode: click the Administrator chip to elevate.',
            'msg.optimized': 'Smart optimize finished. Freed {0}.',
            'msg.about': 'Zyon Optimizer {0} \u00b7 created by {1} \u00b7 free for everyone',
            'msg.tray': 'Zyon keeps running in the tray. Click its icon to come back.'
        },
        ur: {
            'app.name': 'Zyon active',
            'pill.admin': 'Administrator',
            'pill.limited': 'Limited mode',
            'ask.placeholder': 'Zyon se poochein: mera FPS game mein kyun girta hai?',
            'ask.free': 'FREE',
            'ask.go': 'Poochein',
            'ask.none': 'Kuch match nahi hua. "clean", "memory" ya "dns" likhein.',
            'tab.mypc': 'Mera PC',
            'tab.optimize': 'Optimize',
            'tab.cleaner': 'Safai',
            'tab.speed': 'Speed',
            'tab.privacy': 'Privacy',
            'tab.benchmark': 'Benchmark',
            'tab.changed': 'Kya badla',
            'mypc.health': 'PC ki sehat',
            'mypc.goOptimize': 'Optimize par jayein \u203a',
            'mypc.healthLabel': 'Sehat',
            'mypc.smartOpt': 'Smart Optimization',
            'mypc.smartOptSub': 'Ek button aur Zyon sab kuch mehfooz tareeqe se check, behtar aur apply karta hai - aur aap sab wapas bhi kar sakte hain.',
            'mypc.bad': 'Kharab',
            'mypc.good': 'Theek',
            'mypc.great': 'Acha',
            'mypc.excellent': 'Behtareen',
            'mypc.optimizeNow': 'Ab optimize karein',
            'mypc.whatAffects': 'Sehat par kya asar daalta hai',
            'mypc.foryou': 'Aap ke liye',
            'mypc.freeLabel': 'HAMESHA FREE',
            'mypc.freeTitle': 'Sab kuch shamil hai',
            'mypc.freeText': 'Koi trial nahi, koi premium nahi, koi ad nahi, koi account nahi. Hammad ne banaya, sab ke liye free.',
            'mypc.creator': 'Banane wala: Hammad',
            'mypc.liveTitle': 'Is waqt aap ke PC par',
            'mypc.goMonitor': 'Monitor par jayein \u203a',
            'mypc.liveNote': 'Live - har 2 second update',
            'mypc.points': 'Behtareen tak {0} points',
            'mypc.upToDate': '{1} mein se {0} theek',
            'mypc.couldBeBetter': 'Behtar ho sakta hai',
            'mypc.looksGood': 'Theek lag raha hai',
            'mypc.fix': 'Theek karein',
            'health.ok': 'Theek',
            'health.warn': 'Theek karein',
            'health.junk': 'Junk files',
            'health.ram': 'Memory pressure',
            'health.startup': 'Startup apps',
            'health.telemetry': 'Telemetry',
            'health.power': 'Power plan',
            'health.hibernate': 'Hibernation',
            'smart.feature': 'MAIN FEATURE',
            'smart.title': 'Sab kuch Zyon par chhor dein.',
            'smart.lead': 'Ek click: hum aap ka PC check karte hain, batate hain kya behtar ho sakta hai, aur sirf mehfooz, reversible tabdeeliyan karte hain.',
            'smart.cta': 'Mera PC check karein',
            'smart.r1': 'Pehle restore point banta hai',
            'smart.r2': 'Har cheez wapas ho sakti hai',
            'smart.r3': 'Chund second lagte hain',
            'an.pill': 'CHECK CHAL RAHA HAI',
            'an.title': 'Aap ka PC check ho raha hai',
            'an.sub': 'Processes aur services dekhi ja rahi hain\u2026',
            'an.checking': 'HUM KYA CHECK KAR RAHE HAIN',
            'an.found': 'AAP KE PC MEIN MILA',
            'an.count': '{0} / {1} hisse check ho gaye',
            'an.lbl.system': 'System',
            'an.lbl.processor': 'Processor',
            'an.lbl.memory': 'Memory',
            'an.lbl.storage': 'Storage',
            'an.lbl.graphics': 'Graphics card',
            'an.lbl.processes': 'Processes aur services',
            'an.sub.system': 'Windows build aur uptime parhi ja rahi hai\u2026',
            'an.sub.processor': 'Processor load aur cores dekh rahe hain\u2026',
            'an.sub.memory': 'Memory modules check ho rahe hain\u2026',
            'an.sub.storage': 'System drive ka size dekha ja raha hai\u2026',
            'an.sub.graphics': 'Graphics card detect ho raha hai\u2026',
            'an.sub.processes': 'Processes aur services check ho rahi hain\u2026',
            'res.pill': 'CHECK MUKAMMAL',
            'res.titleMany': '{0} cheezein behtar ho sakti hain',
            'res.titleNone': 'Aap ka PC pehle se theek hai',
            'res.lead': 'Jo karna hai wo tick karein, phir Optimize dabaiye.',
            'res.leadNone': 'Abhi kuch theek karne ki zaroorat nahi. Safai tab se cleaning kar sakte hain.',
            'res.optimize': 'Ab optimize karein',
            'res.again': 'Dobara check karein',
            'res.running': 'Chal raha hai',
            'res.done': 'Mukammal. {0} free hua.',
            'find.junk': 'Junk files',
            'find.junkSub': 'Temp folders, update cache, thumbnails, recycle bin',
            'find.ram': 'Memory busy hai',
            'find.ramSub': 'RAM {0}% chal rahi hai - memory trim madad karti hai',
            'find.dns': 'Purana DNS cache',
            'find.dnsSub': 'Flush karein taake websites aur game servers naye se resolve hon',
            'find.telemetry': 'Telemetry on hai',
            'find.telemetrySub': 'Windows diagnostics data bhejta rehta hai',
            'find.hibernate': 'Hibernation file',
            'find.hibernateSub': 'hiberfil.sys system drive par jagah leti hai',
            'find.power': 'Power plan balanced hai',
            'find.powerSub': 'High performance Windows ko CPU slow karne se rokta hai',
            'clean.title': 'Safai',
            'clean.lead': 'Sab kuch jo Windows khud dobara bana leta hai - aap ki koi personal file nahi chhui jati.',
            'clean.total': 'KUL JUNK MILA',
            'clean.cleanNow': 'Ab saaf karein',
            'clean.temp': 'User temp files',
            'clean.tempSub': '%TEMP% mein apps aur installers ka kachra',
            'clean.temp-win': 'Windows temp',
            'clean.temp-winSub': 'C:\\Windows\\Temp ke bache hue files',
            'clean.updates': 'Windows update cache',
            'clean.updatesSub': 'Pehle install ho chuke update packages',
            'clean.delivery': 'Delivery optimization',
            'clean.deliverySub': 'PCs ke darmiyan share hone wale update chunks',
            'clean.thumbs': 'Thumbnail cache',
            'clean.thumbsSub': 'Zaroorat par khud dobara ban jati hai',
            'clean.recycle': 'Recycle bin',
            'clean.recycleSub': 'Woh sab jo aap delete kar chuke hain',
            'clean.dumps': 'Crash dumps',
            'clean.dumpsSub': 'Crash hone wale apps ki diagnostic files',
            'clean.inetcache': 'Browser aur web cache',
            'clean.inetcacheSub': 'Windows apps ka INetCache',
            'clean.prefetch': 'Prefetch data',
            'clean.prefetchSub': 'App launch hints, Windows dobara bana leta hai',
            'speed.title': 'Speed',
            'speed.lead': 'Memory, power, startup aur woh visual effects jin par Windows waqt zaya karta hai.',
            'speed.live': 'LIVE LOAD',
            'speed.quick': 'QUICK ACTIONS',
            'speed.freeRam': 'is waqt free memory',
            'speed.trim': 'Trim',
            'speed.startup': 'programs Windows ke sath start hote hain',
            'speed.manage': 'Manage',
            'speed.power': 'POWER PLAN',
            'speed.balanced': 'Balanced',
            'speed.high': 'High',
            'speed.startupTitle': 'STARTUP APPS',
            'speed.noStartup': 'Koi startup entry nahi mili.',
            'stat.cpu': 'Processor',
            'stat.ram': 'Memory',
            'stat.disk': 'System drive',
            'priv.title': 'Privacy',
            'priv.lead': 'Windows jo data bhejta hai usay band karein. Har switch reversible hai.',
            'priv.telemetry': 'Telemetry aur diagnostics',
            'priv.telemetrySub': 'DiagTrack service band aur telemetry policy off.',
            'priv.adid': 'Advertising ID',
            'priv.adidSub': 'Apps aap ki advertising ID se profile nahi bana sakte.',
            'priv.hibernate': 'Hibernation file',
            'priv.hibernateSub': 'hiberfil.sys hata kar kai GB free. Sleep phir bhi chalta hai.',
            'priv.visual': 'Speed ke liye visual effects',
            'priv.visualSub': 'Windows ki bhaari animations aur shadows band.',
            'priv.note': 'Zyon Windows mein sirf yeh settings chhoota hai - aur har ek yahan se ya "Kya badla" se wapas on ho sakti hai.',
            'bench.title': 'Benchmark',
            'bench.lead': 'CPU, memory aur disk ka asli test. Optimize ke baad dobara chalayein aur compare karein.',
            'bench.score': 'SCORE',
            'bench.note': 'Abhi naapa nahi gaya',
            'bench.start': 'Benchmark shuru karein',
            'bench.running': 'Benchmark chal raha hai\u2026',
            'bench.done': 'Mukammal - optimize ke baad dobara chalayein',
            'bench.best': 'Ab tak ka behtareen score: {0}',
            'bench.cpu': 'CPU',
            'bench.memory': 'Memory',
            'bench.write': 'Disk write',
            'bench.read': 'Disk read',
            'bench.proc': 'Processes',
            'bench.ops': 'ops/ms',
            'bench.mbps': 'MB/s',
            'chg.title': 'Kya badla',
            'chg.lead': 'Zyon ne jo bhi badla hai yahan likha hai - aur wapas bhi ho sakta hai.',
            'chg.clear': 'List saaf karein',
            'chg.empty': 'Abhi kuch nahi. Optimization chalayein to yahan aayega.',
            'chg.undo': 'Wapas',
            'chg.freed': '{0} free hua',
            'common.cancel': 'Cancel',
            'common.ok': 'Aage barhein',
            'common.clean': 'Saaf karein',
            'log.empty': 'Abhi kuch nahi.',
            'log.wait': 'Engine ka intezar\u2026',
            'act.quickboost': 'Smart optimize',
            'act.clean': 'Junk saaf hua',
            'act.ramtrim': 'Memory trim hui',
            'act.dnsflush': 'DNS cache flush hua',
            'act.powerplan.high': 'Power plan high performance',
            'act.powerplan.balanced': 'Power plan balanced',
            'act.hibernate.off': 'Hibernation band',
            'act.hibernate.on': 'Hibernation on',
            'act.telemetry.off': 'Telemetry band',
            'act.telemetry.on': 'Telemetry wapas on',
            'act.adid.off': 'Advertising ID band',
            'act.adid.on': 'Advertising ID wapas on',
            'act.visualfx.performance': 'Visual effects performance par',
            'act.visualfx.default': 'Visual effects default par',
            'act.restorepoint': 'Restore point bana',
            'act.ping': 'Latency test hua',
            'act.benchmark': 'Benchmark chala',
            'act.diskopt': 'System drive optimize hui',
            'act.repair': 'System files repair huin',
            'msg.error': 'Yeh kaam nahi hua. Administrator ke tor par chala kar dobara koshish karein.',
            'msg.busy': 'Ek kaam abhi chal raha hai. Zara intezar karein.',
            'msg.done': 'Ho gaya.',
            'msg.scanning': 'PC scan ho raha hai\u2026',
            'msg.elevate': 'Administrator ke tor par restart karein?',
            'msg.elevateBody': 'Windows ijazat mangega. Gehri safai aur tweaks ke liye zaroori hai.',
            'msg.confirm': 'Yeh tabdeeli apply karein?',
            'msg.confirmBody': 'Ise "Kya badla" tab se wapas kiya ja sakta hai.',
            'msg.undo': 'Yeh tabdeeli wapas karein?',
            'msg.undoBody': 'Windows waisa hi ho jayega jaisa pehle tha.',
            'msg.undoDone': 'Tabdeeli wapas ho gayi.',
            'msg.cleared': 'List saaf ho gayi.',
            'msg.notAdmin': 'Limited mode: elevate karne ke liye Administrator chip par click karein.',
            'msg.optimized': 'Smart optimize mukammal. {0} free hua.',
            'msg.about': 'Zyon Optimizer {0} \u00b7 banane wala {1} \u00b7 sab ke liye free',
            'msg.tray': 'Zyon tray mein chal raha rahega. Wapas aane ke liye us ke icon par click karein.'
        }
    };

    function t(key, a, b) {
        var table = TEXT[state.lang] || TEXT.en;
        var value = table[key];
        if (value === undefined || value === null) { value = TEXT.en[key]; }
        if (value === undefined || value === null) { value = key; }
        if (a !== undefined && a !== null) { value = value.replace('{0}', a); }
        if (b !== undefined && b !== null) { value = value.replace('{1}', b); }
        return value;
    }

    /* ------------------------------------------------------------ dom helpers */
    function $(id) { return document.getElementById(id); }

    function addClass(el, cls) {
        if (!el) { return; }
        if ((' ' + el.className + ' ').indexOf(' ' + cls + ' ') < 0) {
            el.className = (el.className + ' ' + cls).replace(/^\s+|\s+$/g, '');
        }
    }

    function removeClass(el, cls) {
        if (!el) { return; }
        el.className = (' ' + el.className + ' ').split(' ' + cls + ' ').join(' ')
            .replace(/^\s+|\s+$/g, '');
    }

    function hasClass(el, cls) {
        return !!el && (' ' + el.className + ' ').indexOf(' ' + cls + ' ') >= 0;
    }

    function setText(el, value) { if (el) { el.innerText = value; } }
    function show(el) { removeClass(el, 'hidden'); }
    function hide(el) { addClass(el, 'hidden'); }

    function on(el, type, fn) {
        if (!el) { return; }
        if (el.addEventListener) { el.addEventListener(type, fn, false); }
        else if (el.attachEvent) { el.attachEvent('on' + type, fn); }
    }

    function onClick(el, fn) {
        if (!el) { return; }
        on(el, 'click', function () { fn(el); });
    }

    function onClickAll(selector, fn) {
        each(document.querySelectorAll(selector), function (el) {
            onClick(el, function (node) { fn(node); });
        });
    }

    function each(list, fn) {
        for (var i = 0; i < list.length; i++) { fn(list[i], i); }
    }

    /* ------------------------------------------------------------ formatting */
    function fmtBytes(bytes) {
        var b = Number(bytes) || 0;
        if (b <= 0) { return '0 B'; }
        if (b >= 1073741824) { return (b / 1073741824).toFixed(2) + ' GB'; }
        if (b >= 1048576) { return Math.round(b / 1048576) + ' MB'; }
        if (b >= 1024) { return Math.round(b / 1024) + ' KB'; }
        return Math.round(b) + ' B';
    }

    function totalJunk(junk) {
        if (!junk) { return 0; }
        var sum = 0;
        for (var key in junk) {
            if (junk.hasOwnProperty(key)) { sum += Number(junk[key]) || 0; }
        }
        return sum;
    }

    function pad2(n) { return n < 10 ? '0' + n : '' + n; }

    /* ------------------------------------------------------------ toasts / modal */
    function toast(message, isError) {
        var host = $('toasts');
        if (!host) { return; }
        var box = document.createElement('div');
        box.className = 'toast' + (isError ? ' err' : '');
        box.innerHTML = '<span class="ico">' + iconSvg(isError ? 'alert' : 'check', 16) +
            '</span><span>' + message + '</span>';
        host.appendChild(box);
        window.setTimeout(function () {
            addClass(box, 'out');
            window.setTimeout(function () {
                if (box.parentNode) { box.parentNode.removeChild(box); }
            }, 300);
        }, 4000);
    }

    var modalCallback = null;

    function askConfirm(title, body, onOk) {
        setText($('modalTitle'), title);
        setText($('modalBody'), body);
        modalCallback = onOk;
        removeClass($('modal'), 'hidden');
    }

    function closeModal() {
        addClass($('modal'), 'hidden');
        modalCallback = null;
    }

    /* ------------------------------------------------------------ files */
    function readFile(path) {
        try {
            if (!fso.FileExists(path)) { return null; }
            var stream = new ActiveXObject('ADODB.Stream');
            stream.Type = 2;
            stream.Charset = 'utf-8';
            stream.Open();
            stream.LoadFromFile(path);
            var text = stream.ReadText();
            stream.Close();
            return text;
        } catch (e) {
            return null;
        }
    }

    function readAnsi(path) {
        try {
            if (!fso.FileExists(path)) { return null; }
            var f = fso.OpenTextFile(path, 1, false, 0);
            var text = f.AtEndOfStream ? '' : f.ReadAll();
            f.Close();
            return text;
        } catch (e) {
            return null;
        }
    }

    function deleteFile(path) {
        try { if (fso.FileExists(path)) { fso.DeleteFile(path, true); } } catch (e) { }
    }

    function writeFile(path, text) {
        try {
            var f = fso.CreateTextFile(path, true, true);
            f.Write(text);
            f.Close();
            return true;
        } catch (e) { return false; }
    }

    function saveSettings() { writeFile(SETTINGS_FILE, 'lang=' + state.lang + '\r\n'); }

    function loadSettings() {
        var text = readAnsi(SETTINGS_FILE);
        if (!text) { return; }
        var lines = text.split(/\r?\n/);
        for (var i = 0; i < lines.length; i++) {
            var parts = lines[i].split('=');
            if (parts.length === 2 && parts[0] === 'lang' && (parts[1] === 'ur' || parts[1] === 'en')) {
                state.lang = parts[1];
            }
        }
    }

    /* ------------------------------------------------------------ history */
    function loadHistory() {
        state.history = [];
        var text = readFile(HISTORY_FILE);
        if (!text) { return; }
        var lines = text.split(/\r?\n/);
        for (var i = 0; i < lines.length; i++) {
            if (!lines[i]) { continue; }
            var p = lines[i].split('\t');
            if (p.length < 3) { continue; }
            state.history.push({
                time: p[0], action: p[1], arg: p[2],
                size: Number(p[3]) || 0,
                undoAction: p[4] || '', undoArg: p[5] || ''
            });
        }
    }

    function saveHistory() {
        var out = [];
        for (var i = 0; i < state.history.length; i++) {
            var h = state.history[i];
            out.push([h.time, h.action, h.arg, h.size || 0, h.undoAction || '', h.undoArg || ''].join('\t'));
        }
        writeFile(HISTORY_FILE, out.join('\r\n'));
    }

    function pushHistory(action, arg, size, undoAction, undoArg) {
        var d = new Date();
        var stamp = d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) +
            ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
        state.history.unshift({
            time: stamp, action: action, arg: arg || '', size: Number(size) || 0,
            undoAction: undoAction || '', undoArg: undoArg || ''
        });
        while (state.history.length > 60) { state.history.pop(); }
        saveHistory();
        renderHistory();
    }

    function actionLabel(action, arg) {
        var key = 'act.' + action + (arg ? '.' + arg : '');
        var value = t(key);
        if (value === key) { value = t('act.' + action); }
        if (value === 'act.' + action) { value = action; }
        return value;
    }

    function undoFor(action, arg) {
        if (action === 'telemetry') { return arg === 'off' ? ['telemetry', 'on'] : ['telemetry', 'off']; }
        if (action === 'adid') { return arg === 'off' ? ['adid', 'on'] : ['adid', 'off']; }
        if (action === 'hibernate') { return arg === 'off' ? ['hibernate', 'on'] : ['hibernate', 'off']; }
        if (action === 'visualfx') { return arg === 'performance' ? ['visualfx', 'default'] : ['visualfx', 'performance']; }
        if (action === 'powerplan') { return arg === 'high' ? ['powerplan', 'balanced'] : ['powerplan', 'high']; }
        return null;
    }

    /* ------------------------------------------------------------ powershell */
    function runScript(script, args) {
        var cmd = 'powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden ' +
            '-ExecutionPolicy Bypass -File "' + LIB_DIR + '\\' + script + '"' + (args ? ' ' + args : '');
        try { sh.Run(cmd, 0, false); return true; } catch (e) { return false; }
    }

    var run = { timer: null, active: false };

    function runAction(action, arg, options) {
        var o = options || {};
        if (run.active) {
            if (o.quiet !== true) { toast(t('msg.busy'), true); }
            if (o.onDone) { o.onDone(false, 0, 'busy'); }
            return;
        }
        run.active = true;
        state.busy = true;
        deleteFile(PROGRESS_FILE);

        var consumed = 0;
        var total = 0;
        var started = new Date().getTime();
        var finished = false;
        var patience = o.patience || 25000;

        if (o.log) { clearLog(o.log); }
        if (o.bar) { setBar(o.bar, 0); }
        if (o.status) { setText($(o.status), t('log.wait')); }

        function handleLine(line) {
            if (!line) { return; }
            if (o.onLine) { o.onLine(line); }
            var parts = line.split('|');
            var kind = parts[0];
            if (kind === 'LOG') {
                if (o.log) { appendLog(o.log, parts.slice(1).join('|')); }
            } else if (kind === 'STEP') {
                if (o.log && parts[3]) { appendLog(o.log, actionLabel(parts[1], '') + ': ' + parts[3]); }
            } else if (kind === 'PCT') {
                var pct = parseInt(parts[1], 10);
                if (!isNaN(pct) && pct >= 0 && o.bar) { setBar(o.bar, pct); }
            } else if (kind === 'TOTAL') {
                total = Number(parts[1]) || 0;
            } else if (kind === 'DONE') {
                finish(parts[1] !== 'err', parts[2] || '');
            }
        }

        function finish(ok, message) {
            if (finished) { return; }
            finished = true;
            if (run.timer) { window.clearInterval(run.timer); run.timer = null; }
            run.active = false;
            state.busy = false;
            if (o.bar) { setBar(o.bar, ok ? 100 : 0); }
            if (!ok) {
                if (o.status) { setText($(o.status), t('msg.error')); }
                if (o.quiet !== true) { toast(t('msg.error'), true); }
            } else if (o.doneKey) {
                if (o.status) { setText($(o.status), t(o.doneKey, fmtBytes(total))); }
                if (o.quiet !== true) { toast(t(o.doneKey, fmtBytes(total)), false); }
            }
            if (o.onDone) { o.onDone(ok, total, message); }
            if (!o.noRefresh) { getStats(true); }
        }

        run.timer = window.setInterval(function () {
            if (finished) { window.clearInterval(run.timer); run.timer = null; return; }
            var elapsed = new Date().getTime() - started;
            if (elapsed > 45 * 60 * 1000) { finish(false, 'timeout'); return; }
            if (consumed === 0 && elapsed > patience) { finish(false, 'no-output'); return; }

            var text = readFile(PROGRESS_FILE);
            if (!text || text.length <= consumed) { return; }
            var tail = text.substring(consumed);
            var cut = tail.lastIndexOf('\n');
            if (cut < 0) { return; }
            var chunk = tail.substring(0, cut + 1);
            consumed += chunk.length;
            var lines = chunk.split(/\r?\n/);
            for (var i = 0; i < lines.length; i++) { handleLine(lines[i]); }
        }, 130);

        if (!runScript('actions.ps1', '-Action ' + action + (arg ? ' -Arg "' + arg + '"' : '') +
                ' -Progress "' + PROGRESS_FILE + '"')) {
            finish(false, 'spawn');
        }
    }

    function setBar(id, pct) {
        var el = $(id);
        if (!el) { return; }
        el.style.width = Math.max(0, Math.min(100, pct)) + '%';
    }

    function clearLog(id) {
        var el = $(id);
        if (!el) { return; }
        el.innerHTML = '<div class="ln empty">' + t('log.empty') + '</div>';
    }

    function appendLog(id, text) {
        var el = $(id);
        if (!el) { return; }
        while (el.firstChild && hasClass(el.firstChild, 'empty')) { el.removeChild(el.firstChild); }
        var ln = document.createElement('div');
        ln.className = 'ln';
        ln.innerText = text;
        el.appendChild(ln);
        el.scrollTop = el.scrollHeight;
        while (el.childNodes.length > 300) { el.removeChild(el.firstChild); }
    }

    /* ------------------------------------------------------------ stats / live */
    function getStats(quiet, callback) {
        if (state.statsBusy) {
            state.statsPending = true;
            if (callback) { window.setTimeout(function () { callback(state.stats); }, 600); }
            return;
        }
        state.statsBusy = true;
        state.statsPending = false;
        deleteFile(STATS_FILE);
        if (!runScript('stats.ps1', '-Out "' + STATS_FILE + '"')) {
            state.statsBusy = false;
            return;
        }
        var tries = 0;
        var timer = window.setInterval(function () {
            tries++;
            var text = readFile(STATS_FILE);
            if (text && text.length > 4) {
                var data = null;
                try { data = JSON.parse(text); } catch (e) { data = null; }
                if (data) {
                    window.clearInterval(timer);
                    state.stats = data;
                    state.statsBusy = false;
                    renderStats(data);
                    if (state.statsPending) { getStats(true); }
                    if (callback) { callback(data); }
                    return;
                }
            }
            if (tries > 400) {
                window.clearInterval(timer);
                state.statsBusy = false;
                if (callback) { callback(null); }
            }
        }, 220);
    }

    function getLive() {
        if (state.liveBusy) { return; }
        state.liveBusy = true;
        deleteFile(LIVE_FILE);
        runScript('live.ps1', '-Out "' + LIVE_FILE + '"');
        var tries = 0;
        var timer = window.setInterval(function () {
            tries++;
            var text = readFile(LIVE_FILE);
            if (text && text.length > 4) {
                var data = null;
                try { data = JSON.parse(text); } catch (e) { data = null; }
                if (data) {
                    window.clearInterval(timer);
                    state.liveBusy = false;
                    state.live = data;
                    renderLive(data);
                    return;
                }
            }
            if (tries > 50) { window.clearInterval(timer); state.liveBusy = false; }
        }, 170);
    }

    /* ------------------------------------------------------------ sphere */
    function makeSphere(canvas) {
        if (!canvas || !canvas.getContext) { return null; }
        var ctx = canvas.getContext('2d');
        var W = canvas.width, H = canvas.height;
        var points = [], count = 520, golden = Math.PI * (3 - Math.sqrt(5));
        for (var i = 0; i < count; i++) {
            var y = 1 - (i / (count - 1)) * 2;
            var r = Math.sqrt(Math.max(0, 1 - y * y));
            var th = golden * i;
            points.push({ x: Math.cos(th) * r, y: y, z: Math.sin(th) * r });
        }
        var angle = 0;
        return function () {
            ctx.clearRect(0, 0, W, H);
            var cx = W / 2, cy = H / 2, R = Math.min(W, H) * 0.44;
            angle += 0.008;
            var ca = Math.cos(angle), sa = Math.sin(angle);
            for (var i = 0; i < points.length; i++) {
                var p = points[i];
                var x = p.x * ca - p.z * sa;
                var z = p.x * sa + p.z * ca;
                var depth = (z + 1) / 2;
                var size = 0.8 + depth * 1.7;
                ctx.fillStyle = 'rgba(255,255,255,' + (0.16 + depth * 0.84).toFixed(3) + ')';
                ctx.fillRect(cx + x * R - size / 2, cy + p.y * R - size / 2, size, size);
            }
        };
    }

    var sphereA = null, sphereB = null;

    function startSpheres() {
        sphereA = makeSphere($('sphere'));
        sphereB = makeSphere($('sphere2'));
        window.setInterval(function () {
            if (state.view !== 'optimize') { return; }
            if (state.stage === 'landing' && sphereA) { sphereA(); }
            else if (state.stage !== 'landing' && sphereB) { sphereB(); }
        }, 45);
    }

    /* ------------------------------------------------------------ gauge */
    function drawGauge(score) {
        var canvas = $('gauge');
        if (!canvas || !canvas.getContext) { return; }
        var ctx = canvas.getContext('2d');
        var W = canvas.width, H = canvas.height;
        var cx = W / 2, cy = H / 2, rOuter = W / 2 - 6;
        ctx.clearRect(0, 0, W, H);

        var startAngle = Math.PI * 0.75;
        var sweep = Math.PI * 1.5;
        var ticks = 44;
        var filled = Math.round((score / 100) * ticks);

        for (var i = 0; i < ticks; i++) {
            var a = startAngle + (i / (ticks - 1)) * sweep;
            var inner = rOuter - (i < filled ? 16 : 10);
            var x1 = cx + Math.cos(a) * inner;
            var y1 = cy + Math.sin(a) * inner;
            var x2 = cx + Math.cos(a) * rOuter;
            var y2 = cy + Math.sin(a) * rOuter;

            ctx.beginPath();
            ctx.moveTo(x1, y1);
            ctx.lineTo(x2, y2);
            ctx.lineWidth = 1.8;
            ctx.lineCap = 'round';
            ctx.strokeStyle = i < filled ? 'rgba(255,255,255,0.95)' : 'rgba(255,255,255,0.14)';
            ctx.stroke();
        }

        // small arrow head at the end of the filled arc
        if (filled > 0 && filled < ticks) {
            var endAngle = startAngle + ((filled - 0.5) / (ticks - 1)) * sweep;
            var ax = cx + Math.cos(endAngle) * (rOuter + 7);
            var ay = cy + Math.sin(endAngle) * (rOuter + 7);
            ctx.beginPath();
            ctx.arc(ax, ay, 2.6, 0, Math.PI * 2);
            ctx.fillStyle = 'rgba(255,255,255,0.95)';
            ctx.fill();
        }
    }

    /* ------------------------------------------------------------ score / health */
    function healthScore(s) {
        if (!s) { return 0; }
        var score = 100;
        var junkGb = totalJunk(s.junk) / 1073741824;
        score -= Math.min(24, junkGb * 6);
        score -= Math.max(0, (s.ramUsedPct || 0) - 55) * 0.42;
        var disk = sysDisk(s);
        score -= Math.max(0, ((disk ? disk.usedPct : 0) - 72)) * 0.45;
        score -= Math.min(10, (s.startupCount || 0) * 0.9);
        if (!s.telemetryOff) { score -= 4; }
        if (s.hibernate) { score -= 3; }
        var plan = (s.powerPlan || '').toLowerCase();
        if (plan.indexOf('balanced') >= 0) { score -= 5; }
        if (!s.admin) { score -= 0; }
        if (score < 12) { score = 12; }
        if (score > 100) { score = 100; }
        return Math.round(score);
    }

    function sysDisk(s) {
        if (!s || !s.disks || !s.disks.length) { return null; }
        for (var i = 0; i < s.disks.length; i++) {
            if (s.disks[i].letter === s.sysDrive) { return s.disks[i]; }
        }
        return s.disks[0];
    }

    function healthRows(s) {
        var rows = [];
        var junk = totalJunk(s.junk);
        var plan = (s.powerPlan || '').toLowerCase();
        var high = plan.indexOf('high') >= 0 || plan.indexOf('performance') >= 0;

        rows.push({ icon: 'broom', key: 'health.junk', warn: junk > 500 * 1048576,
            text: fmtBytes(junk), goto: 'cleaner' });
        rows.push({ icon: 'ram', key: 'health.ram', warn: (s.ramUsedPct || 0) >= 75,
            text: (s.ramUsedPct || 0) + '%', goto: 'speed' });
        rows.push({ icon: 'spark', key: 'health.startup', warn: (s.startupCount || 0) > 8,
            text: (s.startupCount || 0) + ' apps', goto: 'speed' });
        rows.push({ icon: 'shield', key: 'health.telemetry', warn: !s.telemetryOff,
            text: s.telemetryOff ? t('health.ok') : t('health.warn'), goto: 'privacy' });
        rows.push({ icon: 'bolt', key: 'health.power', warn: !high,
            text: s.powerPlan || '--', goto: 'speed' });
        rows.push({ icon: 'moon', key: 'health.hibernate', warn: !!s.hibernate,
            text: s.hibernate ? t('health.warn') : t('health.ok'), goto: 'privacy' });
        return rows;
    }

    function renderDashboard(s) {
        var score = healthScore(s);
        setText($('healthValue'), score + '%');
        setText($('healthLabel'), score >= 70 ? t('mypc.looksGood') : t('mypc.couldBeBetter'));
        setText($('healthPoints'), t('mypc.points', Math.max(0, 100 - score)));
        setBar('scoreTrack', score);
        drawGauge(score);

        var rows = healthRows(s);
        var warn = 0;
        for (var i = 0; i < rows.length; i++) { if (rows[i].warn) { warn++; } }
        setText($('healthMeta'), t('mypc.upToDate', rows.length - warn, rows.length));

        var host = $('healthRows');
        var html = '';
        for (var j = 0; j < rows.length; j++) {
            var r = rows[j];
            html += '<div class="hrow" data-goto="' + r.goto + '">' +
                '<span class="ico">' + iconSvg(r.icon, 15) + '</span>' +
                '<span class="name">' + t(r.key) + '</span>' +
                '<span class="state ' + (r.warn ? 'warn' : 'ok') + '">' + r.text + '</span>' +
                '<span class="fix">' + (r.warn ? t('mypc.fix') : '') + '</span></div>';
        }
        host.innerHTML = html;

        each(host.querySelectorAll('.hrow'), function (row) {
            onClick(row, function () { switchView(row.getAttribute('data-goto')); });
        });
    }

    /* ------------------------------------------------------------ cleaner */
    var CLEAN_ITEMS = [
        { id: 'temp', icon: 'folder', key: 'clean.temp', sub: 'clean.tempSub', junk: 'temp', on: true },
        { id: 'temp-win', icon: 'folder', key: 'clean.temp-win', sub: 'clean.temp-winSub', junk: 'tempwin', on: true },
        { id: 'updates', icon: 'download', key: 'clean.updates', sub: 'clean.updatesSub', junk: 'updates', on: true },
        { id: 'delivery', icon: 'cloud', key: 'clean.delivery', sub: 'clean.deliverySub', junk: 'delivery', on: true },
        { id: 'thumbs', icon: 'image', key: 'clean.thumbs', sub: 'clean.thumbsSub', junk: 'thumbs', on: true },
        { id: 'recycle', icon: 'trash', key: 'clean.recycle', sub: 'clean.recycleSub', junk: 'recycle', on: true },
        { id: 'dumps', icon: 'alert', key: 'clean.dumps', sub: 'clean.dumpsSub', junk: 'dumps', on: true },
        { id: 'inetcache', icon: 'globe', key: 'clean.inetcache', sub: 'clean.inetcacheSub', junk: 'inetcache', on: true },
        { id: 'prefetch', icon: 'zap', key: 'clean.prefetch', sub: 'clean.prefetchSub', junk: 'prefetch', on: false }
    ];

    function renderCleaner(s) {
        var junk = (s && s.junk) || {};
        var host = $('cleanGrid');
        var html = '';
        var total = 0;

        for (var i = 0; i < CLEAN_ITEMS.length; i++) {
            var item = CLEAN_ITEMS[i];
            var size = Number(junk[item.junk]) || 0;
            if (state.cleaner[item.id] === undefined) { state.cleaner[item.id] = item.on; }
            if (state.cleaner[item.id]) { total += size; }
            html += '<div class="clean-item' + (state.cleaner[item.id] ? ' on' : '') +
                '" data-clean="' + item.id + '">' +
                '<div class="row1"><span class="ico">' + iconSvg(item.icon, 15) + '</span>' +
                '<b>' + t(item.key) + '</b><span class="tick"></span></div>' +
                '<div class="size">' + fmtBytes(size) + '</div>' +
                '<small>' + t(item.sub) + '</small></div>';
        }
        host.innerHTML = html;
        setText($('cleanTotal'), fmtBytes(total));

        each(host.querySelectorAll('.clean-item'), function (node) {
            onClick(node, function () {
                var id = node.getAttribute('data-clean');
                state.cleaner[id] = !state.cleaner[id];
                if (state.cleaner[id]) { addClass(node, 'on'); } else { removeClass(node, 'on'); }
                renderCleaner(state.stats);
            });
        });
    }

    function selectedCleaners() {
        var out = [];
        for (var i = 0; i < CLEAN_ITEMS.length; i++) {
            if (state.cleaner[CLEAN_ITEMS[i].id]) { out.push(CLEAN_ITEMS[i].id); }
        }
        return out;
    }

    function runCleaner() {
        var ids = selectedCleaners();
        if (!ids.length) { return; }
        runAction('clean', ids.join(','), {
            bar: 'cleanBar',
            status: 'cleanStatus',
            quiet: true,
            onDone: function (ok, total) {
                if (ok) {
                    pushHistory('clean', ids.join(','), total, '', '');
                    toast(t('msg.optimized', fmtBytes(total)), false);
                }
            }
        });
    }

    /* ------------------------------------------------------------ startup */
    function renderStartup(s) {
        var host = $('startupList');
        if (!host) { return; }
        var items = (s && s.startup) || [];
        if (!items.length) {
            host.innerHTML = '<div class="empty-state">' + t('speed.noStartup') + '</div>';
            return;
        }
        var html = '';
        for (var i = 0; i < items.length; i++) {
            html += '<div class="row-item">' +
                '<span class="ico">' + iconSvg('power', 15) + '</span>' +
                '<div class="row-txt"><b>' + items[i].name + '</b>' +
                '<small>' + (items[i].command || items[i].location || '') + '</small></div></div>';
        }
        host.innerHTML = html;
    }

    /* ------------------------------------------------------------ benchmark */
    function benchCell(label, value, unit) {
        return '<div class="bench-cell"><small>' + label + '</small><b>' + value +
            (unit ? ' <span style="font-size:10px;color:#7c7c85;">' + unit + '</span>' : '') +
            '</b></div>';
    }

    function drawWave(values) {
        var canvas = $('benchWave');
        if (!canvas || !canvas.getContext) { return; }
        var ctx = canvas.getContext('2d');
        var W = canvas.width, H = canvas.height;
        ctx.clearRect(0, 0, W, H);
        if (!values.length) { return; }

        var max = 1;
        for (var i = 0; i < values.length; i++) { if (values[i] > max) { max = values[i]; } }

        var stepX = W / Math.max(1, values.length - 1);
        var grad = ctx.createLinearGradient(0, 0, 0, H);
        grad.addColorStop(0, 'rgba(255,255,255,0.35)');
        grad.addColorStop(1, 'rgba(255,255,255,0.01)');

        ctx.beginPath();
        ctx.moveTo(0, H);
        for (var j = 0; j < values.length; j++) {
            var x = j * stepX;
            var y = H - (values[j] / max) * (H - 12) - 6;
            ctx.lineTo(x, y);
        }
        ctx.lineTo(W, H);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();

        ctx.beginPath();
        for (var k = 0; k < values.length; k++) {
            var px = k * stepX;
            var py = H - (values[k] / max) * (H - 12) - 6;
            if (k === 0) { ctx.moveTo(px, py); } else { ctx.lineTo(px, py); }
        }
        ctx.strokeStyle = 'rgba(255,255,255,0.9)';
        ctx.lineWidth = 1.5;
        ctx.stroke();
    }

    function loadBench() {
        var text = readFile(BENCH_FILE);
        if (!text) { return; }
        try {
            var data = JSON.parse(text);
            if (data && data.score) { state.bench = data; renderBench(); }
        } catch (e) { }
    }

    function saveBench() {
        if (state.bench) { writeFile(BENCH_FILE, JSON.stringify(state.bench)); }
    }

    function renderBench() {
        var b = state.bench;
        var score = b ? b.score : null;
        setText($('benchScore'), score ? String(score) : '--');
        setText($('benchNote'), b ? t('bench.done') : t('bench.note'));

        var html = '';
        if (b) {
            html += benchCell(t('bench.cpu'), b.cpu, t('bench.ops'));
            html += benchCell(t('bench.memory'), b.memory, t('bench.mbps'));
            html += benchCell(t('bench.write'), b.write, t('bench.mbps'));
            html += benchCell(t('bench.read'), b.read, t('bench.mbps'));
            html += benchCell(t('bench.proc'), b.processes, '');
        }
        $('benchGrid').innerHTML = html;
        if (b && b.wave) { drawWave(b.wave); }
        else { drawWave([]); }
    }

    function runBenchmark() {
        var values = [];
        state.benchValues = values;
        setText($('benchScore'), '--');
        setText($('benchNote'), t('bench.note'));

        var pulse = window.setInterval(function () {
            var last = values.length ? values[values.length - 1] : 40;
            var next = Math.max(8, Math.min(100, last + (Math.random() * 46 - 23)));
            values.push(next);
            while (values.length > 90) { values.shift(); }
            drawWave(values);
        }, 120);

        var result = { cpu: 0, memory: 0, write: 0, read: 0, processes: 0, score: 0 };

        runAction('benchmark', '', {
            status: 'benchStatus',
            quiet: true,
            patience: 120000,
            noRefresh: true,
            onLine: function (line) {
                if (line.indexOf('BENCH|') !== 0) { return; }
                var parts = line.split('|');
                var key = parts[1];
                var value = parseFloat(parts[2]);
                if (isNaN(value)) { return; }
                if (key === 'cpu') { result.cpu = Math.round(value); }
                if (key === 'memory') { result.memory = Math.round(value); }
                if (key === 'writing') { result.write = Math.round(value); }
                if (key === 'reading') { result.read = Math.round(value); }
                if (key === 'processes') { result.processes = Math.round(value); }
                if (key === 'score') { result.score = Math.round(value); }
            },
            onDone: function (ok) {
                window.clearInterval(pulse);
                if (ok && result.score) {
                    result.wave = values.slice(0);
                    state.bench = result;
                    saveBench();
                    renderBench();
                    pushHistory('benchmark', '', 0, '', '');
                    toast(t('act.benchmark'), false);
                } else {
                    setText($('benchNote'), t('msg.error'));
                }
            }
        });
        setText($('benchStatus'), t('bench.running'));
    }

    /* ------------------------------------------------------------ analysis */
    var AREAS = [
        { id: 'system', icon: 'windows', key: 'an.lbl.system', sub: 'an.sub.system' },
        { id: 'processor', icon: 'cpu', key: 'an.lbl.processor', sub: 'an.sub.processor' },
        { id: 'memory', icon: 'ram', key: 'an.lbl.memory', sub: 'an.sub.memory' },
        { id: 'storage', icon: 'disk', key: 'an.lbl.storage', sub: 'an.sub.storage' },
        { id: 'graphics', icon: 'gpu', key: 'an.lbl.graphics', sub: 'an.sub.graphics' },
        { id: 'processes', icon: 'process', key: 'an.lbl.processes', sub: 'an.sub.processes' }
    ];

    function areaValue(id, s) {
        if (!s) { return '--'; }
        if (id === 'system') { return (s.os || 'Windows') + (s.winVer ? ' \u00b7 ' + s.winVer : ''); }
        if (id === 'processor') { return (s.cpu || '--') + (s.cores ? ' \u00b7 ' + s.cores + ' cores' : ''); }
        if (id === 'memory') { return fmtBytes(s.ramTotal || 0) + ' RAM' + (s.ramSpeed ? ' \u00b7 ' + s.ramSpeed + ' MHz' : ''); }
        if (id === 'storage') {
            var disk = sysDisk(s);
            var kind = s.mediaType === 'SSD' ? 'SSD ' : (s.mediaType === 'HDD' ? 'HDD ' : '');
            return kind + (disk ? fmtBytes(disk.total) : '--');
        }
        if (id === 'graphics') { return s.gpu || '--'; }
        if (id === 'processes') { return (s.processes || 0) + ' processes \u00b7 ' + (s.services || 0) + ' services'; }
        return '--';
    }

    function buildChecklist() {
        var host = $('anChecks');
        if (!host) { return; }
        var html = '';
        for (var i = 0; i < AREAS.length; i++) {
            html += '<div class="chk" data-area="' + AREAS[i].id + '">' +
                '<span class="box ico">' + iconSvg(AREAS[i].icon, 14) + '</span>' +
                '<span>' + t(AREAS[i].key) + '</span>' +
                '<span class="mark ico">' + iconSvg('check', 15) + '</span></div>';
        }
        host.innerHTML = html;
    }

    function buildFoundCards() {
        var host = $('anFound');
        if (!host) { return; }
        var html = '';
        for (var i = 0; i < AREAS.length; i++) {
            html += '<div class="found-card" data-area="' + AREAS[i].id + '">' +
                '<span class="box ico">' + iconSvg(AREAS[i].icon, 14) + '</span>' +
                '<span style="min-width:0;overflow:hidden;">' +
                '<small>' + t(AREAS[i].key) + '</small>' +
                '<b>' + t('log.wait') + '</b></span></div>';
        }
        host.innerHTML = html;
    }

    function buildNodes() {
        var host = $('anNodes');
        if (!host) { return; }
        var html = '';
        for (var i = 0; i < AREAS.length; i++) {
            var angle = (-60 + i * 60) * Math.PI / 180;
            var x = 140 + Math.cos(angle) * 104;
            var y = 140 + Math.sin(angle) * 104;
            html += '<div class="an-node" data-area="' + AREAS[i].id + '" ' +
                'style="left:' + Math.round(x) + 'px;top:' + Math.round(y) + 'px;">' +
                iconSvg(AREAS[i].icon, 14) +
                '<span class="badge ico">' + iconSvg('check', 9) + '</span></div>';
        }
        host.innerHTML = html;
    }

    function setStage(stage) {
        state.stage = stage;
        hide($('smartLanding'));
        hide($('smartAnalyzing'));
        hide($('smartResults'));
        if (stage === 'landing') { show($('smartLanding')); }
        if (stage === 'analyzing') { show($('smartAnalyzing')); }
        if (stage === 'results') { show($('smartResults')); }
    }

    function setPercent(done, total) {
        setText($('anPct'), Math.round((done / total) * 100) + '%');
        setText($('anCount'), t('an.count', done, total));
    }

    function startAnalysis() {
        switchView('optimize');
        setStage('analyzing');
        buildChecklist();
        buildFoundCards();
        buildNodes();
        setPercent(0, AREAS.length);
        setText($('anSub'), t('an.sub'));

        var index = 0;

        function markRow(area, cls) {
            var row = document.querySelector('#anChecks .chk[data-area="' + area + '"]');
            if (!row) { return; }
            removeClass(row, 'active');
            removeClass(row, 'done');
            if (cls) { addClass(row, cls); }
        }

        function markNode(area, cls) {
            var node = document.querySelector('#anNodes .an-node[data-area="' + area + '"]');
            if (!node) { return; }
            removeClass(node, 'active');
            removeClass(node, 'done');
            if (cls) { addClass(node, cls); }
        }

        function fillCard(area, value) {
            var card = document.querySelector('#anFound .found-card[data-area="' + area + '"]');
            if (!card) { return; }
            addClass(card, 'on');
            var b = card.querySelectorAll('b');
            if (b.length) { b[0].innerText = value; }
        }

        function tick() {
            if (state.stage !== 'analyzing') { return; }

            if (index > 0) {
                var prev = AREAS[index - 1].id;
                markRow(prev, 'done');
                markNode(prev, 'done');
            }
            if (index >= AREAS.length) {
                setPercent(AREAS.length, AREAS.length);
                window.setTimeout(showResults, 520);
                return;
            }

            var area = AREAS[index];
            markRow(area.id, 'active');
            markNode(area.id, 'active');
            setText($('anSub'), t(area.sub));
            fillCard(area.id, areaValue(area.id, state.stats));
            setPercent(index + 1, AREAS.length);
            index++;
            window.setTimeout(tick, 560 + Math.round(Math.random() * 260));
        }

        window.setTimeout(tick, 320);
    }

    function beginAnalyze() {
        if (state.busy) { return; }
        if (!state.stats) { getStats(true); }
        startAnalysis();
    }

    /* ------------------------------------------------------------ findings */
    function buildFindings(s) {
        var out = [];
        if (!s) { return out; }

        var junk = totalJunk(s.junk);
        if (junk > 8 * 1048576) {
            out.push({ id: 'junk', key: 'find.junk', sub: 'find.junkSub', size: junk, checked: true,
                steps: [{ action: 'clean', arg: 'temp,temp-win,updates,delivery,thumbs,recycle,dumps,inetcache' }] });
        }
        if ((s.ramUsedPct || 0) >= 60) {
            out.push({ id: 'ram', key: 'find.ram', sub: 'find.ramSub', subArg: s.ramUsedPct, size: 0, checked: true,
                steps: [{ action: 'ramtrim', arg: '' }] });
        }
        out.push({ id: 'dns', key: 'find.dns', sub: 'find.dnsSub', size: 0, checked: true,
            steps: [{ action: 'dnsflush', arg: '' }] });
        if (!s.telemetryOff) {
            out.push({ id: 'telemetry', key: 'find.telemetry', sub: 'find.telemetrySub', size: 0, checked: true,
                steps: [{ action: 'telemetry', arg: 'off' }] });
        }
        if (s.hibernate) {
            out.push({ id: 'hibernate', key: 'find.hibernate', sub: 'find.hibernateSub', size: 0, checked: true,
                steps: [{ action: 'hibernate', arg: 'off' }] });
        }
        var plan = (s.powerPlan || '').toLowerCase();
        if (plan.indexOf('balanced') >= 0) {
            out.push({ id: 'power', key: 'find.power', sub: 'find.powerSub', size: 0, checked: true,
                steps: [{ action: 'powerplan', arg: 'high' }] });
        }
        return out;
    }

    function showResults(reset) {
        state.findings = buildFindings(state.stats);
        setStage('results');

        var list = $('resList');
        list.innerHTML = '';

        if (!state.findings.length) {
            setText($('resTitle'), t('res.titleNone'));
            setText($('resLead'), t('res.leadNone'));
            hide($('btnOptimize'));
        } else {
            setText($('resTitle'), t('res.titleMany', state.findings.length));
            setText($('resLead'), t('res.lead'));
            show($('btnOptimize'));
        }

        for (var i = 0; i < state.findings.length; i++) {
            (function (item) {
                var row = document.createElement('label');
                row.className = 'res-item';
                var sub = item.subArg !== undefined ? t(item.sub, item.subArg) : t(item.sub);
                row.innerHTML =
                    '<input type="checkbox" class="cb" ' + (item.checked ? 'checked' : '') + '>' +
                    '<span class="box"></span>' +
                    '<span class="res-txt"><b>' + t(item.key) + '</b><small>' + sub + '</small></span>' +
                    '<span class="res-size">' + (item.size ? fmtBytes(item.size) : '') + '</span>';
                row.querySelectorAll('input')[0].setAttribute('data-find', item.id);
                list.appendChild(row);
            })(state.findings[i]);
        }

        if (reset !== false) {
            hide($('optProgressWrap'));
            setBar('optProgress', 0);
            setText($('optStatus'), '');
        }
    }

    function selectedFindings() {
        var out = [];
        var boxes = document.querySelectorAll('#resList .cb');
        for (var i = 0; i < boxes.length; i++) {
            if (!boxes[i].checked) { continue; }
            var id = boxes[i].getAttribute('data-find');
            for (var j = 0; j < state.findings.length; j++) {
                if (state.findings[j].id === id) { out.push(state.findings[j]); }
            }
        }
        return out;
    }

    function runOptimize() {
        var chosen = selectedFindings();
        if (run.active) { return; }

        var queue = [];
        if (state.admin) { queue.push({ action: 'restorepoint', arg: '' }); }
        for (var i = 0; i < chosen.length; i++) {
            for (var j = 0; j < chosen[i].steps.length; j++) { queue.push(chosen[i].steps[j]); }
        }
        if (!queue.length) { return; }

        show($('optProgressWrap'));
        setBar('optProgress', 0);
        var total = 0;
        var position = 0;

        function next() {
            if (position >= queue.length) {
                setText($('optStatus'), t('res.done', fmtBytes(total)));
                toast(t('msg.optimized', fmtBytes(total)), false);
                var btn = $('btnOptimize');
                if (btn) { btn.disabled = false; }
                getStats(true, function () { showResults(false); });
                return;
            }
            var step = queue[position];
            position++;
            setText($('optStatus'), t('res.running') + ': ' + actionLabel(step.action, step.arg));
            setBar('optProgress', Math.round(((position - 1) / queue.length) * 100));

            runAction(step.action, step.arg, {
                quiet: true,
                noRefresh: true,
                patience: 180000,
                onDone: function (ok, size) {
                    if (ok) {
                        total += size || 0;
                        var undo = undoFor(step.action, step.arg);
                        pushHistory(step.action, step.arg, size || 0,
                            undo ? undo[0] : '', undo ? undo[1] : '');
                    }
                    setBar('optProgress', Math.round((position / queue.length) * 100));
                    next();
                }
            });
        }

        next();
    }

    /* ------------------------------------------------------------ render */
    function renderStats(s) {
        if (!s) { return; }
        var disk = sysDisk(s);

        renderDashboard(s);
        renderCleaner(s);
        renderStartup(s);

        setText($('ramFree'), fmtBytes(s.ramFree || 0));
        setText($('startupCount'), String(s.startupCount || 0));
        highlightPower(s.powerPlan);

        setSwitch('swTelemetry', !!s.telemetryOff);
        setSwitch('swAdId', !!s.adIdOff);
        setSwitch('swHibernate', !s.hibernate);
        setSwitch('swVisualFx', Number(s.visualFx) === 2);

        if (s.admin && !state.admin) { state.admin = true; }
        updateAdminPill();

        if (disk) {
            setText($('valDisk'), (disk.usedPct || 0) + '%');
            setText($('valDisk2'), (disk.usedPct || 0) + '%');
        }
        if (state.live) { renderLive(state.live); }

        if (state.stage === 'analyzing') {
            each(document.querySelectorAll('#anFound .found-card.on'), function (card) {
                var area = card.getAttribute('data-area');
                var b = card.querySelectorAll('b');
                if (b.length) { b[0].innerText = areaValue(area, s); }
            });
        }
    }

    function renderLive(l) {
        var cpu = Number(l.cpuLoad) || 0;
        var ram = Number(l.ramUsedPct) || 0;
        var disk = 0;
        if (l.disks && l.disks.length) {
            disk = l.disks[0].usedPct || 0;
            var s = state.stats;
            if (s && s.sysDrive) {
                for (var i = 0; i < l.disks.length; i++) {
                    if (l.disks[i].letter === s.sysDrive) { disk = l.disks[i].usedPct || 0; }
                }
            }
        }

        setText($('valCpu'), cpu + '%');
        setText($('valRam'), ram + '%');
        setText($('valDisk'), disk + '%');
        setText($('valCpu2'), cpu + '%');
        setText($('valRam2'), ram + '%');
        setText($('valDisk2'), disk + '%');

        applyBar('barCpu', cpu);
        applyBar('barRam', ram);
        applyBar('barDisk', disk);
        applyBar('barCpu2', cpu);
        applyBar('barRam2', ram);
        applyBar('barDisk2', disk);

        state.cpuHistory.push(cpu);
        while (state.cpuHistory.length > 60) { state.cpuHistory.shift(); }
        drawSpark('spark');
        drawSpark('spark2');

        if (l.ramFree) { setText($('ramFree'), fmtBytes(l.ramFree)); }
        setText($('liveNote'), l.cpu || '');
    }

    function applyBar(id, pct) {
        var el = $(id);
        if (!el) { return; }
        el.style.width = Math.max(0, Math.min(100, pct)) + '%';
        if (pct >= 85) { el.className = 'bad'; }
        else if (pct >= 65) { el.className = 'warn'; }
        else { el.className = ''; }
    }

    function drawSpark(id) {
        var canvas = $(id);
        if (!canvas || !canvas.getContext) { return; }
        var ctx = canvas.getContext('2d');
        var w = canvas.width, h = canvas.height;
        ctx.clearRect(0, 0, w, h);
        var data = state.cpuHistory;
        if (data.length < 2) { return; }

        var stepX = w / Math.max(1, data.length - 1);
        var grad = ctx.createLinearGradient(0, 0, 0, h);
        grad.addColorStop(0, 'rgba(255,255,255,0.30)');
        grad.addColorStop(1, 'rgba(255,255,255,0.01)');

        ctx.beginPath();
        ctx.moveTo(0, h);
        for (var i = 0; i < data.length; i++) {
            ctx.lineTo(i * stepX, h - (data[i] / 100) * (h - 4) - 2);
        }
        ctx.lineTo(w, h);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();

        ctx.beginPath();
        for (var j = 0; j < data.length; j++) {
            var x = j * stepX;
            var y = h - (data[j] / 100) * (h - 4) - 2;
            if (j === 0) { ctx.moveTo(x, y); } else { ctx.lineTo(x, y); }
        }
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.lineWidth = 1.4;
        ctx.stroke();
    }

    function setSwitch(id, value) {
        var el = $(id);
        if (!el) { return; }
        if (value) { addClass(el, 'on'); } else { removeClass(el, 'on'); }
    }

    function highlightPower(plan) {
        var name = (plan || '').toLowerCase();
        var high = name.indexOf('high') >= 0 || name.indexOf('performance') >= 0;
        each(document.querySelectorAll('#powerSeg .seg'), function (seg) {
            var p = seg.getAttribute('data-plan');
            if ((p === 'high' && high) || (p === 'balanced' && !high)) { addClass(seg, 'active'); }
            else { removeClass(seg, 'active'); }
        });
    }

    function renderHistory() {
        var host = $('historyList');
        if (!host) { return; }
        if (!state.history.length) {
            host.innerHTML = '<div class="empty-state">' + t('chg.empty') + '</div>';
            return;
        }
        var html = '';
        for (var i = 0; i < state.history.length; i++) {
            var h = state.history[i];
            var label = actionLabel(h.action, h.arg);
            var extra = h.size > 0 ? ' \u00b7 ' + t('chg.freed', fmtBytes(h.size)) : '';
            var icon = h.action === 'clean' || h.action === 'quickboost' ? 'broom' :
                (h.action === 'ramtrim' ? 'ram' : (h.action === 'dnsflush' ? 'wifi' :
                    (h.action === 'restorepoint' ? 'target' :
                        (h.action === 'benchmark' ? 'chart' : 'sliders'))));
            html += '<div class="hist-item">' +
                '<span class="ico">' + iconSvg(icon, 16) + '</span>' +
                '<span class="hist-txt"><b>' + label + '</b><small>' + h.time + extra + '</small></span>' +
                (h.undoAction ? '<button class="btn-ghost small" data-undo="' + i + '">' +
                    t('chg.undo') + '</button>' : '') +
                '</div>';
        }
        host.innerHTML = html;

        each(host.querySelectorAll('button[data-undo]'), function (btn) {
            onClick(btn, function () {
                var index = parseInt(btn.getAttribute('data-undo'), 10);
                var entry = state.history[index];
                if (!entry || !entry.undoAction) { return; }
                askConfirm(t('msg.undo'), t('msg.undoBody'), function () {
                    runAction(entry.undoAction, entry.undoArg, {
                        quiet: true,
                        log: 'speedLog',
                        onDone: function (ok) {
                            if (ok) {
                                state.history.splice(index, 1);
                                saveHistory();
                                renderHistory();
                                toast(t('msg.undoDone'), false);
                            }
                        }
                    });
                });
            });
        });
    }

    /* ------------------------------------------------------------ navigation */
    function switchView(name) {
        state.view = name;
        each(document.querySelectorAll('#tabs .tab'), function (tab) {
            if (tab.getAttribute('data-view') === name) { addClass(tab, 'active'); }
            else { removeClass(tab, 'active'); }
        });
        each(document.querySelectorAll('.rail-item[data-view]'), function (item) {
            if (item.getAttribute('data-view') === name) { addClass(item, 'active'); }
            else { removeClass(item, 'active'); }
        });
        each(document.querySelectorAll('.view'), function (view) {
            if (view.id === 'view-' + name) { addClass(view, 'active'); }
            else { removeClass(view, 'active'); }
        });
        var content = $('content');
        if (content) { content.scrollTop = 0; }
        if (name === 'changed') { renderHistory(); }
    }

    /* ------------------------------------------------------------ admin */
    function updateAdminPill() {
        var pill = $('adminPill');
        if (!pill) { return; }
        if (state.admin) {
            pill.className = 'pill-admin';
            pill.innerText = t('pill.admin');
        } else {
            pill.className = 'pill-admin warn';
            pill.innerText = t('pill.limited');
        }
    }

    function detectAdmin() {
        try { state.admin = (sh.Run('cmd.exe /c net session >nul 2>&1', 0, true) === 0); }
        catch (e) { state.admin = false; }
        updateAdminPill();
    }

    function elevate() {
        try {
            shellApp.ShellExecute('mshta.exe', '"' + HTA_FILE + '"', '', 'runas', 1);
            window.setTimeout(function () { window.close(); }, 700);
        } catch (e) { toast(t('msg.error'), true); }
    }

    /* ------------------------------------------------------------ ask box */
    var ASK_ITEMS = [
        { q: 'Analyze my PC', icon: 'spark', run: function () { beginAnalyze(); } },
        { q: 'Clean junk files', icon: 'broom', run: function () { switchView('cleaner'); runCleaner(); } },
        { q: 'Trim memory', icon: 'ram', run: function () { switchView('speed'); runQuick('ramtrim', '', 'speedLog', 'speedStatus'); } },
        { q: 'Flush DNS cache', icon: 'wifi', run: function () { switchView('speed'); runQuick('dnsflush', '', 'speedLog', 'speedStatus'); } },
        { q: 'Set power plan to high', icon: 'bolt', run: function () { switchView('speed'); runQuick('powerplan', 'high', 'speedLog', 'speedStatus'); } },
        { q: 'Disable telemetry', icon: 'shield', run: function () { switchView('privacy'); } },
        { q: 'Run a benchmark', icon: 'chart', run: function () { switchView('benchmark'); runBenchmark(); } },
        { q: 'Startup apps', icon: 'power', run: function () { switchView('speed'); } },
        { q: 'What changed', icon: 'history', run: function () { switchView('changed'); } }
    ];

    function renderAsk(query) {
        var host = $('askResults');
        if (!host) { return; }
        var q = (query || '').toLowerCase();
        var html = '';
        var shown = 0;
        state.askMatches = [];
        for (var i = 0; i < ASK_ITEMS.length && shown < 6; i++) {
            if (q && ASK_ITEMS[i].q.toLowerCase().indexOf(q) < 0) { continue; }
            state.askMatches.push(i);
            html += '<div class="ask-row" data-ask="' + i + '">' +
                '<span class="ico">' + iconSvg(ASK_ITEMS[i].icon, 15) + '</span>' +
                '<span>' + ASK_ITEMS[i].q + '</span>' +
                '<span class="hint">Enter</span></div>';
            shown++;
        }
        host.innerHTML = html || '<div class="ask-row"><span>' + t('ask.none') + '</span></div>';
        show(host);

        each(host.querySelectorAll('.ask-row[data-ask]'), function (row) {
            onClick(row, function () {
                runAsk(parseInt(row.getAttribute('data-ask'), 10));
            });
        });
    }

    function runAsk(index) {
        if (index === undefined || index === null || !ASK_ITEMS[index]) { return; }
        hide($('askResults'));
        $('askInput').value = '';
        ASK_ITEMS[index].run();
    }

    function runAskFirst() {
        if (!state.askMatches.length) {
            renderAsk($('askInput').value);
            return;
        }
        runAsk(state.askMatches[0]);
    }

    function runQuick(action, arg, logId, statusId) {
        runAction(action, arg, {
            log: logId,
            status: statusId,
            quiet: true,
            patience: 60000,
            onDone: function (ok, size, message) {
                if (ok) {
                    var undo = undoFor(action, arg);
                    pushHistory(action, arg, size, undo ? undo[0] : '', undo ? undo[1] : '');
                    toast(actionLabel(action, arg), false);
                }
            }
        });
    }

    /* ------------------------------------------------------------ boot */
    function applyLanguage() {
        each(document.querySelectorAll('[data-i18n]'), function (el) {
            var key = el.getAttribute('data-i18n');
            var text = t(key);
            if (text !== key) { el.innerText = text; }
        });
        each(document.querySelectorAll('[data-i18n-ph]'), function (el) {
            el.placeholder = t(el.getAttribute('data-i18n-ph'));
        });
        updateAdminPill();
        if (state.stats) { renderStats(state.stats); }
        if (state.stage === 'results' && state.findings.length) { showResults(false); }
        if (state.stage === 'analyzing') { buildChecklist(); buildFoundCards(); }
        renderBench();
    }

    function bind() {
        onClickAll('.rail-item[data-view]', function (item) {
            switchView(item.getAttribute('data-view'));
        });
        onClickAll('#tabs .tab', function (tab) {
            switchView(tab.getAttribute('data-view'));
        });
        onClickAll('[data-goto]', function (link) {
            switchView(link.getAttribute('data-goto'));
        });

        onClick($('adminPill'), function () {
            if (state.admin) { toast(t('pill.admin'), false); return; }
            askConfirm(t('msg.elevate'), t('msg.elevateBody'), elevate);
        });

        onClick($('btnTray'), function () {
            toast(t('msg.tray'), false);
            window.setTimeout(function () { window.close(); }, 500);
        });
        onClick($('btnLang'), function () {
            state.lang = state.lang === 'en' ? 'ur' : 'en';
            saveSettings();
            applyLanguage();
            renderHistory();
            toast(state.lang === 'ur' ? 'Zubaan: Roman Urdu' : 'Language: English', false);
        });
        onClick($('btnAbout'), function () {
            toast(t('msg.about', APP_VERSION, CREATOR), false);
        });
        onClick($('railAvatar'), function () {
            toast(t('msg.about', APP_VERSION, CREATOR), false);
        });
        onClick($('railCrown'), function () {
            shellApp.ShellExecute(REPO_URL, '', '', 'open', 1);
        });
        onClick($('railSettings'), function () {
            shellApp.ShellExecute('explorer.exe', '"' + APP_DIR + '"', '', 'open', 1);
        });
        onClick($('btnCreator'), function () {
            shellApp.ShellExecute(REPO_URL, '', '', 'open', 1);
        });

        onClick($('btnOptimizeNow'), function () { beginAnalyze(); });
        onClick($('btnAnalyze'), beginAnalyze);
        onClick($('btnReanalyze'), function () {
            if (run.active) { return; }
            beginAnalyze();
        });
        onClick($('btnOptimize'), function () {
            runOptimize();
            $('btnOptimize').disabled = true;
        });

        onClick($('btnCleanAll'), runCleaner);
        onClick($('btnBench'), function () {
            if (run.active) { return; }
            runBenchmark();
        });

        onClickAll('#powerSeg .seg', function (seg) {
            var plan = seg.getAttribute('data-plan');
            runQuick('powerplan', plan === 'high' ? 'high' : 'balanced', 'speedLog', 'speedStatus');
        });

        onClick($('btnStartupTask'), function () {
            try { sh.Run('taskmgr.exe /0 /startup', 1, false); } catch (e) { }
        });

        onClickAll('[data-action]', function (btn) {
            runQuick(btn.getAttribute('data-action'), btn.getAttribute('data-arg') || '',
                btn.getAttribute('data-log') || 'speedLog',
                btn.getAttribute('data-status') || 'speedStatus');
        });

        onClick($('swTelemetry'), function (el) { toggleSwitch(el, 'telemetry', !hasClass(el, 'on'), 'off', 'privStatus'); });
        onClick($('swAdId'), function (el) { toggleSwitch(el, 'adid', !hasClass(el, 'on'), 'off', 'privStatus'); });
        onClick($('swHibernate'), function (el) { toggleSwitch(el, 'hibernate', !hasClass(el, 'on'), 'off', 'privStatus'); });
        onClick($('swVisualFx'), function (el) { toggleSwitch(el, 'visualfx', !hasClass(el, 'on'), 'performance', 'privStatus'); });

        onClick($('btnClearHistory'), function () {
            state.history = [];
            saveHistory();
            renderHistory();
            toast(t('msg.cleared'), false);
        });

        onClick($('modalCancel'), closeModal);
        onClick($('modalOk'), function () {
            var cb = modalCallback;
            closeModal();
            if (cb) { cb(); }
        });

        var askInput = $('askInput');
        on(askInput, 'focus', function () { addClass($('askBox'), 'focus'); renderAsk(askInput.value); });
        on(askInput, 'blur', function () {
            removeClass($('askBox'), 'focus');
            window.setTimeout(function () { hide($('askResults')); }, 180);
        });
        on(askInput, 'keyup', function (ev) {
            var e = ev || window.event;
            if (e.keyCode === 27) { hide($('askResults')); askInput.value = ''; return; }
            if (e.keyCode === 13) {
                runAskFirst();
                return;
            }
            renderAsk(askInput.value);
        });
        onClick($('btnAsk'), function () {
            if (!state.askMatches.length) { renderAsk(askInput.value); }
            runAskFirst();
        });

        document.onkeydown = function (ev) {
            var e = ev || window.event;
            if (e.keyCode === 27) { closeModal(); hide($('askResults')); }
            if (e.ctrlKey && e.keyCode === 75) {
                try { $('askInput').focus(); } catch (err) { }
                if (e.preventDefault) { e.preventDefault(); }
                return false;
            }
        };
    }

    function toggleSwitch(el, action, turnOn, offValue, statusId) {
        var arg = (action === 'telemetry' || action === 'adid' || action === 'hibernate')
            ? (turnOn ? offValue : 'on')
            : (turnOn ? offValue : 'default');

        askConfirm(t('msg.confirm'), t('msg.confirmBody'), function () {
            setSwitch(el.id, turnOn);
            runAction(action, arg, {
                quiet: true,
                status: statusId,
                onDone: function (ok) {
                    if (!ok) { setSwitch(el.id, !turnOn); return; }
                    var undo = undoFor(action, arg);
                    pushHistory(action, arg, 0, undo ? undo[0] : '', undo ? undo[1] : '');
                }
            });
        });
    }

    function boot() {
        paintIcons(document);
        loadSettings();
        detectAdmin();
        loadHistory();
        loadBench();
        bind();
        applyLanguage();
        switchView('mypc');
        setStage('landing');
        startSpheres();
        clearLog('speedLog');
        renderHistory();
        renderBench();
        getStats(true);
        getLive();
        window.setInterval(getLive, 2200);
        window.setInterval(function () { getStats(true); }, 45000);
        if (!state.admin) {
            window.setTimeout(function () { toast(t('msg.notAdmin'), false); }, 2600);
        }
    }

    window.onload = boot;
})();
