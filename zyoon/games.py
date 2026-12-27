"""Game discovery + the running-process scanner used by the detector."""
from __future__ import annotations

import glob
import json
import os
import re
import time

from . import config, logbus, store, winapi

STORE = store.STORE

# Executables that are games whatever else is running.
GAME_EXE = {
    "cs2.exe": "Counter-Strike 2", "csgo.exe": "CS:GO", "valorant.exe": "VALORANT",
    "valorant-win64-shipping.exe": "VALORANT", "league of legends.exe": "League of Legends",
    "gta5.exe": "GTA V", "gtav.exe": "GTA V", "rdr2.exe": "Red Dead Redemption 2",
    "fortniteclient-win64-shipping.exe": "Fortnite", "r5apex.exe": "Apex Legends",
    "dota2.exe": "Dota 2", "overwatch.exe": "Overwatch 2", "destiny2.exe": "Destiny 2",
    "cod.exe": "Call of Duty", "modernwarfare.exe": "Modern Warfare",
    "bf2042.exe": "Battlefield 2042", "rainbowsix.exe": "Rainbow Six Siege",
    "rainbowsix_dx11.exe": "Rainbow Six Siege", "pubg.exe": "PUBG", "tslgame.exe": "PUBG",
    "minecraft.windows.exe": "Minecraft", "javaw.exe": "Minecraft",
    "genshinimpact.exe": "Genshin Impact", "yuanshen.exe": "Genshin Impact",
    "starrail.exe": "Honkai: Star Rail", "wutheringwaves.exe": "Wuthering Waves",
    "eldenring.exe": "Elden Ring", "sekiro.exe": "Sekiro", "darksoulsiii.exe": "Dark Souls III",
    "cyberpunk2077.exe": "Cyberpunk 2077", "witcher3.exe": "The Witcher 3",
    "hogwartslegacy.exe": "Hogwarts Legacy", "spiderman.exe": "Spider-Man",
    "acodyssey.exe": "Assassin's Creed Odyssey", "acvalhalla.exe": "AC Valhalla",
    "farcry5.exe": "Far Cry 5", "farcry6.exe": "Far Cry 6", "forzahorizon5.exe": "Forza Horizon 5",
    "fh5.exe": "Forza Horizon 5", "rocketleague.exe": "Rocket League",
    "footballmanager.exe": "Football Manager", "fifa23.exe": "FIFA 23", "fc24.exe": "EA FC 24",
    "fc25.exe": "EA FC 25", "pes2021.exe": "eFootball PES", "efootball.exe": "eFootball",
    "thefinals.exe": "THE FINALS", "marvelrivals.exe": "Marvel Rivals",
    "deltaforceclient-win64-shipping.exe": "Delta Force", "helldivers2.exe": "Helldivers 2",
    "blackmythwukong.exe": "Black Myth: Wukong", "bg3.exe": "Baldur's Gate 3", "bg3_dx11.exe": "Baldur's Gate 3",
    "palworld-win64-shipping.exe": "Palworld", "rustclient.exe": "Rust", "dayz_x64.exe": "DayZ",
    "escapefromtarkov.exe": "Escape from Tarkov", "warzone.exe": "Warzone",
    "lol.launcher.exe": "LoL Launcher", "gta5_enhanced.exe": "GTA V Enhanced",
    "dyinglight2.exe": "Dying Light 2", "stray.exe": "Stray", "terraria.exe": "Terraria",
    "eurotrucks2.exe": "Euro Truck Simulator 2", "beamng.drive.exe": "BeamNG.drive",
    "assettocorsa.exe": "Assetto Corsa", "pcars2avx.exe": "Project CARS 2",
    "deadbydaylight-win64-shipping.exe": "Dead by Daylight", "dbd.exe": "Dead by Daylight",
    "huntgame.exe": "Hunt: Showdown", "nrar.exe": "NARAKA", "naraka.exe": "NARAKA",
    "swbf2.exe": "Star Wars Battlefront II", "halo_infinite.exe": "Halo Infinite",
    "haloinfinite.exe": "Halo Infinite", "ageofempires4.exe": "Age of Empires IV",
    "aoe2de.exe": "Age of Empires II DE", "totalwar3.exe": "Total War: Warhammer III",
    "civ6.exe": "Civilization VI", "factorio.exe": "Factorio", "rimworldwin64.exe": "RimWorld",
    "oxygennotincluded.exe": "Oxygen Not Included", "cities2.exe": "Cities: Skylines II",
    "planetcoaster.exe": "Planet Coaster", "thesims4.exe": "The Sims 4",
    "genshinimpactcn.exe": "Genshin Impact", "zenlesszonezero.exe": "Zenless Zone Zero",
    "osu!.exe": "osu!", "unturned.exe": "Unturned", "gmod.exe": "Garry's Mod",
    "hl2.exe": "Half-Life 2", "portal2.exe": "Portal 2", "left4dead2.exe": "Left 4 Dead 2",
    "tf_osx64.exe": "Team Fortress 2", "thefinals_shipping.exe": "THE FINALS",
    "squadgame.exe": "Squad", "insurgencysandstorm.exe": "Insurgency: Sandstorm",
    "deeprockgalactic.exe": "Deep Rock Galactic", "vrising.exe": "V Rising",
    "valheim.exe": "Valheim", "7daystodie.exe": "7 Days to Die", "conanexiles.exe": "Conan Exiles",
    "arksurvivalevolved.exe": "ARK", "shootergame.exe": "ARK",
    "dbfz.exe": "Dragon Ball FighterZ", "tekken8.exe": "Tekken 8", "streetfighter6.exe": "Street Fighter 6",
    "mk11.exe": "Mortal Kombat 11", "mk1.exe": "Mortal Kombat 1",
}

