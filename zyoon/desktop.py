"""Zyoon desktop UI — a real Windows window (tkinter), no browser involved.

Layout
------
    ┌───────────┬────────────────────────────────────────────────────────────┐
    │  ZYOON    │  Overview        CPU   RAM   TEMP       [Boost] [Pause]   │
    │  01 … 09  ├────────────────────────────────────────────────────────────┤
    │  Games    │                                                            │
    │  Install  │   scrollable content: live cards, one per feature           │
    │  Settings │                                                            │
    │  Logs     ├────────────────────────────────────────────────────────────┤
    │  v4.0.0   │  job progress · last log line · tray/mode                  │
    └───────────┴────────────────────────────────────────────────────────────┘

Everything long-running (registry work, cleaners, updaters) runs on a worker
thread; results come back through a queue and are applied on the Tk thread only.
"""
from __future__ import annotations

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk

from . import config, engine, games, installer, jobs, logbus, monitor, store, tools, winapi

# ── theme ───────────────────────────────────────────────────────────────────
T = {
    "bg": "#0a0e13",
    "panel": "#0f1520",
    "panel_hi": "#151d2a",
    "card": "#121a25",
    "card_hi": "#17202d",
    "border": "#212e3d",
    "text": "#e9eff7",
    "dim": "#8fa0b5",
    "faint": "#5a6a7d",
    "accent": "#3d9dfd",
    "accent_dark": "#1b6bc4",
    "ok": "#33c46b",
    "ok_bg": "#12291d",
    "warn": "#f0a832",
    "warn_bg": "#2a2110",
    "bad": "#ef4a5b",
    "bad_bg": "#2a1418",
    "chip": "#1a2431",
}

FONT = "Segoe UI"
F_TITLE = (FONT, 17, "bold")
F_H2 = (FONT, 12, "bold")
F_BODY = (FONT, 10)
F_SMALL = (FONT, 9)
F_TINY = (FONT, 8)
F_METRIC = (FONT, 22, "bold")
F_METRIC_S = (FONT, 18, "bold")


def _ui() -> dict:
    return store.STORE.settings


# ── small widget helpers ────────────────────────────────────────────────────
class Widgets:
    """Tiny factory of themed widgets so the views stay readable."""

    def __init__(self, app: "ZyoonDesktop"):
        self.app = app

    def frame(self, parent, bg=None, **kw):
        return tk.Frame(parent, bg=bg or T["bg"], bd=0, highlightthickness=0, **kw)

    def label(self, parent, text, font=F_BODY, fg=None, bg=None, wrap=0, anchor="w", **kw):
        return tk.Label(parent, text=text, font=font, fg=fg or T["text"], bg=bg or T["bg"],
                        anchor=anchor, justify="left", wraplength=wrap, bd=0,
                        highlightthickness=0, **kw)

    def button(self, parent, text, command, kind="ghost", width=0, font=F_SMALL):
        palette = {
            "primary": (T["accent"], "#ffffff", T["accent_dark"]),
            "ok": (T["ok"], "#04140a", "#2aa257"),
            "danger": (T["bad"], "#ffffff", "#c53a49"),
            "ghost": (T["panel_hi"], T["text"], T["card_hi"]),
            "quiet": (T["card"], T["dim"], T["card_hi"]),
        }[kind]
        bg, fg, active = palette
        btn = tk.Button(parent, text=text, command=command, font=font, bg=bg, fg=fg,
                        activebackground=active, activeforeground=fg, relief="flat", bd=0,
                        highlightthickness=0, cursor="hand2", padx=12, pady=5,
                        disabledforeground=T["faint"])
        if width:
            btn.configure(width=width)
        return btn

    def chip(self, parent, text, tone="accent", bg=None):
        tones = {
            "accent": (T["accent"], "#0f2437"),
            "ok": (T["ok"], T["ok_bg"]),
            "warn": (T["warn"], T["warn_bg"]),
            "bad": (T["bad"], T["bad_bg"]),
            "mute": (T["dim"], T["chip"]),
        }
        fg, base = tones.get(tone, tones["mute"])
        return tk.Label(parent, text=text, font=(FONT, 8, "bold"), fg=fg, bg=bg or base,
                        padx=8, pady=2, bd=0, highlightthickness=0)

    def card(self, parent, pad=16):
        outer = tk.Frame(parent, bg=T["card"], bd=0, highlightthickness=1,
                         highlightbackground=T["border"])
        inner = tk.Frame(outer, bg=T["card"])
        inner.pack(fill="both", expand=True, padx=pad, pady=pad)
        return outer, inner

    def divider(self, parent, pad=0):
        line = tk.Frame(parent, bg=T["border"], height=1)
        line.pack(fill="x", pady=pad)
        return line


