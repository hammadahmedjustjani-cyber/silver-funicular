/* ==========================================================================
   ZYOON Free Optimizer - app.js
   Runs inside the HTA (MSHTML / IE11 engine): plain ES5, no build step.
   Talks to PowerShell through small text files so the UI never blocks.
   ========================================================================== */

(function () {
    'use strict';

    /* ------------------------------------------------------------ shell */
    var sh = new ActiveXObject('WScript.Shell');
    var fso = new ActiveXObject('Scripting.FileSystemObject');
    var shellApp = new ActiveXObject('Shell.Application');

    var APP_VERSION = '1.0.0';
    var REPO_URL = 'https://github.com/hammadahmedjustjani-cyber/silver-funicular';

    function pathOfHta() {
        var raw = window.location.href;
        raw = decodeURI(raw);
        raw = raw.replace(/^file:\/{2,3}/i, '');
        raw = raw.replace(/\//g, '\\');
        return raw;
    }

    var HTA_PATH = pathOfHta();
    var APP_DIR = HTA_PATH.substring(0, HTA_PATH.lastIndexOf('\\'));
    var LIB_DIR = APP_DIR + '\\lib';
    var TMP_DIR = sh.ExpandEnvironmentStrings('%TEMP%');
    var PROGRESS_FILE = TMP_DIR + '\\zyoon-progress.txt';
    var STATS_FILE = TMP_DIR + '\\zyoon-stats.json';
    var LIVE_FILE = TMP_DIR + '\\zyoon-live.json';
    var SETTINGS_FILE = APP_DIR + '\\zyoon-settings.ini';

    var state = {
        lang: 'en',
        admin: false,
        busy: false,
        stats: null,
        live: null,
        cpuHistory: [],
        cleanBytes: 0
    };

    /* ------------------------------------------------------------ icons */
    var SVG_OPEN = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" ' +
        'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" ' +
        'stroke-linejoin="round">';
    var SVG_CLOSE = '</svg>';

    var ICONS = {
        gauge: '<path d="M12 14l4-4"/><path d="M3.6 18a9 9 0 1 1 16.8 0"/>',
        broom: '<path d="M20 4l-9 9"/><path d="M16 8l2 2"/><path d="M11 12l5 5-6 4-4-9z"/>',
        rocket: '<path d="M5 15c-1 3-1 5-1 5s2 0 5-1"/><path d="M14 4c4 0 6 2 6 6-2 5-6 9-9 10l-3-3c1-3 5-7 10-9z"/><circle cx="15" cy="9" r="1.5"/>',
        sliders: '<path d="M4 6h8"/><path d="M16 6h4"/><circle cx="14" cy="6" r="2"/><path d="M4 12h3"/><path d="M11 12h9"/><circle cx="9" cy="12" r="2"/><path d="M4 18h8"/><path d="M16 18h4"/><circle cx="14" cy="18" r="2"/>',
        wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9l-3.8 3.8z"/>',
        info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="7.6" r="0.9"/>',
        refresh: '<path d="M21 4v6h-6"/><path d="M3 20v-6h6"/><path d="M4.6 9a8 8 0 0 1 13.2-3l3.2 3"/><path d="M19.4 15a8 8 0 0 1-13.2 3L3 15"/>',
        folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
        trash: '<path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6 7l1 13h10l1-13"/><path d="M10 11v6"/><path d="M14 11v6"/>',
        ram: '<rect x="3" y="8" width="18" height="8" rx="2"/><path d="M7 16v3"/><path d="M12 16v3"/><path d="M17 16v3"/><path d="M7 11h2"/>',
        activity: '<path d="M3 12h4l3 8 4-16 3 8h4"/>',
        pc: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8"/><path d="M12 16v4"/>',
        list: '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>',
        download: '<path d="M12 4v10"/><path d="M8 11l4 4 4-4"/><path d="M4 18h16"/>',
        cloud: '<path d="M7 18a4 4 0 0 1-.5-7.97A5 5 0 0 1 16 9.5a3.5 3.5 0 0 1 1 6.9z"/>',
        image: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="10" r="1.5"/><path d="M21 16l-5-5-9 8"/>',
        alert: '<path d="M12 3l9 17H3z"/><path d="M12 9v5"/><circle cx="12" cy="17" r="0.9"/>',
        globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c4 4 4 14 0 18"/><path d="M12 3c-4 4-4 14 0 18"/>',
        zap: '<path d="M13 2L4 14h6l-1 8 9-12h-6z"/>',
        bolt: '<path d="M13 2L4 14h6l-1 8 9-12h-6z"/>',
        network: '<circle cx="12" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M12 7v5"/><path d="M12 12l-6 5"/><path d="M12 12l6 5"/>',
        shield: '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
        moon: '<path d="M20 14A8.5 8.5 0 0 1 10 4a8 8 0 1 0 10 10z"/>',
        disk: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.5"/><path d="M15 15l4 4"/>',
        terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3"/><path d="M13 15h4"/>',
        check: '<path d="M4 12l5 5L20 6"/>',
        x: '<path d="M6 6l12 12"/><path d="M18 6L6 18"/>'
    };

    function iconSvg(name, size) {
        var body = ICONS[name] || ICONS.info;
        var s = size ? size : 18;
        return SVG_OPEN.replace('width="18" height="18"', 'width="' + s + '" height="' + s + '"') + body + SVG_CLOSE;
    }

    function paintIcons(root) {
        var nodes = (root || document).querySelectorAll('[data-icon]');
        for (var i = 0; i < nodes.length; i++) {
            var el = nodes[i];
            el.innerHTML = iconSvg(el.getAttribute('data-icon'));
        }
    }

    /* ------------------------------------------------------------ i18n */
    var TEXT = {
        en: {
            'brand.sub': 'FREE OPTIMIZER',
            'brand.free': '100% FREE \u00b7 FOR EVERYONE',
            'nav.overview': 'Overview',
            'nav.clean': 'Cleaner',
            'nav.boost': 'Booster',
            'nav.tweaks': 'Tweaks',
            'nav.repair': 'Repair',
            'nav.about': 'About',
            'chip.adminOn': 'Administrator',
            'chip.adminOff': 'Limited mode \u00b7 click to elevate',
            'page.overview.title': 'Overview',
            'page.overview.sub': 'Your PC at a glance.',
            'page.clean.title': 'Cleaner',
            'page.clean.sub': 'Delete the files Windows no longer needs.',
            'page.boost.title': 'Booster',
            'page.boost.sub': 'Memory, network, power and startup.',
            'page.tweaks.title': 'Tweaks',
            'page.tweaks.sub': 'Reversible Windows switches.',
            'page.repair.title': 'Repair',
            'page.repair.sub': 'Fix Windows files and tune the system drive.',
            'page.about.title': 'About',
            'page.about.sub': 'Free, open and ad-free \u2014 forever.',
            'overview.ringLabel': 'System health',
            'overview.title': 'One-click boost',
            'overview.desc': 'Clears junk files, flushes the DNS cache, trims memory and tunes the power plan \u2014 no ads, no sign-up, no nonsense.',
            'overview.junk': 'junk found',
            'overview.ram': 'RAM used',
            'overview.startup': 'startup apps',
            'overview.boost': 'BOOST NOW',
            'overview.ready': 'Ready when you are.',
            'overview.live': 'Live performance',
            'overview.liveNote': 'Sampling every 2 seconds\u2026',
            'overview.thisPc': 'This PC',
            'overview.pipeline': 'Boost pipeline',
            'stat.cpu': 'Processor',
            'stat.ram': 'Memory',
            'stat.disk': 'System drive',
            'kv.os': 'Windows',
            'kv.cpu': 'Processor',
            'kv.ram': 'Memory',
            'kv.disk': 'Disk',
            'kv.uptime': 'Uptime',
            'kv.power': 'Power plan',
            'step.temp': 'User temp files',
            'step.temp-win': 'Windows temp',
            'step.updates': 'Windows update cache',
            'step.delivery': 'Delivery optimization',
            'step.thumbs': 'Thumbnail cache',
            'step.recycle': 'Recycle bin',
            'step.dumps': 'Crash dumps',
            'step.inetcache': 'Browser cache',
            'step.prefetch': 'Prefetch data',
            'step.dns': 'DNS cache',
            'step.ram': 'Memory trim',
            'step.power': 'Power plan',
            'step.hibernate': 'Hibernation',
            'step.telemetry': 'Telemetry services',
            'step.visualfx': 'Visual effects',
            'step.sfc': 'SFC /scannow',
            'step.dism': 'DISM restore health',
            'step.disktrim': 'Drive optimization',
            'step.uninstall': 'Removing app',
            'step.logs': 'Windows logs',
            'clean.title': 'Select what to clean',
            'clean.temp': 'User temp files',
            'clean.tempSub': '%TEMP% leftovers from apps and installers',
            'clean.temp-win': 'Windows temp',
            'clean.temp-winSub': 'C:\\Windows\\Temp build leftovers',
            'clean.updates': 'Windows update cache',
            'clean.updatesSub': 'Already installed update packages',
            'clean.delivery': 'Delivery optimization',
            'clean.deliverySub': 'Cached update chunks shared between PCs',
            'clean.thumbs': 'Thumbnail cache',
            'clean.thumbsSub': 'thumbcache_*.db files (rebuild automatically)',
            'clean.recycle': 'Recycle bin',
            'clean.recycleSub': 'Everything you already deleted',
            'clean.dumps': 'Crash dumps & error reports',
            'clean.dumpsSub': 'Diagnostic files from crashed apps',
            'clean.inetcache': 'Browser & system web cache',
            'clean.inetcacheSub': 'INetCache from Windows apps',
            'clean.prefetch': 'Prefetch data',
            'clean.prefetchSub': 'Optional: app launch hints (Windows relearns)',
            'clean.run': 'Clean selected',
            'clean.rescan': 'Rescan',
            'clean.selected': 'SELECTED',
            'clean.ready': 'Nothing running.',
            'clean.notes': 'Good to know',
            'clean.note1': 'All of this is safe: Windows rebuilds thumbnails, prefetch data and update caches on its own.',
            'clean.note2': 'Your documents, downloads, photos and installed programs are never touched.',
            'clean.note3': 'Run as administrator for the deepest clean (the Windows update cache needs it).',
            'boost.ramTitle': 'Free up memory',
            'boost.ramSub': 'Free physical memory right now',
            'boost.ramBtn': 'Trim memory',
            'boost.dnsTitle': 'Network refresh',
            'boost.dnsSub': 'Flush the DNS resolver cache so websites and game servers resolve fresh instead of using stale entries.',
            'boost.dnsBtn': 'Flush DNS',
            'boost.powerTitle': 'Power plan',
            'boost.powerSub': 'High performance stops Windows from slowing the CPU down to save power.',
            'boost.powerBalanced': 'Balanced',
            'boost.powerHigh': 'High performance',
            'boost.startupTitle': 'Startup apps',
            'boost.startupSub': 'Programs that start with Windows and slow the boot down.',
            'boost.startupBtn': 'Manage in Task Manager',
            'boost.startupFolder': 'Startup folder',
            'boost.activity': 'Activity',
            'boost.logEmpty': 'Nothing yet \u2014 run a task above.',
            'tweaks.title': 'System tweaks',
            'tweaks.telemetry': 'Disable telemetry & diagnostics',
            'tweaks.telemetrySub': 'Stops the DiagTrack service and blocks the telemetry policy.',
            'tweaks.hibernate': 'Disable hibernation',
            'tweaks.hibernateSub': 'Removes hiberfil.sys and frees several GB on the system drive.',
            'tweaks.visualfx': 'Visual effects for performance',
            'tweaks.visualfxSub': 'Turns off heavy shadows and transparency animation in Windows.',
            'tweaks.warnTitle': 'Before you toggle',
            'tweaks.warn1': 'Every tweak here is reversible \u2014 switch it back off to restore Windows defaults.',
            'tweaks.warn2': 'Turning hibernation off also removes Fast Startup; sleep still works.',
            'tweaks.warn3': 'A restart may be needed before a tweak is fully applied.',
            'common.refresh': 'Refresh state',
            'common.cancel': 'Cancel',
            'common.confirm': 'Confirm',
            'repair.sfcTitle': 'Deep system repair',
            'repair.sfcSub': 'Runs SFC /scannow and DISM /RestoreHealth to repair corrupted Windows files. This can take 10-30 minutes \u2014 keep the window open.',
            'repair.sfcBtn': 'Start deep repair',
            'repair.diskTitle': 'Optimise system drive',
            'repair.diskSub': 'Sends TRIM to SSDs (or defragments hard drives) so writes stay fast and healthy.',
            'repair.diskBtn': 'Optimise drive',
            'repair.log': 'Repair log',
            'repair.logEmpty': 'Output appears here while a repair runs.',
            'about.badgeFree': '100% FREE',
            'about.badgeAds': 'NO ADS',
            'about.badgeSignup': 'NO SIGN-UP',
            'about.version': 'Version',
            'about.released': 'Released',
            'about.license': 'License',
            'about.mode': 'Mode',
            'about.host': 'Computer',
            'about.openFolder': 'Open app folder',
            'about.github': 'Project page',
            'about.pledgeTitle': 'Our promise',
            'about.pledge1': 'ZYOON is free for everyone, forever. No trial, no premium tier, no ads, no data collection and no bundles.',
            'about.pledge2': 'The full source code ships with the app: every file is readable, editable and reusable.',
            'about.pledge3': 'Nothing is uploaded anywhere. All cleaning happens locally on your PC with PowerShell.',
            'about.uninstall': 'Remove from this PC',
            'about.disclaimer': 'Provided as-is, without warranty. Use at your own risk.',
            'rating.excellent': 'EXCELLENT',
            'rating.good': 'GOOD',
            'rating.fair': 'FAIR',
            'rating.low': 'NEEDS A BOOST',
            'msg.scanning': 'Scanning your PC\u2026',
            'msg.scanned': 'Scan complete.',
            'msg.boostRunning': 'Boosting\u2026',
            'msg.boostDone': 'Boost finished. Freed {0}.',
            'msg.cleanRunning': 'Cleaning\u2026',
            'msg.cleanDone': 'Clean finished. Freed {0}.',
            'msg.taskRunning': 'Working\u2026',
            'msg.taskDone': 'Done.',
            'msg.error': 'Something went wrong. Run as administrator and try again.',
            'msg.noAdmin': 'Limited mode: right-click the app and choose "Run as administrator" for full power.',
            'msg.elevate': 'Restart as administrator?',
            'msg.elevateBody': 'Windows will ask for permission. Full cleaning and tweaks need it.',
            'msg.confirmTweak': 'Apply this tweak?',
            'msg.confirmTweakBody': 'It can be switched back off at any time.',
            'msg.confirmRepair': 'Start deep repair?',
            'msg.confirmRepairBody': 'SFC and DISM can take 10-30 minutes and should not be interrupted.',
            'msg.confirmDisk': 'Optimise the system drive?',
            'msg.confirmDiskBody': 'SSDs get TRIM, hard drives get a defrag pass. It may take a while.',
            'msg.confirmUninstall': 'Remove ZYOON from this PC?',
            'msg.confirmUninstallBody': 'The app folder is deleted. Your files and settings stay untouched.',
            'msg.powerChanged': 'Power plan set to {0}.',
            'msg.nothingSelected': 'Select at least one item to clean.',
            'msg.logEmpty': 'Nothing yet.'
        },
        ur: {
            'brand.sub': 'FREE OPTIMIZER',
            'brand.free': '100% FREE \u00b7 SAB KE LIYE',
            'nav.overview': 'Overview',
            'nav.clean': 'Safai',
            'nav.boost': 'Speed',
            'nav.tweaks': 'Tweaks',
            'nav.repair': 'Repair',
            'nav.about': 'Baare mein',
            'chip.adminOn': 'Administrator',
            'chip.adminOff': 'Limited mode \u00b7 elevate karne ke liye click karein',
            'page.overview.title': 'Overview',
            'page.overview.sub': 'Aap ke PC ka ek nazar mein jaiza.',
            'page.clean.title': 'Safai',
            'page.clean.sub': 'Woh files hataayein jo Windows ko ab zaroori nahi.',
            'page.boost.title': 'Speed',
            'page.boost.sub': 'Memory, network, power aur startup.',
            'page.tweaks.title': 'Tweaks',
            'page.tweaks.sub': 'Aise switches jo wapas default par ja sakte hain.',
            'page.repair.title': 'Repair',
            'page.repair.sub': 'Windows files theek karein aur drive optimize karein.',
            'page.about.title': 'Baare mein',
            'page.about.sub': 'Free, open aur bilkul ad-free \u2014 hamesha.',
            'overview.ringLabel': 'System health',
            'overview.title': 'Ek click mein boost',
            'overview.desc': 'Junk files saaf, DNS cache flush, memory free aur power plan tune \u2014 koi ad nahi, koi sign-up nahi.',
            'overview.junk': 'junk mila',
            'overview.ram': 'RAM use',
            'overview.startup': 'startup apps',
            'overview.boost': 'BOOST KAREIN',
            'overview.ready': 'Jab tayyar hon tab dabaiye.',
            'overview.live': 'Live performance',
            'overview.liveNote': 'Har 2 second baad sample ho raha hai\u2026',
            'overview.thisPc': 'Yeh PC',
            'overview.pipeline': 'Boost ke steps',
            'stat.cpu': 'Processor',
            'stat.ram': 'Memory',
            'stat.disk': 'System drive',
            'kv.os': 'Windows',
            'kv.cpu': 'Processor',
            'kv.ram': 'Memory',
            'kv.disk': 'Disk',
            'kv.uptime': 'Uptime',
            'kv.power': 'Power plan',
            'step.temp': 'User temp files',
            'step.temp-win': 'Windows temp',
            'step.updates': 'Windows update cache',
            'step.delivery': 'Delivery optimization',
            'step.thumbs': 'Thumbnail cache',
            'step.recycle': 'Recycle bin',
            'step.dumps': 'Crash dumps',
            'step.inetcache': 'Browser cache',
            'step.prefetch': 'Prefetch data',
            'step.dns': 'DNS cache',
            'step.ram': 'Memory trim',
            'step.power': 'Power plan',
            'step.hibernate': 'Hibernation',
            'step.telemetry': 'Telemetry services',
            'step.visualfx': 'Visual effects',
            'step.sfc': 'SFC /scannow',
            'step.dism': 'DISM restore health',
            'step.disktrim': 'Drive optimization',
            'step.uninstall': 'App remove ho rahi hai',
            'step.logs': 'Windows logs',
            'clean.title': 'Chunein kya saaf karna hai',
            'clean.temp': 'User temp files',
            'clean.tempSub': '%TEMP% mein apps aur installers ka kachra',
            'clean.temp-win': 'Windows temp',
            'clean.temp-winSub': 'C:\\Windows\\Temp ke bache hue files',
            'clean.updates': 'Windows update cache',
            'clean.updatesSub': 'Pehle install ho chuke update packages',
            'clean.delivery': 'Delivery optimization',
            'clean.deliverySub': 'PCs ke darmiyan share hone wale update chunks',
            'clean.thumbs': 'Thumbnail cache',
            'clean.thumbsSub': 'thumbcache_*.db files (khud dobara ban jati hain)',
            'clean.recycle': 'Recycle bin',
            'clean.recycleSub': 'Woh sab jo aap delete kar chuke hain',
            'clean.dumps': 'Crash dumps aur error reports',
            'clean.dumpsSub': 'Crash hone wale apps ki diagnostic files',
            'clean.inetcache': 'Browser aur system web cache',
            'clean.inetcacheSub': 'Windows apps ka INetCache',
            'clean.prefetch': 'Prefetch data',
            'clean.prefetchSub': 'Optional: app launch hints (Windows dobara bana lega)',
            'clean.run': 'Chuni hui safai karein',
            'clean.rescan': 'Dobara scan',
            'clean.selected': 'SELECTED',
            'clean.ready': 'Kuch nahi chal raha.',
            'clean.notes': 'Zaroori baat',
            'clean.note1': 'Yeh sab mehfooz hai: Windows thumbnails, prefetch aur update cache khud dobara bana leta hai.',
            'clean.note2': 'Aap ke documents, downloads, photos aur installed programs ko kabhi nahi chhua jata.',
            'clean.note3': 'Gehri safai ke liye app ko administrator ke tor par chalayein (update cache ke liye zaroori hai).',
            'boost.ramTitle': 'Memory free karein',
            'boost.ramSub': 'Is waqt free physical memory',
            'boost.ramBtn': 'Memory trim',
            'boost.dnsTitle': 'Network refresh',
            'boost.dnsSub': 'DNS cache flush karein taake websites aur game servers purane entries ki jagah naye se resolve hon.',
            'boost.dnsBtn': 'DNS flush',
            'boost.powerTitle': 'Power plan',
            'boost.powerSub': 'High performance Windows ko CPU slow karne se rokta hai.',
            'boost.powerBalanced': 'Balanced',
            'boost.powerHigh': 'High performance',
            'boost.startupTitle': 'Startup apps',
            'boost.startupSub': 'Woh programs jo Windows ke sath start hote hain aur boot slow karte hain.',
            'boost.startupBtn': 'Task Manager mein manage karein',
            'boost.startupFolder': 'Startup folder',
            'boost.activity': 'Activity',
            'boost.logEmpty': 'Abhi kuch nahi \u2014 oopar koi task chalayein.',
            'tweaks.title': 'System tweaks',
            'tweaks.telemetry': 'Telemetry aur diagnostics band karein',
            'tweaks.telemetrySub': 'DiagTrack service band aur telemetry policy block.',
            'tweaks.hibernate': 'Hibernation band karein',
            'tweaks.hibernateSub': 'hiberfil.sys hat jati hai aur system drive par kai GB free hote hain.',
            'tweaks.visualfx': 'Performance ke liye visual effects',
            'tweaks.visualfxSub': 'Windows ke bhaari shadows aur transparency animation band.',
            'tweaks.warnTitle': 'Toggle se pehle',
            'tweaks.warn1': 'Yahan har tweak reversible hai \u2014 switch wapas off karein to Windows default aa jata hai.',
            'tweaks.warn2': 'Hibernation off karne se Fast Startup bhi chala jata hai; sleep phir bhi kaam karta hai.',
            'tweaks.warn3': 'Kuch tweaks ke liye restart zaroori ho sakta hai.',
            'common.refresh': 'State refresh karein',
            'common.cancel': 'Cancel',
            'common.confirm': 'Confirm',
            'repair.sfcTitle': 'Gehri system repair',
            'repair.sfcSub': 'SFC /scannow aur DISM /RestoreHealth chalata hai taake kharab Windows files theek hon. 10-30 minute lag sakte hain \u2014 window khuli rakhein.',
            'repair.sfcBtn': 'Repair shuru karein',
            'repair.diskTitle': 'System drive optimize',
            'repair.diskSub': 'SSD ko TRIM (ya HDD ko defrag) bhejta hai taake writes tez aur sehatmand rahein.',
            'repair.diskBtn': 'Drive optimize',
            'repair.log': 'Repair log',
            'repair.logEmpty': 'Repair chalte waqt output yahan aayega.',
            'about.badgeFree': '100% FREE',
            'about.badgeAds': 'KOI AD NAHI',
            'about.badgeSignup': 'KOI SIGN-UP NAHI',
            'about.version': 'Version',
            'about.released': 'Release',
            'about.license': 'License',
            'about.mode': 'Mode',
            'about.host': 'Computer',
            'about.openFolder': 'App folder kholein',
            'about.github': 'Project page',
            'about.pledgeTitle': 'Hamara wada',
            'about.pledge1': 'ZYOON sab ke liye hamesha free hai. Koi trial nahi, koi premium nahi, koi ad nahi, koi data collection nahi.',
            'about.pledge2': 'Poora source code app ke sath aata hai: har file parhi, badli aur dobara istemal ki ja sakti hai.',
            'about.pledge3': 'Kahin kuch upload nahi hota. Tamam safai aap ke PC par PowerShell se hoti hai.',
            'about.uninstall': 'Is PC se hataayein',
            'about.disclaimer': 'Jaisa hai waisa, bina warranty. Istemal apni zimmedari par.',
            'rating.excellent': 'BEHTAREEN',
            'rating.good': 'ACHA',
            'rating.fair': 'THEEK',
            'rating.low': 'BOOST CHAHIYE',
            'msg.scanning': 'PC scan ho raha hai\u2026',
            'msg.scanned': 'Scan mukammal.',
            'msg.boostRunning': 'Boost chal raha hai\u2026',
            'msg.boostDone': 'Boost mukammal. {0} free hua.',
            'msg.cleanRunning': 'Safai chal rahi hai\u2026',
            'msg.cleanDone': 'Safai mukammal. {0} free hua.',
            'msg.taskRunning': 'Kaam chal raha hai\u2026',
            'msg.taskDone': 'Ho gaya.',
            'msg.error': 'Kuch ghalat hua. Administrator ke tor par chalakar dobara koshish karein.',
            'msg.noAdmin': 'Limited mode: poori power ke liye app par right-click karke "Run as administrator" chunein.',
            'msg.elevate': 'Administrator ke tor par restart karein?',
            'msg.elevateBody': 'Windows ijazat mangega. Gehri safai aur tweaks ke liye zaroori hai.',
            'msg.confirmTweak': 'Yeh tweak apply karein?',
            'msg.confirmTweakBody': 'Ise kabhi bhi wapas off kiya ja sakta hai.',
            'msg.confirmRepair': 'Gehri repair shuru karein?',
            'msg.confirmRepairBody': 'SFC aur DISM 10-30 minute le sakte hain aur beech mein rukna nahi chahiye.',
            'msg.confirmDisk': 'System drive optimize karein?',
            'msg.confirmDiskBody': 'SSD ko TRIM, HDD ko defrag. Thora waqt lag sakta hai.',
            'msg.confirmUninstall': 'ZYOON is PC se hataayein?',
            'msg.confirmUninstallBody': 'App folder delete ho jayega. Aap ki files aur settings mehfooz rahengi.',
            'msg.powerChanged': 'Power plan {0} par set ho gaya.',
            'msg.nothingSelected': 'Safai ke liye kam az kam ek item chunein.',
            'msg.logEmpty': 'Abhi kuch nahi.'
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

    function applyLanguage() {
        var nodes = document.querySelectorAll('[data-i18n]');
        for (var i = 0; i < nodes.length; i++) {
            var key = nodes[i].getAttribute('data-i18n');
            var text = t(key);
            if (text !== key) { nodes[i].innerText = text; }
        }
        var langs = document.querySelectorAll('.lang-switch .lang');
        for (var j = 0; j < langs.length; j++) {
            if (langs[j].getAttribute('data-lang') === state.lang) { addClass(langs[j], 'active'); }
            else { removeClass(langs[j], 'active'); }
        }
        updateAdminChip();
        if (state.stats) { renderStats(state.stats); }
    }

    /* ------------------------------------------------------------ dom helpers */
    function $(id) { return document.getElementById(id); }

    function addClass(el, cls) {
        if (!el) { return; }
        if ((' ' + el.className + ' ').indexOf(' ' + cls + ' ') < 0) { el.className = el.className + ' ' + cls; }
    }

    function removeClass(el, cls) {
        if (!el) { return; }
        var out = (' ' + el.className + ' ').split(' ' + cls + ' ').join(' ');
        el.className = out.replace(/^\s+|\s+$/g, '');
    }

    function hasClass(el, cls) {
        return el && (' ' + el.className + ' ').indexOf(' ' + cls + ' ') >= 0;
    }

    function setText(el, value) {
        if (!el) { return; }
        el.innerText = value;
    }

    /* ------------------------------------------------------------ formatting */
    function fmtBytes(bytes) {
        var b = Number(bytes) || 0;
        if (b <= 0) { return '0 B'; }
        if (b >= 1073741824) { return (b / 1073741824).toFixed(2) + ' GB'; }
        if (b >= 1048576) { return (b / 1048576).toFixed(1) + ' MB'; }
        if (b >= 1024) { return Math.round(b / 1024) + ' KB'; }
        return Math.round(b) + ' B';
    }

    /* ------------------------------------------------------------ toasts / modal */
    function toast(message, isError) {
        var host = $('toasts');
        var box = document.createElement('div');
        box.className = 'toast' + (isError ? ' err' : '');
        box.innerHTML = '<span class="ico">' + iconSvg(isError ? 'alert' : 'check') + '</span><span>' + message + '</span>';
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
        setText($('modalBody'), body);
        modalCallback = onOk;
        removeClass($('modal'), 'hidden');
    }

    function closeModal() {
        addClass($('modal'), 'hidden');
        modalCallback = null;
    }

    /* ------------------------------------------------------------ files */
    function readTextFile(path) {
        try {
            if (!fso.FileExists(path)) { return null; }
            var f = fso.OpenTextFile(path, 1, false, 0); // ForReading, ANSI/system default
            var text = f.AtEndOfStream ? '' : f.ReadAll();
            f.Close();
            return text;
        } catch (e) {
            return null;
        }
    }

    function readUtf8File(path) {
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
            return readTextFile(path);
        }
    }

    function deleteFile(path) {
        try {
            if (fso.FileExists(path)) { fso.DeleteFile(path, true); }
        } catch (e) { }
    }

    function writeSettings() {
        try {
            var f = fso.CreateTextFile(SETTINGS_FILE, true, false);
            f.WriteLine('lang=' + state.lang);
            f.Close();
        } catch (e) { }
    }

    function loadSettings() {
        var text = readTextFile(SETTINGS_FILE);
        if (!text) { return; }
        var lines = text.split(/\r?\n/);
        for (var i = 0; i < lines.length; i++) {
            var parts = lines[i].split('=');
            if (parts.length === 2 && parts[0] === 'lang') {
                if (parts[1] === 'ur' || parts[1] === 'en') { state.lang = parts[1]; }
            }
        }
    }

    /* ------------------------------------------------------------ powershell */
    function runScript(script, args) {
        var cmd = 'powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden ' +
            '-ExecutionPolicy Bypass -File "' + LIB_DIR + '\\' + script + '"' + (args ? ' ' + args : '');
        try {
            sh.Run(cmd, 0, false);
            return true;
        } catch (e) {
            return false;
        }
    }

    /* ------------------------------------------------------------ actions */
    var activeRun = null;

    function runAction(action, arg, options) {
        var o = options || {};
        if (state.busy) {
            toast(t('msg.taskRunning'), false);
            return;
        }
        state.busy = true;
        deleteFile(PROGRESS_FILE);

        var consumed = 0;
        var total = 0;
        var started = new Date().getTime();
        var finished = false;
        var stepBox = o.steps ? $(o.steps) : null;

        if (o.resetSteps && stepBox) {
            var items = stepBox.querySelectorAll('li');
            for (var i = 0; i < items.length; i++) {
                items[i].className = '';
                var d = items[i].querySelectorAll('.detail');
                if (d.length) { d[0].innerText = ''; }
            }
        }
        if (o.bar) { setBar(o.bar, 0); }
        if (o.log) { clearLog(o.log); }

        function ensureStep(id) {
            if (!stepBox) { return null; }
            var li = stepBox.querySelector('li[data-step="' + id + '"]');
            if (li) { return li; }
            li = document.createElement('li');
            li.setAttribute('data-step', id);
            li.innerHTML = '<span class="mark"></span><span class="label">' + t('step.' + id) +
                '</span><span class="detail"></span>';
            stepBox.appendChild(li);
            return li;
        }

        function handleLine(line) {
            if (!line) { return; }
            var parts = line.split('|');
            var kind = parts[0];
            if (kind === 'LOG') {
                if (o.log) { appendLog(o.log, parts.slice(1).join('|')); }
            } else if (kind === 'STEP') {
                var li = ensureStep(parts[1]);
                if (li) {
                    li.className = parts[2];
                    var detail = li.querySelectorAll('.detail');
                    if (detail.length) { detail[0].innerText = parts[3] || ''; }
                }
                if (o.log && parts[3]) {
                    appendLog(o.log, t('step.' + parts[1]) + ': ' + parts[3]);
                }
            } else if (kind === 'PCT') {
                var pct = parseInt(parts[1], 10);
                if (!isNaN(pct) && pct >= 0) {
                    if (o.bar) { setBar(o.bar, pct); }
                    if (o.ring) { setRing(pct, t('msg.taskRunning'), Math.round(pct) + '%'); }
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
            if (timer) { window.clearInterval(timer); }
            state.busy = false;
            if (o.bar) { setBar(o.bar, ok ? 100 : 0); }
            if (ok) {
                if (o.status) { setText($(o.status), t(o.doneKey || 'msg.taskDone', fmtBytes(total))); }
                if (o.quiet !== true) {
                    toast(t(o.doneKey || 'msg.taskDone', fmtBytes(total)), false);
                }
            } else {
                if (o.status) { setText($(o.status), t('msg.error')); }
                toast(t('msg.error'), true);
            }
            if (o.onDone) { o.onDone(ok, total, message); }
            getStats(true);
        }

        var patience = o.patience || 25000;
        var timer = window.setInterval(function () {
            if (finished) {
                window.clearInterval(timer);
                return;
            }
            var elapsed = new Date().getTime() - started;
            if (elapsed > 45 * 60 * 1000) {
                finish(false, 'timeout');
                return;
            }
            if (consumed === 0 && elapsed > patience) {
                finish(false, 'no-output');
                return;
            }
            var text = readUtf8File(PROGRESS_FILE);
            if (!text || text.length <= consumed) { return; }
            var tail = text.substring(consumed);
            var cut = tail.lastIndexOf('\n');
            if (cut < 0) { return; }
            var chunk = tail.substring(0, cut + 1);
            consumed += chunk.length;
            var lines = chunk.split(/\r?\n/);
            for (var i = 0; i < lines.length; i++) { handleLine(lines[i]); }
        }, 140);

        if (!runScript('actions.ps1', '-Action ' + action + (arg ? ' -Arg "' + arg + '"' : '') +
                ' -Progress "' + PROGRESS_FILE + '"')) {
            finish(false, 'spawn');
        }
    }

    function setBar(id, pct) {
        var el = $(id);
        if (!el) { return; }
        if (pct < 0) { pct = 0; }
        if (pct > 100) { pct = 100; }
        el.style.width = pct + '%';
    }

    function clearLog(id) {
        var el = $(id);
        if (!el) { return; }
        el.innerHTML = '<div class="ln empty">' + t('msg.logEmpty') + '</div>';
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
        while (el.childNodes.length > 400) { el.removeChild(el.firstChild); }
    }

    /* ------------------------------------------------------------ ring */
    var RING_R = 92;
    var RING_C = 2 * Math.PI * RING_R;
    var ringValue = 0;
    var ringAnim = null;

    function ringPaint(pct, color) {
        var el = $('ringFg');
        if (!el) { return; }
        var offset = RING_C * (1 - Math.max(0, Math.min(100, pct)) / 100);
        el.setAttribute('stroke-dasharray', RING_C.toFixed(2));
        el.setAttribute('stroke-dashoffset', offset.toFixed(2));
        el.style.stroke = color;
    }

    function ringColor(pct) {
        if (pct >= 85) { return '#34d399'; }
        if (pct >= 70) { return '#22d3ee'; }
        if (pct >= 45) { return '#fbbf24'; }
        return '#fb7185';
    }

    function rateLabel(pct) {
        if (pct >= 85) { return t('rating.excellent'); }
        if (pct >= 70) { return t('rating.good'); }
        if (pct >= 45) { return t('rating.fair'); }
        return t('rating.low');
    }

    function showHealth(score) {
        setRing(score, t('overview.ringLabel'));
    }

    function setRing(target, label, unit) {
        if (ringAnim) { window.clearInterval(ringAnim); }
        var from = ringValue;
        var to = Math.max(0, Math.min(100, target));
        var start = new Date().getTime();
        var duration = 650;
        if (label) { setText($('ringLabel'), label); }
        ringAnim = window.setInterval(function () {
            var p = (new Date().getTime() - start) / duration;
            if (p >= 1) {
                p = 1;
                window.clearInterval(ringAnim);
                ringAnim = null;
            }
            var eased = 1 - Math.pow(1 - p, 3);
            var value = from + (to - from) * eased;
            ringValue = value;
            ringPaint(value, ringColor(value));
            setText($('ringValue'), Math.round(value));
            setText($('ringUnit'), unit !== undefined ? unit : rateLabel(value));
        }, 16);
    }

    /* ------------------------------------------------------------ sparkline */
    function drawSpark() {
        var canvas = $('spark');
        if (!canvas || !canvas.getContext) { return; }
        var ctx = canvas.getContext('2d');
        var w = canvas.width;
        var h = canvas.height;
        ctx.clearRect(0, 0, w, h);
        var data = state.cpuHistory;
        if (data.length < 2) { return; }

        var stepX = w / Math.max(1, (data.length - 1));
        var grad = ctx.createLinearGradient(0, 0, 0, h);
        grad.addColorStop(0, 'rgba(34,211,238,0.55)');
        grad.addColorStop(1, 'rgba(34,211,238,0.02)');

        ctx.beginPath();
        ctx.moveTo(0, h);
        for (var i = 0; i < data.length; i++) {
            var x = i * stepX;
            var y = h - (data[i] / 100) * (h - 4) - 2;
            ctx.lineTo(x, y);
        }
        ctx.lineTo(w, h);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();

        ctx.beginPath();
        for (var j = 0; j < data.length; j++) {
            var px = j * stepX;
            var py = h - (data[j] / 100) * (h - 4) - 2;
            if (j === 0) { ctx.moveTo(px, py); } else { ctx.lineTo(px, py); }
        }
        ctx.strokeStyle = '#67e8f9';
        ctx.lineWidth = 1.6;
        ctx.stroke();
    }

    /* ------------------------------------------------------------ data */
    function getStats(quiet) {
        if (state.statsBusy) {
            state.statsPending = true;
            return;
        }
        state.statsBusy = true;
        state.statsPending = false;
        deleteFile(STATS_FILE);
        if (!quiet) { setText($('boostStatus'), t('msg.scanning')); }
        if (!runScript('stats.ps1', '-Out "' + STATS_FILE + '"')) {
            state.statsBusy = false;
            return;
        }
        var tries = 0;
        var timer = window.setInterval(function () {
            tries++;
            var text = readUtf8File(STATS_FILE);
            if (text && text.length > 4) {
                var data = null;
                try { data = JSON.parse(text); } catch (e) { data = null; }
                if (data) {
                    window.clearInterval(timer);
                    state.stats = data;
                    state.statsBusy = false;
                    renderStats(data);
                    if (state.statsPending) { getStats(true); }
                    return;
                }
            }
            if (tries > 300) {
                window.clearInterval(timer);
                state.statsBusy = false;
            }
        }, 250);
    }

    function getLive() {
        if (state.liveBusy) { return; }
        state.liveBusy = true;
        deleteFile(LIVE_FILE);
        runScript('live.ps1', '-Out "' + LIVE_FILE + '"');
        var tries = 0;
        var timer = window.setInterval(function () {
            tries++;
            var text = readUtf8File(LIVE_FILE);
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
            if (tries > 40) {
                window.clearInterval(timer);
                state.liveBusy = false;
            }
        }, 180);
    }

    function totalJunk(junk) {
        if (!junk) { return 0; }
        var sum = 0;
        for (var key in junk) {
            if (junk.hasOwnProperty(key)) { sum += Number(junk[key]) || 0; }
        }
        return sum;
    }

    function healthScore(s) {
        var score = 100;
        var junkGb = totalJunk(s.junk) / 1073741824;
        score -= Math.min(26, junkGb * 6);
        score -= Math.max(0, (s.ramUsedPct || 0) - 55) * 0.45;
        var diskPct = 0;
        if (s.disks && s.disks.length) {
            var sys = s.sysDrive || 'C:';
            for (var i = 0; i < s.disks.length; i++) {
                if (s.disks[i].letter === sys) { diskPct = s.disks[i].usedPct; }
            }
            if (!diskPct) { diskPct = s.disks[0].usedPct; }
        }
        score -= Math.max(0, diskPct - 72) * 0.5;
        score -= Math.min(9, (s.startupCount || 0) * 1.0);
        if (score < 15) { score = 15; }
        if (score > 100) { score = 100; }
        return Math.round(score);
    }

    /* ------------------------------------------------------------ render */
    function renderStats(s) {
        if (!s) { return; }
        // hero pills
        setText($('pillJunk'), fmtBytes(totalJunk(s.junk)));
        setText($('pillRam'), (s.ramUsedPct || 0) + '%');
        setText($('pillStartup'), String(s.startupCount || 0));

        // this pc card
        var buildTag = '';
        if (s.build) {
            var buildParts = String(s.build).split(' / ');
            buildTag = ' (' + (buildParts[1] || buildParts[0]) + ')';
        }
        setText($('kvOs'), (s.os || 'Windows') + buildTag);
        setText($('kvCpu'), s.cpu || '--');
        setText($('kvRam'), fmtBytes(s.ramTotal || 0) + ' \u00b7 ' + fmtBytes(s.ramFree || 0) + ' free');
        var sysDisk = null;
        if (s.disks) {
            for (var i = 0; i < s.disks.length; i++) {
                if (s.disks[i].letter === s.sysDrive) { sysDisk = s.disks[i]; }
            }
            if (!sysDisk && s.disks.length) { sysDisk = s.disks[0]; }
        }
        if (sysDisk) {
            setText($('kvDisk'), sysDisk.letter + ' \u00b7 ' + fmtBytes(sysDisk.free) + ' free / ' +
                fmtBytes(sysDisk.total));
        }
        setText($('kvUptime'), (s.uptimeHours || 0) + ' h');
        setText($('kvPower'), s.powerPlan || '--');
        setText($('kvHost'), (s.hostname || '') + ' \\ ' + (s.user || ''));
        setText($('kvVersion'), APP_VERSION);
        setText($('kvMode'), s.admin ? 'Administrator' : 'Limited');

        // clean page sizes
        var junk = s.junk || {};
        var map = {
            sizeTemp: junk.temp, sizeTempWin: junk.tempwin, sizeUpdates: junk.updates,
            sizeDelivery: junk.delivery, sizeThumbs: junk.thumbs, sizeRecycle: junk.recycle,
            sizeDumps: junk.dumps, sizeInetcache: junk.inetcache, sizePrefetch: junk.prefetch
        };
        for (var id in map) {
            if (map.hasOwnProperty(id)) { setText($(id), fmtBytes(map[id])); }
        }

        // booster page
        setText($('ramFree'), fmtBytes(s.ramFree || 0));
        setText($('startupCount'), String(s.startupCount || 0));
        highlightPower(s.powerPlan);

        // tweaks switches
        setSwitch('swTelemetry', !!s.telemetryOff);
        setSwitch('swHibernate', !s.hibernate);
        setSwitch('swVisualFx', Number(s.visualFx) === 2);

        // ring
        var score = healthScore(s);
        state.score = score;
        if (!state.busy) { showHealth(score); }

        updateCleanTotal();
        if (state.live) { renderLive(state.live); }
    }

    function renderLive(l) {
        var cpu = Number(l.cpuLoad) || 0;
        var ram = Number(l.ramUsedPct) || 0;
        var disk = 0;
        if (l.disks && l.disks.length) {
            disk = l.disks[0].usedPct;
            var stats = state.stats;
            if (stats && stats.sysDrive) {
                for (var i = 0; i < l.disks.length; i++) {
                    if (l.disks[i].letter === stats.sysDrive) { disk = l.disks[i].usedPct; }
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
        while (state.cpuHistory.length > 48) { state.cpuHistory.shift(); }
        drawSpark();

        if (l.ramFree) { setText($('ramFree'), fmtBytes(l.ramFree)); }
        setText($('liveNote'), (l.cpu || '') + '');
    }

    function applyBar(id, pct) {
        var el = $(id);
        if (!el) { return; }
        var p = Math.max(0, Math.min(100, pct));
        el.style.width = p + '%';
        if (p >= 85) { el.className = 'bad'; }
        else if (p >= 65) { el.className = 'warn'; }
        else { el.className = ''; }
    }

    function setSwitch(id, on) {
        var el = $(id);
        if (!el) { return; }
        if (on) { addClass(el, 'on'); } else { removeClass(el, 'on'); }
    }

    function highlightPower(plan) {
        var segs = document.querySelectorAll('#powerSeg .seg');
        var name = (plan || '').toLowerCase();
        var isHigh = name.indexOf('high') >= 0 || name.indexOf('performance') >= 0 ||
            name.indexOf('ultimate') >= 0;
        for (var i = 0; i < segs.length; i++) {
            var plan2 = segs[i].getAttribute('data-plan');
            if ((plan2 === 'high' && isHigh) || (plan2 === 'balanced' && !isHigh)) {
                addClass(segs[i], 'active');
            } else {
                removeClass(segs[i], 'active');
            }
        }
    }

    function updateCleanTotal() {
        var total = 0;
        var rows = document.querySelectorAll('#cleanList .cb');
        var junk = (state.stats && state.stats.junk) || {};
        var byId = {
            'temp': junk.temp, 'temp-win': junk.tempwin, 'updates': junk.updates,
            'delivery': junk.delivery, 'thumbs': junk.thumbs, 'recycle': junk.recycle,
            'dumps': junk.dumps, 'inetcache': junk.inetcache, 'prefetch': junk.prefetch
        };
        for (var i = 0; i < rows.length; i++) {
            if (rows[i].checked) {
                total += Number(byId[rows[i].getAttribute('data-clean')]) || 0;
            }
        }
        state.cleanBytes = total;
        setText($('cleanSize'), fmtBytes(total));
    }

    /* ------------------------------------------------------------ admin */
    function updateAdminChip() {
        var chip = $('adminChip');
        var text = $('adminText');
        if (!chip || !text) { return; }
        if (state.admin) {
            chip.className = 'chip ok';
            text.innerText = t('chip.adminOn');
        } else {
            chip.className = 'chip warn';
            text.innerText = t('chip.adminOff');
        }
    }

    function detectAdmin() {
        try {
            var code = sh.Run('cmd.exe /c net session >nul 2>&1', 0, true);
            state.admin = (code === 0);
        } catch (e) {
            state.admin = false;
        }
        updateAdminChip();
    }

    function elevate() {
        try {
            shellApp.ShellExecute('mshta.exe', '"' + HTA_PATH + '"', '', 'runas', 1);
            window.setTimeout(function () { window.close(); }, 700);
        } catch (e) {
            toast(t('msg.error'), true);
        }
    }

    /* ------------------------------------------------------------ navigation */
    var PAGE_KEYS = {
        overview: ['page.overview.title', 'page.overview.sub'],
        clean: ['page.clean.title', 'page.clean.sub'],
        boost: ['page.boost.title', 'page.boost.sub'],
        tweaks: ['page.tweaks.title', 'page.tweaks.sub'],
        repair: ['page.repair.title', 'page.repair.sub'],
        about: ['page.about.title', 'page.about.sub']
    };

    function goPage(name) {
        var items = document.querySelectorAll('#nav .nav-item');
        for (var i = 0; i < items.length; i++) {
            if (items[i].getAttribute('data-page') === name) { addClass(items[i], 'active'); }
            else { removeClass(items[i], 'active'); }
        }
        var pages = document.querySelectorAll('.page');
        for (var j = 0; j < pages.length; j++) {
            if (pages[j].id === 'page-' + name) { addClass(pages[j], 'active'); }
            else { removeClass(pages[j], 'active'); }
        }
        var keys = PAGE_KEYS[name];
        if (keys) {
            setText($('pageTitle'), t(keys[0]));
            setText($('pageSub'), t(keys[1]));
        }
        try { $('pages').scrollTop = 0; } catch (e) { }
    }

    /* ------------------------------------------------------------ wire up */
    function on(el, type, handler) {
        if (!el) { return; }
        if (el.addEventListener) { el.addEventListener(type, handler, false); }
        else if (el.attachEvent) { el.attachEvent('on' + type, handler); }
    }

    function onClick(el, fn) {
        if (!el) { return; }
        on(el, 'click', function () { fn(el); });
    }

    function bind() {
        var i;

        var nav = document.querySelectorAll('#nav .nav-item');
        for (i = 0; i < nav.length; i++) {
            (function (item) {
                onClick(item, function () { goPage(item.getAttribute('data-page')); });
            })(nav[i]);
        }

        var langs = document.querySelectorAll('.lang-switch .lang');
        for (i = 0; i < langs.length; i++) {
            (function (item) {
                onClick(item, function () {
                    state.lang = item.getAttribute('data-lang');
                    writeSettings();
                    applyLanguage();
                });
            })(langs[i]);
        }

        onClick($('adminChip'), function () {
            if (!state.admin) {
                askConfirm(t('msg.elevate'), t('msg.elevateBody'), elevate);
            } else {
                toast(t('chip.adminOn'), false);
            }
        });

        onClick($('btnBoost'), doBoost);
        onClick($('btnRefresh'), function () {
            toast(t('msg.scanning'), false);
            getStats(false);
            getLive();
        });
        onClick($('btnFolder'), function () {
            shellApp.ShellExecute('explorer.exe', '"' + APP_DIR + '"', '', 'open', 1);
        });
        onClick($('btnScan'), function () { getStats(false); });
        onClick($('btnClean'), doClean);

        onClick($('modalCancel'), closeModal);
        onClick($('modalOk'), function () {
            var cb = modalCallback;
            closeModal();
            if (cb) { cb(); }
        });

        var cbs = document.querySelectorAll('#cleanList .cb');
        for (i = 0; i < cbs.length; i++) {
            onClick(cbs[i], function () { updateCleanTotal(); });
        }

        var segs = document.querySelectorAll('#powerSeg .seg');
        for (i = 0; i < segs.length; i++) {
            (function (seg) {
                onClick(seg, function () {
                    var plan = seg.getAttribute('data-plan');
                    var arg = plan === 'high' ? 'high' : 'balanced';
                    runAction('powerplan', arg, {
                        log: 'boostLog',
                        quiet: true,
                        onDone: function (ok) { if (ok) { highlightPower(plan === 'high' ? 'High performance' : 'Balanced'); } }
                    });
                });
            })(segs[i]);
        }

        var quick = document.querySelectorAll('[data-action]');
        for (i = 0; i < quick.length; i++) {
            (function (btn) {
                onClick(btn, function () {
                    var action = btn.getAttribute('data-action');
                    var arg = btn.getAttribute('data-arg') || '';
                    if (action === 'repair' || action === 'diskopt') {
                        var title = action === 'repair' ? t('msg.confirmRepair') : t('msg.confirmDisk');
                        var body = action === 'repair' ? t('msg.confirmRepairBody') : t('msg.confirmDiskBody');
                        askConfirm(title, body, function () { runQuick(action, arg); });
                        return;
                    }
                    runQuick(action, arg);
                });
            })(quick[i]);
        }

        onClick($('btnStartupTask'), function () {
            try { sh.Run('taskmgr.exe /0 /startup', 1, false); } catch (e) { }
        });
        onClick($('btnStartupFolder'), function () {
            var folder = sh.ExpandEnvironmentStrings('%APPDATA%') +
                '\\Microsoft\\Windows\\Start Menu\\Programs\\Startup';
            shellApp.ShellExecute('explorer.exe', '"' + folder + '"', '', 'open', 1);
        });

        onClick($('swTelemetry'), function (el) { toggleTweak('telemetry', el); });
        onClick($('swHibernate'), function (el) { toggleTweak('hibernate', el); });
        onClick($('swVisualFx'), function (el) { toggleTweak('visualfx', el); });
        onClick($('btnTweaksRefresh'), function () { getStats(false); });

        onClick($('btnAboutFolder'), function () {
            shellApp.ShellExecute('explorer.exe', '"' + APP_DIR + '"', '', 'open', 1);
        });
        onClick($('btnAboutGithub'), function () {
            shellApp.ShellExecute(REPO_URL, '', '', 'open', 1);
        });
        onClick($('btnUninstall'), function () {
            askConfirm(t('msg.confirmUninstall'), t('msg.confirmUninstallBody'), function () {
                runAction('uninstall', '', { quiet: true });
                window.setTimeout(function () { window.close(); }, 1800);
            });
        });

        document.onkeydown = function (ev) {
            var e = ev || window.event;
            if (e.keyCode === 27) { closeModal(); }
        };
    }

    function runQuick(action, arg) {
        var o = { log: 'boostLog' };
        if (action === 'ramtrim') { o.doneKey = 'msg.taskDone'; }
        if (action === 'dnsflush') { o.doneKey = 'msg.taskDone'; }
        if (action === 'repair' || action === 'diskopt') {
            o.log = 'repairLog';
            o.patience = 180000;
        }
        runAction(action, arg, o);
    }

    function toggleTweak(kind, el) {
        var on = !hasClass(el, 'on');
        var titles = {
            telemetry: ['tweaks.telemetry', 'msg.confirmTweakBody'],
            hibernate: ['tweaks.hibernate', 'msg.confirmTweakBody'],
            visualfx: ['tweaks.visualfx', 'msg.confirmTweakBody']
        };
        var info = titles[kind];
        askConfirm(t(info[0]), t(info[1]), function () {
            var action = kind;
            var arg = '';
            if (kind === 'telemetry') { arg = on ? 'off' : 'on'; }
            if (kind === 'hibernate') { arg = on ? 'off' : 'on'; }
            if (kind === 'visualfx') { arg = on ? 'performance' : 'default'; }
            setSwitch(el.id, on);
            runAction(action, arg, {
                log: 'boostLog',
                quiet: true,
                onDone: function (ok) { if (!ok) { setSwitch(el.id, !on); } }
            });
        });
    }

    function selectedCleaners() {
        var out = [];
        var rows = document.querySelectorAll('#cleanList .cb');
        for (var i = 0; i < rows.length; i++) {
            if (rows[i].checked) { out.push(rows[i].getAttribute('data-clean')); }
        }
        return out;
    }

    function doClean() {
        var ids = selectedCleaners();
        if (!ids.length) {
            toast(t('msg.nothingSelected'), true);
            return;
        }
        runAction('clean', ids.join(','), {
            bar: 'cleanBar',
            status: 'cleanStatus',
            doneKey: 'msg.cleanDone',
            log: 'boostLog',
            steps: 'boostSteps',
            resetSteps: true
        });
        setText($('cleanStatus'), t('msg.cleanRunning'));
    }

    function doBoost() {
        runAction('quickboost', '', {
            bar: 'boostBar',
            status: 'boostStatus',
            steps: 'boostSteps',
            resetSteps: true,
            ring: true,
            doneKey: 'msg.boostDone',
            onDone: function (ok) {
                if (ok && state.stats) {
                    showHealth(healthScore(state.stats));
                }
            }
        });
        setText($('boostStatus'), t('msg.boostRunning'));
        var btn = $('btnBoost');
        btn.disabled = true;
        var restore = window.setInterval(function () {
            if (!state.busy) {
                window.clearInterval(restore);
                btn.disabled = false;
            }
        }, 400);
    }

    /* ------------------------------------------------------------ boot */
    function boot() {
        paintIcons(document);
        loadSettings();
        detectAdmin();
        bind();
        applyLanguage();
        goPage('overview');
        setBar('boostBar', 0);
        setBar('cleanBar', 0);
        ringPaint(0, '#22d3ee');
        getStats(true);
        getLive();
        window.setInterval(getLive, 2200);
        window.setInterval(function () { getStats(true); }, 45000);
        if (!state.admin) {
            window.setTimeout(function () { toast(t('msg.noAdmin'), false); }, 2500);
        }
    }

    window.onload = boot;
})();