# Heavy apps that deserve game-mode treatment too.
HEAVY_APPS = {
    "obs64.exe": "OBS Studio", "obs32.exe": "OBS Studio", "adobe premiere pro.exe": "Premiere Pro",
    "aftereffects.exe": "After Effects", "blender.exe": "Blender", "davinci resolve.exe": "DaVinci Resolve",
    "handbrakecli.exe": "HandBrake", "vmware-vmx.exe": "VMware", "virtualboxvm.exe": "VirtualBox",
    "photoshop.exe": "Photoshop", "unity.exe": "Unity Editor",
    "unrealeditor.exe": "Unreal Editor", "xsplit.core.exe": "XSplit",
}

LAUNCHER_HINTS = ("steamapps", "epic games", "riot games", "battle.net", "ea games",
                  "ubisoft", "gog galaxy", "xboxgames", "games", "riot client")

_LAST: dict = {"game": None, "ts": 0}


def is_game_exe(exe: str, path: str = "") -> str | None:
    low = (exe or "").lower()
    if low in GAME_EXE:
        return GAME_EXE[low]
    if low in HEAVY_APPS:
        return HEAVY_APPS[low]
    p = (path or "").lower()
    if any(h in p for h in LAUNCHER_HINTS) and low.endswith(".exe"):
        stem = low[:-4]
        if not any(x in stem for x in ("launcher", "setup", "unins", "crash", "helper", "redist")):
            return stem.replace("_", " ").title()
    return None


_PROC_CACHE: dict = {"ts": 0.0, "rows": []}


def running_processes(force: bool = False) -> list[dict]:
    """[{pid, name, path, mem_mb}] — Toolhelp snapshot, cached for 2 s."""
    now = time.time()
    if not force and _PROC_CACHE["rows"] and now - _PROC_CACHE["ts"] < 1.8:
        return list(_PROC_CACHE["rows"])
    rows = _scan_processes()
    _PROC_CACHE.update({"ts": now, "rows": rows})
    return list(rows)


def _scan_processes() -> list[dict]:
    if not config.IS_WINDOWS:
        return _fake_processes()
    try:
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260),
            ]

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        rows = []
        if k32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                pid = entry.th32ProcessID
                name = entry.szExeFile
                mem = 0
                path = ""
                h = k32.OpenProcess(0x1000 | 0x0400, False, pid)
                if h:
                    try:
                        counters = PROCESS_MEMORY_COUNTERS()
                        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
                        if psapi.GetProcessMemoryInfo(h, ctypes.byref(counters), counters.cb):
                            mem = counters.WorkingSetSize / (1024 * 1024)
                        path = winapi._process_image_name(h)
                    finally:
                        k32.CloseHandle(h)
                rows.append({"pid": int(pid), "name": name.lower(), "exe": name,
                             "path": path, "mem_mb": round(mem, 1),
                             "priority": int(entry.pcPriClassBase)})
                if not k32.Process32NextW(snap, ctypes.byref(entry)):
                    break
        k32.CloseHandle(snap)
        return rows
    except Exception as exc:
        logbus.warn(f"Process scan failed: {exc}", "monitor")
        return _fake_processes()


_PREVIEW_GAMES = ["game.exe", "steam.exe", "chrome.exe", "discord.exe", "explorer.exe",
                  "Code.exe", "Spotify.exe", "nvcontainer.exe", "MSIAfterburner.exe"]


def _fake_processes() -> list[dict]:
    import random

    rows = []
    base = [
        ("explorer.exe", 180), ("chrome.exe", 920), ("Discord.exe", 410), ("steam.exe", 240),
        ("Code.exe", 620), ("Spotify.exe", 280), ("svchost.exe", 120), ("dwm.exe", 95),
        ("System", 0), ("MsMpEng.exe", 210), ("nvcontainer.exe", 60), ("python.exe", 140),
        ("SearchHost.exe", 90), ("OneDrive.exe", 150), ("Teams.exe", 380),
    ]
    for i, (name, mem) in enumerate(base):
        rows.append({"pid": 1000 + i * 37, "name": name.lower(), "exe": name,
                     "path": r"C:\Program Files\Apps\\" + name, "mem_mb": mem + random.randint(-20, 40),
                     "priority": 8})
    # a "game" shows up when the demo toggle is on
    if STORE.settings.get("sim_game_running"):
        rows.append({"pid": 4242, "name": "game.exe", "exe": "GTA5.exe",
                     "path": r"D:\Games\GTA V\GTA5.exe", "mem_mb": 3840, "priority": 8})
    return rows