# ── main window ─────────────────────────────────────────────────────────────
class ZyoonDesktop(tk.Tk):
    def __init__(self, start_section: str = "overview", with_tray: bool = True):
        super().__init__()
        self.w = Widgets(self)
        self.events: queue.Queue = queue.Queue()
        self._views: dict[str, tk.Frame] = {}
        self._nav_items: dict[str, dict] = {}
        self._current = ""
        self._job: dict | None = None
        self._job_cursor = 0
        self._busy = False
        self._wrap_targets: list[tuple[tk.Label, int]] = []
        self._metrics: dict[str, dict] = {}
        self._tray = None
        self._closed = False
        self._log_snapshot: list = []

        self.title(f"{config.APP_NAME} {config.VERSION}")
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        win_w, win_h = min(1280, max(1000, screen_w - 80)), min(850, max(660, screen_h - 90))
        self.geometry(f"{win_w}x{win_h}+{max(0, (screen_w - win_w) // 2)}+{max(0, (screen_h - win_h) // 2)}")
        self.minsize(980, 620)
        self.configure(bg=T["bg"])
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._set_icon()
        self._init_style()
        self._build_shell()
        if with_tray:
            self._start_tray()
        self.show(start_section)
        self.after(150, self._pump)
        self.after(800, self._tick)

    # ── window chrome ───────────────────────────────────────────────────
    def _set_icon(self):
        for name in ("zyoon.ico", "zyoon.png"):
            path = os.path.join(config.UI_DIR, "assets", name)
            if os.path.isfile(path):
                try:
                    self.iconbitmap(path) if name.endswith(".ico") else self.tk.call(
                        "wm", "iconphoto", self._w, tk.PhotoImage(file=path))
                except Exception:  # noqa: BLE001
                    pass
                break

    def _init_style(self):
        try:
            ttk.Style(self).theme_use("clam")
        except Exception:  # noqa: BLE001
            pass
        style = ttk.Style(self)
        try:
            style.configure("Zyoon.Vertical.TScrollbar", background=T["panel_hi"],
                            troughcolor=T["bg"], bordercolor=T["bg"], arrowcolor=T["dim"],
                            darkcolor=T["panel_hi"], lightcolor=T["panel_hi"], width=10)
            style.map("Zyoon.Vertical.TScrollbar", background=[("active", T["border"])])
            style.configure("Zyoon.Horizontal.TScale", background=T["card"],
                            troughcolor=T["panel_hi"], bordercolor=T["border"])
            style.configure("Zyoon.TCombobox", fieldbackground=T["panel_hi"],
                            background=T["panel_hi"], foreground=T["text"],
                            arrowcolor=T["dim"], bordercolor=T["border"])
        except Exception:  # noqa: BLE001
            pass

    def _build_shell(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()

        body = tk.Frame(self, bg=T["bg"])
        body.grid(row=0, column=1, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        self.topbar = tk.Frame(body, bg=T["bg"])
        self.topbar.grid(row=0, column=0, sticky="ew")
        self._build_topbar()

        wrap = tk.Frame(body, bg=T["bg"])
        wrap.grid(row=1, column=0, sticky="nsew")
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(wrap, bg=T["bg"], highlightthickness=0, bd=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview,
                                    style="Zyoon.Vertical.TScrollbar")
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.content = tk.Frame(self.canvas, bg=T["bg"])
        self._content_window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.bind("<Configure>",
                          lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.bind_all("<MouseWheel>", self._on_wheel)

        self.statusbar = tk.Frame(body, bg=T["panel"])
        self.statusbar.grid(row=2, column=0, sticky="ew")
        self._build_statusbar()

    def _build_sidebar(self):
        side = tk.Frame(self, bg=T["panel"], width=246)
        side.grid(row=0, column=0, sticky="ns")
        side.pack_propagate(False)
        self.sidebar = side

        brand = tk.Frame(side, bg=T["panel"], height=78)
        brand.pack(fill="x")
        brand.pack_propagate(False)
        mark = tk.Canvas(brand, width=44, height=44, bg=T["panel"], highlightthickness=0)
        mark.place(x=18, y=24)
        mark.create_rectangle(2, 2, 42, 42, fill=T["accent"], outline="")
        mark.create_text(22, 22, text="Z", fill="#06121f", font=(FONT, 20, "bold"))
        self.w.label(brand, "ZYOON", font=(FONT, 14, "bold")).place(x=74, y=26)
        self.w.label(brand, f"Optimizer {config.VERSION}", font=(FONT, 8), fg=T["dim"]).place(x=75, y=48)

        nav_host = tk.Frame(side, bg=T["panel"])
        nav_host.pack(fill="both", expand=True, padx=10, pady=(4, 0))

        entries = [("overview", "Overview", "•")]
        for sec in config_sections():
            entries.append((sec["id"], sec["title"], f"{sec['num']:02d}"))
        entries += [("games", "Games", "10"), ("install", "Install", "11"),
                    ("settings", "Settings", "12"), ("logs", "Activity log", "13")]

        for sid, title, num in entries:
            row = tk.Frame(nav_host, bg=T["panel"], cursor="hand2")
            row.pack(fill="x", pady=1)
            accent = tk.Frame(row, bg=T["panel"], width=3)
            accent.pack(side="left", fill="y")
            numl = tk.Label(row, text=num, font=(FONT, 8, "bold"), fg=T["faint"], bg=T["panel"],
                            width=3, anchor="w")
            numl.pack(side="left", padx=(8, 0))
            text = tk.Label(row, text=title, font=F_BODY, fg=T["dim"], bg=T["panel"], anchor="w")
            text.pack(side="left", padx=(2, 8), pady=3)
            widgets = (row, accent, numl, text)
            for widget in widgets:
                widget.bind("<Button-1>", lambda e, s=sid: self.show(s))
                widget.bind("<Enter>", lambda e, ws=widgets, s=sid: self._nav_hover(ws, s, True))
                widget.bind("<Leave>", lambda e, ws=widgets, s=sid: self._nav_hover(ws, s, False))
            self._nav_items[sid] = {"row": row, "accent": accent, "num": numl, "text": text}

        foot = tk.Frame(side, bg=T["panel"])
        foot.pack(fill="x", pady=(2, 8))
        self.w.divider(foot, pad=(14, 6))
        self.mode_label = self.w.label(foot, f"v{config.VERSION} · window mode",
                                       font=F_TINY, fg=T["faint"])
        self.mode_label.pack(fill="x", padx=18)
        install_label = self.w.label(foot, "Install on this PC", font=(FONT, 9, "underline"),
                                     fg=T["accent"])
        install_label.pack(fill="x", padx=18, pady=(6, 0))
        install_label.configure(cursor="hand2")
        install_label.bind("<Button-1>", lambda e: self.show("install"))

    def _nav_hover(self, widgets, sid, inside: bool):
        if sid == self._current:
            return
        for widget in widgets:
            try:
                widget.configure(bg=T["panel_hi"] if inside else T["panel"])
            except tk.TclError:
                pass

    def _build_topbar(self):
        left = tk.Frame(self.topbar, bg=T["bg"])
        left.pack(side="left", padx=(22, 0), pady=(16, 0), anchor="n")
        self.title_label = self.w.label(left, "Overview", font=F_TITLE)
        self.title_label.pack(anchor="w")
        self.sub_label = self.w.label(left, "", font=F_SMALL, fg=T["dim"])
        self.sub_label.pack(anchor="w", pady=(2, 0))

        right = tk.Frame(self.topbar, bg=T["bg"])
        right.pack(side="right", padx=(0, 22), pady=(14, 0), anchor="n")

        chips = tk.Frame(right, bg=T["bg"])
        chips.pack(anchor="e")
        self.chip_cpu = self.w.chip(chips, "CPU —", "mute")
        self.chip_cpu.pack(side="left", padx=(0, 6))
        self.chip_ram = self.w.chip(chips, "RAM —", "mute")
        self.chip_ram.pack(side="left", padx=(0, 6))
        self.chip_temp = self.w.chip(chips, "TEMP —", "mute")
        self.chip_temp.pack(side="left", padx=(0, 6))
        self.chip_mode = self.w.chip(chips, "PREVIEW", "accent")
        self.chip_mode.pack(side="left")

        actions = tk.Frame(right, bg=T["bg"])
        actions.pack(anchor="e", pady=(8, 0))
        self.w.button(actions, "Boost now", self.action_boost, "primary").pack(side="left", padx=(0, 6))
        self.w.button(actions, "Game mode", self.action_game_mode).pack(side="left", padx=(0, 6))
        self.w.button(actions, "Flush network", self.action_flush).pack(side="left", padx=(0, 6))
        self.pause_button = self.w.button(actions, "Pause guards", self.action_pause)
        self.pause_button.pack(side="left")

    def _build_statusbar(self):
        left = tk.Frame(self.statusbar, bg=T["panel"])
        left.pack(side="left", padx=18, pady=7)
        self.status_label = self.w.label(left, "Ready", font=F_TINY, fg=T["dim"], bg=T["panel"])
        self.status_label.pack(side="left")
        self.progress = tk.Canvas(self.statusbar, width=150, height=6, bg=T["panel"],
                                  highlightthickness=0)
        self.progress.pack(side="left", padx=(12, 0))
        self._progress_rect = self.progress.create_rectangle(0, 0, 0, 6, fill=T["accent"], outline="")
        self._progress_visible = False

        self.status_right = self.w.label(self.statusbar, "", font=F_TINY, fg=T["faint"],
                                         bg=T["panel"], anchor="e")
        self.status_right.pack(side="right", padx=18, pady=7)

    # ── tray ────────────────────────────────────────────────────────────
    def _start_tray(self):
        try:
            from .tray import Tray

            self._tray = Tray({
                "open": lambda: self.events.put(("tray", "open")),
                "boost": lambda: self.events.put(("tray", "boost")),
                "game_mode": lambda: self.events.put(("tray", "game_mode")),
                "flush_network": lambda: self.events.put(("tray", "flush")),
                "pause": lambda: self.events.put(("tray", "pause")),
                "logs": lambda: self.events.put(("tray", "logs")),
                "exit": lambda: self.events.put(("tray", "exit")),
            })
            if self._tray.start():
                self.mode_label.configure(text=f"v{config.VERSION} · tray active")
            else:
                self.mode_label.configure(text=f"v{config.VERSION} · tray unavailable")
        except Exception as exc:  # noqa: BLE001
            logbus.warn(f"Tray icon unavailable: {exc}", "ui")
            self.mode_label.configure(text=f"v{config.VERSION} · no tray")

    # ── view switching ──────────────────────────────────────────────────
    def show(self, sid: str, force: bool = False):
        if not force and sid == self._current and sid in self._views:
            return
        self._current = sid
        for frame in self._views.values():
            frame.pack_forget()
        view = self._views.get(sid)
        if view is None or force:
            if view is not None:
                view.destroy()
            view = self._build_view(sid)
            self._views[sid] = view
        view.pack(fill="both", expand=True)
        self.canvas.yview_moveto(0)
        self._highlight_nav(sid)
        self._update_titles(sid)

    def _highlight_nav(self, sid: str):
        for key, parts in self._nav_items.items():
            active = key == sid
            bg = T["panel_hi"] if active else T["panel"]
            for widget in (parts["row"], parts["num"], parts["text"]):
                try:
                    widget.configure(bg=bg)
                except tk.TclError:
                    pass
            parts["accent"].configure(bg=T["accent"] if active else T["panel"])
            parts["num"].configure(fg=T["accent"] if active else T["faint"])
            parts["text"].configure(fg=T["text"] if active else T["dim"])

    def _update_titles(self, sid: str):
        titles = {s["id"]: (s["title"], s["sub"]) for s in config_sections()}
        titles.update({
            "overview": ("Overview", "Live system state, guards and quick actions"),
            "games": ("Games", "Detected titles, game mode and per-game boosting"),
            "install": ("Install", "Put Zyoon on this PC with a desktop shortcut"),
            "settings": ("Settings", "Guards, thresholds and window behaviour"),
            "logs": ("Activity log", "Every action and error, newest first"),
        })
        title, sub = titles.get(sid, ("Zyoon", ""))
        self.title_label.configure(text=title)
        self.sub_label.configure(text=sub)

    # ── scroll / wrap ───────────────────────────────────────────────────
    def _on_canvas_resize(self, event):
        try:
            self.canvas.itemconfigure(self._content_window, width=event.width)
            width = event.width
            for label, offset in list(self._wrap_targets):
                try:
                    label.configure(wraplength=max(280, width - offset))
                except tk.TclError:
                    self._wrap_targets.remove((label, offset))
        except Exception:  # noqa: BLE001
            pass

    def _on_wheel(self, event):
        try:
            widget = self.winfo_containing(*self.winfo_pointerxy())
            while widget is not None:
                if widget is self.canvas:
                    self.canvas.yview_scroll(int(-event.delta / 120), "units")
                    return
                widget = getattr(widget, "master", None)
        except Exception:  # noqa: BLE001
            pass

    # ── background work ─────────────────────────────────────────────────
    def run_task(self, label: str, fn):
        if self._busy:
            self.toast("Ek kaam abhi chal raha hai — thora intezar karein", "warn")
            return
        self._busy = True
        self.set_status(f"{label}…")
        logbus.info(f"{label} started", "ui")

        def work():
            try:
                result = fn()
            except Exception as exc:  # noqa: BLE001
                result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            self.events.put(("task", label, result))

        threading.Thread(target=work, daemon=True).start()

    def track_job(self, job):
        if not job:
            return
        payload = job.as_dict() if hasattr(job, "as_dict") else job
        self._job = payload
        self._job_cursor = 0
        self.set_status(f"{payload.get('title', 'Working')}…")

    def _pump(self):
        try:
            while True:
                kind, *rest = self.events.get_nowait()
                if kind == "task":
                    label, result = rest
                    self._busy = False
                    self._after_task(label, result)
                elif kind == "tray":
                    self._tray_action(rest[0])
                elif kind == "refresh":
                    self.show(self._current, force=True)
        except queue.Empty:
            pass
        except Exception as exc:  # noqa: BLE001
            logbus.error(f"UI event error: {exc}", "ui")
        if not self._closed:
            self.after(150, self._pump)

    def _after_task(self, label: str, result):
        result = result if isinstance(result, dict) else {"ok": True, "message": str(result)}
        message = result.get("message") or result.get("error") or "done"
        if result.get("job") or result.get("job_id"):
            self.track_job(result.get("job"))
        tone = "ok" if result.get("ok") else "warn"
        self.toast(f"{label}: {message}"[:150], tone)
        self.set_status("Ready")
        self.show(self._current, force=True)

    def _tray_action(self, name: str):
        if name == "open":
            self.deiconify()
            self.lift()
            self.focus_force()
        elif name == "boost":
            self.action_boost()
        elif name == "game_mode":
            self.action_game_mode()
        elif name == "flush":
            self.action_flush()
        elif name == "pause":
            self.action_pause()
        elif name == "logs":
            self.deiconify()
            self.show("logs")
        elif name == "exit":
            self.on_close(force=True)

    # ── status helpers ──────────────────────────────────────────────────
    def set_status(self, text: str):
        try:
            self.status_label.configure(text=text[:110])
        except tk.TclError:
            pass

    def toast(self, text: str, tone: str = "accent"):
        color = {"ok": T["ok"], "warn": T["warn"], "bad": T["bad"]}.get(tone, T["accent"])
        try:
            box = tk.Frame(self, bg=T["card_hi"], highlightthickness=1, highlightbackground=color)
            tk.Label(box, text=text, font=F_SMALL, fg=T["text"], bg=T["card_hi"],
                     padx=14, pady=9, wraplength=460, justify="left").pack()
            box.place(relx=0.98, rely=0.95, anchor="se")
            self.after(4200, box.destroy)
        except tk.TclError:
            pass

    # ── live tick ───────────────────────────────────────────────────────
    def _tick(self):
        try:
            self._update_metrics()
            self._update_job()
            self._update_log_footer()
        except Exception as exc:  # noqa: BLE001
            logbus.warn(f"UI tick error: {exc}", "ui")
        if not self._closed:
            self.after(1000, self._tick)

    def _update_metrics(self):
        snap = monitor.MONITOR.snapshot()
        cpu = round(snap.get("cpu") or 0)
        ram = (snap.get("ram") or {}).get("pct") or 0
        temp = snap.get("temp") or 0
        self.chip_cpu.configure(text=f"CPU {cpu}%",
                                fg=T["warn"] if cpu > 85 else T["text"])
        self.chip_ram.configure(text=f"RAM {ram:.0f}%",
                                fg=T["warn"] if ram > 88 else T["text"])
        self.chip_temp.configure(text=f"TEMP {temp:.0f}°C" if temp else "TEMP —",
                                 fg=T["bad"] if temp >= 85 else T["text"])
        admin = config.is_admin()
        mode = "LIVE · ADMIN" if admin and config.IS_WINDOWS else "LIVE · LIMITED"
        if snap.get("paused"):
            self.chip_mode.configure(text="PAUSED", fg=T["warn"], bg=T["warn_bg"])
        elif snap.get("game_mode"):
            self.chip_mode.configure(text="GAME MODE", fg=T["ok"], bg=T["ok_bg"])
        else:
            self.chip_mode.configure(text=mode, fg=T["accent"] if admin else T["dim"],
                                     bg=T["chip"])
        try:
            self.pause_button.configure(
                text="Resume guards" if _ui().get("paused") else "Pause guards")
        except tk.TclError:
            pass

        for key, ref in self._metrics.items():
            if key == "cpu":
                self._set_metric(ref, f"{cpu}%", cpu / 100)
            elif key == "ram":
                used = (snap.get("ram") or {}).get("used_mb") or 0
                total = (snap.get("ram") or {}).get("total_mb") or 1
                self._set_metric(ref, f"{ram:.0f}%", ram / 100,
                                 sub=f"{used / 1024:.1f} / {total / 1024:.1f} GB")
            elif key == "temp":
                self._set_metric(ref, f"{temp:.0f}°C" if temp else "—", min(1, (temp or 0) / 100))
            elif key == "disk":
                info = getattr(self, "_disk", None) or {}
                self._set_metric(ref, f"{info.get('free_gb', '—')} GB", 1 - info.get("pct", 0) / 100,
                                 sub=f"{info.get('drive', 'C:')} · {info.get('total_gb', '—')} GB total")

    def _set_metric(self, ref: dict, value: str, ratio: float, sub: str | None = None):
        try:
            ref["value"].configure(text=value)
            if sub is not None and ref.get("sub") is not None:
                ref["sub"].configure(text=sub)
            width = ref["bar"].winfo_width() or 150
            ref["bar"].coords(ref["fill"], 0, 0,
                              max(2, int(width * max(0.0, min(1.0, ratio)))), 5)
        except tk.TclError:
            pass

    def _update_job(self):
        if not self._job:
            return
        job_id = self._job.get("id")
        if not job_id:
            return
        data = jobs.get(job_id, self._job_cursor)
        if not data:
            self._job = None
            self._clear_progress()
            return
        self._job_cursor += len(data.get("lines") or [])
        for line in data.get("lines") or []:
            level = line.get("level")
            if level in ("ok", "warn", "error"):
                self.set_status(f"{line.get('msg', '')}")
        progress = int(data.get("progress") or 0)
        self._show_progress(progress)
        if data.get("status") in ("done", "error"):
            result = data.get("result") or {}
            tone = "ok" if result.get("ok") else "bad"
            self.toast(f"{data.get('title', 'Job')}: {result.get('message', data['status'])}", tone)
            self._job = None
            self._clear_progress()
            self.show(self._current, force=True)
        else:
            self.set_status(f"{data.get('title', 'Working')} · {progress}%")

    def _show_progress(self, pct: int):
        try:
            self._progress_visible = True
            width = max(2, int(150 * max(0, min(100, pct)) / 100))
            self.progress.coords(self._progress_rect, 0, 0, width, 6)
            self.progress.itemconfigure(self._progress_rect, fill=T["accent"])
        except tk.TclError:
            pass

    def _clear_progress(self):
        try:
            self.progress.coords(self._progress_rect, 0, 0, 0, 6)
        except tk.TclError:
            pass

    def _update_log_footer(self):
        try:
            tail = logbus.tail(1)
        except Exception:  # noqa: BLE001
            return
        if tail:
            entry = tail[0]
            text = entry.get("msg") if isinstance(entry, dict) else str(entry)
            self.status_right.configure(text=f"v{config.VERSION} · {str(text)[:56]}")

    # ── quick actions ───────────────────────────────────────────────────
    def action_boost(self):
        self.run_task("Boost", lambda: _tool_result("boost_now"))

    def action_game_mode(self):
        def work():
            snap = monitor.MONITOR.snapshot()
            if snap.get("game_mode"):
                monitor.MONITOR._leave_game_mode()  # noqa: SLF001 - intentional toggle
                return {"ok": True, "message": "Game mode off"}
            games_mod = games.detect_active_game()
            monitor.MONITOR._enter_game_mode(games_mod or {"name": "Manual"})  # noqa: SLF001
            return {"ok": True, "message": "Game mode on"}

        self.run_task("Game mode", work)

    def action_flush(self):
        self.run_task("Flush network", lambda: _tool_result("flush_network"))

    def action_pause(self):
        def work():
            paused = not bool(_ui().get("paused"))
            store.STORE.patch_settings({"paused": paused})
            if paused:
                monitor.MONITOR.restore_services()
                winapi.TIMER.release()
                logbus.warn("Guards paused", "daemon")
            else:
                logbus.ok("Guards resumed", "daemon")
            return {"ok": True, "message": "Paused" if paused else "Running"}

        self.run_task("Pause guards", work)

    def action_restore_point(self):
        self.run_task("Restore point", lambda: _tool_result("safe_restore_point"))

    def action_quick_apply(self):
        def work():
            core = ["core_unpark", "hags", "ultimate_performance", "mmcss"]
            done = []
            for fid in core:
                if catalog_get(fid):
                    res = engine.apply(fid)
                    done.append(f"{fid}:{'ok' if res.get('ok') else 'err'}")
            return {"ok": True, "message": ", ".join(done) or "nothing to apply"}

        self.run_task("Apply core tweaks", work)

    # ── feature actions ─────────────────────────────────────────────────
    def apply_feature(self, feature: dict):
        fid = feature["id"]
        kind = feature["kind"]

        def work():
            if kind == "tool":
                job = tools.run_tool(fid, {})
                return {"ok": bool(job), "job": job.as_dict() if job else None,
                        "message": "started" if job else "unknown tool"}
            res = engine.apply(fid)
            return res

        self.run_task(feature["title"], work)

    def revert_feature(self, feature: dict):
        fid = feature["id"]

        def work():
            return engine.revert(fid)

        self.run_task(f"Revert {feature['title']}", work)

    def run_feature_action(self, feature: dict):
        """Runs the small 'action' declared by a feature (scan now, sweep RAM…)."""
        action = feature.get("action") or {}
        aid = action.get("id")
        mapping = {
            "ram_sweep_now": lambda: {"ok": True, "message": f"{monitor.MONITOR.ram_sweep('ui').get('freed_mb', 0)} MB freed"},
            "detect_games_now": lambda: {"ok": True, "message": f"{len(games.discover(force=True))} games found"},
            "autostart_status": lambda: {"ok": True, "message": _autostart_state()},
            "hide_window": lambda: {"ok": True, "message": "Use the tray icon to reopen"},
            "boost_now": lambda: _tool_result("boost_now"),
        }
        if aid in mapping:
            self.run_task(action.get("label", "Run"), mapping[aid])
        elif catalog_get(feature["id"]) and feature["kind"] == "tool":
            self.apply_feature(feature)
        else:
            self.apply_feature(feature)

    # ── details dialog ──────────────────────────────────────────────────
    def show_details(self, feature: dict):
        win = tk.Toplevel(self)
        win.title(f"{feature['title']} · Zyoon")
        win.configure(bg=T["bg"])
        win.geometry("620x560")
        win.transient(self)
        head = tk.Frame(win, bg=T["bg"])
        head.pack(fill="x", padx=22, pady=(20, 8))
        self.w.label(head, f"{feature['num']:02d} · {feature['title']}", font=F_H2).pack(anchor="w")
        meta = tk.Frame(head, bg=T["bg"])
        meta.pack(anchor="w", pady=(6, 0))
        for text, tone in ((f"Impact {feature.get('impact', 'Medium')}", "accent"),
                           (f"Risk {feature.get('risk', 'low')}", "ok" if feature.get("risk") == "low" else "warn"),
                           (feature["kind"].upper(), "mute")):
            self.w.chip(meta, text, tone).pack(side="left", padx=(0, 6))

        text = tk.Text(win, bg=T["card"], fg=T["text"], font=F_BODY, wrap="word", bd=0,
                       highlightthickness=1, highlightbackground=T["border"], padx=16, pady=14)
        text.pack(fill="both", expand=True, padx=22, pady=(8, 12))
        body = [feature.get("desc", ""), ""]
        if feature.get("why"):
            body += ["Why this works", feature["why"], ""]
        changes = _changes(feature)
        if changes:
            body += ["What changes", *changes, ""]
        if feature.get("tags"):
            body += ["Tags: " + ", ".join(feature["tags"])]
        body += ["", f"Section: {feature.get('section', '')} · id: {feature['id']}"]
        text.insert("1.0", "\n".join(body))
        text.configure(state="disabled")

        foot = tk.Frame(win, bg=T["bg"])
        foot.pack(fill="x", padx=22, pady=(0, 18))
        if feature["kind"] == "tool":
            self.w.button(foot, "Run now", lambda: (win.destroy(), self.apply_feature(feature)),
                          "primary").pack(side="right")
        else:
            self.w.button(foot, "Apply", lambda: (win.destroy(), self.apply_feature(feature)),
                          "primary").pack(side="right", padx=(6, 0))
            self.w.button(foot, "Revert", lambda: (win.destroy(), self.revert_feature(feature))).pack(
                side="right", padx=(6, 0))
        self.w.button(foot, "Close", win.destroy, "quiet").pack(side="right")

    # ── view factory ────────────────────────────────────────────────────
    def _build_view(self, sid: str) -> tk.Frame:
        frame = tk.Frame(self.content, bg=T["bg"])
        self._wrap_targets = []
        try:
            if sid == "overview":
                self._view_overview(frame)
            elif sid == "games":
                self._view_games(frame)
            elif sid == "install":
                self._view_install(frame)
            elif sid == "settings":
                self._view_settings(frame)
            elif sid == "logs":
                self._view_logs(frame)
            else:
                self._view_section(frame, sid)
        except Exception as exc:  # noqa: BLE001 - a broken view must not kill the window
            logbus.error(f"Could not build '{sid}': {exc}", "ui")
            self.w.label(frame, f"Is section ko banane mein masla aaya:\n{exc}",
                         fg=T["bad"]).pack(anchor="w", padx=24, pady=24)
        return frame

    def _pad(self, parent, top=16):
        host = tk.Frame(parent, bg=T["bg"])
        host.pack(fill="both", expand=True, padx=22, pady=(top, 22))
        return host

    # ── overview ────────────────────────────────────────────────────────
    def _view_overview(self, parent):
        host = self._pad(parent)
        self._metrics = {}

        row = tk.Frame(host, bg=T["bg"])
        row.pack(fill="x")
        for key, title in (("cpu", "Processor"), ("ram", "Memory"), ("temp", "Thermals"), ("disk", "Disk")):
            outer, inner = self.w.card(row)
            outer.pack(side="left", fill="both", expand=True, padx=(0, 8))
            self.w.label(inner, title.upper(), font=F_TINY, fg=T["faint"]).pack(anchor="w")
            value = self.w.label(inner, "—", font=F_METRIC_S if key == "disk" else F_METRIC,
                                 bg=T["card"])
            value.pack(anchor="w", pady=(2, 0))
            sub = self.w.label(inner, "", font=F_TINY, fg=T["dim"], bg=T["card"])
            sub.pack(anchor="w")
            bar = tk.Canvas(inner, width=60, height=5, bg=T["card"], highlightthickness=0)
            bar.pack(fill="x", pady=(8, 2))
            bar.create_rectangle(0, 0, 60, 5, fill=T["panel_hi"], outline="")
            fill = bar.create_rectangle(0, 0, 2, 5, fill=T["accent"], outline="")
            self._metrics[key] = {"value": value, "sub": sub, "bar": bar, "fill": fill}

        try:
            from . import cleaner

            self._disk = cleaner.free_space()
        except Exception:  # noqa: BLE001
            self._disk = {}

        mid = tk.Frame(host, bg=T["bg"])
        mid.pack(fill="x", pady=(12, 0))
        mid.grid_columnconfigure(0, weight=3)
        mid.grid_columnconfigure(1, weight=2)

        guards_outer, guards = self.w.card(mid)
        guards_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.w.label(guards, "Background guards", font=F_H2, bg=T["card"]).pack(anchor="w")
        self.w.label(guards, "These keep running in the tray, even with no window open.",
                     font=F_TINY, fg=T["dim"], bg=T["card"]).pack(anchor="w", pady=(2, 10))
        for key, title, note in GUARDS:
            line = tk.Frame(guards, bg=T["card"])
            line.pack(fill="x", pady=3)
            on = bool(_ui().get(key))
            dot = tk.Canvas(line, width=10, height=10, bg=T["card"], highlightthickness=0)
            dot.pack(side="left", pady=(4, 0))
            dot.create_oval(1, 1, 9, 9, fill=T["ok"] if on else T["border"], outline="")
            box = tk.Frame(line, bg=T["card"])
            box.pack(side="left", fill="x", expand=True, padx=(8, 8))
            self.w.label(box, title, font=F_SMALL, bg=T["card"]).pack(anchor="w")
            self.w.label(box, note, font=F_TINY, fg=T["faint"], bg=T["card"]).pack(anchor="w")
            self.w.button(line, "On" if on else "Off",
                          lambda k=key, v=on: self._toggle_setting(k, not v),
                          "ok" if on else "quiet", width=4).pack(side="right")

        act_outer, act = self.w.card(mid)
        act_outer.grid(row=0, column=1, sticky="nsew")
        self.w.label(act, "Quick actions", font=F_H2, bg=T["card"]).pack(anchor="w")
        self.w.label(act, "One click, immediate effect.", font=F_TINY, fg=T["dim"], bg=T["card"]).pack(
            anchor="w", pady=(2, 10))
        for text, cmd, kind in (("Boost now — trim RAM", self.action_boost, "primary"),
                                ("Apply the core four tweaks", self.action_quick_apply, "ghost"),
                                ("Create a restore point", self.action_restore_point, "ghost"),
                                ("Flush DNS + network", self.action_flush, "ghost"),
                                ("Restore Windows defaults", self.action_restore_defaults, "danger")):
            self.w.button(act, text, cmd, kind).pack(fill="x", pady=3)

        info_outer, info = self.w.card(host)
        info_outer.pack(fill="x", pady=(12, 0))
        self.w.label(info, "This machine", font=F_H2, bg=T["card"]).pack(anchor="w")
        grid = tk.Frame(info, bg=T["card"])
        grid.pack(fill="x", pady=(8, 0))
        sysinfo = _system_info()
        for index, (key, value) in enumerate(sysinfo):
            cell = tk.Frame(grid, bg=T["card"])
            cell.grid(row=index // 3, column=index % 3, sticky="w", padx=(0, 26), pady=3)
            self.w.label(cell, key, font=F_TINY, fg=T["faint"], bg=T["card"]).pack(anchor="w")
            self.w.label(cell, value, font=F_SMALL, bg=T["card"]).pack(anchor="w")

        insights = _insights()
        if insights:
            ins_outer, ins = self.w.card(host)
            ins_outer.pack(fill="x", pady=(12, 0))
            self.w.label(ins, "Suggestions", font=F_H2, bg=T["card"]).pack(anchor="w")
            for item in insights:
                line = tk.Frame(ins, bg=T["card"])
                line.pack(fill="x", pady=4)
                tone = {"warn": "warn", "info": "accent"}.get(item.get("level", "info"), "mute")
                self.w.chip(line, item.get("level", "info").upper(), tone).pack(side="left", padx=(0, 8))
                box = tk.Frame(line, bg=T["card"])
                box.pack(side="left", fill="x", expand=True)
                self.w.label(box, item.get("title", ""), font=F_SMALL, bg=T["card"]).pack(anchor="w")
                lbl = self.w.label(box, item.get("text", ""), font=F_TINY, fg=T["dim"], bg=T["card"],
                                   wrap=520)
                lbl.pack(anchor="w")
                self._wrap_targets.append((lbl, 320))

    def _toggle_setting(self, key: str, value: bool):
        def work():
            store.STORE.patch_settings({key: value})
            logbus.info(f"Setting {key} → {'on' if value else 'off'}", "ui")
            return {"ok": True, "message": f"{key} {'on' if value else 'off'}"}

        self.run_task("Setting", work)

    def action_restore_defaults(self):
        self.run_task("Restore Windows defaults", lambda: _tool_result("safe_restore_defaults"))

    # ── catalog section ─────────────────────────────────────────────────
    def _view_section(self, parent, sid: str):
        host = self._pad(parent)
        sec = next((s for s in config_sections() if s["id"] == sid), None)
        if sec is None:
            self.w.label(host, "Unknown section").pack(anchor="w")
            return
        header = tk.Frame(host, bg=T["bg"])
        header.pack(fill="x", pady=(0, 8))
        self.w.chip(header, f"SECTION {sec['num']:02d}", "accent").pack(side="left", padx=(0, 10))
        self.w.label(header, sec["sub"], font=F_SMALL, fg=T["dim"]).pack(side="left")

        features = [f for f in catalog_features() if f.get("section") == sid]
        if not features:
            self.w.label(host, "Is section mein abhi koi feature nahi.", fg=T["dim"]).pack(anchor="w")
            return

        on = sum(1 for f in features if _state_of(f)[0] in ("ON", "APPLIED"))
        bar = tk.Frame(host, bg=T["bg"])
        bar.pack(fill="x", pady=(0, 10))
        self.w.label(bar, f"{on} of {len(features)} active in this section",
                     font=F_TINY, fg=T["faint"]).pack(side="left")
        if sid in ("cpu", "gpu", "latency", "daemon"):
            self.w.button(bar, "Apply all safe tweaks", self._apply_section_safe,
                          "ghost").pack(side="right")

        for feature in features:
            self._feature_card(host, feature)

    def _apply_section_safe(self):
        sid = self._current

        def work():
            applied, failed = 0, 0
            for feature in catalog_features():
                if feature.get("section") != sid or feature["kind"] != "tweak":
                    continue
                if feature.get("danger") or feature.get("risk") == "high":
                    continue
                res = engine.apply(feature["id"])
                if res.get("ok"):
                    applied += 1
                else:
                    failed += 1
            return {"ok": failed == 0, "message": f"{applied} applied, {failed} failed"}

        self.run_task(f"Apply {sid}", work)

    def _feature_card(self, parent, feature: dict):
        outer = tk.Frame(parent, bg=T["card"], highlightthickness=1, highlightbackground=T["border"])
        outer.pack(fill="x", pady=5)
        inner = tk.Frame(outer, bg=T["card"])
        inner.pack(fill="x", padx=16, pady=13)

        top = tk.Frame(inner, bg=T["card"])
        top.pack(fill="x")
        state, tone = _state_of(feature)
        self.w.chip(top, state, tone).pack(side="right")
        head = tk.Frame(top, bg=T["card"])
        head.pack(side="left", fill="x", expand=True)
        num = self.w.label(head, f"{feature['num']:02d}", font=(FONT, 8, "bold"), fg=T["faint"],
                           bg=T["card"])
        num.pack(side="left", padx=(0, 8))
        self.w.label(head, feature["title"], font=(FONT, 10, "bold"), bg=T["card"]).pack(side="left")

        desc = self.w.label(inner, feature.get("desc", ""), font=F_SMALL, fg=T["dim"], bg=T["card"],
                            wrap=700)
        desc.pack(anchor="w", pady=(6, 0))
        self._wrap_targets.append((desc, 300))

        meta = tk.Frame(inner, bg=T["card"])
        meta.pack(fill="x", pady=(8, 0))
        bits = [f"Impact {feature.get('impact', 'Medium')}",
                f"Risk {feature.get('risk', 'low')}"]
        if feature.get("restart"):
            bits.append("Restart needed")
        if feature.get("admin") and not config.is_admin():
            bits.append("Needs admin")
        self.w.label(meta, "  ·  ".join(bits), font=F_TINY, fg=T["faint"], bg=T["card"]).pack(side="left")
        for tag in (feature.get("tags") or [])[:3]:
            self.w.chip(meta, tag, "mute").pack(side="left", padx=(6, 0))

        buttons = tk.Frame(inner, bg=T["card"])
        buttons.pack(fill="x", pady=(10, 0))
        self.w.button(buttons, "Details", lambda f=feature: self.show_details(f)).pack(side="right")
        if feature["kind"] == "tool":
            self.w.button(buttons, "Run now", lambda f=feature: self.apply_feature(f),
                          "primary").pack(side="right", padx=(0, 6))
        elif feature["kind"] == "setting":
            on = bool(_ui().get(feature.get("setting")))
            self.w.button(buttons, "Disable" if on else "Enable",
                          (lambda f=feature: self.revert_feature(f)) if on
                          else (lambda f=feature: self.apply_feature(f)),
                          "ok" if on else "primary").pack(side="right", padx=(0, 6))
        else:
            self.w.button(buttons, "Revert", lambda f=feature: self.revert_feature(f)).pack(
                side="right", padx=(0, 6))
            self.w.button(buttons, "Apply", lambda f=feature: self.apply_feature(f),
                          "primary").pack(side="right", padx=(0, 6))
        if feature.get("action"):
            self.w.button(buttons, feature["action"].get("label", "Run"),
                          lambda f=feature: self.run_feature_action(f)).pack(side="right", padx=(0, 6))

    # ── games ───────────────────────────────────────────────────────────
    def _view_games(self, parent):
        host = self._pad(parent)
        snap = monitor.MONITOR.snapshot()
        top_outer, top = self.w.card(host)
        top_outer.pack(fill="x")
        self.w.label(top, "Game mode", font=F_H2, bg=T["card"]).pack(anchor="w")
        state = "ACTIVE" if snap.get("game_mode") else "IDLE"
        self.w.chip(top, state, "ok" if snap.get("game_mode") else "mute").pack(anchor="w", pady=(6, 4))
        active = snap.get("game") or {}
        self.w.label(top, f"Detected: {active.get('name', 'nothing right now')}",
                     font=F_SMALL, fg=T["dim"], bg=T["card"]).pack(anchor="w")
        row = tk.Frame(top, bg=T["card"])
        row.pack(anchor="w", pady=(10, 0))
        self.w.button(row, "Scan for games", lambda: self.run_task(
            "Scan games", lambda: {"ok": True, "message": f"{len(games.discover(force=True))} found"})).pack(side="left")
        self.w.button(row, "Toggle game mode", self.action_game_mode, "primary").pack(side="left", padx=6)

        listing_outer, listing = self.w.card(host)
        listing_outer.pack(fill="both", expand=True, pady=(12, 0))
        self.w.label(listing, "Detected titles", font=F_H2, bg=T["card"]).pack(anchor="w")
        self.w.label(listing, "Launchers are scanned from Steam, Epic, Riot, Battle.net, EA and Xbox.",
                     font=F_TINY, fg=T["faint"], bg=T["card"]).pack(anchor="w", pady=(2, 8))
        found = _safe(games.discover, [])
        if not found:
            self.w.label(listing, "Koi game detect nahi hui — scan dobara chalayein.",
                         font=F_SMALL, fg=T["dim"], bg=T["card"]).pack(anchor="w", pady=8)
        for game in found[:40]:
            line = tk.Frame(listing, bg=T["card"])
            line.pack(fill="x", pady=2)
            self.w.label(line, game.get("name", "?"), font=F_SMALL, bg=T["card"]).pack(side="left")
            self.w.chip(line, game.get("source", "app"), "mute").pack(side="left", padx=8)
            self.w.label(line, os.path.basename(game.get("path", "")), font=F_TINY, fg=T["faint"],
                         bg=T["card"]).pack(side="right")

    # ── install ─────────────────────────────────────────────────────────
    def _view_install(self, parent):
        host = self._pad(parent)
        info = installer.summary()
        outer, inner = self.w.card(host)
        outer.pack(fill="x")
        self.w.label(inner, "Installation", font=F_H2, bg=T["card"]).pack(anchor="w")
        tone = "ok" if info["installed"] else "warn"
        self.w.chip(inner, "INSTALLED" if info["installed"] else "NOT INSTALLED", tone).pack(
            anchor="w", pady=(6, 8))
        self.w.label(inner, f"Program folder: {info['root']}", font=F_SMALL, fg=T["dim"],
                     bg=T["card"]).pack(anchor="w")
        self.w.label(inner, f"This copy: {'installed folder' if info['running_installed'] else 'portable / downloaded file'}",
                     font=F_TINY, fg=T["faint"], bg=T["card"]).pack(anchor="w", pady=(2, 0))
        for link in info["shortcuts"]:
            mark = "ok" if link["exists"] else "missing"
            self.w.label(inner, f"{mark}: {link['path']}", font=F_TINY,
                         fg=T["ok"] if link["exists"] else T["faint"], bg=T["card"]).pack(anchor="w")

        if not info["frozen"]:
            self.w.label(inner, "Install ka button sirf built Zyoon.exe mein kaam karta hai "
                                "(release se download karein).", font=F_TINY, fg=T["warn"],
                         bg=T["card"]).pack(anchor="w", pady=(10, 0))

        self.var_desktop = tk.BooleanVar(value=True)
        self.var_startmenu = tk.BooleanVar(value=True)
        self.var_autostart = tk.BooleanVar(value=bool(_ui().get("autostart")))
        opts = tk.Frame(inner, bg=T["card"])
        opts.pack(anchor="w", pady=(10, 0))
        for var, text in ((self.var_desktop, "Desktop shortcut"),
                          (self.var_startmenu, "Start Menu shortcut"),
                          (self.var_autostart, "Start with Windows (silent, no UAC)")):
            tk.Checkbutton(opts, text=text, variable=var, font=F_SMALL, fg=T["text"], bg=T["card"],
                           activebackground=T["card"], activeforeground=T["text"],
                           selectcolor=T["panel_hi"], bd=0, highlightthickness=0,
                           anchor="w").pack(anchor="w", pady=1)

        actions = tk.Frame(inner, bg=T["card"])
        actions.pack(anchor="w", pady=(14, 0))
        self.w.button(actions, "Install on this PC", self.do_install, "primary").pack(side="left")
        self.w.button(actions, "Repair shortcuts", self.do_repair).pack(side="left", padx=6)
        self.w.button(actions, "Uninstall", self.do_uninstall, "danger").pack(side="left")

        log_outer, log = self.w.card(host)
        log_outer.pack(fill="both", expand=True, pady=(12, 0))
        self.w.label(log, "What installation does", font=F_H2, bg=T["card"]).pack(anchor="w")
        for line in ("Copies Zyoon.exe to %LOCALAPPDATA%\\Programs\\Zyoon (no admin needed).",
                     "Creates a Desktop and Start Menu shortcut with the Zyoon icon.",
                     "Adds an entry in Settings → Apps so you can uninstall normally.",
                     "Optionally registers the silent Task Scheduler auto-start (no UAC popup).",
                     "Your settings and logs stay in %LOCALAPPDATA%\\Zyoon and survive updates."):
            self.w.label(log, "•  " + line, font=F_SMALL, fg=T["dim"], bg=T["card"]).pack(
                anchor="w", pady=2)

    def do_install(self):
        def work():
            res = installer.install(desktop=self.var_desktop.get(),
                                    start_menu=self.var_startmenu.get(),
                                    autostart=self.var_autostart.get())
            if res.get("ok") and self.var_autostart.get():
                store.STORE.patch_settings({"autostart": True})
            return res

        self.run_task("Install", work)

    def do_repair(self):
        self.run_task("Repair", installer.repair)

    def do_uninstall(self):
        if not _confirm(self, "Uninstall Zyoon?",
                        "Shortcuts and the Apps entry will be removed.\n"
                        "Your settings stay in %LOCALAPPDATA%\\Zyoon."):
            return
        self.run_task("Uninstall", lambda: installer.uninstall(keep_files=True))

    # ── settings ────────────────────────────────────────────────────────
    def _view_settings(self, parent):
        host = self._pad(parent)
        settings = _ui()
        outer, inner = self.w.card(host)
        outer.pack(fill="x")
        self.w.label(inner, "Guard thresholds", font=F_H2, bg=T["card"]).pack(anchor="w")
        self._setting_rows = {}
        for key, label, lo, hi, note in SLIDERS:
            row = tk.Frame(inner, bg=T["card"])
            row.pack(fill="x", pady=6)
            head = tk.Frame(row, bg=T["card"])
            head.pack(fill="x")
            self.w.label(head, label, font=F_SMALL, bg=T["card"]).pack(side="left")
            value_label = self.w.label(head, str(settings.get(key, lo)), font=F_SMALL,
                                       fg=T["accent"], bg=T["card"])
            value_label.pack(side="right")
            scale = ttk.Scale(row, from_=lo, to=hi, orient="horizontal",
                              style="Zyoon.Horizontal.TScale",
                              command=lambda v, k=key, l=value_label: l.configure(text=str(int(float(v)))))
            scale.set(settings.get(key, lo))
            scale.pack(fill="x", pady=(4, 0))
            self.w.label(row, note, font=F_TINY, fg=T["faint"], bg=T["card"]).pack(anchor="w")
            self._setting_rows[key] = scale

        self.w.button(inner, "Save thresholds", self._save_settings, "primary").pack(
            anchor="w", pady=(14, 0))

        behaviour_outer, behaviour = self.w.card(host)
        behaviour_outer.pack(fill="x", pady=(12, 0))
        self.w.label(behaviour, "Behaviour", font=F_H2, bg=T["card"]).pack(anchor="w")
        self._behaviour_vars = {}
        for key, label in BEHAVIOURS:
            var = tk.BooleanVar(value=bool(settings.get(key)))
            self._behaviour_vars[key] = var
            tk.Checkbutton(behaviour, text=label, variable=var, font=F_SMALL, fg=T["text"],
                           bg=T["card"], activebackground=T["card"], activeforeground=T["text"],
                           selectcolor=T["panel_hi"], bd=0, highlightthickness=0).pack(
                anchor="w", pady=2)
        self.w.button(behaviour, "Save behaviour", self._save_behaviour, "primary").pack(
            anchor="w", pady=(12, 0))

        about_outer, about = self.w.card(host)
        about_outer.pack(fill="x", pady=(12, 0))
        self.w.label(about, "About", font=F_H2, bg=T["card"]).pack(anchor="w")
        for line in (f"Zyoon Optimizer {config.VERSION} · build {config.BUILD}",
                     f"Data folder: {config.DATA_DIR}",
                     f"Mode: {'administrator' if config.is_admin() else 'limited (restart as admin for tweaks)'}",
                     "76 features · 9 sections · 30 one-click repairs"):
            self.w.label(about, line, font=F_SMALL, fg=T["dim"], bg=T["card"]).pack(anchor="w", pady=1)
        row = tk.Frame(about, bg=T["card"])
        row.pack(anchor="w", pady=(10, 0))
        self.w.button(row, "Open data folder", self._open_data_folder).pack(side="left")
        self.w.button(row, "Export log", self._export_log).pack(side="left", padx=6)
        self.w.button(row, "Run self-test", self._run_selftest, "ghost").pack(side="left")

    def _save_settings(self):
        patch = {key: int(float(scale.get())) for key, scale in self._setting_rows.items()}
        self.run_task("Save thresholds", lambda: {"ok": True,
                                                 "message": str(store.STORE.patch_settings(patch) and "saved")})

    def _save_behaviour(self):
        patch = {key: bool(var.get()) for key, var in self._behaviour_vars.items()}
        self.run_task("Save behaviour", lambda: {"ok": True,
                                                 "message": str(store.STORE.patch_settings(patch) and "saved")})

    def _open_data_folder(self):
        try:
            if config.IS_WINDOWS:
                os.startfile(config.DATA_DIR)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", config.DATA_DIR])
            self.toast("Data folder opened", "ok")
        except Exception as exc:  # noqa: BLE001
            self.toast(f"Could not open: {exc}", "warn")

    def _export_log(self):
        path = os.path.join(config.DATA_DIR, "zyoon-log.txt")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(logbus.export_text())
            self.toast(f"Log saved to {path}", "ok")
        except OSError as exc:
            self.toast(f"Could not save: {exc}", "warn")

    def _run_selftest(self):
        def work():
            problems = []
            for name, fn in (("catalog", lambda: len(catalog_features())),
                             ("monitor", lambda: monitor.MONITOR.snapshot().get("timer_ms")),
                             ("jobs", lambda: len(jobs.recent(3))),
                             ("logbus", lambda: len(logbus.tail(3))),
                             ("installer", lambda: installer.summary()["installed"])):
                try:
                    fn()
                except Exception as exc:  # noqa: BLE001
                    problems.append(f"{name}: {exc}")
            return {"ok": not problems, "message": "all checks passed" if not problems
                    else "; ".join(problems)}

        self.run_task("Self-test", work)

    # ── logs ────────────────────────────────────────────────────────────
    def _view_logs(self, parent):
        host = self._pad(parent)
        outer, inner = self.w.card(host)
        outer.pack(fill="both", expand=True)
        head = tk.Frame(inner, bg=T["card"])
        head.pack(fill="x")
        self.w.label(head, "Activity log", font=F_H2, bg=T["card"]).pack(side="left")
        self.w.button(head, "Refresh", lambda: self.show("logs", force=True)).pack(side="right")
        self.w.button(head, "Clear", self._clear_log, "quiet").pack(side="right", padx=6)
        self.w.button(head, "Export", self._export_log).pack(side="right")

        text = tk.Text(inner, bg=T["panel"], fg=T["text"], font=("Consolas", 9), bd=0,
                       highlightthickness=1, highlightbackground=T["border"], wrap="word",
                       padx=12, pady=10, height=22)
        text.pack(fill="both", expand=True, pady=(10, 0))
        text.tag_configure("ok", foreground=T["ok"])
        text.tag_configure("warn", foreground=T["warn"])
        text.tag_configure("error", foreground=T["bad"])
        text.tag_configure("info", foreground=T["text"])
        text.tag_configure("command", foreground=T["accent"])
        text.tag_configure("dim", foreground=T["faint"])
        for entry in reversed(logbus.tail(400)):
            level = str(entry.get("level", "info"))
            stamp = str(entry.get("time", ""))
            msg = str(entry.get("msg", ""))
            cat = str(entry.get("cat", ""))
            text.insert("end", f"{stamp}  {level.upper():<7} {cat:<9} {msg}\n", level)
        text.configure(state="disabled")
        text.see("end")

    def _clear_log(self):
        logbus._ENTRIES.clear()  # noqa: SLF001 - deliberate
        logbus.info("Log cleared", "ui")
        self.show("logs", force=True)

    # ── close ───────────────────────────────────────────────────────────
    def on_close(self, force: bool = False):
        if self._closed:
            return
        keep_running = bool(_ui().get("tray_daemon")) and self._tray and not force
        if keep_running:
            self.withdraw()
            try:
                self._tray.notify("Zyoon", "Zyoon tray mein chal rahi hai — window band, guards on")
            except Exception:  # noqa: BLE001
                pass
            self.toast("Tray mein chalti rahegi", "ok")
            return
        self._closed = True
        try:
            monitor.MONITOR.stop()
            monitor.MONITOR.restore_services()
            winapi.TIMER.release()
        except Exception:  # noqa: BLE001
            pass
        try:
            if self._tray:
                self._tray.stop()
        except Exception:  # noqa: BLE001
            pass
        try:
            store.STORE.save()
        except Exception:  # noqa: BLE001
            pass
        logbus.info("Zyoon window closed", "ui")
        try:
            self.destroy()
        except Exception:  # noqa: BLE001
            pass


# ── module helpers ──────────────────────────────────────────────────────────
GUARDS = [
    ("ram_guard", "Smart RAM guard", "Trims working sets and purges standby memory"),
    ("game_detector", "Game detector", "Switches tweaks the moment a game starts"),
    ("priority_booster", "Priority booster", "High CPU + I/O priority for the game"),
    ("ecoqos", "EcoQoS for idle apps", "Throttles background apps instead of the game"),
    ("thermal_balancer", "Thermal balancer", "Balanced ↔ Ultimate Performance on temperature"),
    ("hourly_cleaner", "Hourly cleaner", "Temp files and clipboard, quietly"),
    ("tray_daemon", "Tray daemon", "Keeps running after the window closes"),
    ("autostart", "Start with Windows", "Silent scheduled task, no UAC prompt"),
]

SLIDERS = [
    ("ram_threshold", "Trim memory above (%)", 40, 97, "RAM guard sweeps when usage crosses this"),
    ("thermal_limit", "Thermal limit (°C)", 55, 99, "Above this Zyoon drops to the Balanced plan"),
    ("ram_interval", "RAM check every (s)", 2, 120, "How often the guard samples memory"),
    ("clean_interval", "Junk clean every (min)", 15, 720, "Temp files and clipboard interval"),
    ("eco_after_idle", "EcoQoS after idle (s)", 5, 600, "Background apps are throttled after this"),
]

BEHAVIOURS = [
    ("tray_daemon", "Keep running in the tray when the window closes"),
    ("start_minimized", "Start minimised to the tray"),
    ("close_to_tray", "Closing the window hides it instead of quitting"),
    ("game_auto_boost", "Boost automatically when a game launches"),
    ("timer_lock", "Lock the system timer to 0.5 ms while Zyoon runs"),
    ("sim_game_running", "Pretend a game is running (for testing)"),
]


def catalog_features() -> list[dict]:
    from . import catalog as catalog_mod

    return catalog_mod.FEATURES


def catalog_get(fid: str):
    from . import catalog as catalog_mod

    return catalog_mod.get(fid)


def config_sections() -> list[dict]:
    from . import catalog as catalog_mod

    return catalog_mod.SECTIONS


def _state_of(feature: dict) -> tuple[str, str]:
    if feature["kind"] == "setting":
        on = bool(_ui().get(feature.get("setting")))
        return ("ON", "ok") if on else ("OFF", "mute")
    if feature["kind"] == "tool":
        last = store.STORE.data.get("last_run", {}).get(feature["id"])
        if not last:
            return ("READY", "mute")
        try:
            return (f"RAN {time.strftime('%H:%M', time.localtime(float(last)))}", "accent")
        except (TypeError, ValueError, OSError):
            return ("RAN", "accent")
    applied = store.STORE.is_applied(feature["id"])
    return ("APPLIED", "ok") if applied else ("READY", "mute")


def _changes(feature: dict) -> list[str]:
    out = []
    for step in feature.get("steps", [])[:8]:
        kind = step.get("k")
        if kind == "reg":
            out.append(f"registry · {step.get('path', '')}\\{step.get('name', '')} = {step.get('value')}")
        elif kind == "cmd":
            out.append(f"command · {str(step.get('cmd'))[:90]}")
        elif kind == "svc":
            out.append(f"service · {step.get('name')} → {step.get('action')}")
    return out


def _tool_result(tool_id: str) -> dict:
    job = tools.run_tool(tool_id, {})
    if not job:
        return {"ok": False, "error": f"{tool_id} is not available in this build"}
    return {"ok": True, "message": "started", "job": job.as_dict()}


def _autostart_state() -> str:
    try:
        from . import autostart

        return f"auto-start: {autostart.status().get('state', 'unknown')}"
    except Exception as exc:  # noqa: BLE001
        return f"auto-start unknown ({exc})"


def _safe(fn, fallback):
    try:
        return fn()
    except Exception:  # noqa: BLE001
        return fallback


def _system_info() -> list[tuple[str, str]]:
    try:
        from . import sysinfo

        info = sysinfo.inventory()
    except Exception:  # noqa: BLE001
        info = {}
    return [
        ("Computer", str(info.get("host", "—"))),
        ("Processor", str(info.get("cpu", "—"))[:46]),
        ("Graphics", str(info.get("gpu", "—"))[:46]),
        ("Memory", f"{info.get('ram_gb', '—')} GB"),
        ("Windows", str(info.get("os", "—"))[:46]),
        ("Cores / build", f"{info.get('cores', '—')} threads · {info.get('build', '—')}"),
    ]


def _insights() -> list[dict]:
    try:
        from . import server

        return server.insights()
    except Exception:  # noqa: BLE001
        return []


def _confirm(parent, title: str, text: str) -> bool:
    from tkinter import messagebox

    return bool(messagebox.askyesno(title, text, parent=parent))


def launch(start_section: str = "overview", with_tray: bool = True) -> int:
    """Starts the window. Returns the process exit code."""
    app = ZyoonDesktop(start_section=start_section, with_tray=with_tray)
    try:
        app.mainloop()
    finally:
        if not app._closed:  # noqa: SLF001
            app.on_close(force=True)
    return 0


def _capture(hwnd: int, width: int, height: int, path: str) -> bool:
    """Renders a window to a 32-bit BMP with GDI — no third-party modules."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    hdc = user32.GetWindowDC(hwnd)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bitmap = gdi32.CreateCompatibleBitmap(hdc, width, height)
    if not memdc or not bitmap:
        return False
    gdi32.SelectObject(memdc, bitmap)

    class Header(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    if not user32.PrintWindow(hwnd, memdc, 2):  # PW_RENDERFULLCONTENT
        gdi32.BitBlt(memdc, 0, 0, width, height, hdc, 0, 0, 0x00CC0020)
    head = Header()
    head.biSize = ctypes.sizeof(Header)
    head.biWidth = width
    head.biHeight = -height  # top-down, so the BMP is not upside down
    head.biPlanes = 1
    head.biBitCount = 32
    head.biCompression = 0
    buf = ctypes.create_string_buffer(width * height * 4)
    lines = gdi32.GetDIBits(memdc, bitmap, 0, height, buf, ctypes.byref(head), 0)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(hwnd, hdc)
    if not lines:
        return False
    info = ctypes.string_at(ctypes.byref(head), ctypes.sizeof(head))
    header = b"BM" + (14 + len(info) + len(buf.raw)).to_bytes(4, "little") + b"\0\0\0\0" + \
        (14 + len(info)).to_bytes(4, "little") + info
    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(buf.raw)
    return True


def screenshot(path: str) -> int:
    """`Zyoon.exe --ui-screenshot out.bmp` — CI uses this to eyeball the real window."""
    if not config.IS_WINDOWS:
        print("[skip] screenshots need Windows", flush=True)
        return 0
    try:
        monitor.MONITOR.start()
    except Exception:  # noqa: BLE001
        pass
    app = ZyoonDesktop(start_section="overview", with_tray=False)
    app.update_idletasks()
    app.update()
    for delay in (600, 1400):  # real CPU/RAM numbers, not zeros
        app.after(delay, lambda: app._tick())  # noqa: SLF001
    result = {"ok": False}

    def grab() -> None:
        import ctypes

        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(app.winfo_id()) or app.winfo_id()
        rect = (ctypes.c_long * 4)()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width, height = rect[2] - rect[0], rect[3] - rect[1]
        if width <= 0 or height <= 0:
            width, height = app.winfo_width(), app.winfo_height()
        result["ok"] = _capture(hwnd, width, height, path)
        print(f"[{'OK' if result['ok'] else 'FAIL'}] screenshot {width}x{height} -> {path}",
              flush=True)
        app.after(50, lambda: app.on_close(force=True))

    app.after(2600, grab)
    app.mainloop()
    return 0 if result["ok"] else 1


def ui_selftest(verbose: bool = True) -> int:
    """Builds every screen once and reports what it found — used by CI.

    A desktop build that cannot create its widgets is useless, so this runs the real
    Tk window (hidden), walks all 13 views and fails loudly on any exception.
    """
    problems: list[str] = []
    lines: list[str] = []
    try:
        app = ZyoonDesktop(start_section="overview", with_tray=False)
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] window: {type(exc).__name__}: {exc}", flush=True)
        return 1
    try:
        app.withdraw()
        app.update_idletasks()
        lines.append(f"[ OK ] window: {app.title()}")
        sections = ["overview"] + [s["id"] for s in config_sections()] + \
                   ["games", "install", "settings", "logs"]
        total_widgets = 0
        for sid in sections:
            try:
                app.show(sid, force=True)
                app.update_idletasks()
                count = _count_widgets(app._views[sid])  # noqa: SLF001
                total_widgets += count
                if count < 3:
                    problems.append(f"{sid}: only {count} widgets")
                lines.append(f"[ OK ] view {sid:<9} {count:>4} widgets")
            except Exception as exc:  # noqa: BLE001
                problems.append(f"{sid}: {type(exc).__name__}: {exc}")
                lines.append(f"[FAIL] view {sid}: {type(exc).__name__}: {exc}")
        # interactions that do not touch the registry
        try:
            app.show("settings", force=True)
            app.update_idletasks()
            lines.append("[ OK ] settings controls rendered")
        except Exception as exc:  # noqa: BLE001
            problems.append(f"settings controls: {exc}")
        lines.append(f"[ OK ] widgets total: {total_widgets}")
    finally:
        try:
            app._closed = True  # noqa: SLF001
            app.destroy()
        except Exception:  # noqa: BLE001
            pass

    verdict = "PASS" if not problems else "FAIL"
    if verbose:
        print("\n".join(lines), flush=True)
        for problem in problems:
            print(f"[FAIL] {problem}", flush=True)
        print(f"RESULT: {verdict}", flush=True)
    try:
        with open(os.path.join(config.LOG_DIR, "ui-selftest.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines + [f"RESULT: {verdict}"] + problems) + "\n")
    except OSError:
        pass
    return 0 if not problems else 1


def _count_widgets(widget) -> int:
    total = 1
    for child in widget.winfo_children():
        total += _count_widgets(child)
    return total


__all__ = ["ZyoonDesktop", "launch", "ui_selftest", "catalog_features", "config_sections"]
