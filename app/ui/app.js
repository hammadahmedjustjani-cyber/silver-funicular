/* ==========================================================================
   Zyon Optimizer 3.1 - app.js
   Runs inside the HTA (MSHTML / IE11). Plain ES5, no build step, no libraries.
   Creator: Hammad.  Free for everyone.
   ========================================================================== */

(function () {
    'use strict';

    /* ------------------------------------------------------------ host */
    var sh = new ActiveXObject('WScript.Shell');
    var fso = new ActiveXObject('Scripting.FileSystemObject');
    var shellApp = new ActiveXObject('Shell.Application');

    var APP_VERSION = '3.1.0';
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
    var BOOST_FILE = TMP_DIR + '\\zyon-booster.json';
    var SETTINGS_FILE = APP_DIR + '\\zyon-settings.ini';
    var HISTORY_FILE = APP_DIR + '\\zyon-history.txt';
    var BENCH_FILE = APP_DIR + '\\zyon-benchmark.txt';
    var LOG_FILE = TMP_DIR + '\\zyon-log.txt';

    var state = {
        lang: 'en',
        admin: false,
        view: 'home',
        stats: null,
        live: null,
        busy: false,
        statsBusy: false,
        statsPending: false,
        liveBusy: false,
        boostBusy: false,
        cpuHistory: [],
        history: [],
        cleaner: {},
        bench: null,
        askMatches: [],
        dialValue: 0,
        dialTarget: 0,
        boost: null,
        scanning: false
    };

    /* ------------------------------------------------------------ icons */
    var ICONS = {
        home: '<path d="M4 10.5L12 4l8 6.5V20a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"/>',
        broom: '<path d="M20 4l-9 9"/><path d="M16 8l2 2"/><path d="M11 12l5 5-6 4-4-9z"/>',
        bolt: '<path d="M13 2L4.5 13.5H11l-1 8.5 8.5-11.5H12z"/>',
        gauge: '<path d="M12 13.5l4-4"/><path d="M3.8 18a9 9 0 1 1 16.4 0"/>',
        chart: '<path d="M4 19.5h16"/><path d="M6.5 16V9"/><path d="M11 16V5.5"/><path d="M15.5 16v-5"/><path d="M20 16v-9"/>',
        history: '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3 4v5h5"/><path d="M12 8v4.4l3 1.8"/>',
        crown: '<path d="M3 17l1.6-9 4.7 4L12 6l2.7 6 4.7-4L21 17z"/><path d="M3 20h18"/>',
        info: '<circle cx="12" cy="12" r="8.6"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r="0.9"/>',
        gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5l1.4 2.2 2.6-.6 1 2.5 2.6.9-.6 2.6 1.8 1.9-1.8 1.9.6 2.6-2.6.9-1 2.5-2.6-.6L12 21.5l-1.4-2.2-2.6.6-1-2.5-2.6-.9.6-2.6L3.2 12 5 10.1l-.6-2.6 2.6-.9 1-2.5 2.6.6z"/>',
        search: '<circle cx="11" cy="11" r="6.5"/><path d="M15.8 15.8L21 21"/>',
        minimize: '<path d="M5 12h14"/>',
        square: '<rect x="5.5" y="5.5" width="13" height="13" rx="2"/>',
        close: '<path d="M6 6l12 12"/><path d="M18 6L6 18"/>',
        plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
        arrow: '<path d="M4 12h15"/><path d="M13.5 6.5L20 12l-6.5 5.5"/>',
        check: '<path d="M4.5 12.5l5 5L20 7"/>',
        refresh: '<path d="M20.5 4.5v5.5H15"/><path d="M3.5 19.5V14H9"/><path d="M4.6 9A8 8 0 0 1 17.4 6l3.1 3"/><path d="M19.4 15A8 8 0 0 1 6.6 18l-3.1-3"/>',
        ram: '<rect x="2.5" y="8" width="19" height="8" rx="2"/><path d="M6.5 16v3"/><path d="M12 16v3"/><path d="M17.5 16v3"/><path d="M6.5 11h3"/>',
        cpu: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/><rect x="9.8" y="9.8" width="4.4" height="4.4" rx="1"/><path d="M10 3v3.5"/><path d="M14 3v3.5"/><path d="M10 17.5V21"/><path d="M14 17.5V21"/><path d="M3 10h3.5"/><path d="M3 14h3.5"/><path d="M17.5 10H21"/><path d="M17.5 14H21"/>',
        disk: '<circle cx="12" cy="12" r="8.6"/><circle cx="12" cy="12" r="2.4"/><path d="M14.6 14.6L19 19"/>',
        windows: '<rect x="3.5" y="3.5" width="7" height="7" rx="1"/><rect x="13.5" y="3.5" width="7" height="7" rx="1"/><rect x="3.5" y="13.5" width="7" height="7" rx="1"/><rect x="13.5" y="13.5" width="7" height="7" rx="1"/>',
        gpu: '<rect x="2.5" y="6.5" width="19" height="11" rx="2"/><circle cx="9" cy="12" r="2.3"/><path d="M15 10.5h3.5"/><path d="M15 13.5h3.5"/>',
        process: '<circle cx="6" cy="6" r="2.4"/><circle cx="18" cy="6" r="2.4"/><circle cx="12" cy="18" r="2.4"/><path d="M8.4 6h7.2"/><path d="M7.4 8.2L11 15.8"/><path d="M16.6 8.2L13 15.8"/>',
        trash: '<path d="M4 7h16"/><path d="M9.5 7V4.5h5V7"/><path d="M6.5 7l1 12.5h9L17.5 7"/><path d="M10.5 10.5v6"/><path d="M13.5 10.5v6"/>',
        download: '<path d="M12 4v10"/><path d="M8 11l4 4 4-4"/><path d="M4 18.5h16"/>',
        chip: '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/><rect x="9.8" y="9.8" width="4.4" height="4.4" rx="1"/><path d="M10 3v3.5"/><path d="M14 3v3.5"/><path d="M10 17.5V21"/><path d="M14 17.5V21"/><path d="M3 10h3.5"/><path d="M3 14h3.5"/><path d="M17.5 10H21"/><path d="M17.5 14H21"/>',
        cloud: '<path d="M7 18a4 4 0 0 1-.5-7.97A5 5 0 0 1 16 9.5a3.5 3.5 0 0 1 1 6.9z"/>',
        image: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="10" r="1.5"/><path d="M21 16l-5-5-9 8"/>',
        alert: '<path d="M12 3.2l9 16.6H3z"/><path d="M12 9.5v4.6"/><circle cx="12" cy="17" r="0.9"/>',
        globe: '<circle cx="12" cy="12" r="8.6"/><path d="M3.4 12h17.2"/><path d="M12 3.4c4 4 4 13.2 0 17.2"/><path d="M12 3.4c-4 4-4 13.2 0 17.2"/>',
        list: '<path d="M8.5 6.5h12"/><path d="M8.5 12h12"/><path d="M8.5 17.5h12"/><circle cx="4.4" cy="6.5" r="1"/><circle cx="4.4" cy="12" r="1"/><circle cx="4.4" cy="17.5" r="1"/>',
        terminal: '<rect x="3" y="4.5" width="18" height="15" rx="2"/><path d="M7.5 9.5l3 2.8-3 2.8"/><path d="M13 15.2h4"/>',
        power: '<path d="M12 3v8"/><path d="M6.6 6.4a8 8 0 1 0 10.8 0"/>',
        moon: '<path d="M20 14.5A8.6 8.6 0 0 1 9.5 4a8.4 8.4 0 1 0 10.5 10.5z"/>',
        shield: '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
        sliders: '<path d="M4 7h6"/><path d="M15 7h5"/><circle cx="12.5" cy="7" r="2"/><path d="M4 17h5"/><path d="M14 17h6"/><circle cx="11.5" cy="17" r="2"/>',
        undo: '<path d="M4 9h9a5.5 5.5 0 1 1 0 11H8"/><path d="M7.5 4.5L3.5 9l4 4.5"/>',
        clock: '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.4V12l3.2 2"/>',
        target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.6"/>',
        spark: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>',
        zap: '<path d="M13 2.5L5.5 13H11l-1 8.5L18.5 11H13z"/>',
        rocket: '<path d="M5 15c-1 3-1 5-1 5s2 0 5-1"/><path d="M14 4c4 0 6 2 6 6-2 5-6 9-9 10l-3-3c1-3 5-7 10-9z"/><circle cx="15" cy="9" r="1.4"/>',
        folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
    };

    function iconSvg(name, size) {
        var body = ICONS[name] || ICONS.info;
        var s = size || 15;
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
            'ask.short': 'Ask Zyon...',
            'ask.long': 'Ask Zyon: Why does my FPS drop mid-game?',
            'ask.free': 'FREE',
            'ask.go': 'Ask',
            'ask.none': 'Nothing matched. Try "clean", "boost" or "benchmark".',
            'home.health': 'PC health',
            'home.goOptimize': 'Go to Optimize',
            'home.checking': 'checking…',
            'home.smart': 'Smart Optimization',
            'home.smartSub': 'One button and Zyon analyzes, improves and applies everything safely.',
            'home.bad': 'Bad',
            'home.good': 'Good',
            'home.great': 'Great',
            'home.excellent': 'Excellent',
            'home.optimizeNow': 'Optimize now',
            'home.affects': 'What affects your health score',
            'home.games': 'Games',
            'home.goBoost': 'Go to Boost',
            'home.addGame': 'Add a game',
            'home.addGameSub': 'No boosted games yet. Open your game and add it here - the booster keeps it smooth.',
            'home.freeLabel': 'FREE FOREVER',
            'home.freeTitle': 'Everything is included',
            'home.freeText': 'No trial, no premium, no ads, no account. Boost, cleanup, diagnosis and benchmark - all free.',
            'home.creator': 'Creator: Hammad',
            'home.live': 'Right now on your PC',
            'home.goMonitor': 'Go to Monitor',
            'home.liveNote': 'Live · updates every 2 s',
            'home.upToDate': '{0} of {1} up to date',
            'home.points': '{0} pts to Excellent',
            'home.couldBeBetter': 'Could be better',
            'home.looksGood': 'Looks good',
            'home.fix': 'Fix',
            'stat.cpu': 'Processor',
            'stat.ram': 'Memory',
            'stat.disk': 'System drive',
            'clean.tabMain': 'Cleanup',
            'clean.tabAuto': 'Automatic cleanup',
            'clean.title': 'Cleanup',
            'clean.lead': 'Free up space by removing cache, temp files, logs and the Recycle Bin - all in one place.',
            'clean.canFree': 'Can free (selected)',
            'clean.clean': 'Clean',
            'clean.system': 'System',
            'clean.apps': 'Games and apps',
            'clean.cache': 'Cache',
            'clean.cacheSub': 'Files apps store to open faster.',
            'clean.temp': 'Temporary Files',
            'clean.tempSub': 'Leftovers from installs, updates and programs.',
            'clean.logs': 'Logs',
            'clean.logsSub': 'Internal Windows and program logs.',
            'clean.recycle': 'Recycle Bin',
            'clean.recycleSub': "Files you've already deleted.",
            'clean.browser': 'Browser cache',
            'clean.browserSub': 'Chrome, Edge, Opera GX and Firefox. Does not delete passwords, history or logins.',
            'clean.discord': 'Discord cache',
            'clean.discordSub': 'Images and videos Discord kept. It downloads again what it needs.',
            'clean.steam': 'Steam and Epic logs',
            'clean.steamSub': 'Launcher logs and error reports.',
            'clean.crash': 'Crash reports',
            'clean.crashSub': 'Files Windows and games save when something crashes.',
            'clean.old': 'Old Windows (Windows.old)',
            'clean.oldSub': 'The previous Windows installation, kept after a major update.',
            'clean.nothing': 'Nothing to clean',
            'clean.deep': 'Windows deep cleanup',
            'clean.deepSub': 'Removes old versions of Windows components (WinSxS folder). It can free a few GB and takes a few minutes.',
            'clean.deepWarn': 'After it, Windows updates already installed can no longer be uninstalled.',
            'clean.deepRun': 'Run deep cleanup',
            'clean.foot': "We only remove what's safe. Your personal files are never touched.",
            'clean.done': 'Cleaned {0}.',
            'home.smartDone': 'Smart Optimization done. {0} freed.',
            'scan.areas': '{0} of 6 areas checked',
            'drv.tab': 'Driver updater',
            'drv.title': 'Driver updater',
            'drv.lead': 'Live scan of GPU, chipset, audio, network, storage controllers and USB drivers — with one silent update and verify run.',
            'drv.updateAll': 'Update & verify all',
            'drv.scan': 'Scan again',
            'drv.device': 'Device',
            'drv.current': 'Current',
            'drv.latest': 'Latest',
            'drv.status': 'Status',
            'drv.ok': 'Up to date',
            'drv.upd': 'Update available',
            'drv.crit': 'Critical',
            'drv.console': 'Live status console',
            'drv.note': 'Zyon uses the Windows driver servicing stack (Windows Update + pnputil): nothing is downloaded from third-party sites, and every step is logged above.',
            'drv.tagOk': 'Up to date',
            'drv.tagUpdate': 'Update available',
            'drv.tagCritical': 'Critical',
            'drv.code': 'code {0}',
            'drv.scanning': 'Scanning hardware…',
            'drv.scanDone': '{0} drivers checked.',
            'drv.updating': 'Updating and verifying…',
            'drv.done': 'Drivers verified.',
            'drv.confirm': 'Zyon will create a restore point, ask Windows Update for driver packages, install them silently, then verify signatures, registry entries and device status codes. Problems are rolled back and retried automatically. Continue?',
            'drv.empty': 'No drivers detected yet',
            'drv.emptySub': 'Press Scan again.',
            'drv.lastScan': 'Last scan {0}',
            'boost.tab': 'Unlimited booster',
            'boost.title': 'Unlimited Time Booster',
            'boost.lead': 'Boosts memory and wipes temp files again and again - with no time limit. Once you turn it on it keeps working in the background even after you close this window.',
            'boost.off': 'booster is off',
            'boost.on': 'booster is running',
            'boost.headline': 'One click. Unlimited boosts.',
            'boost.sub': 'Boost now for an instant clean-up, or switch on the background booster and leave it - it never expires.',
            'boost.subOn': 'Working in the background. You can close Zyon and it keeps going.',
            'boost.now': 'Boost now',
            'boost.turnOn': 'Turn on background booster',
            'boost.turnOff': 'Stop background booster',
            'boost.cycles': 'Boosts done',
            'boost.freed': 'Freed by booster',
            'boost.ram': 'Free memory now',
            'boost.uptime': 'Running for',
            'boost.last': 'Last boost',
            'boost.toggle': 'Background booster',
            'boost.toggleHint': 'on till you switch it off',
            'boost.prio': 'High CPU priority',
            'boost.plan': 'Power plan',
            'boost.nagle': 'Low latency (Nagle)',
            'boost.tray': 'Tray status',
            'boost.prioOn': 'Active',
            'boost.prioOff': 'OFF',
            'boost.lowLatency': 'ON',
            'boost.offShort': 'OFF',
            'boost.trayOn': 'Running in tray',
            'boost.trayOff': '—',
            'boost.does': 'WHAT THE BOOSTER DOES',
            'boost.d1': 'Trims the working memory of every app (RAM free instantly).',
            'boost.d2': 'Deletes temp files older than one hour - never your documents.',
            'boost.d3': 'Flushes the DNS cache every few minutes so games connect fast.',
            'boost.d4': 'Repeats forever - no timer, no expiry, free.',
            'boost.bg': 'BACKGROUND MODE',
            'boost.b1': 'Keeps running after you close Zyon (hidden PowerShell worker).',
            'boost.b2': 'Survives until you press "Stop" here or from the tray icon.',
            'boost.b3': 'Shows its live status here whenever you come back.',
            'boost.b4': 'Zero cost - it is just Windows PowerShell, already on your PC.',
            'boost.started': 'Background booster started - unlimited time.',
            'boost.stopped': 'Background booster stopped.',
            'boost.boosted': 'Boost done. Freed {0}.',
            'diag.tabDiag': 'Diagnostics',
            'diag.tabInfo': 'Info',
            'diag.tabBench': 'Benchmark',
            'diag.title': 'PC Diagnosis',
            'diag.again': 'Analyze again',
            'diag.fixAll': 'Fix all',
            'diag.grade': 'Your PC grade',
            'diag.important': 'Important',
            'diag.headsUp': 'Heads up',
            'diag.upToDate': 'Up to date',
            'diag.foot': 'Every fix keeps the original value and can be undone in What changed.',
            'diag.waiting': 'Waiting for the first analysis…',
            'diag.analysing': 'Checking your PC…',
            'diag.done': 'Analysis complete - {0} things can be improved.',
            'diag.allGood': 'Everything looks good.',
            'diag.need': '{0} things to improve.',
            'diag.issue': 'issue',
            'diag.issues': 'issues',
            'diag.allgood': 'All good',
            'diag.fix': 'Fix',
            'diag.ok': 'Up to date',
            'diag.importantTag': 'Important',
            'diag.headsUpTag': 'Heads up',
            'bench.tab': 'Benchmark',
            'bench.title': 'Benchmark',
            'bench.lead': 'A real test of your CPU, memory and disk - a few seconds. Run it again after optimizing to compare.',
            'bench.start': 'Start benchmark',
            'bench.score': 'SCORE',
            'bench.note': 'Not measured yet',
            'bench.running': 'Benchmark running…',
            'bench.done': 'Finished - run it again after optimizing',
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
            'act.quickboost': 'Smart optimize',
            'act.clean': 'Junk cleaned',
            'act.ramtrim': 'Memory trimmed',
            'act.boost': 'Booster cycle',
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
            'act.benchmark': 'Benchmark run',
            'act.diskopt': 'System drive optimised',
            'act.repair': 'System files repaired',
            'act.deepclean': 'Windows deep cleanup',
            'msg.error': 'That did not work. Run as administrator and try again.',
            'msg.busy': 'Another task is still running. Give it a second.',
            'msg.done': 'Done.',
            'msg.elevate': 'Restart as administrator?',
            'msg.elevateBody': 'Windows will ask for permission. Deep cleaning and tweaks need it.',
            'msg.confirm': 'Apply this change?',
            'msg.confirmBody': 'It can be undone from the What changed screen.',
            'msg.undo': 'Undo this change?',
            'msg.undoBody': 'Windows will be set back the way it was before.',
            'msg.undoDone': 'Change undone.',
            'msg.cleared': 'List cleared.',
            'msg.notAdmin': 'Limited mode: click the Administrator chip to elevate.',
            'msg.tray': 'Zyon keeps running in the tray. Click its icon to come back.',
            'msg.about': 'Zyon Optimizer {0} · created by {1} · free for everyone',
            'msg.scan': 'Scanning your PC…'
        },
        ur: {
            'app.name': 'Zyon active',
            'ask.short': 'Zyon se poochein...',
            'ask.long': 'Zyon se poochein: mera FPS game mein kyun girta hai?',
            'ask.free': 'FREE',
            'ask.go': 'Poochein',
            'ask.none': 'Kuch match nahi hua. "clean", "boost" ya "benchmark" likhein.',
            'home.health': 'PC ki sehat',
            'home.goOptimize': 'Optimize par jayein',
            'home.checking': 'check ho raha hai…',
            'home.smart': 'Smart Optimization',
            'home.smartSub': 'Ek button aur Zyon sab kuch mehfooz tareeqe se check, behtar aur apply karta hai.',
            'home.bad': 'Kharab',
            'home.good': 'Theek',
            'home.great': 'Acha',
            'home.excellent': 'Behtareen',
            'home.optimizeNow': 'Ab optimize karein',
            'home.affects': 'Sehat par kya asar daalta hai',
            'home.games': 'Games',
            'home.goBoost': 'Boost par jayein',
            'home.addGame': 'Game add karein',
            'home.addGameSub': 'Abhi koi game boost nahi hui. Game khol kar yahan add karein - booster usay smooth rakhta hai.',
            'home.freeLabel': 'HAMESHA FREE',
            'home.freeTitle': 'Sab kuch shamil hai',
            'home.freeText': 'Koi trial, premium, ad ya account nahi. Boost, safai, diagnosis aur benchmark - sab free.',
            'home.creator': 'Banane wala: Hammad',
            'home.live': 'Is waqt aap ke PC par',
            'home.goMonitor': 'Monitor par jayein',
            'home.liveNote': 'Live · har 2 second',
            'home.upToDate': '{1} mein se {0} theek',
            'home.points': 'Behtareen tak {0} points',
            'home.couldBeBetter': 'Behtar ho sakta hai',
            'home.looksGood': 'Theek lag raha hai',
            'home.fix': 'Fix',
            'stat.cpu': 'Processor',
            'stat.ram': 'Memory',
            'stat.disk': 'System drive',
            'clean.tabMain': 'Safai',
            'clean.tabAuto': 'Automatic safai',
            'clean.title': 'Safai',
            'clean.lead': 'Cache, temp files, logs aur Recycle Bin hata kar jagah banayein - sab ek jagah.',
            'clean.canFree': 'Free ho sakta hai (selected)',
            'clean.clean': 'Saaf karein',
            'clean.system': 'System',
            'clean.apps': 'Games aur apps',
            'clean.cache': 'Cache',
            'clean.cacheSub': 'Apps jaldi kholne ke liye rakhi files.',
            'clean.temp': 'Temporary Files',
            'clean.tempSub': 'Installs, updates aur programs ka kachra.',
            'clean.logs': 'Logs',
            'clean.logsSub': 'Windows aur programs ke andaruni logs.',
            'clean.recycle': 'Recycle Bin',
            'clean.recycleSub': 'Jo files aap delete kar chuke hain.',
            'clean.browser': 'Browser cache',
            'clean.browserSub': 'Chrome, Edge, Opera GX aur Firefox. Passwords, history ya logins nahi hatte.',
            'clean.discord': 'Discord cache',
            'clean.discordSub': 'Discord ki rakhi images/videos. Zaroorat par dobara download ho jati hain.',
            'clean.steam': 'Steam aur Epic logs',
            'clean.steamSub': 'Launcher logs aur error reports.',
            'clean.crash': 'Crash reports',
            'clean.crashSub': 'Crash hone par Windows/games ki save ki hui files.',
            'clean.old': 'Purani Windows (Windows.old)',
            'clean.oldSub': 'Baray update ke baad rakhi hui purani Windows installation.',
            'clean.nothing': 'Kuch nahi hai',
            'clean.deep': 'Windows deep cleanup',
            'clean.deepSub': 'Windows components ke purane versions (WinSxS) hataata hai. Kai GB free ho sakte hain, kuch minute lagte hain.',
            'clean.deepWarn': 'Is ke baad installed Windows updates uninstall nahi ho sakte.',
            'clean.deepRun': 'Deep cleanup chalayein',
            'clean.foot': 'Hum sirf mehfooz cheezein hataate hain. Aap ki personal files ko kabhi nahi chhua jata.',
            'clean.done': '{0} saaf ho gaya.',
            'home.smartDone': 'Smart Optimization mukammal. {0} free hua.',
            'scan.areas': '6 mein se {0} areas check ho gaye',
            'drv.tab': 'Driver updater',
            'drv.title': 'Driver updater',
            'drv.lead': 'GPU, chipset, audio, network, storage aur USB drivers ka live scan — phir ek hi click mein silent update aur verify.',
            'drv.updateAll': 'Update aur verify all',
            'drv.scan': 'Dobara scan',
            'drv.device': 'Device',
            'drv.current': 'Mojooda',
            'drv.latest': 'Naya',
            'drv.status': 'Status',
            'drv.ok': 'Up to date',
            'drv.upd': 'Update available',
            'drv.crit': 'Critical',
            'drv.console': 'Live status console',
            'drv.note': 'Zyon Windows ki apni driver servicing (Windows Update + pnputil) use karta hai — kisi third-party site se kuch download nahi hota, aur har step upar log hota hai.',
            'drv.tagOk': 'Up to date',
            'drv.tagUpdate': 'Update available',
            'drv.tagCritical': 'Critical',
            'drv.code': 'code {0}',
            'drv.scanning': 'Hardware scan ho raha hai…',
            'drv.scanDone': '{0} drivers check ho gaye.',
            'drv.updating': 'Update aur verify chal raha hai…',
            'drv.done': 'Drivers verify ho gaye.',
            'drv.confirm': 'Zyon restore point banaye ga, Windows Update se driver packages mangega, unhein silently install karega, phir signatures, registry aur device status codes verify karega. Nakaam hone par rollback aur retry khud karega. Chalayein?',
            'drv.empty': 'Abhi koi driver detect nahi hua',
            'drv.emptySub': 'Dobara scan dabaiye.',
            'drv.lastScan': 'Aakhri scan {0}',
            'boost.tab': 'Unlimited booster',
            'boost.title': 'Unlimited Time Booster',
            'boost.lead': 'Memory boost aur temp files ki safai baar baar - koi time limit nahi. Aik dafa on karein to window band karne ke baad bhi background mein chalta rehta hai.',
            'boost.off': 'booster band hai',
            'boost.on': 'booster chal raha hai',
            'boost.headline': 'Aik click. Unlimited boosts.',
            'boost.sub': 'Turant safai ke liye Boost now dabaiye, ya background booster on kar ke chhor dein - yeh kabhi expire nahi hota.',
            'boost.subOn': 'Background mein kaam kar raha hai. Zyon band karein, yeh chalta rahega.',
            'boost.now': 'Boost now',
            'boost.turnOn': 'Background booster on karein',
            'boost.turnOff': 'Background booster band karein',
            'boost.cycles': 'Boosts mukammal',
            'boost.freed': 'Booster ne free kiya',
            'boost.ram': 'Abhi free memory',
            'boost.uptime': 'Chal raha hai',
            'boost.last': 'Aakhri boost',
            'boost.toggle': 'Background booster',
            'boost.toggleHint': 'jab tak aap band na karein',
            'boost.prio': 'High CPU priority',
            'boost.plan': 'Power plan',
            'boost.nagle': 'Low latency (Nagle)',
            'boost.tray': 'Tray status',
            'boost.prioOn': 'Active',
            'boost.prioOff': 'OFF',
            'boost.lowLatency': 'ON',
            'boost.offShort': 'OFF',
            'boost.trayOn': 'Tray mein chal raha',
            'boost.trayOff': '—',
            'boost.does': 'BOOSTER KYA KARTA HAI',
            'boost.d1': 'Har app ki working memory trim karta hai (RAM foran free).',
            'boost.d2': 'Aik ghante se purani temp files hataata hai - aap ke documents kabhi nahi.',
            'boost.d3': 'Har chand minute DNS cache flush karta hai taake games tez connect hon.',
            'boost.d4': 'Hamesha dohrata hai - koi timer, koi expiry, free.',
            'boost.bg': 'BACKGROUND MODE',
            'boost.b1': 'Zyon band karne ke baad bhi chalta rehta hai (chhupa PowerShell worker).',
            'boost.b2': 'Jab tak aap yahan ya tray se "Stop" na karein, chalta rehta hai.',
            'boost.b3': 'Wapas aane par apni live status yahan dikhata hai.',
            'boost.b4': 'Koi kharcha nahi - yeh Windows ka PowerShell hai jo pehle se maujood hai.',
            'boost.started': 'Background booster on - unlimited time.',
            'boost.stopped': 'Background booster band.',
            'boost.boosted': 'Boost mukammal. {0} free hua.',
            'diag.tabDiag': 'Diagnostics',
            'diag.tabInfo': 'Info',
            'diag.tabBench': 'Benchmark',
            'diag.title': 'PC Diagnosis',
            'diag.again': 'Dobara check karein',
            'diag.fixAll': 'Sab fix karein',
            'diag.grade': 'Aap ke PC ka grade',
            'diag.important': 'Important',
            'diag.headsUp': 'Dhyan dein',
            'diag.upToDate': 'Theek hai',
            'diag.foot': 'Har fix purani value yaad rakhta hai aur "Kya badla" se wapas ho sakta hai.',
            'diag.waiting': 'Pehle analysis ka intezar…',
            'diag.analysing': 'Aap ka PC check ho raha hai…',
            'diag.done': 'Analysis mukammal - {0} cheezein behtar ho sakti hain.',
            'diag.allGood': 'Sab theek lag raha hai.',
            'diag.need': '{0} cheezein behtar ho sakti hain.',
            'diag.issue': 'masla',
            'diag.issues': 'masle',
            'diag.allgood': 'Sab theek',
            'diag.fix': 'Fix',
            'diag.ok': 'Theek hai',
            'diag.importantTag': 'Important',
            'diag.headsUpTag': 'Dhyan dein',
            'bench.tab': 'Benchmark',
            'bench.title': 'Benchmark',
            'bench.lead': 'CPU, memory aur disk ka asli test - chund second. Optimize ke baad dobara chalayein.',
            'bench.start': 'Benchmark shuru karein',
            'bench.score': 'SCORE',
            'bench.note': 'Abhi naapa nahi gaya',
            'bench.running': 'Benchmark chal raha hai…',
            'bench.done': 'Mukammal - optimize ke baad dobara chalayein',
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
            'act.quickboost': 'Smart optimize',
            'act.clean': 'Junk saaf hua',
            'act.ramtrim': 'Memory trim hui',
            'act.boost': 'Booster cycle',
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
            'act.benchmark': 'Benchmark chala',
            'act.diskopt': 'System drive optimize hui',
            'act.repair': 'System files repair huin',
            'act.deepclean': 'Windows deep cleanup',
            'msg.error': 'Yeh kaam nahi hua. Administrator ke tor par chala kar dobara koshish karein.',
            'msg.busy': 'Ek kaam abhi chal raha hai. Zara intezar karein.',
            'msg.done': 'Ho gaya.',
            'msg.elevate': 'Administrator ke tor par restart karein?',
            'msg.elevateBody': 'Windows ijazat mangega. Gehri safai aur tweaks ke liye zaroori hai.',
            'msg.confirm': 'Yeh tabdeeli apply karein?',
            'msg.confirmBody': 'Ise "Kya badla" screen se wapas kiya ja sakta hai.',
            'msg.undo': 'Yeh tabdeeli wapas karein?',
            'msg.undoBody': 'Windows waisa hi ho jayega jaisa pehle tha.',
            'msg.undoDone': 'Tabdeeli wapas ho gayi.',
            'msg.cleared': 'List saaf ho gayi.',
            'msg.notAdmin': 'Limited mode: elevate karne ke liye Administrator chip par click karein.',
            'msg.tray': 'Zyon tray mein chal raha rahega. Wapas aane ke liye icon par click karein.',
            'msg.about': 'Zyon Optimizer {0} · banane wala {1} · sab ke liye free',
            'msg.scan': 'PC scan ho raha hai…'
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

    /* ------------------------------------------------------------ dom */
    function $(id) { return document.getElementById(id); }

    function esc(text) {
        if (text === undefined || text === null) { return ''; }
        return String(text)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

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

    /* ------------------------------------------------------------ format */
    function fmtBytes(bytes) {
        var b = Number(bytes) || 0;
        if (b <= 0) { return '0 B'; }
        if (b >= 1073741824) { return (b / 1073741824).toFixed(2) + ' GB'; }
        if (b >= 1048576) { return Math.round(b / 1048576) + ' MB'; }
        if (b >= 1024) { return Math.round(b / 1024) + ' KB'; }
        return Math.round(b) + ' B';
    }

    function fmtDuration(ms) {
        var secs = Math.floor((Number(ms) || 0) / 1000);
        if (secs < 60) { return secs + 's'; }
        var mins = Math.floor(secs / 60);
        if (mins < 60) { return mins + 'm ' + (secs % 60) + 's'; }
        var hours = Math.floor(mins / 60);
        return hours + 'h ' + (mins % 60) + 'm';
    }

    function pad2(n) { return n < 10 ? '0' + n : '' + n; }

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

    function logError(text) {
        try {
            var d = new Date();
            var line = d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()) +
                ' ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds()) +
                '  ' + text + '\r\n';
            var f = fso.OpenTextFile(LOG_FILE, 8, true);
            f.Write(line);
            f.Close();
        } catch (e) { }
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

    /* ------------------------------------------------------------ toasts */
    function toast(message, isError) {
        var host = $('toasts');
        if (!host) { return; }
        var box = document.createElement('div');
        box.className = 'toast' + (isError ? ' err' : '');
        box.innerHTML = '<span class="ico">' + iconSvg(isError ? 'alert' : 'check', 15) +
            '</span><span>' + message + '</span>';
        host.appendChild(box);
        window.setTimeout(function () {
            addClass(box, 'out');
            window.setTimeout(function () {
                if (box.parentNode) { box.parentNode.removeChild(box); }
            }, 320);
        }, 4200);
    }

    var modalCallback = null;

    function askConfirm(title, body, onOk) {
        setText($('modalTitle'), title);
        $('modalBody').innerHTML = body;
        modalCallback = onOk;
        removeClass($('modal'), 'hidden');
    }

    function closeModal() {
        addClass($('modal'), 'hidden');
        modalCallback = null;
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
        var patience = o.patience || 30000;

        if (o.bar) { setBar(o.bar, 0); }
        if (o.status) { setText($(o.status), ''); }
        if (o.wheel) { dialWheel(o.wheel, true, 0); }
        if (o.scan) { scannerStart(); }

        function handleLine(line) {
            if (!line) { return; }
            if (o.onLine) { o.onLine(line); }
            var parts = line.split('|');
            var kind = parts[0];
            if (kind === 'LOG') {
                if (o.log) { appendLog(o.log, parts.slice(1).join('|')); }
            } else if (kind === 'STEP') {
                if (o.status && parts[3]) { setText($(o.status), parts[3]); }
                if (o.log && parts[3]) { appendLog(o.log, parts[1] + ': ' + parts[3]); }
            } else if (kind === 'PCT') {
                var pct = parseInt(parts[1], 10);
                if (!isNaN(pct) && pct >= 0) {
                    if (o.bar) { setBar(o.bar, pct); }
                    if (o.wheel) { dialWheel(o.wheel, true, pct); }
                    if (o.scan) { scannerSetPct(pct); }
                }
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
            if (o.wheel) {
                var wd = dials[o.wheel];
                if (wd) {
                    wd.busyPct = 100;
                    window.setTimeout(function () { dialWheel(o.wheel, false); }, ok ? 500 : 0);
                }
            }
            if (o.scan) {
                scannerSetPct(100);
                window.setTimeout(scannerStop, ok ? 700 : 0);
            }
            if (!ok) {
                logError('action ' + action + ' failed: ' + (message || 'unknown'));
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

        if (!runScript(o.script || 'actions.ps1', '-Action ' + action + (arg ? ' -Arg "' + arg + '"' : '') +
                ' -Progress "' + PROGRESS_FILE + '"')) {
            finish(false, 'spawn');
        }
    }

    function setBar(id, pct) {
        var el = $(id);
        if (!el) { return; }
        el.style.width = Math.max(0, Math.min(100, pct)) + '%';
    }

    function appendLog(id, text) {
        var el = $(id);
        if (!el) { return; }
        var ln = document.createElement('div');
        ln.className = 'ln';
        ln.innerText = text;
        el.appendChild(ln);
        el.scrollTop = el.scrollHeight;
        while (el.childNodes.length > 200) { el.removeChild(el.firstChild); }
    }

    /* ------------------------------------------------------------ stats */
    function getStats(quiet, callback) {
        if (state.statsBusy) {
            state.statsPending = true;
            if (callback) { window.setTimeout(function () { callback(state.stats); }, 700); }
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
            if (tries > 450) {
                window.clearInterval(timer);
                state.statsBusy = false;
                logError('stats.ps1 produced no JSON within 90s');
                toast(t('msg.error'), true);
                if (callback) { callback(null); }
            }
        }, 200);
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
            if (tries > 60) { window.clearInterval(timer); state.liveBusy = false; }
        }, 170);
    }

    /* ==========================================================================
       THE DIAL  -  the clock-circle animation from the original app.
       Ring of 64 radial ticks, clockwise from 12 o'clock, bright ticks for the
       current value, a soft comet glow on the head that keeps breathing.
       ========================================================================== */
    var dials = {};

    function dialInit(id) {
        var canvas = $(id);
        if (!canvas || !canvas.getContext) { return null; }
        var d = {
            canvas: canvas,
            ctx: canvas.getContext('2d'),
            value: 0,
            target: 0,
            phase: 0,
            color: '255,255,255',
            busy: false,
            busyPct: 0,
            spin: 0,
            runner: 0
        };
        dials[id] = d;
        return d;
    }

    function dialDraw(d) {
        var ctx = d.ctx;
        var W = d.canvas.width;
        var H = d.canvas.height;
        var cx = W / 2;
        var cy = H / 2;
        var outer = Math.min(W, H) / 2 - 18;
        var ticks = 64;
        var span = Math.PI * 2;
        var i, angle, len, alpha, r1, r2, isOn, fromHead;

        ctx.clearRect(0, 0, W, H);

        function tick(index, length, width, opacity) {
            var a = (-Math.PI / 2) + ((index % ticks) / ticks) * span;
            ctx.beginPath();
            ctx.moveTo(cx + Math.cos(a) * (outer - length), cy + Math.sin(a) * (outer - length));
            ctx.lineTo(cx + Math.cos(a) * outer, cy + Math.sin(a) * outer);
            ctx.lineWidth = width;
            ctx.lineCap = 'round';
            ctx.strokeStyle = 'rgba(' + d.color + ',' + opacity.toFixed(3) + ')';
            ctx.stroke();
        }

        if (d.busy) {
            /* WHEEL: a comet of ticks runs round the ring while work is running */
            var head = d.spin % ticks;
            for (i = 0; i < ticks; i++) {
                var back = ((head - i) % ticks + ticks) % ticks;
                if (back <= 9) {
                    var t = 1 - back / 10;
                    var a1 = 0.14 + 0.86 * t * t;
                    var l1 = 10 + 5 * t;
                    tick(i, l1, back < 2 ? 2.2 : 1.7, back < 2 ? 1 : a1);
                } else {
                    tick(i, 5, 1.6, 0.14);
                }
            }
            dialGlow(d, cx, cy, outer, (-Math.PI / 2) + (head / ticks) * span, 24, 0.34);
            return;
        }

        /* VALUE RING: bright ticks up to the value (video behaviour) */
        var pct = Math.max(0, Math.min(100, d.value));
        var active = Math.round((pct / 100) * ticks);

        for (i = 0; i < ticks; i++) {
            isOn = i < active;
            fromHead = active - i;
            len = isOn ? 10 : 5;
            alpha = isOn ? 0.90 : 0.15;
            if (isOn && fromHead <= 1) { len = 15; alpha = 1; }
            else if (isOn && fromHead <= 3) { len = 12; alpha = 1; }
            tick(i, len, (isOn && fromHead <= 3) ? 2.1 : 1.6, alpha);
        }

        /* slow runner light: keeps the wheel alive even when nothing is running */
        var runner = d.runner % ticks;
        for (i = 0; i < 5; i++) {
            var idx = (Math.round(runner) + i) % ticks;
            var fade = i === 0 ? 0.30 : (i === 1 ? 0.20 : (i === 2 ? 0.13 : 0.07));
            tick(idx, 9, 1.6, fade);
        }

        /* head bloom (breathing) */
        if (active > 0 && active < ticks) {
            dialGlow(d, cx, cy, outer, (-Math.PI / 2) + ((active - 0.5) / ticks) * span, 19, 0.24);
        }
    }

    function dialGlow(d, cx, cy, outer, headAngle, radius, strength) {
        var ctx = d.ctx;
        var breath = 0.6 + 0.4 * Math.sin(d.phase);
        var hx = cx + Math.cos(headAngle) * (outer - 2);
        var hy = cy + Math.sin(headAngle) * (outer - 2);
        var r = radius + breath * 6;
        var glow = ctx.createRadialGradient(hx, hy, 0, hx, hy, r);
        glow.addColorStop(0, 'rgba(' + d.color + ',' + (strength * breath).toFixed(3) + ')');
        glow.addColorStop(0.45, 'rgba(' + d.color + ',' + (strength * 0.42 * breath).toFixed(3) + ')');
        glow.addColorStop(1, 'rgba(' + d.color + ',0)');
        ctx.beginPath();
        ctx.arc(hx, hy, r, 0, Math.PI * 2);
        ctx.fillStyle = glow;
        ctx.fill();

        ctx.beginPath();
        ctx.arc(hx, hy, 2.1, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(' + d.color + ',0.98)';
        ctx.fill();
    }

    /* wheel mode: on = spinning comet, off = settle to the real value */
    function dialWheel(id, on, pct) {
        var d = dials[id] || dialInit(id);
        if (!d) { return; }
        d.busy = !!on;
        if (typeof pct === 'number') { d.busyPct = Math.max(0, Math.min(100, pct)); }
        if (on) { d.spin = 0; }
    }

    function dialSet(id, value) {
        var d = dials[id] || dialInit(id);
        if (!d) { return; }
        d.target = Math.max(0, Math.min(100, value));
    }

    var DIAL_VIEW = { dial: 'home', boostDial: 'booster' };

    function dialTick() {
        for (var key in dials) {
            if (!dials.hasOwnProperty(key)) { continue; }
            var d = dials[key];
            if (!d.canvas || !d.canvas.getContext) { continue; }
            if (DIAL_VIEW[key] && state.view !== DIAL_VIEW[key]) { continue; }
            var diff = d.target - d.value;
            if (Math.abs(diff) > 0.25) {
                d.value += diff * 0.085;
            } else if (d.value !== d.target) {
                d.value = d.target;
            }
            d.phase += 0.12;
            if (d.phase > Math.PI * 2) { d.phase -= Math.PI * 2; }

            if (d.busy) {
                d.spin = (d.spin + 0.62) % 64;
                d.phase += 0.16;
            } else {
                d.runner = (d.runner + 0.28) % 64;
            }
            dialDraw(d);

            if (key === 'dial') {
                setText($('healthValue'), Math.round(d.busy ? d.busyPct : d.value) + '%');
            }
            if (key === 'boostDial' && d.busy) {
                setText($('boostPct'), Math.round(d.busyPct) + '%');
            }
        }
    }

    /* ==========================================================================
       SCANNER  -  locked radar + 3D dotted sphere (Home).
       Values are fixed by spec:
         grid 32px at 3.5% white, #0A0A0E, radial edge vignette
         sphere: 22 rings, X tilt 0.42 rad, front dots #FFFFFF @1.9px,
                 back dots #2A2A35 @0.8px
         4 badges 28x28 (#141419, 1px rgba(255,255,255,0.18)) at 90 degrees,
                 orbit radius 86px
         idle: orbit 0.012 rad/frame, sphere Y 0.022 rad/frame
         6 segment progress track at radius 112px
       ========================================================================== */
    var SCAN = {
        SIZE: 260,
        RING: 112,
        ORBIT: 86,
        BADGE: 28,
        SPHERE: 62,
        ORBIT_SPEED: 0.012,
        SPHERE_SPEED: 0.022,
        TILT: 0.42,
        SEGMENTS: 6,
        FAST: 2.6,
        GRID: 32
    };

    var scan = {
        canvas: null,
        ctx: null,
        dots: [],
        orbit: 0,
        yaw: 0,
        active: false,
        value: 0,
        pct: 0,
        shown: 0,
        pulse: 0,
        speed: 1,
        speedFrom: 1,
        speedTo: 1,
        speedT: 1
    };

    function scannerInit() {
        var canvas = $('scanner');
        if (!canvas || !canvas.getContext) { return false; }
        scan.canvas = canvas;
        scan.ctx = canvas.getContext('2d');

        /* 22 rings: 11 latitude + 11 longitude */
        var dots = [];
        var lat, lon, i, j;

        for (lat = -75; lat <= 75; lat += 15) {
            var rLat = lat * Math.PI / 180;
            var radius = Math.cos(rLat);
            var y = Math.sin(rLat);
            var count = Math.max(6, Math.round(26 * radius));
            for (i = 0; i < count; i++) {
                var a = (i / count) * Math.PI * 2;
                dots.push({ x: Math.cos(a) * radius, y: y, z: Math.sin(a) * radius });
            }
        }

        for (lon = 0; lon < 11; lon++) {
            var rLon = (lon / 11) * Math.PI;
            for (j = 0; j < 12; j++) {
                var b = -Math.PI / 2 + (j / 11) * Math.PI;
                dots.push({
                    x: Math.cos(rLon) * Math.cos(b),
                    y: Math.sin(b),
                    z: Math.sin(rLon) * Math.cos(b)
                });
            }
        }

        scan.dots = dots;
        return true;
    }

    function roundPath(ctx, x, y, w, h, r) {
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.lineTo(x + w - r, y);
        ctx.arcTo ? ctx.arcTo(x + w, y, x + w, y + r, r) : ctx.lineTo(x + w, y + r);
        ctx.lineTo(x + w, y + h - r);
        ctx.arcTo ? ctx.arcTo(x + w, y + h, x + w - r, y + h, r) : ctx.lineTo(x + w - r, y + h);
        ctx.lineTo(x + r, y + h);
        ctx.arcTo ? ctx.arcTo(x, y + h, x, y + h - r, r) : ctx.lineTo(x, y + h - r);
        ctx.lineTo(x, y + r);
        ctx.arcTo ? ctx.arcTo(x, y, x + r, y, r) : ctx.lineTo(x + r, y);
        ctx.closePath();
    }

    function badgeIcon(ctx, kind, cx, cy) {
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.fillStyle = 'rgba(255,255,255,0.85)';
        ctx.lineWidth = 1.1;

        if (kind === 'cpu') {
            ctx.strokeRect(cx - 4, cy - 4, 8, 8);
            ctx.fillRect(cx - 1.4, cy - 1.4, 2.8, 2.8);
            for (var p = -2; p <= 2; p += 2) {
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
            for (var k = -3; k <= 3; k += 2) {
                ctx.beginPath();
                ctx.moveTo(cx + k, cy - 3); ctx.lineTo(cx + k, cy + 3);
                ctx.stroke();
            }
            return;
        }
        if (kind === 'storage') {
            ctx.beginPath();
            ctx.ellipse ? ctx.ellipse(cx, cy - 4, 5, 2, 0, 0, Math.PI * 2) : ctx.arc(cx, cy - 4, 2, 0, Math.PI * 2);
            ctx.stroke();
            ctx.beginPath();
            ctx.moveTo(cx - 5, cy - 4); ctx.lineTo(cx - 5, cy + 4);
            ctx.moveTo(cx + 5, cy - 4); ctx.lineTo(cx + 5, cy + 4);
            ctx.stroke();
            ctx.beginPath();
            ctx.ellipse ? ctx.ellipse(cx, cy + 4, 5, 2, 0, 0, Math.PI) : ctx.arc(cx, cy + 4, 2, 0, Math.PI);
            ctx.stroke();
            return;
        }
        /* GPU / network card */
        ctx.strokeRect(cx - 6, cy - 4, 12, 8);
        ctx.beginPath();
        ctx.arc(cx - 2, cy, 2.1, 0, Math.PI * 2);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(cx + 2, cy - 2); ctx.lineTo(cx + 4.5, cy - 2);
        ctx.moveTo(cx + 2, cy); ctx.lineTo(cx + 4.5, cy);
        ctx.moveTo(cx + 2, cy + 2); ctx.lineTo(cx + 4.5, cy + 2);
        ctx.stroke();
    }

    function scannerDraw() {
        var ctx = scan.ctx;
        var S = SCAN.SIZE;
        var c = S / 2;
        var i;

        /* background + 32px grid + vignette */
        ctx.fillStyle = '#0A0A0E';
        ctx.fillRect(0, 0, S, S);

        ctx.strokeStyle = 'rgba(255,255,255,0.035)';
        ctx.lineWidth = 1;
        for (i = SCAN.GRID; i < S; i += SCAN.GRID) {
            ctx.beginPath();
            ctx.moveTo(i, 0); ctx.lineTo(i, S);
            ctx.moveTo(0, i); ctx.lineTo(S, i);
            ctx.stroke();
        }

        var vig = ctx.createRadialGradient(c, c, S * 0.22, c, c, S * 0.72);
        vig.addColorStop(0, 'rgba(10,10,14,0)');
        vig.addColorStop(0.72, 'rgba(10,10,14,0.45)');
        vig.addColorStop(1, 'rgba(10,10,14,0.95)');
        ctx.fillStyle = vig;
        ctx.fillRect(0, 0, S, S);

        /* ---- 6-segment progress track (radius 112) ---- */
        var segs = SCAN.SEGMENTS;
        var per = (Math.PI * 2) / segs;
        var gap = 0.075;
        var filled = (scan.shown / 100) * segs;

        for (i = 0; i < segs; i++) {
            var s0 = (-Math.PI / 2) + i * per + gap / 2;
            var s1 = s0 + per - gap;

            ctx.beginPath();
            ctx.arc(c, c, SCAN.RING, s0, s1, false);
            ctx.lineWidth = 3;
            ctx.lineCap = 'round';
            ctx.strokeStyle = 'rgba(255,255,255,0.10)';
            ctx.stroke();

            var fill = Math.min(1, Math.max(0, filled - i));
            if (fill > 0) {
                var breathe = 0.55 + 0.45 * Math.sin(scan.pulse + i * 0.7);
                ctx.beginPath();
                ctx.arc(c, c, SCAN.RING, s0, s0 + (s1 - s0) * fill, false);
                ctx.lineWidth = 7;
                ctx.strokeStyle = 'rgba(255,255,255,' + (0.13 * breathe).toFixed(3) + ')';
                ctx.stroke();

                ctx.beginPath();
                ctx.arc(c, c, SCAN.RING, s0, s0 + (s1 - s0) * fill, false);
                ctx.lineWidth = 3.2;
                ctx.strokeStyle = 'rgba(255,255,255,0.97)';
                ctx.stroke();
            }
        }

        /* ---- 3D dotted sphere (22 rings, fixed tilt) ---- */
        var cosY = Math.cos(scan.yaw);
        var sinY = Math.sin(scan.yaw);
        var cosX = Math.cos(SCAN.TILT);
        var sinX = Math.sin(SCAN.TILT);
        var D = scan.dots;

        for (i = 0; i < D.length; i++) {
            var d = D[i];
            var x1 = d.x * cosY + d.z * sinY;
            var z1 = -d.x * sinY + d.z * cosY;
            var y1 = d.y * cosX - z1 * sinX;
            var z2 = d.y * sinX + z1 * cosX;
            var depth = (z2 + 1) / 2;
            var persp = 1 / (1 + z2 * 0.28);
            var px = c + x1 * SCAN.SPHERE * persp;
            var py = c + y1 * SCAN.SPHERE * persp;

            if (depth >= 0.5) {
                ctx.fillStyle = '#FFFFFF';
                ctx.beginPath();
                ctx.arc(px, py, 1.9, 0, Math.PI * 2);
                ctx.fill();
            } else {
                ctx.fillStyle = '#2A2A35';
                ctx.beginPath();
                ctx.arc(px, py, 0.8, 0, Math.PI * 2);
                ctx.fill();
            }
        }

        /* ---- 4 orbital icon badges (28x28, radius 86, 90 degrees apart) ---- */
        var kinds = ['cpu', 'ram', 'storage', 'gpu'];
        for (i = 0; i < 4; i++) {
            var a = scan.orbit + (i / 4) * Math.PI * 2 - Math.PI / 2;
            var bx = c + Math.cos(a) * SCAN.ORBIT;
            var by = c + Math.sin(a) * SCAN.ORBIT;
            var half = SCAN.BADGE / 2;

            roundPath(ctx, bx - half, by - half, SCAN.BADGE, SCAN.BADGE, 8);
            ctx.fillStyle = '#141419';
            ctx.fill();
            ctx.strokeStyle = 'rgba(255,255,255,0.18)';
            ctx.lineWidth = 1;
            ctx.stroke();

            badgeIcon(ctx, kinds[i], bx, by);
        }
    }

    function scannerTick() {
        if (!scan.canvas || state.view !== 'home') { return; }

        if (scan.speedT < 1) {
            scan.speedT = Math.min(1, scan.speedT + 0.05);
            var t = scan.speedT;
            var e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
            scan.speed = scan.speedFrom + (scan.speedTo - scan.speedFrom) * e;
        }

        scan.pulse += 0.06;
        if (scan.pulse > Math.PI * 2) { scan.pulse -= Math.PI * 2; }

        scan.orbit += SCAN.ORBIT_SPEED * scan.speed;
        scan.yaw += SCAN.SPHERE_SPEED * scan.speed;
        if (scan.orbit > Math.PI * 2) { scan.orbit -= Math.PI * 2; }
        if (scan.yaw > Math.PI * 2) { scan.yaw -= Math.PI * 2; }

        scan.shown += (scan.pct - scan.shown) * 0.10;
        if (Math.abs(scan.pct - scan.shown) < 0.2) { scan.shown = scan.pct; }

        scannerDraw();

        if (scan.active) {
            var areas = Math.min(SCAN.SEGMENTS, Math.floor(scan.shown / 100 * SCAN.SEGMENTS + 0.0001));
            setText($('healthValue'), Math.round(scan.shown) + '%');
            setText($('healthLabel'), t('scan.areas', areas));
        }
    }

    function scannerValue(value) {
        scan.value = Math.max(0, Math.min(100, value));
        if (!scan.active) { setText($('healthValue'), Math.round(scan.value) + '%'); }
    }

    function scannerStart() {
        scan.active = true;
        scan.pct = 0;
        scan.shown = 0;
        scan.speedFrom = scan.speed;
        scan.speedTo = SCAN.FAST;
        scan.speedT = 0;
    }

    function scannerSetPct(pct) {
        scan.pct = Math.max(0, Math.min(100, pct));
    }

    function scannerStop() {
        scan.active = false;
        scan.speedFrom = scan.speed;
        scan.speedTo = 1;
        scan.speedT = 0;
        scan.pct = 0;
        setText($('healthValue'), Math.round(scan.value) + '%');
        setText($('healthLabel'), scan.value >= 70 ? t('home.looksGood') : t('home.couldBeBetter'));
    }

    /* ==========================================================================
       HEALTH  -  score + rows
       ========================================================================== */
    function totalJunk(junk) {
        if (!junk) { return 0; }
        var sum = 0;
        for (var k in junk) {
            if (junk.hasOwnProperty(k) && k !== 'deep') { sum += Number(junk[k]) || 0; }
        }
        return sum;
    }

    function sysDisk(s) {
        if (!s || !s.disks || !s.disks.length) { return null; }
        for (var i = 0; i < s.disks.length; i++) {
            if (s.disks[i].letter === s.sysDrive) { return s.disks[i]; }
        }
        return s.disks[0];
    }

    function healthScore(s) {
        if (!s) { return 0; }
        var score = 100;
        var junkGb = totalJunk(s.junk) / 1073741824;
        score -= Math.min(22, junkGb * 3.5);
        score -= Math.max(0, (s.ramUsedPct || 0) - 55) * 0.42;
        var disk = sysDisk(s);
        score -= Math.max(0, ((disk ? disk.usedPct : 0) - 72)) * 0.4;
        score -= Math.min(9, (s.startupCount || 0) * 0.7);
        if (!s.telemetryOff) { score -= 3; }
        if (s.hibernate) { score -= 3; }
        var plan = (s.powerPlan || '').toLowerCase();
        if (plan.indexOf('balanced') >= 0) { score -= 5; }
        if (score < 10) { score = 10; }
        if (score > 100) { score = 100; }
        return Math.round(score);
    }

    function healthRows(s) {
        var rows = [];
        var junk = totalJunk(s.junk);
        var disk = sysDisk(s);
        var plan = (s.powerPlan || '').toLowerCase();
        var high = plan.indexOf('high') >= 0 || plan.indexOf('performance') >= 0;

        rows.push({
            icon: 'broom', key: 'Junk files', goto: 'cleanup',
            state: junk > 800 * 1048576 ? 'warn' : 'ok',
            text: junk > 800 * 1048576 ? fmtBytes(junk) : t('diag.ok')
        });
        rows.push({
            icon: 'ram', key: 'Memory', goto: 'booster',
            state: (s.ramUsedPct || 0) >= 75 ? 'warn' : 'ok',
            text: (s.ramUsedPct || 0) + '%'
        });
        rows.push({
            icon: 'power', key: 'Lean startup', goto: 'diagnosis',
            state: (s.startupCount || 0) > 8 ? 'warn' : 'ok',
            text: (s.startupCount || 0) + ' apps'
        });
        rows.push({
            icon: 'shield', key: 'Telemetry', goto: 'diagnosis',
            state: s.telemetryOff ? 'ok' : 'warn',
            text: s.telemetryOff ? t('diag.ok') : 'On'
        });
        rows.push({
            icon: 'bolt', key: 'Power plan', goto: 'diagnosis',
            state: high ? 'ok' : 'warn',
            text: s.powerPlan || '--'
        });
        return rows;
    }

    function gradeFor(score) {
        if (score >= 90) { return { letter: 'A', cls: 'good', text: 'Excellent' }; }
        if (score >= 78) { return { letter: 'B', cls: 'good', text: 'Good' }; }
        if (score >= 62) { return { letter: 'C', cls: 'mid', text: 'Could be better' }; }
        if (score >= 45) { return { letter: 'D', cls: '', text: 'Needs attention' }; }
        return { letter: 'E', cls: '', text: 'Needs attention' };
    }

    function renderHome(s) {
        var score = healthScore(s);
        var grade = gradeFor(score);

        scannerValue(score);
        setText($('healthValue'), score + '%');
        setText($('healthLabel'), score >= 70 ? t('home.looksGood') : t('home.couldBeBetter'));
        setText($('healthPoints'), '→ ' + t('home.points', Math.max(0, 100 - score)));
        setBar('scoreTrack', score);

        var rows = healthRows(s);
        var warn = 0;
        for (var i = 0; i < rows.length; i++) { if (rows[i].state !== 'ok') { warn++; } }
        setText($('healthMeta'), t('home.upToDate', rows.length - warn, rows.length));

        var html = '';
        for (var j = 0; j < rows.length; j++) {
            var r = rows[j];
            html += '<div class="hrow" data-goto="' + r.goto + '">' +
                '<span class="ico">' + iconSvg(r.icon, 14) + '</span>' +
                '<span class="name">' + r.key + '</span>' +
                '<span class="state ' + r.state + '">' + r.text + '</span>' +
                '<span class="fix">' + (r.state !== 'ok' ? t('home.fix') : '') + '</span></div>';
        }
        $('healthRows').innerHTML = html;
        each($('healthRows').querySelectorAll('.hrow'), function (row) {
            onClick(row, function () { switchView(row.getAttribute('data-goto')); });
        });

        renderDiagnosis(s);
    }

    /* ------------------------------------------------------------ cleaner */
    var CLEAN_ITEMS = [
        { group: 'system', id: 'cache', icon: 'cloud', key: 'clean.cache', sub: 'clean.cacheSub', on: true },
        { group: 'system', id: 'temp', icon: 'folder', key: 'clean.temp', sub: 'clean.tempSub', on: true },
        { group: 'system', id: 'logs', icon: 'terminal', key: 'clean.logs', sub: 'clean.logsSub', on: true },
        { group: 'system', id: 'recycle', icon: 'trash', key: 'clean.recycle', sub: 'clean.recycleSub', on: false, perm: true },
        { group: 'apps', id: 'browser', icon: 'globe', key: 'clean.browser', sub: 'clean.browserSub', on: true },
        { group: 'apps', id: 'discord', icon: 'image', key: 'clean.discord', sub: 'clean.discordSub', on: true },
        { group: 'apps', id: 'steamlogs', icon: 'list', key: 'clean.steam', sub: 'clean.steamSub', on: true },
        { group: 'apps', id: 'crash', icon: 'alert', key: 'clean.crash', sub: 'clean.crashSub', on: true },
        { group: 'apps', id: 'oldwindows', icon: 'windows', key: 'clean.old', sub: 'clean.oldSub', on: false, perm: true }
    ];

    function cleanItemHtml(item, size) {
        var on = state.cleaner[item.id];
        var amount = size > 0 ? fmtBytes(size) : t('clean.nothing');
        return '<div class="clean-item' + (on ? ' on' : '') + (size > 0 ? '' : ' empty') +
            '" data-clean="' + item.id + '">' +
            '<span class="ic">' + iconSvg(item.icon, 14) + '</span>' +
            '<div class="body"><b>' + t(item.key) +
            (item.perm ? '<span class="chip-perm">PERMANENT</span>' : '') + '</b>' +
            '<small>' + t(item.sub) + '</small>' +
            '<div class="amount' + (size > 0 ? '' : ' none') + '">' + amount + '</div></div>' +
            '<span class="tick"></span></div>';
    }

    function renderCleanup(s) {
        var junk = (s && s.junk) || {};
        var sysHtml = '';
        var appHtml = '';
        var total = 0;
        var count = 0;

        for (var i = 0; i < CLEAN_ITEMS.length; i++) {
            var item = CLEAN_ITEMS[i];
            if (state.cleaner[item.id] === undefined) { state.cleaner[item.id] = item.on; }
            var size = Number(junk[item.id]) || 0;
            if (state.cleaner[item.id]) { total += size; count++; }
            if (item.group === 'system') { sysHtml += cleanItemHtml(item, size); }
            else { appHtml += cleanItemHtml(item, size); }
        }

        $('cleanSystem').innerHTML = sysHtml;
        $('cleanApps').innerHTML = appHtml;
        setText($('cleanTotal'), fmtBytes(total));
        setText($('cleanCount'), '(' + count + ')');

        var rows = document.querySelectorAll('.clean-item');
        for (var j = 0; j < rows.length; j++) {
            (function (node) {
                onClick(node, function () {
                    var id = node.getAttribute('data-clean');
                    state.cleaner[id] = !state.cleaner[id];
                    renderCleanup(state.stats);
                });
            })(rows[j]);
        }
    }

    function selectedCleanIds() {
        var out = [];
        for (var i = 0; i < CLEAN_ITEMS.length; i++) {
            if (state.cleaner[CLEAN_ITEMS[i].id]) { out.push(CLEAN_ITEMS[i].id); }
        }
        return out;
    }

    function runCleaner() {
        var ids = selectedCleanIds();
        if (!ids.length) { return; }
        runAction('clean', ids.join(','), {
            bar: 'cleanBar',
            status: 'cleanStatus',
            scan: true,
            quiet: true,
            patience: 120000,
            onDone: function (ok, total) {
                if (ok) {
                    pushHistory('clean', ids.join(','), total, '', '');
                    toast(t('clean.done', fmtBytes(total)), false);
                    getStats(true);
                }
            }
        });
    }

    function runDeepClean() {
        runAction('deepclean', '', {
            bar: 'cleanBar',
            status: 'cleanStatus',
            scan: true,
            quiet: true,
            patience: 600000,
            onDone: function (ok, total) {
                if (ok) {
                    pushHistory('deepclean', '', total, '', '');
                    toast(t('clean.done', fmtBytes(total)), false);
                }
            }
        });
    }

    /* ------------------------------------------------------------ diagnosis */
    function buildIssues(s) {
        var out = [];
        if (!s) { return out; }
        var junk = totalJunk(s.junk);
        var disk = sysDisk(s);
        var plan = (s.powerPlan || '').toLowerCase();
        var high = plan.indexOf('high') >= 0 || plan.indexOf('performance') >= 0;

        var storage = { title: 'Memory, disk and power', icon: 'disk', sub: 'Build and temp data that cost performance.', issues: [], ok: [] };
        if (junk > 300 * 1048576) {
            storage.issues.push({
                title: 'Junk files piling up', tag: 'Important', level: 'bad',
                text: fmtBytes(junk) + ' of cache, temp files, logs and crash reports can be removed safely.',
                action: 'clean', arg: 'cache,temp,logs,browser,discord,steamlogs,crash', label: 'Fix'
            });
        } else {
            storage.ok.push({ name: 'Junk files', text: fmtBytes(junk) });
        }
        if (disk && disk.usedPct >= 85) {
            storage.issues.push({
                title: 'System drive is almost full', tag: 'Important', level: 'bad',
                text: 'Only ' + fmtBytes(disk.free) + ' free of ' + fmtBytes(disk.total) + '. Windows slows down badly below 10%.',
                action: 'clean', arg: 'temp,logs,recycle,cache', label: 'Fix'
            });
        } else if (disk) {
            storage.ok.push({ name: 'Disk space', text: fmtBytes(disk.free) + ' free' });
        }
        if ((s.ramUsedPct || 0) >= 70) {
            storage.issues.push({
                title: 'Memory is busy', tag: 'Heads up', level: 'warn',
                text: s.ramUsedPct + '% of your RAM is in use. Trimming working sets frees it instantly.',
                action: 'ramtrim', arg: '', label: 'Fix'
            });
        } else {
            storage.ok.push({ name: 'Memory', text: (s.ramUsedPct || 0) + '% used' });
        }
        if (!high) {
            storage.issues.push({
                title: 'Power plan limiting the CPU', tag: 'Important', level: 'bad',
                text: 'Your PC is on a power-saving plan - the CPU never reaches its max frequency.',
                action: 'powerplan', arg: 'high', label: 'Fix'
            });
        } else {
            storage.ok.push({ name: 'Power plan', text: s.powerPlan || 'High performance' });
        }

        var win = { title: 'Windows and privacy', icon: 'windows', sub: 'Settings that hold back FPS or send data out.', issues: [], ok: [] };
        if (!s.telemetryOff) {
            win.issues.push({
                title: 'Telemetry is still on', tag: 'Heads up', level: 'warn',
                text: 'Windows keeps reporting diagnostics data in the background.',
                action: 'telemetry', arg: 'off', label: 'Fix'
            });
        } else {
            win.ok.push({ name: 'Telemetry', text: 'Off' });
        }
        if (s.hibernate) {
            win.issues.push({
                title: 'Hibernation file is on', tag: 'Heads up', level: 'warn',
                text: 'hiberfil.sys takes several GB on the system drive. Sleep still works without it.',
                action: 'hibernate', arg: 'off', label: 'Fix'
            });
        } else {
            win.ok.push({ name: 'Hibernation file', text: 'Off' });
        }
        if (Number(s.visualFx) !== 2) {
            win.issues.push({
                title: 'Heavy visual effects', tag: 'Heads up', level: 'warn',
                text: 'Windows animations and shadows cost a few FPS in games.',
                action: 'visualfx', arg: 'performance', label: 'Fix'
            });
        } else {
            win.ok.push({ name: 'Visual effects', text: 'Performance' });
        }
        win.ok.push({ name: 'Advertising ID', text: s.adIdOff ? 'Off' : 'On' });

        out.push(storage);
        out.push(win);
        return out;
    }

    function renderDiagnosis(s) {
        if (!s) { return; }
        var groups = buildIssues(s);
        var important = 0;
        var headsUp = 0;
        var okCount = 0;
        var html = '';
        var totalIssues = 0;

        for (var g = 0; g < groups.length; g++) {
            var grp = groups[g];
            for (var i = 0; i < grp.issues.length; i++) {
                if (grp.issues[i].tag === 'Important') { important++; } else { headsUp++; }
                totalIssues++;
            }
            okCount += grp.ok.length;

            var tag = grp.issues.length
                ? '<span class="tag ' + (grp.issues.length > 1 ? 'bad' : 'warn') + '">' +
                  grp.issues.length + ' ' + (grp.issues.length > 1 ? t('diag.issues') : t('diag.issue')) + '</span>'
                : '<span class="tag ok">' + t('diag.allgood') + '</span>';

            html += '<div class="card"><div class="diag-head"><span class="ico">' + iconSvg(grp.icon, 14) + '</span>' +
                '<b>' + grp.title + '</b>' + tag + '</div>' +
                '<div class="diag-sub">' + grp.sub + '</div>';

            for (var j = 0; j < grp.issues.length; j++) {
                var iss = grp.issues[j];
                html += '<div class="diag-issue">' +
                    '<div class="ttl">' + iss.title +
                    '<span class="tag ' + (iss.level === 'bad' ? 'bad' : 'warn') + '">' + iss.tag + '</span></div>' +
                    '<p>' + iss.text + '</p>' +
                    '<button class="btn-white small" data-fix="' + iss.action + '" data-arg="' + (iss.arg || '') + '">' +
                    iss.label + '</button></div>';
            }
            for (var k = 0; k < grp.ok.length; k++) {
                html += '<div class="drow"><span class="nm">' + grp.ok[k].name + '</span>' +
                    '<span class="st ok">' + t('diag.ok') + '</span></div>';
            }
            html += '</div>';
        }

        $('diagCards').innerHTML = html;

        var score = healthScore(s);
        var grade = gradeFor(score);
        var letter = $('gradeLetter');
        letter.innerText = grade.letter;
        letter.className = 'grade-letter ' + (grade.cls || '');
        setText($('gradeText'), grade.text);
        setText($('gradeSub'), totalIssues ? t('diag.need', totalIssues) : t('diag.allGood'));
        setText($('countImportant'), important);
        setText($('countHeadsUp'), headsUp);
        setText($('countOk'), okCount);

        var disk = sysDisk(s);
        var kind = (s.mediaType || '').toUpperCase();
        setText($('diagStrip'), 'Your PC: ' + (s.hostname || 'this PC') + ' · ' + (s.cpu || '--') +
            ' · ' + fmtBytes(s.ramTotal || 0) + ' RAM' + (s.ramSpeed ? ' at ' + s.ramSpeed + ' MHz' : '') +
            ' · Windows on ' + (kind === 'SSD' ? 'an SSD' : (kind === 'HDD' ? 'an HDD' : 'a ' + (kind || 'disk'))) +
            (disk ? ' (' + fmtBytes(disk.free) + ' free)' : ''));

        each($('diagCards').querySelectorAll('button[data-fix]'), function (btn) {
            onClick(btn, function () {
                var action = btn.getAttribute('data-fix');
                var arg = btn.getAttribute('data-arg') || '';
                askConfirm(t('msg.confirm'), t('msg.confirmBody'), function () {
                    runAction(action, arg, {
                        status: 'diagStatus',
                        bar: 'diagBar',
                        quiet: true,
                        onDone: function (ok, size) {
                            if (!ok) { return; }
                            var undo = undoFor(action, arg);
                            pushHistory(action, arg, size, undo ? undo[0] : '', undo ? undo[1] : '');
                            toast(actionLabel(action, arg), false);
                            getStats(true, function () { renderDiagnosis(state.stats); });
                        }
                    });
                });
            });
        });

        if (!state.scanning) {
            setText($('diagLead'), totalIssues ? t('diag.done', totalIssues) : t('diag.allGood'));
        }
    }

    function smartOptimize() {
        switchView('home');
        setText($('homeStatus'), t('msg.scan'));
        setText($('diagLead'), t('msg.scan'));
        runAction('quickboost', '', {
            bar: 'diagBar',
            status: 'diagStatus',
            scan: true,
            quiet: true,
            patience: 180000,
            onDone: function (ok, total) {
                setText($('homeStatus'), '');
                if (!ok) { return; }
                pushHistory('quickboost', '', total, '', '');
                toast(t('home.smartDone', fmtBytes(total)), false);
                getStats(true, function () {
                    renderDiagnosis(state.stats);
                    renderHome(state.stats);
                });
            }
        });
    }

    function runScan() {
        if (state.scanning) { return; }
        state.scanning = true;
        setText($('diagLead'), t('diag.analysing'));
        setBar('diagBar', 4);
        scannerStart();
        scannerSetPct(4);
        var pct = 4;
        var timer = window.setInterval(function () {
            pct += 9;
            if (pct > 92) { pct = 92; }
            setBar('diagBar', pct);
            scannerSetPct(pct);
        }, 160);
        getStats(true, function () {
            window.clearInterval(timer);
            setBar('diagBar', 100);
            scannerSetPct(100);
            state.scanning = false;
            renderDiagnosis(state.stats);
            renderHome(state.stats);
            window.setTimeout(function () {
                setBar('diagBar', 0);
                scannerStop();
            }, 700);
        });
    }

    /* ------------------------------------------------------------ booster */
    function readBoost() {
        var text = readFile(BOOST_FILE);
        if (!text) { return null; }
        try { return JSON.parse(text); } catch (e) { return null; }
    }

    function renderBooster(b) {
        state.boost = b;
        var on = !!(b && b.on);
        var ramFreePct = 0;
        if (b && b.ramFree && b.ramTotal) {
            ramFreePct = Math.round((Number(b.ramFree) / Number(b.ramTotal)) * 100);
        }

        setText($('boostStateLabel'), on ? t('boost.on') : t('boost.off'));
        setText($('boostSub'), on ? t('boost.subOn') : t('boost.sub'));
        setText($('boostCycles'), String((b && b.cycles) || 0));
        setText($('boostFreed'), fmtBytes((b && b.freed) || 0));
        setText($('boostRam'), b && b.ramFree ? fmtBytes(b.ramFree) : '--');
        setText($('boostUptime'), on && b && b.startedAt ? fmtDuration(new Date().getTime() - Number(b.startedAt)) : '--');
        setText($('boostLast'), b && b.lastRun ? new Date(Number(b.lastRun)).toTimeString().substring(0, 5) : '--');
        setText($('btnBoostToggle'), on ? t('boost.turnOff') : t('boost.turnOn'));

        setText($('boostPrio'), on && b && b.prio ? t('boost.prioOn') : t('boost.prioOff'));
        setText($('boostPlan'), b && b.plan ? b.plan : '--');
        setText($('boostNagle'), on && b && b.nagle ? t('boost.lowLatency') : t('boost.offShort'));
        setText($('boostTray'), on ? t('boost.trayOn') : t('boost.trayOff'));
        var sw = $('boostSwitch');
        if (sw) {
            if (on) { addClass(sw, 'on'); } else { removeClass(sw, 'on'); }
        }

        if (on) {
            dialSet('boostDial', Math.max(4, Math.min(100, ramFreePct)));
        } else {
            dialSet('boostDial', 0);
        }
        var bd = dials.boostDial;
        if (!bd || !bd.busy) {
            setText($('boostPct'), on ? (ramFreePct + '%') : 'OFF');
        }
    }

    function refreshBoost() {
        renderBooster(readBoost());
    }

    function boostNow() {
        setText($('boostStatus'), t('boost.now') + '…');
        runAction('boost', '', {
            status: 'boostStatus',
            wheel: 'boostDial',
            quiet: true,
            patience: 120000,
            onDone: function (ok, total) {
                if (!ok) { return; }
                toast(t('boost.boosted', fmtBytes(total)), false);
                pushHistory('boost', '', total, '', '');
                window.setTimeout(refreshBoost, 700);
                getStats(true);
            }
        });
    }

    function boosterToggle() {
        var b = readBoost();
        if (b && b.on) {
            runScript('booster.ps1', '-Stop');
            toast(t('boost.stopped'), false);
            window.setTimeout(refreshBoost, 900);
            return;
        }
        runScript('booster.ps1', '-Loop');
        toast(t('boost.started'), false);
        setText($('boostStatus'), t('boost.started'));
        window.setTimeout(refreshBoost, 1200);
    }

    /* ------------------------------------------------------- driver updater */
    var DRIVERS_FILE = TMP_DIR + '\\zyon-drivers.json';
    var drv = { data: null, scanning: false, updating: false, asked: false };

    function readDrivers() {
        var text = readFile(DRIVERS_FILE);
        if (!text) { return null; }
        try { return JSON.parse(text); } catch (e) { return null; }
    }

    function clearConsole(id) {
        var el = $(id);
        if (el) { el.innerHTML = ''; }
    }

    function drvTag(status) {
        if (status === 'critical') { return '<span class="tag bad">' + t('drv.tagCritical') + '</span>'; }
        if (status === 'update') { return '<span class="tag warn">' + t('drv.tagUpdate') + '</span>'; }
        return '<span class="tag ok">' + t('drv.tagOk') + '</span>';
    }

    function renderDrivers(data) {
        var items = (data && data.items) || [];
        var ok = 0, upd = 0, crit = 0;
        var html = '';
        var i;

        for (i = 0; i < items.length; i++) {
            var it = items[i];
            var cls = it.status === 'critical' ? 'critical' : (it.status === 'update' ? 'update' : 'ok');
            if (cls === 'critical') { crit++; } else if (cls === 'update') { upd++; } else { ok++; }

            var meta = (it.vendor || '--') + ' · ' + (it.class || '--');
            if (it.problem) { meta += ' · ' + t('drv.code', it.problem); }

            html += '<div class="drv-row">' +
                '<div class="drv-name"><b>' + esc(it.name || '--') + '</b><small>' + esc(meta) + '</small></div>' +
                '<div class="drv-ver">' + esc(it.version || '--') + '</div>' +
                '<div class="drv-ver">' + esc(it.latest || '--') + '</div>' +
                '<div class="drv-tag">' + drvTag(cls) + '</div>' +
                '</div>';
        }

        if (!html) {
            html = '<div class="drv-row"><div class="drv-name"><b>' + t('drv.empty') + '</b>' +
                '<small>' + t('drv.emptySub') + '</small></div></div>';
        }

        var host = $('drvRows');
        if (host) { host.innerHTML = html; }
        setText($('drvOk'), String(ok));
        setText($('drvUpdate'), String(upd));
        setText($('drvCritical'), String(crit));
        if (data && data.time) {
            setText($('drvStatus'), t('drv.lastScan', data.time.replace('T', ' ').substring(0, 16)));
        }
    }

    function refreshDrivers(force) {
        var data = readDrivers();
        if (data) {
            drv.data = data;
            renderDrivers(data);
            return;
        }
        if (force !== true && !drv.asked) {
            drv.asked = true;
            scanDrivers();
        }
    }

    function scanDrivers() {
        if (drv.scanning || run.active) { return; }
        drv.scanning = true;
        clearConsole('drvConsole');
        setText($('drvStatus'), t('drv.scanning'));
        runAction('scan', '', {
            script: 'drivers.ps1',
            bar: 'drvBar',
            status: 'drvStatus',
            log: 'drvConsole',
            quiet: true,
            patience: 240000,
            noRefresh: true,
            onDone: function (ok) {
                drv.scanning = false;
                if (!ok) { return; }
                var data = readDrivers();
                if (data) {
                    drv.data = data;
                    renderDrivers(data);
                    toast(t('drv.scanDone', ((data.items || []).length)), false);
                }
            }
        });
    }

    function updateDrivers() {
        if (drv.updating || run.active) { return; }
        askConfirm(t('drv.updateAll'), t('drv.confirm'), function () {
            drv.updating = true;
            clearConsole('drvConsole');
            setText($('drvStatus'), t('drv.updating'));
            runAction('update', '', {
                script: 'drivers.ps1',
                bar: 'drvBar',
                status: 'drvStatus',
                log: 'drvConsole',
                quiet: true,
                patience: 900000,
                noRefresh: true,
                onDone: function (ok, total) {
                    drv.updating = false;
                    pushHistory('drivers', '', 0, '', '');
                    var data = readDrivers();
                    if (data) { drv.data = data; renderDrivers(data); }
                    toast(ok ? t('drv.done') : t('msg.error'), !ok);
                }
            });
        });
    }

    /* ------------------------------------------------------------ benchmark */
    function benchCell(label, value, unit) {
        return '<div class="bench-cell"><small>' + label + '</small><b>' + value +
            (unit ? ' <span>' + unit + '</span>' : '') + '</b></div>';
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
        grad.addColorStop(0, 'rgba(255,255,255,0.30)');
        grad.addColorStop(1, 'rgba(255,255,255,0.01)');
        ctx.beginPath();
        ctx.moveTo(0, H);
        for (var j = 0; j < values.length; j++) {
            ctx.lineTo(j * stepX, H - (values[j] / max) * (H - 14) - 7);
        }
        ctx.lineTo(W, H);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();
        ctx.beginPath();
        for (var k = 0; k < values.length; k++) {
            var px = k * stepX;
            var py = H - (values[k] / max) * (H - 14) - 7;
            if (k === 0) { ctx.moveTo(px, py); } else { ctx.lineTo(px, py); }
        }
        ctx.strokeStyle = 'rgba(255,255,255,0.92)';
        ctx.lineWidth = 1.6;
        ctx.stroke();
    }

    function loadBench() {
        var text = readFile(BENCH_FILE);
        if (!text) { return; }
        try {
            var data = JSON.parse(text);
            if (data && data.score) { state.bench = data; }
        } catch (e) { }
        renderBench();
    }

    function renderBench() {
        var b = state.bench;
        setText($('benchScore'), b ? String(b.score) : '--');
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
        drawWave(b && b.wave ? b.wave : []);
    }

    function runBenchmark() {
        var values = [];
        setText($('benchScore'), '--');
        setText($('benchNote'), t('bench.running'));
        setText($('benchStatus'), t('bench.running'));

        var pulse = window.setInterval(function () {
            var last = values.length ? values[values.length - 1] : 40;
            var next = Math.max(8, Math.min(100, last + (Math.random() * 46 - 23)));
            values.push(next);
            while (values.length > 90) { values.shift(); }
            drawWave(values);
        }, 110);

        var result = { cpu: 0, memory: 0, write: 0, read: 0, processes: 0, score: 0 };

        runAction('benchmark', '', {
            bar: 'benchBar',
            status: 'benchStatus',
            quiet: true,
            patience: 180000,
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
                    writeFile(BENCH_FILE, JSON.stringify(result));
                    renderBench();
                    pushHistory('benchmark', '', 0, '', '');
                    toast(t('act.benchmark'), false);
                } else {
                    setText($('benchNote'), t('msg.error'));
                }
            }
        });
    }

    /* ------------------------------------------------------------ live */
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
        applyBar('barCpu', cpu);
        applyBar('barRam', ram);
        applyBar('barDisk', disk);

        state.cpuHistory.push(cpu);
        while (state.cpuHistory.length > 60) { state.cpuHistory.shift(); }
        drawSpark('spark');

    }

    function applyBar(id, pct) {
        var el = $(id);
        if (!el) { return; }
        el.style.width = Math.max(0, Math.min(100, pct)) + '%';
        el.className = pct >= 85 ? 'bad' : (pct >= 65 ? 'warn' : '');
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
        grad.addColorStop(0, 'rgba(255,255,255,0.26)');
        grad.addColorStop(1, 'rgba(255,255,255,0.01)');
        ctx.beginPath();
        ctx.moveTo(0, h);
        for (var i = 0; i < data.length; i++) {
            ctx.lineTo(i * stepX, h - (data[i] / 100) * (h - 6) - 3);
        }
        ctx.lineTo(w, h);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();
        ctx.beginPath();
        for (var j = 0; j < data.length; j++) {
            var x = j * stepX;
            var y = h - (data[j] / 100) * (h - 6) - 3;
            if (j === 0) { ctx.moveTo(x, y); } else { ctx.lineTo(x, y); }
        }
        ctx.strokeStyle = 'rgba(255,255,255,0.85)';
        ctx.lineWidth = 1.4;
        ctx.stroke();
    }

    /* ------------------------------------------------------------ render */
    function renderStats(s) {
        if (!s) { return; }
        renderHome(s);
        renderCleanup(s);
        if (s.admin && !state.admin) { state.admin = true; }
        updateAdminPill();
        if (state.live) { renderLive(state.live); }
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
            var extra = h.size > 0 ? ' · ' + t('chg.freed', fmtBytes(h.size)) : '';
            var icon = h.action === 'clean' || h.action === 'deepclean' ? 'broom' :
                (h.action === 'ramtrim' || h.action === 'boost' ? 'ram' :
                    (h.action === 'dnsflush' ? 'globe' :
                        (h.action === 'restorepoint' ? 'target' :
                            (h.action === 'benchmark' ? 'chart' : 'sliders'))));
            html += '<div class="hist-item">' +
                '<span class="ico">' + iconSvg(icon, 15) + '</span>' +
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
                        onDone: function (ok) {
                            if (!ok) { return; }
                            state.history.splice(index, 1);
                            saveHistory();
                            renderHistory();
                            toast(t('msg.undoDone'), false);
                            getStats(true);
                        }
                    });
                });
            });
        });
    }

    /* ------------------------------------------------------------ nav */
    function switchView(name) {
        state.view = name;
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
        if (name === 'home' && scan.canvas) { scannerDraw(); }
        if (name === 'booster' && dials.boostDial) { dialDraw(dials.boostDial); }
        if (name === 'changed') { renderHistory(); }
        if (name === 'booster') { refreshBoost(); }
        if (name === 'diagnosis') { renderDiagnosis(state.stats); }
        if (name === 'drivers') { refreshDrivers(); }
        if (name === 'cleanup') { renderCleanup(state.stats); }
    }

    /* ------------------------------------------------------------ admin */
    function updateAdminPill() {
        var pill = $('adminPill');
        if (!pill) { return; }
        if (state.admin) {
            pill.className = 'pill-admin';
            pill.innerText = 'Administrator';
        } else {
            pill.className = 'pill-admin warn';
            pill.innerText = 'Limited mode';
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

    /* ------------------------------------------------------------ ask */
    var ASK_ITEMS = [
        { q: 'Clean junk files', icon: 'broom', run: function () { switchView('cleanup'); } },
        { q: 'Boost my PC now', icon: 'bolt', run: function () { switchView('booster'); boostNow(); } },
        { q: 'Turn on the unlimited booster', icon: 'zap', run: function () { switchView('booster'); boosterToggle(); } },
        { q: 'Analyze my PC', icon: 'gauge', run: function () { runScan(); } },
        { q: 'Trim memory', icon: 'ram', run: function () { runAction('ramtrim', '', { quiet: true, status: 'diagStatus', onDone: function () { toast('Memory trimmed', false); } }); switchView('diagnosis'); } },
        { q: 'Flush DNS cache', icon: 'globe', run: function () { runAction('dnsflush', '', { quiet: true, status: 'diagStatus', onDone: function () { toast('DNS flushed', false); } }); } },
        { q: 'Set power plan to high performance', icon: 'power', run: function () { runAction('powerplan', 'high', { quiet: true, status: 'diagStatus' }); switchView('diagnosis'); } },
        { q: 'Turn off telemetry', icon: 'shield', run: function () { runAction('telemetry', 'off', { quiet: true, status: 'diagStatus' }); switchView('diagnosis'); } },
        { q: 'Run a benchmark', icon: 'chart', run: function () { switchView('benchmark'); runBenchmark(); } },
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
                '<span class="ico">' + iconSvg(ASK_ITEMS[i].icon, 14) + '</span>' +
                '<span>' + ASK_ITEMS[i].q + '</span>' +
                '<span class="hint">Enter</span></div>';
            shown++;
        }
        host.innerHTML = html || '<div class="ask-row"><span>' + t('ask.none') + '</span></div>';
        show(host);
        each(host.querySelectorAll('.ask-row[data-ask]'), function (row) {
            onClick(row, function () { runAsk(parseInt(row.getAttribute('data-ask'), 10)); });
        });
    }

    function runAsk(index) {
        if (index === undefined || index === null || !ASK_ITEMS[index]) { return; }
        hide($('askResults'));
        if ($('askInputMain')) { $('askInputMain').value = ''; }
        ASK_ITEMS[index].run();
    }

    function runAskFirst() {
        if (!state.askMatches.length) { renderAsk(''); }
        if (state.askMatches.length) { runAsk(state.askMatches[0]); }
    }

    /* ------------------------------------------------------------ about */
    function showAbout() {
        var body = 'Zyon Optimizer ' + APP_VERSION + ' &middot; created by <b>' + CREATOR + '</b><br>' +
            'Free for everyone - no ads, no accounts, no telemetry.<br><br>' +
            '<a class="link" id="langSwitch">' +
            (state.lang === 'en' ? 'Roman Urdu mein dekhein' : 'Switch to English') + '</a>' +
            ' &nbsp;·&nbsp; <a class="link" id="openLog">Open error log</a>' +
            '<br><small style="color:#75757e;">' + APP_DIR + '</small>';
        askConfirm('About Zyon Optimizer', body, function () {
            shellApp.ShellExecute(REPO_URL, '', '', 'open', 1);
        });
        window.setTimeout(function () {
            onClick($('openLog'), function () {
                try {
                    if (!fso.FileExists(LOG_FILE)) { writeFile(LOG_FILE, ''); }
                    shellApp.ShellExecute(LOG_FILE, '', '', 'open', 1);
                } catch (e) { toast('No log file yet.', false); }
            });
        }, 30);
        window.setTimeout(function () {
            onClick($('langSwitch'), function () {
                state.lang = state.lang === 'en' ? 'ur' : 'en';
                saveSettings();
                applyLanguage();
                closeModal();
                showAbout();
            });
        }, 30);
    }

    /* ------------------------------------------------------------ bind */
    function bind() {
        /* window chrome */
        onClick($('btnMin'), function () { toast(t('msg.tray'), false); window.setTimeout(function () { window.close(); }, 400); });
        onClick($('btnClose'), function () { window.close(); });
        onClick($('btnMax'), function () {
            try {
                if (window.screenTop <= 0 && window.screenLeft <= 0) {
                    window.moveTo(120, 90);
                    window.resizeTo(1000, 640);
                } else {
                    window.moveTo(0, 0);
                    window.resizeTo(screen.availWidth, screen.availHeight);
                }
            } catch (e) { }
        });

        /* drag the frameless window by its titlebar */
        var drag = { on: false, sx: 0, sy: 0, wx: 0, wy: 0 };
        var bar = $('titlebar');
        on(bar, 'mousedown', function (ev) {
            var e = ev || window.event;
            var target = e.target || e.srcElement;
            var tag = (target.tagName || '').toUpperCase();
            if (tag === 'BUTTON' || tag === 'INPUT') { return; }
            drag.on = true;
            drag.sx = e.screenX;
            drag.sy = e.screenY;
            drag.wx = window.screenLeft;
            drag.wy = window.screenTop;
            if (e.preventDefault) { e.preventDefault(); }
        });
        on(document, 'mousemove', function (ev) {
            var e = ev || window.event;
            spotlight(e);
            if (!drag.on) { return; }
            try {
                window.moveTo(drag.wx + (e.screenX - drag.sx), drag.wy + (e.screenY - drag.sy));
            } catch (err) { }
        });
        on(document, 'mouseup', function () { drag.on = false; });

        /* nav */
        onClickAll('.rail-item[data-view]', function (item) {
            switchView(item.getAttribute('data-view'));
        });
        onClickAll('[data-goto]', function (el) {
            switchView(el.getAttribute('data-goto'));
        });

        /* chrome buttons */
        onClick($('adminPill'), function () {
            if (state.admin) { toast('Administrator', false); return; }
            askConfirm(t('msg.elevate'), t('msg.elevateBody'), elevate);
        });
        onClick($('railCrown'), function () { toast('Zyon Optimizer is free for everyone - no Pro needed.', false); });
        onClick($('railHelp'), showAbout);
        onClick($('railSettings'), function () {
            shellApp.ShellExecute('explorer.exe', '"' + APP_DIR + '"', '', 'open', 1);
        });
        onClick($('btnCreator'), showAbout);

        /* home */
        onClick($('btnOptimizeNow'), function () {
            askConfirm('Smart Optimization', 'Zyon will clean junk, trim memory, flush DNS and apply only safe and reversible fixes. Everything can be undone in What changed.', function () {
                smartOptimize();
            });
        });
        onClick($('btnFixAll'), function () {
            askConfirm(t('diag.fixAll'), t('msg.confirmBody'), smartOptimize);
        });
        onClick($('addGame'), function () {
            switchView('booster');
            toast('Booster keeps your games smooth - turn it on there.', false);
        });

        /* cleanup */
        onClick($('btnCleanAll'), runCleaner);
        onClick($('btnDeepClean'), function () {
            askConfirm(t('clean.deep'), t('clean.deepWarn'), runDeepClean);
        });
        onClickAll('[data-cleaninfo]', function (pill) {
            each(document.querySelectorAll('[data-cleaninfo]'), function (p) { removeClass(p, 'active'); });
            addClass(pill, 'active');
            if (pill.getAttribute('data-cleaninfo') !== 'main') {
                toast('Automatic cleanup and RAM boost are included free - use the Booster screen.', false);
                switchView('booster');
            }
        });

        /* booster */
        onClick($('btnBoostNow'), boostNow);
        onClick($('btnBoostToggle'), boosterToggle);
        onClick($('boostSwitch'), boosterToggle);
        onClick($('btnDrvScan'), function () { scanDrivers(); });
        onClick($('btnDrvUpdate'), function () { updateDrivers(); });

        /* diagnosis */
        onClick($('btnAnalyze'), runScan);

        /* benchmark */
        onClick($('btnBench'), function () {
            if (run.active) { return; }
            runBenchmark();
        });

        /* history */
        onClick($('btnClearHistory'), function () {
            state.history = [];
            saveHistory();
            renderHistory();
            toast(t('msg.cleared'), false);
        });

        /* modal */
        onClick($('modalCancel'), closeModal);
        onClick($('modalOk'), function () {
            var cb = modalCallback;
            closeModal();
            if (cb) { cb(); }
        });

        /* ask boxes */
        var main = $('askInputMain');
        var top = $('askInput');

        on(main, 'focus', function () { addClass($('askBox'), 'focus'); renderAsk(main.value); });
        on(main, 'blur', function () {
            removeClass($('askBox'), 'focus');
            window.setTimeout(function () { hide($('askResults')); }, 180);
        });
        on(main, 'keyup', function (ev) {
            var e = ev || window.event;
            if (e.keyCode === 27) { hide($('askResults')); main.value = ''; return; }
            if (e.keyCode === 13) { runAskFirst(); return; }
            renderAsk(main.value);
        });
        onClick($('btnAsk'), function () {
            if (!state.askMatches.length) { renderAsk(main.value); }
            runAskFirst();
        });

        function openAskFromTop() {
            var seed = top ? top.value : '';
            switchView('home');
            try { main.focus(); } catch (e) { }
            main.value = seed;
            renderAsk(seed);
        }
        onClick($('tbSearch'), openAskFromTop);
        onClick(top, openAskFromTop);
        on(top, 'focus', function () { window.setTimeout(openAskFromTop, 10); });
        on(top, 'keyup', function (ev) {
            var e = ev || window.event;
            if (e.keyCode === 13) { switchView('home'); main.value = top.value; renderAsk(top.value); runAskFirst(); }
        });

        document.onkeydown = function (ev) {
            var e = ev || window.event;
            if (e.keyCode === 27) { closeModal(); hide($('askResults')); }
            if (e.ctrlKey && e.keyCode === 75) {
                switchView('home');
                try { if (top) { top.focus(); } else { main.focus(); } } catch (err) { }
                if (e.preventDefault) { e.preventDefault(); }
                return false;
            }
        };
    }

    /* ------------------------------------------------------------ spotlight */
    var spotShown = false;

    function spotlight(e) {
        var el = $('spotlight');
        if (!el) { return; }
        var x = (e.clientX || 0) + (document.body.scrollLeft || 0);
        var y = (e.clientY || 0) + (document.body.scrollTop || 0);
        el.style.left = x + 'px';
        el.style.top = y + 'px';
        if (!spotShown) {
            spotShown = true;
            el.style.opacity = '1';
        }
    }

    /* ------------------------------------------------------------ language */
    function applyLanguage() {
        each(document.querySelectorAll('[data-i18n]'), function (el) {
            var key = el.getAttribute('data-i18n');
            var text = t(key);
            if (text !== key) { el.innerText = text; }
        });
        each(document.querySelectorAll('[data-i18n-ph]'), function (el) {
            el.placeholder = t(el.getAttribute('data-i18n-ph'));
        });
        if (state.stats) {
            renderHome(state.stats);
            renderCleanup(state.stats);
        }
        renderHistory();
        renderBench();
        refreshBoost();
    }

    /* ------------------------------------------------------------ boot */
    function boot() {
        paintIcons(document);
        loadSettings();
        detectAdmin();
        loadHistory();
        dialInit('boostDial');
        window.setInterval(dialTick, 60);
        if (scannerInit()) {
            scannerDraw();
            window.setInterval(scannerTick, 60);
        }

        bind();
        applyLanguage();
        switchView('home');
        renderHistory();
        renderBench();
        loadBench();
        refreshBoost();

        var drvBoot = readDrivers();
        if (drvBoot) { drv.data = drvBoot; renderDrivers(drvBoot); }

        getStats(true);
        getLive();
        window.setInterval(getLive, 2200);
        window.setInterval(function () { getStats(true); }, 45000);
        window.setInterval(refreshBoost, 3000);
        window.setInterval(refreshBoost, 15000);

        if (!state.admin) {
            window.setTimeout(function () { toast(t('msg.notAdmin'), false); }, 2600);
        }
    }

    window.onload = boot;
})();