def detect_active_game() -> dict | None:
    """Return {pid, name, exe, path, mem_mb} for the running game with the most memory."""
    best = None
    for p in running_processes():
        label = is_game_exe(p.get("exe", ""), p.get("path", ""))
        if label:
            p = dict(p)
            p["label"] = label
            if best is None or p.get("mem_mb", 0) > best.get("mem_mb", 0):
                best = p
    return best


# ── installed game discovery for the GPU binding card ───────────────────────
def steam_libraries() -> list[str]:
    libs = []
    if not config.IS_WINDOWS:
        return [r"D:\SteamLibrary", r"C:\Program Files (x86)\Steam"]
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            base = winreg.QueryValueEx(k, "SteamPath")[0]
        libs.append(base)
        vdf = os.path.join(base, "steamapps", "libraryfolders.vdf")
        if os.path.exists(vdf):
            with open(vdf, "r", encoding="utf-8", errors="ignore") as fh:
                for m in re.finditer(r'"path"\s+"([^"]+)"', fh.read()):
                    libs.append(m.group(1).replace("\\\\", "\\"))
    except OSError:
        pass
    return list(dict.fromkeys(libs))


def _scan_steam(libs: list[str], limit: int = 60) -> list[dict]:
    found = []
    for lib in libs:
        common = os.path.join(lib, "steamapps", "common")
        if not os.path.isdir(common):
            continue
        try:
            for entry in os.scandir(common):
                if not entry.is_dir():
                    continue
                for root, _dirs, files in os.walk(entry.path):
                    depth = root[len(entry.path):].count(os.sep)
                    if depth > 3:
                        continue
                    for f in files:
                        if f.lower().endswith(".exe") and is_game_exe(f.lower(), root):
                            found.append({"name": entry.name, "path": os.path.join(root, f),
                                          "source": "steam"})
                            break
                    if found and found[-1].get("path", "").startswith(entry.path):
                        break
                if len(found) >= limit:
                    return found
        except OSError:
            continue
    return found


def _scan_epic() -> list[dict]:
    out = []
    if not config.IS_WINDOWS:
        return out
    manifest_dir = r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests"
    try:
        for f in glob.glob(os.path.join(manifest_dir, "*.item"))[:80]:
            with open(f, "r", encoding="utf-8", errors="ignore") as fh:
                data = json.load(fh)
            loc = data.get("InstallLocation")
            if loc and os.path.isdir(loc):
                for root, _d, files in os.walk(loc):
                    exes = [x for x in files if x.lower().endswith(".exe") and is_game_exe(x.lower(), root)]
                    if exes:
                        out.append({"name": data.get("DisplayName", "Epic Game"),
                                    "path": os.path.join(root, exes[0]), "source": "epic"})
                        break
    except Exception:  # noqa: BLE001 - a broken launcher must never break the app
        pass
    return out


def discover(force: bool = False) -> list[dict]:
    """Installed games, cached for 10 minutes."""
    cache_file = os.path.join(config.CACHE_DIR, "games.json")
    if not force and os.path.exists(cache_file) and time.time() - os.path.getmtime(cache_file) < 600:
        try:
            with open(cache_file, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass

    if config.IS_WINDOWS:
        rows = _scan_steam(steam_libraries()) + _scan_epic()
    else:
        rows = [
            {"name": "GTA V", "path": r"D:\Games\GTA V\GTA5.exe", "source": "local"},
            {"name": "VALORANT", "path": r"C:\Riot Games\VALORANT\live\VALORANT.exe", "source": "riot"},
            {"name": "Counter-Strike 2", "path": r"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\cs2.exe", "source": "steam"},
            {"name": "Fortnite", "path": r"C:\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe", "source": "epic"},
            {"name": "Forza Horizon 5", "path": r"D:\XboxGames\Forza Horizon 5\Content\ForzaHorizon5.exe", "source": "xbox"},
        ]
    for extra in STORE.settings.get("extra_games") or []:
        rows.append({"name": extra.get("name"), "path": extra.get("path"), "source": "manual"})
    seen, uniq = set(), []
    for r in rows:
        key = (r.get("path") or "").lower()
        if key and key not in seen:
            seen.add(key)
            uniq.append(r)
    try:
        with open(cache_file, "w", encoding="utf-8") as fh:
            json.dump(uniq, fh)
    except OSError:
        pass
    return uniq


def known_games() -> list[dict]:
    rows = discover()
    active = detect_active_game()
    if active and active.get("path"):
        rows.append({"name": active.get("label") or active.get("exe"), "path": active["path"], "source": "running"})
    return rows
