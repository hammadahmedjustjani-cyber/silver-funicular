"""Zyoon's background daemon: telemetry sampling + every automated guard."""
from __future__ import annotations

import collections
import math
import os
import random
import threading
import time

from . import config, games, logbus, store, winapi

STORE = store.STORE

GAME_SERVICES = ["SysMain", "WSearch", "DiagTrack", "wuauserv"]
ECO_WHITELIST_EXTRA = {"csrss.exe", "wininit.exe", "winlogon.exe", "smss.exe", "services.exe",
                       "lsass.exe", "dwm.exe", "explorer.exe", "audiodg.exe", "svchost.exe",
                       "system", "registry", "memory compression", "msmpeng.exe",
                       "python.exe", "pythonw.exe", "zyoon.exe", "conhost.exe"}


class Monitor:
    def __init__(self):
        self.lock = threading.RLock()
        self.history = {
            "cpu": collections.deque(maxlen=90),
            "ram": collections.deque(maxlen=90),
            "gpu": collections.deque(maxlen=90),
            "temp": collections.deque(maxlen=90),
            "net": collections.deque(maxlen=90),
        }
        self.cpu = 0.0
        self.ram = {"total_mb": 0, "used_mb": 0, "pct": 0.0}
        self.gpu = {"name": "GPU", "util": 0, "mem_mb": 0, "temp": 0}
        self.temp = 0.0
        self.game: dict | None = None
        self.game_mode = False
        self.paused_services: list[dict] = []
        self.started = time.time()
        self.last_ram_sweep = 0.0
        self.unlimited_since = 0.0
        self._unl_prio = 0.0
        self._unl_sweep = 0.0
        self._unl_log = 0.0
        self.last_clean = 0.0
        self.last_eco = 0.0
        self.last_thermal = 0.0
        self.freed_mb = 0.0
        self.throttled = 0
        self.trimmed = 0
        self._prev_times = winapi.cpu_times()
        self._prev_wall = time.time()
        self._proc_seen: dict[int, float] = {}
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._thermal_thread: threading.Thread | None = None
        self._thermal_cache = 0.0
        self._thermal_ts = 0.0
        self._gpu_ts = 0.0
        self._sim_phase = random.random() * 10
        self.events: collections.deque = collections.deque(maxlen=40)
        self.proc_count = 0
        self._eco_pids: set[int] = set()

    # ── lifecycle ───────────────────────────────────────────────────────
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="zyoon-monitor", daemon=True)
        self._thread.start()
        self._thermal_thread = threading.Thread(target=self._thermal_loop, name="zyoon-thermal", daemon=True)
        self._thermal_thread.start()
        logbus.info("Background daemon started · guards armed", "daemon")

    def stop(self):
        self._stop.set()

    def _loop(self):
        tick = 0
        while not self._stop.is_set():
            try:
                self._sample()
                paused = bool(STORE.settings.get("paused"))
                if self.unlimited and not paused:
                    self._unlimited_tick()
                if not paused:
                    every = max(2, int(STORE.settings.get("ram_interval") or 8))
                    if STORE.settings.get("ram_guard") and time.time() - self.last_ram_sweep >= every:
                        self.ram_sweep("guard")
                    if tick % 5 == 0:
                        self._eco_sweep()
                    if tick % 30 == 0:
                        self._thermal_guard()
                    self._hourly_check()
                tick += 1
            except Exception as exc:  # never let the daemon die
                logbus.error(f"Monitor error: {exc}", "daemon")
            time.sleep(1.0)

    # ── sampling ────────────────────────────────────────────────────────
    def _sample(self):
        cpu = self._cpu_percent()
        mem = winapi.memory_info()
        with self.lock:
            self.cpu = cpu
            total = mem.get("total_mb") or 0
            self.ram = {
                "total_mb": total,
                "used_mb": round(total - (mem.get("avail_mb") or 0)),
                "pct": mem.get("used_pct") or 0,
                "avail_mb": mem.get("avail_mb") or 0,
            }
            self._update_gpu()
            temp = self._thermal_cache or self._fallback_temp(cpu)
            self.temp = round(temp, 1)
            for key, val in (("cpu", self.cpu), ("ram", self.ram["pct"]),
                             ("gpu", self.gpu.get("util", 0)), ("temp", self.temp)):
                self.history[key].append(round(float(val), 1))
        self._game_tick()

    def _cpu_percent(self) -> float:
        if not config.IS_WINDOWS:
            self._sim_phase += 0.22
            base = 26 + 14 * math.sin(self._sim_phase) + 7 * math.sin(self._sim_phase * 2.7)
            if self.game_mode:
                base += 26
            return round(max(2.0, min(97.0, base + random.uniform(-4, 4))), 1)
        idle, kern, user = winapi.cpu_times()
        pi, pk, pu = self._prev_times
        di, dk, du = idle - pi, kern - pk, user - pu
        total = dk + du
        self._prev_times = (idle, kern, user)
        if total <= 0:
            return self.cpu
        busy = total - di
        return round(max(0.0, min(100.0, 100.0 * busy / total)), 1)

    def _update_gpu(self):
        if time.time() - self._gpu_ts < 2.5:
            return
        self._gpu_ts = time.time()
        if not config.IS_WINDOWS:
            phase = self._sim_phase * 0.7
            util = max(3, 34 + 18 * math.sin(phase) + random.uniform(-5, 5))
            if self.game_mode:
                util = min(99, util + 48)
            with self.lock:
                self.gpu = {"name": "NVIDIA GeForce RTX 4060", "util": int(util),
                            "mem_mb": int(2400 + util * 26), "temp": int(self.temp or 55), "vram_mb": 8188}
            return
        try:
            res = winapi.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,temperature.gpu,memory.total",
                              "--format=csv,noheader,nounits"], timeout=6, shell_kind="direct")
            line = (res.get("out") or "").strip().splitlines()
            if line:
                parts = [p.strip() for p in line[0].split(",")]
                with self.lock:
                    self.gpu = {"name": parts[0], "util": int(float(parts[1])),
                                "mem_mb": int(float(parts[2])), "temp": int(float(parts[3])),
                                "vram_mb": int(float(parts[4])) if len(parts) > 4 else 0}
                return
        except Exception:
            pass
        # AMD / Intel fallback — no cheap API, keep the last readable state
        with self.lock:
            if not self.gpu.get("name") or self.gpu["name"] == "GPU":
                self.gpu = {"name": "Discrete GPU", "util": 0, "mem_mb": 0,
                            "temp": int(self.temp or 0), "vram_mb": 0}

    def _fallback_temp(self, cpu: float) -> float:
        if self._thermal_cache:
            return self._thermal_cache
        if not config.IS_WINDOWS:
            base = 46 + (self.cpu / 100) * 34
            return base + random.uniform(-1.5, 1.5)
        base = 42 + (cpu / 100) * 28
        return base

    def _thermal_loop(self):
        while not self._stop.is_set():
            if config.IS_WINDOWS:
                try:
                    res = winapi.run(
                        "Get-CimInstance -Namespace root/WMI -ClassName MSAcpi_ThermalZoneTemperature "
                        "| Select-Object -ExpandProperty CurrentTemperature",
                        timeout=12, shell_kind="ps")
                    vals = [float(x) for x in (res.get("out") or "").split() if x.replace(".", "").isdigit()]
                    if vals:
                        self._thermal_cache = max(vals) / 10.0 - 273.15
                        self._thermal_ts = time.time()
                except Exception:
                    pass
            else:
                self._thermal_cache = 0.0
            time.sleep(15)

    # ── game detection & auto boost ─────────────────────────────────────
    def _game_tick(self):
        if not STORE.settings.get("game_detector", True):
            if self.game_mode:
                self._leave_game_mode()
            return
        procs = games.running_processes()
        self.proc_count = len(procs)
        active = games.detect_active_game()
        prev = self.game
        self.game = active
        if active and not self.game_mode:
            self._enter_game_mode(active)
        elif not active and self.game_mode:
            self._leave_game_mode()
        elif active and self.game_mode and prev and active.get("pid") != prev.get("pid"):
            self._boost_process(active)

    def _enter_game_mode(self, active: dict):
        self.game_mode = True
        self.event(f"Game detected · {active.get('label') or active.get('exe')}")
        logbus.ok(f"Game mode ON · {active.get('label') or active.get('exe')}", "game")
        if STORE.settings.get("priority_booster", True):
            self._boost_process(active)
        if STORE.settings.get("game_pause_services"):
            self.pause_services()
        if STORE.settings.get("timer_lock"):
            winapi.TIMER.lock(0.5)
        self.ram_sweep("game-start")

    def _leave_game_mode(self):
        self.game_mode = False
        self.event("Game closed · normal mode restored")
        logbus.info("Game mode OFF · normal mode restored", "game")
        self.restore_services()
        if STORE.settings.get("timer_lock") and not STORE.settings.get("paused"):
            winapi.TIMER.lock(0.5)

    def event(self, text: str, level: str = "info"):
        with self.lock:
            self.events.appendleft({"ts": time.time(), "text": text, "level": level})

    def _boost_process(self, active: dict):
        pid = int(active.get("pid") or 0)
        if pid <= 0:
            return
        cpu_ok = winapi.set_process_priority(pid, "high")
        io_ok = winapi.set_io_priority(pid, True)
        if cpu_ok or io_ok:
            self.event(f"{active.get('label') or active.get('exe')} → HIGH CPU + HIGH I/O priority", "ok")
            logbus.ok(f"Priority boosted · {active.get('label') or active.get('exe')} (pid {pid})", "game")

    # ── RAM guard ───────────────────────────────────────────────────────
    def ram_sweep(self, reason: str = "manual") -> dict:
        self.last_ram_sweep = time.time()
        before = winapi.memory_info()
        res = winapi.empty_working_set_all()
        self._purge_standby()
        after = winapi.memory_info()
        freed = max(0.0, (after.get("avail_mb", 0) - before.get("avail_mb", 0)))
        if not config.IS_WINDOWS:
            freed = float(res.get("freed_mb") or 0)
        self.freed_mb += freed
        self.trimmed += int(res.get("trimmed") or 0)
        STORE.bump("ram_freed_mb", freed)
        text = f"RAM guard · trimmed {res.get('trimmed', 0)} process working sets, freed {freed:.0f} MB ({reason})"
        logbus.ok(text, "ram")
        self.event(text, "ok")
        return {"freed_mb": round(freed, 1), "trimmed": res.get("trimmed", 0)}

    def _purge_standby(self):
        if not config.IS_WINDOWS:
            return
        try:
            import ctypes

            # SystemMemoryListInformation = 0x50, MemoryPurgeStandbyList = 4
            cmd = ctypes.c_int(4)
            ntdll = ctypes.WinDLL("ntdll")
            ntdll.NtSetSystemInformation(0x50, ctypes.byref(cmd), ctypes.sizeof(cmd))
        except Exception:
            pass

    # ── EcoQoS ──────────────────────────────────────────────────────────
    def _eco_sweep(self):
        if not STORE.settings.get("ecoqos"):
            return
        now = time.time()
        self.last_eco = now
        idle_after = float(STORE.settings.get("eco_after_idle") or 45)
        whitelist = set(x.lower() for x in (STORE.settings.get("whitelist") or [])) | ECO_WHITELIST_EXTRA
        procs = games.running_processes()
        self.proc_count = len(procs)
        if self.game:
            game_pid = int(self.game.get("pid") or 0)
        else:
            game_pid = 0
        target = set()
        for p in procs:
            pid = int(p.get("pid") or 0)
            name = (p.get("exe") or "").lower()
            if pid <= 4 or pid == game_pid or pid == os.getpid():
                continue
            if name in whitelist or name.startswith("zyoon"):
                continue
            if name.endswith(".exe") and any(x in name for x in ("setup", "unins", "installer")):
                pass
            first = self._proc_seen.get(pid)
            if first is None:
                # first sighting starts the idle clock (a background/startup app)
                self._proc_seen[pid] = now
                continue
            if now - first >= idle_after:
                target.add(pid)
        for pid in list(self._proc_seen):
            if pid not in {int(p.get('pid') or 0) for p in procs}:
                self._proc_seen.pop(pid, None)
        foreground = winapi.foreground_pid()
        alive = {int(p.get("pid") or 0) for p in procs}
        # ── give an app its speed back as soon as it is used again
        for pid in list(self._eco_pids):
            if pid not in alive:
                self._eco_pids.discard(pid)
                continue
            if pid == foreground or pid == game_pid:
                winapi.set_eco_qos(pid, False)
                winapi.set_process_priority(pid, "normal")
                self._eco_pids.discard(pid)
                self.event("Efficiency mode lifted from a foreground app", "ok")
        applied = 0
        for pid in target:
            if pid in self._eco_pids:
                continue
            if winapi.set_eco_qos(pid, True) and winapi.set_process_priority(pid, "below"):
                self._eco_pids.add(pid)
                applied += 1
        if applied:
            self.throttled = len(self._eco_pids)
            self.event(f"Efficiency mode applied to {applied} idle app(s)", "info")

    # ── thermal balancer ────────────────────────────────────────────────
    def _thermal_guard(self):
        if not STORE.settings.get("thermal_balancer"):
            return
        limit = float(STORE.settings.get("thermal_limit") or 82)
        restore = float(STORE.settings.get("thermal_restore") or 72)
        temp = self.temp
        if not temp:
            return
        normal_plan = STORE.settings.get("plan_normal") or "Ultimate Performance"
        eco_plan = STORE.settings.get("plan_eco") or "Balanced"
        now = time.time()
        if temp >= limit and now - self.last_thermal > 45:
            self.last_thermal = now
            winapi.run(f'powercfg /setactive "{eco_plan}"')
            logbus.warn(f"Thermal guard · {temp:.0f}°C ≥ {limit:.0f}°C → power plan balanced", "thermal")
            self.event(f"Thermal guard dropped to {eco_plan}", "warn")
        elif temp <= restore and self.last_thermal and now - self.last_thermal > 60 and temp < restore - 2:
            self.last_thermal = now
            winapi.run(f'powercfg /setactive "{normal_plan}"')
            logbus.ok(f"Thermal normal · {temp:.0f}°C → {normal_plan} restored", "thermal")
            self.event(f"Back to {normal_plan}", "ok")

    # ── hourly cleaner ──────────────────────────────────────────────────
    def _hourly_check(self):
        if not STORE.settings.get("hourly_cleaner"):
            return
        interval = float(STORE.settings.get("clean_interval") or 60) * 60
        if time.time() - self.last_clean < interval:
            return
        self.last_clean = time.time()
        try:
            from . import cleaner

            freed = cleaner.quick_sweep()
            if freed:
                text = f"Hourly sweep · {freed:.0f} MB of temp & clip cache removed"
                logbus.ok(text, "clean")
                self.event(text, "ok")
        except Exception as exc:
            logbus.warn(f"Hourly sweep skipped: {exc}", "clean")

    # ── service pausing for gaming ──────────────────────────────────────
    def pause_services(self):
        if self.paused_services:
            return
        for name in GAME_SERVICES:
            st = winapi.service_state(name)
            if st.get("exists") and st.get("running"):
                winapi.service_control(name, "stop")
                self.paused_services.append({"name": name, "start": st.get("start")})
        if self.paused_services:
            text = "Gaming pause · " + ", ".join(x["name"] for x in self.paused_services)
            logbus.info(text, "services")
            self.event(text, "info")

    def restore_services(self):
        for row in self.paused_services:
            winapi.service_control(row["name"], "start")
        if self.paused_services:
            logbus.info("Services resumed after game exit", "services")
        self.paused_services = []

    # ── unlimited 24/7 booster ──────────────────────────────────────────
    @property
    def unlimited(self) -> bool:
        return bool(STORE.settings.get("unlimited_boost"))

    def set_unlimited(self, on: bool, sweep: bool = True) -> dict:
        """Arms or disarms the 24/7 booster. There is no timer and no auto-off.

        `sweep=False` arms it instantly (timer + priority) and lets the daemon thread
        do the memory sweep on its own 25 s cadence — the UI never waits for it.
        """
        on = bool(on)
        STORE.patch_settings({"unlimited_boost": on})
        if on:
            self.unlimited_since = self.unlimited_since or time.time()
            winapi.TIMER.lock(0.5)
            self._unl_prio = 0.0            # priorities apply on this first pass
            self._unl_sweep = time.time()   # first memory sweep 25 s later
            self._unlimited_tick(force=sweep)
            logbus.ok("Unlimited Boost armed · timer 0.5 ms, RAM + priority management, 24/7", "boost")
            self.event("Unlimited Boost ON · runs until you switch it off", "ok")
        else:
            self.unlimited_since = 0.0
            if not STORE.settings.get("timer_lock"):
                getattr(winapi.TIMER, "restore", lambda: None)()
            logbus.info("Unlimited Boost off", "boost")
            self.event("Unlimited Boost off", "info")
        return {"ok": True, "unlimited": on,
                "session_s": int(time.time() - self.unlimited_since) if on else 0}

    def _unlimited_tick(self, force: bool = False) -> None:
        now = time.time()
        if not self.unlimited_since:
            self.unlimited_since = now
        # 1) keep the 0.5 ms timer locked — some games reset it
        if not winapi.TIMER.active:
            winapi.TIMER.lock(0.5)
        # 2) foreground + game process get high CPU and I/O priority
        if force or now - self._unl_prio >= 5:
            self._unl_prio = now
            for pid in filter(None, (winapi.foreground_pid(),
                                     int((self.game or {}).get("pid") or 0))):
                winapi.set_process_priority(int(pid), "high")
                winapi.set_io_priority(int(pid), True)
        # 3) standby list + working sets, quietly, every 25 s
        if force or now - self._unl_sweep >= 25:
            self._unl_sweep = now
            before = winapi.memory_info()
            res = winapi.empty_working_set_all()
            self._purge_standby()
            after = winapi.memory_info()
            freed = max(0.0, (after.get("avail_mb", 0) - before.get("avail_mb", 0)))
            self.freed_mb += freed
            self.trimmed += int(res.get("trimmed") or 0)
            self.last_ram_sweep = now
            STORE.bump("ram_freed_mb", freed)
            if now - self._unl_log >= 300:  # one line every 5 minutes, not spam
                self._unl_log = now
                logbus.ok(f"Unlimited Boost · freed {freed:.0f} MB · timer "
                          f"{winapi.TIMER.current_ms()} ms · still running", "boost")

    # ── boost ───────────────────────────────────────────────────────────
    def boost_now(self) -> dict:
        started = time.time()
        before = winapi.memory_info()
        sweep = self.ram_sweep("boost")
        try:
            from . import cleaner

            cleaner.quick_sweep()
        except Exception:
            pass
        winapi.run("ipconfig /flushdns")
        if STORE.settings.get("timer_lock"):
            winapi.TIMER.lock(0.5)
        after = winapi.memory_info()
        freed = max(sweep.get("freed_mb", 0), (after.get("avail_mb", 0) - before.get("avail_mb", 0)))
        STORE.bump("boosts")
        return {
            "freed_mb": round(max(0.0, freed), 1),
            "trimmed": sweep.get("trimmed", 0),
            "seconds": round(time.time() - started, 1),
            "ram_pct": after.get("used_pct", 0),
        }

    # ── snapshot for the API ────────────────────────────────────────────
    def snapshot(self) -> dict:
        with self.lock:
            hist = {k: list(v)[-60:] for k, v in self.history.items()}
            return {
                "cpu": round(self.cpu, 1),
                "ram": dict(self.ram),
                "gpu": dict(self.gpu),
                "temp": round(self.temp, 1),
                "history": hist,
                "game": {k: self.game.get(k) for k in ("pid", "exe", "label", "mem_mb")} if self.game else None,
                "game_mode": self.game_mode,
                "paused": bool(STORE.settings.get("paused")),
                "timer_ms": winapi.TIMER.current_ms(),
                "timer_locked": winapi.TIMER.active,
                "unlimited": self.unlimited,
                "unlimited_since": self.unlimited_since,
                "unlimited_s": int(time.time() - self.unlimited_since) if self.unlimited_since else 0,
                "uptime": int(time.time() - self.started),
                "freed_mb": round(self.freed_mb, 1),
                "trimmed": self.trimmed,
                "throttled": self.throttled,
                "proc_count": self.proc_count,
                "paused_services": [x["name"] for x in self.paused_services],
                "events": list(self.events)[:12],
                "mode": config.runtime_mode(),
            }


MONITOR = Monitor()
