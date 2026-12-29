"""Zyoon Optimizer — the native Windows window.

This is a real Tk window, not a browser: no Chromium, no HTTP, no localhost.
Everything is painted on canvases so the look matches the web design system
(onyx palette, violet/cyan accents, rings, sparklines) pixel for pixel:

  ┌────┬──────────────────────────────────────────────┐
  │rail│ top bar: status · search · chips · actions   │
  │ 66 ├──────────────────────────────────────────────┤
  │ px │ scrollable content (hero, cards, features)   │
  └────┴──────────────────────────────────────────────┘
"""

from __future__ import annotations

import math
import os
import random
import sys
import queue
import threading
import time
import tkinter as tk
import tkinter.font as tkfont

from . import catalog, config, engine, installer, logbus, monitor, store, sysinfo, tools

# ── palette (identical to zyoon/ui/app.css) ────────────────────────────────
T = {
    "bg": "#08080a", "bg2": "#0a0a0d", "panel": "#0d0d11", "card": "#101014",
    "card2": "#14141a", "hi": "#17171f", "line": "#1d1d24", "line2": "#2a2a34",
    "txt": "#f4f4f7", "txt2": "#c9c9d2", "mut": "#8b8b96", "dim": "#5c5c68",
    "accent": "#8b5cf6", "accent2": "#22d3ee", "accent3": "#f472b6",
    "ok": "#3ddc97", "warn": "#f5a524", "bad": "#f4525f",
    "violet_tx": "#c4b5fd", "ok_tx": "#86efac", "warn_tx": "#fcd34d", "bad_tx": "#fca5a5",
    "raise": "#1e1e28", "raise2": "#363642", "switch_off": "#23232d",
}
T.update({
    "obsidian": "#08080c", "glass": "#0c0c13", "glass_hi": "#12121a",
    "edge": "#20202a", "shadow": "#050507", "glow_v": "#2a1d4d", "glow_c": "#0d2b31",
})


def rgb(hex_color: str) -> tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    return int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)


def mix(a: str, b: str, t: float) -> str:
    """Linear blend — Tk has no alpha, so translucency is baked into the colour."""
    (r1, g1, b1), (r2, g2, b2) = rgb(a), rgb(b)
    t = max(0.0, min(1.0, t))
    return "#%02x%02x%02x" % (round(r1 + (r2 - r1) * t), round(g1 + (g2 - g1) * t),
                              round(b1 + (b2 - b1) * t))


def lighten(color: str, amount: float) -> str:
    return mix(color, "#ffffff", amount)


def darken(color: str, amount: float) -> str:
    return mix(color, "#000000", amount)


# ── tiny line icons (same shapes as the web SVG set) ───────────────────────
ICONS = {
    "home": [("line", (.18, .46, .5, .2, .82, .46)), ("line", (.27, .44, .27, .82, .73, .82, .73, .44))],
    "bolt": [("poly", (.58, .1, .28, .56, .47, .56, .4, .9, .72, .42, .52, .42))],
    "cpu": [("rect", (.3, .3, .7, .7)), ("rect", (.43, .43, .57, .57)),
            ("line", (.5, .12, .5, .3)), ("line", (.5, .7, .5, .88)),
            ("line", (.12, .5, .3, .5)), ("line", (.7, .5, .88, .5))],
    "gpu": [("rect", (.12, .28, .88, .74)), ("oval", (.62, .51, .11)), ("line", (.26, .74, .26, .84))],
    "temp": [("line", (.42, .22, .42, .58)), ("line", (.58, .22, .58, .58)),
             ("oval", (.5, .68, .17)), ("line", (.5, .18, .5, .2))],
    "disk": [("rect", (.14, .28, .86, .72)), ("line", (.14, .5, .86, .5)), ("line", (.72, .61, .8, .61))],
    "shield": [("poly", (.5, .1, .84, .24, .78, .62, .5, .9, .22, .62, .16, .24)),
               ("line", (.36, .48, .47, .6, .66, .37))],
    "sparkles": [("poly", (.44, .12, .5, .38, .74, .44, .5, .5, .44, .78, .38, .5, .14, .44, .38, .38)),
                 ("poly", (.76, .6, .79, .72, .9, .75, .79, .79, .76, .9, .73, .79, .62, .75, .73, .72))],
    "gauge": [("arc", (.5, .55, .38, 160, 220)), ("line", (.5, .55, .68, .38)), ("line", (.34, .74, .66, .74))],
    "rocket": [("line", (.35, .65, .2, .8)), ("line", (.42, .78, .3, .9)),
               ("poly", (.55, .18, .82, .28, .72, .55, .45, .72, .3, .5))],
    "trash": [("line", (.16, .28, .84, .28)), ("line", (.38, .2, .62, .2)),
              ("poly", (.24, .3, .76, .3, .7, .86, .3, .86)), ("line", (.42, .42, .42, .74)),
              ("line", (.58, .42, .58, .74))],
    "wrench": [("arc", (.35, .38, .22, 30, 220)), ("line", (.47, .5, .82, .84)), ("line", (.72, .74, .86, .6))],
    "wifi": [("arc", (.5, .74, .38, 210, 120)), ("arc", (.5, .74, .24, 210, 120)), ("oval", (.5, .78, .05))],
    "download": [("line", (.5, .14, .5, .58)), ("poly", (.34, .44, .5, .62, .66, .44)),
                 ("poly", (.2, .72, .2, .86, .8, .86, .8, .72))],
    "play": [("poly", (.36, .22, .78, .5, .36, .78))],
    "settings": [("oval", (.5, .5, .18)), ("line", (.5, .12, .5, .26)), ("line", (.5, .74, .5, .88)),
                 ("line", (.12, .5, .26, .5)), ("line", (.74, .5, .88, .5))],
    "list": [("line", (.3, .28, .86, .28)), ("line", (.3, .5, .86, .5)), ("line", (.3, .72, .86, .72)),
             ("oval", (.16, .28, .04)), ("oval", (.16, .5, .04)), ("oval", (.16, .72, .04))],
    "clock": [("oval", (.5, .5, .36)), ("line", (.5, .5, .5, .3)), ("line", (.5, .5, .66, .58))],
    "search": [("oval", (.44, .44, .28)), ("line", (.64, .64, .84, .84))],
    "power": [("arc", (.5, .54, .34, 130, 280)), ("line", (.5, .14, .5, .46))],
    "refresh": [("arc", (.5, .5, .34, 300, 250)), ("poly", (.74, .22, .82, .4, .64, .42))],
    "check": [("line", (.24, .52, .44, .72, .78, .32))],
    "arrow": [("line", (.2, .5, .76, .5)), ("poly", (.58, .32, .78, .5, .58, .68))],
    "eye": [("line", (.12, .5, .3, .32, .7, .32, .88, .5, .7, .68, .3, .68, .12, .5)), ("oval", (.5, .5, .12))],
    "history": [("arc", (.5, .52, .33, 40, 290)), ("line", (.5, .52, .5, .34)),
                ("line", (.5, .52, .64, .6)), ("poly", (.17, .32, .2, .5, .36, .46))],
    "install": [("rect", (.18, .18, .82, .82)), ("line", (.5, .32, .5, .62)),
                ("poly", (.38, .5, .5, .64, .62, .5))],
    "sliders": [("line", (.14, .3, .86, .3)), ("oval", (.38, .3, .07)), ("line", (.14, .56, .86, .56)),
                ("oval", (.62, .56, .07)), ("line", (.14, .8, .7, .8))],
    "globe": [("oval", (.5, .5, .34)), ("line", (.16, .5, .84, .5)), ("arc", (.5, .5, .34, 0, 180))],
    "layers": [("poly", (.5, .14, .86, .34, .5, .54, .14, .34)), ("line", (.14, .52, .5, .72, .86, .52)),
               ("line", (.14, .68, .5, .88, .86, .68))],
    "x": [("line", (.3, .3, .7, .7)), ("line", (.7, .3, .3, .7))],
    "minus": [("line", (.26, .5, .74, .5))],
    "plus": [("line", (.26, .5, .74, .5)), ("line", (.5, .26, .5, .74))],
    "dot": [("oval", (.5, .5, .16))],
}


def draw_icon(cv: tk.Canvas, name: str, cx: float, cy: float, size: float, color: str,
              tags=(), width: float = 0, shadow: bool = False) -> list:
    """Draws one line icon centred on (cx, cy), optionally with a soft shadow."""
    made: list = []
    if shadow:
        made += draw_icon(cv, name, cx, cy + 1.2, size, mix(color, "#000000", 0.72), tags,
                          width + 0.6)
    ops = ICONS.get(name, ICONS["dot"])
    lw = width or max(1.0, size / 9.0)
    made = made if shadow else []
    for op in ops:
        kind, data = op[0], op[1]
        if kind == "line":
            pts = []
            for i in range(0, len(data), 2):
                pts.extend([cx + (data[i] - 0.5) * size, cy + (data[i + 1] - 0.5) * size])
            if len(pts) >= 4:
                made.append(cv.create_line(*pts, fill=color, width=lw, capstyle="round",
                                           joinstyle="round", tags=tags))
        elif kind == "poly":
            pts = []
            for i in range(0, len(data), 2):
                pts.extend([cx + (data[i] - 0.5) * size, cy + (data[i + 1] - 0.5) * size])
            made.append(cv.create_polygon(*pts, fill="", outline=color, width=lw,
                                          joinstyle="round", tags=tags))
        elif kind == "rect":
            x1, y1, x2, y2 = data
            made.append(cv.create_rectangle(cx + (x1 - 0.5) * size, cy + (y1 - 0.5) * size,
                                            cx + (x2 - 0.5) * size, cy + (y2 - 0.5) * size,
                                            outline=color, width=lw, tags=tags))
        elif kind == "oval":
            x, y, r = data
            made.append(cv.create_oval(cx + (x - 0.5) * size - r * size, cy + (y - 0.5) * size - r * size,
                                       cx + (x - 0.5) * size + r * size, cy + (y - 0.5) * size + r * size,
                                       outline=color, width=lw, tags=tags))
        elif kind == "arc":
            x, y, r, start, extent = data
            made.append(cv.create_arc(cx + (x - 0.5) * size - r * size, cy + (y - 0.5) * size - r * size,
                                      cx + (x - 0.5) * size + r * size, cy + (y - 0.5) * size + r * size,
                                      start=start, extent=extent, style="arc", outline=color,
                                      width=lw, tags=tags))
    return made


def round_points(x1: float, y1: float, x2: float, y2: float, r: float, steps: int = 6) -> list:
    """Point list for a rounded rectangle (Tk has no rounded primitives)."""
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts: list[float] = []
    corners = ((x2 - r, y1 + r, -90, 0), (x2 - r, y2 - r, 0, 90),
               (x1 + r, y2 - r, 90, 180), (x1 + r, y1 + r, 180, 270))
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            ang = math.radians(a0 + (a1 - a0) * i / steps)
            pts.extend([cx + r * math.cos(ang), cy + r * math.sin(ang)])
    return pts


def rrect(cv: tk.Canvas, x1, y1, x2, y2, r, fill, outline="", width=1, tags=()):
    return cv.create_polygon(round_points(x1, y1, x2, y2, r), fill=fill or "",
                             outline=outline or "", width=width if outline else 0,
                             joinstyle="round", tags=tags)


def wrap_lines(text: str, font: tkfont.Font, width: float) -> list[str]:
    lines: list[str] = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if not cur or font.measure(trial) <= width:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def text_height(text: str, font: tkfont.Font, width: float) -> float:
    return len(wrap_lines(text, font, width)) * font.metrics("linespace")


# ── painter: HTML-ish layout helpers on top of a Canvas ────────────────────
class P:
    def __init__(self, app: "ZyoonDesktop", cv: tk.Canvas, width: int):
        self.app = app
        self.c = cv
        self.w = width
        self.x = 0.0
        self.y = 0.0
        self._seq = 0
        self.F = app.F

    # ids
    def tag(self, base: str) -> str:
        self._seq += 1
        return f"{base}{self._seq}"

    def text(self, x, y, s, font="body", color=None, anchor="nw", width=None, tags=()):
        return self.c.create_text(x, y, text=s, font=self.F[font], anchor=anchor,
                                  fill=color or T["txt"], width=width or 0, tags=tags)

    def text_h(self, s, font="body", width=400) -> float:
        return text_height(s, self.F[font], width)

    def card(self, x, y, w, h, r=16, fill=None, outline=None, tags=(), glow=None):
        """Carbon-glass card: drop shadow, 1px hairline, inner top highlight."""
        c = self.c
        base = fill or T["glass"]
        rrect(c, x + 1, y + 5, x + w + 1, y + h + 6, r, mix(T["bg"], "#000000", 0.5), "", 0)
        rrect(c, x - 1, y + 2, x + w - 1, y + h + 3, r, mix(T["bg"], "#000000", 0.28), "", 0)
        body = rrect(c, x, y, x + w, y + h, r, base,
                     outline if outline is not None else T["line"], 1, tags)
        c.create_line(x + r, y + 1.4, x + w - r, y + 1.4, fill=mix(base, "#ffffff", 0.08))
        c.create_line(x + r, y + h - 1.4, x + w - r, y + h - 1.4, fill=mix(base, "#000000", 0.45))
        if glow:
            rrect(c, x - 1, y - 1, x + w + 1, y + h + 1, r + 1, "", glow, 1)
        return body

    def hr(self, x, y, w, color=None):
        self.c.create_line(x, y, x + w, y, fill=color or T["line"], width=1)

    def icon(self, name, cx, cy, size, color, tags=()):
        return draw_icon(self.c, name, cx, cy, size, color, tags)

    def pill(self, x, y, label, kind="", font="pill", icon=None):
        f = self.F[font]
        tw = f.measure(label) + (16 if icon else 0)
        h = 22
        w = tw + 18
        colors = {
            "": (T["card2"], T["line2"], T["txt2"]),
            "violet": (mix(T["accent"], T["bg"], 0.86), mix(T["accent"], T["bg"], 0.62), T["violet_tx"]),
            "ok": (mix(T["ok"], T["bg"], 0.88), mix(T["ok"], T["bg"], 0.7), T["ok_tx"]),
            "warn": (mix(T["warn"], T["bg"], 0.88), mix(T["warn"], T["bg"], 0.7), T["warn_tx"]),
            "bad": (mix(T["bad"], T["bg"], 0.86), mix(T["bad"], T["bg"], 0.68), T["bad_tx"]),
        }
        bg, line, fg = colors.get(kind, colors[""])
        rrect(self.c, x, y, x + w, y + h, 11, bg, line, 1)
        tx = x + 9 + (16 if icon else 0)
        if icon:
            self.icon(icon, x + 16, y + 11, 12, fg)
        self.c.create_text(tx, y + 11, text=label, font=f, anchor="w", fill=fg)
        return w

    def button(self, x, y, label, cmd=None, kind="default", w=None, h=32, font="btn", icon=None):
        f = self.F[font]
        pad = 13
        tw = f.measure(label)
        if w is None:
            w = tw + pad * 2 + (18 if icon else 0)
        styles = {
            "default": (T["hi"], T["line2"], T["txt"], T["raise"]),
            "primary": ("#ffffff", "#ffffff", "#0a0a0d", "#f1f1f4"),
            "violet": (T["accent"], lighten(T["accent"], .25), "#ffffff", lighten(T["accent"], .08)),
            "ghost": ("", "", T["mut"], T["raise"]),
            "danger": (mix(T["bad"], T["bg"], .86), mix(T["bad"], T["bg"], .62), T["bad_tx"],
                       mix(T["bad"], T["bg"], .78)),
        }
        bg, line, fg, hover = styles.get(kind, styles["default"])
        tag = self.tag("btn")
        glow_tag = self.tag("glow")
        body = rrect(self.c, x, y, x + w, y + h, 9 if h <= 32 else 11, bg or T["card"], line, 1,
                     tags=(tag,))
        glow = rrect(self.c, x - 1, y - 1, x + w + 1, y + h + 1, 10 if h <= 32 else 12, "",
                     mix(fg, T["card"], 0.45), 1, tags=(glow_tag,))
        self.c.itemconfigure(glow, state="hidden")
        items = [body]
        cx = x + w / 2
        if icon:
            icon_x = x + pad + 6
            items += self.icon(icon, icon_x, y + h / 2, 13, fg, tags=(tag,))
            tx = icon_x + 12
            items.append(self.c.create_text(tx, y + h / 2, text=label, font=f, anchor="w",
                                            fill=fg, tags=(tag,)))
        else:
            items.append(self.c.create_text(cx, y + h / 2, text=label, font=f, anchor="center",
                                            fill=fg, tags=(tag,)))
        if cmd is not None and self.app.alive:
            def on_enter(_event=None):
                self.c.itemconfigure(glow, state="normal")
                self.c.itemconfig(body, fill=hover)

            def on_leave(_event=None):
                self.c.itemconfigure(glow, state="hidden")
                self.c.itemconfig(body, fill=bg or T["card"])

            self.c.tag_bind(tag, "<Button-1>", lambda e: cmd())
            self.c.tag_bind(tag, "<Enter>", on_enter)
            self.c.tag_bind(tag, "<Leave>", on_leave)
        return w

    def switch(self, x, y, on: bool, cmd, scale=1.0):
        w, h = 38 * scale, 22 * scale
        tag = self.tag("sw")
        track = rrect(self.c, x, y, x + w, y + h, h / 2,
                      T["accent"] if on else T["switch_off"],
                      lighten(T["accent"], .3) if on else "#2e2e3a", 1, tags=(tag,))
        knob_r = (h - 4) / 2
        kx = x + w - 2 - knob_r if on else x + 2 + knob_r
        knob = self.c.create_oval(kx - knob_r, y + h / 2 - knob_r, kx + knob_r, y + h / 2 + knob_r,
                                  fill="#ffffff" if on else "#8a8a97", outline="", tags=(tag,))
        if cmd is not None and self.app.alive:
            def flip(_event=None):
                self._animate_switch(track, knob, x, y, w, h, not on, cmd)

            self.c.tag_bind(tag, "<Button-1>", flip)
            self.c.tag_bind(tag, "<Enter>", lambda e: self.c.configure(cursor="hand2"))
            self.c.tag_bind(tag, "<Leave>", lambda e: self.c.configure(cursor=""))
        return w, (track, knob)

    def _animate_switch(self, track, knob, x, y, w, h, on, cmd):
        """Knob glides over ~120 ms; the action fires when it lands."""
        knob_r = (h - 4) / 2
        start = x + w - 2 - knob_r if on else x + 2 + knob_r
        end = x + 2 + knob_r if on else x + w - 2 - knob_r
        steps = 6

        def frame(i=0):
            if not self.app.alive:
                return
            t = i / steps
            eased = 1 - (1 - t) ** 3
            kx = start + (end - start) * eased
            try:
                self.c.coords(knob, kx - knob_r, y + h / 2 - knob_r, kx + knob_r,
                              y + h / 2 + knob_r)
                self.c.itemconfig(track, fill=mix(T["switch_off"], T["accent"], eased) if on
                                  else mix(T["accent"], T["switch_off"], eased))
            except Exception:  # noqa: BLE001
                return
            if i < steps:
                self.app.after(20, lambda: frame(i + 1))
            elif cmd is not None:
                cmd()

        frame()

    def gauge(self, cx, cy, r, pct, color, label):
        self.c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=mix("#ffffff", T["bg"], 0.93),
                           width=4)
        extent = -359.9 * max(0.0, min(1.0, pct))
        arc = None
        if abs(extent) > 1:
            arc = self.c.create_arc(cx - r, cy - r, cx + r, cy + r, start=90, extent=extent,
                                    style="arc", outline=color, width=4)
        txt = self.c.create_text(cx, cy, text=label, font=self.F["tiny"], fill=T["txt2"])
        return arc, txt

    def spark(self, x, y, w, h, values, color):
        base = mix("#ffffff", T["bg"], 0.94)
        self.c.create_line(x, y + h, x + w, y + h, fill=base, width=1)
        pts = [v for v in values if isinstance(v, (int, float))][-40:]
        if len(pts) < 2:
            return None
        lo, hi = min(pts), max(pts)
        span = max(1e-6, hi - lo)
        step = w / (len(pts) - 1)
        coords = []
        for i, v in enumerate(pts):
            coords.extend([x + i * step, y + h - 2 - (v - lo) / span * (h - 4)])
        return self.c.create_line(*coords, fill=color, width=2, smooth=True)


# ── the window ────────────────────────────────────────────────────────────
RAIL = [
    ("overview", "home", "Overview"),
    ("daemon", "rocket", "Automation"),
    ("cpu", "cpu", "CPU & Power"),
    ("gpu", "gpu", "GPU Power"),
    ("latency", "gauge", "FPS & Latency"),
    ("updates", "download", "Updates"),
    ("cleaner", "trash", "Cleaner"),
    ("network", "wifi", "Network"),
    ("repair", "wrench", "Repair"),
    ("safety", "shield", "Safety"),
    ("games", "play", "Games"),
    ("install", "install", "Install"),
    ("settings", "sliders", "Settings"),
    ("logs", "list", "Activity log"),
]

GUARDS = [
    ("ram_guard", "Smart RAM guard", "Trims working sets and purges standby memory"),
    ("game_detector", "Game detector", "Switches tweaks the moment a game starts"),
    ("priority_booster", "Priority booster", "High CPU + I/O priority for the game"),
    ("ecoqos", "EcoQoS for idle apps", "Throttles background apps instead of the game"),
    ("thermal_balancer", "Thermal balancer", "Balances \u2192 Ultimate Performance on temperature"),
    ("hourly_cleaner", "Hourly cleaner", "Temp files and clipboard, quietly"),
    ("tray_daemon", "Tray daemon", "Keeps running after the window closes"),
    ("autostart", "Start with Windows", "Silent scheduled task, no UAC prompt"),
]


def config_sections() -> list:
    return list(getattr(catalog, "SECTIONS", []))


class ZyoonDesktop(tk.Tk):
    """The whole application window."""

    def __init__(self, start_section: str = "overview", with_tray: bool = True):
        super().__init__()
        self.withdraw()
        self.alive = True
        self.strict = False
        self.with_tray = with_tray
        self.view = start_section if start_section in {r[0] for r in RAIL} else "overview"
        self.query = ""
        self.events: queue.Queue = queue.Queue()
        self._tray = None
        self._closed = False
        self._rendering = False
        self._sig = ""
        self._live_metrics: dict = {}
        self._chips: dict = {}
        self._toast_after = None
        self._job_title = ""
        self._job_started = 0.0
        self._rail_items: dict = {}
        self._last_width = 0

        self.F = self._make_fonts()
        self.sysinfo = self._sysinfo()
        self.disk = self._disk()
        self.snap = self._snapshot()
        self.insights = self._insights()
        self.games_list: list = []
        self._games_loaded = False
        self._games_loading = False

        self.configure(bg=T["bg"])
        self.title(f"{config.APP_NAME} {config.VERSION}")
        try:
            ico = os.path.join(config.UI_DIR, "assets", "zyoon.ico")
            if os.path.isfile(ico):
                self.iconbitmap(ico)
        except Exception:  # noqa: BLE001
            pass
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        win_w, win_h = min(1320, max(1020, sw - 80)), min(880, max(680, sh - 96))
        self.geometry(f"{win_w}x{win_h}+{max(0, (sw - win_w) // 2)}+{max(0, (sh - win_h) // 2)}")
        self.minsize(1000, 640)

        self._build()
        self._start_tray()
        self.deiconify()
        self.after(60, lambda: self.render(keep_scroll=False))
        self.after(1200, self._tick)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ── small data helpers ──────────────────────────────────────────────
    @staticmethod
    def _make_fonts() -> dict:
        def f(size, weight="normal", family="Segoe UI"):
            try:
                return tkfont.Font(family=family, size=size, weight=weight)
            except tk.TclError:
                return tkfont.Font(size=size, weight=weight)

        return {
            "body": f(10), "small": f(9), "tiny": f(8), "pill": f(8),
            "btn": f(9), "btn_sm": f(8), "btn_lg": f(10),
            "h1": f(15, "bold"), "hero": f(19, "bold"), "metric": f(19, "bold"),
            "label": f(8, "bold"), "title": f(10, "bold"), "feat": f(10, "bold"),
            "mono": f(8, "normal", "Consolas"), "brand": f(15, "bold"),
        }

    @staticmethod
    def _sysinfo() -> dict:
        try:
            return sysinfo.inventory()
        except Exception:  # noqa: BLE001
            return {}

    @staticmethod
    def _disk() -> dict:
        try:
            from . import cleaner

            return cleaner.free_space() or {}
        except Exception:  # noqa: BLE001
            return {}

    @staticmethod
    def _snapshot() -> dict:
        try:
            return monitor.MONITOR.snapshot()
        except Exception:  # noqa: BLE001
            return {}

    @staticmethod
    def _games() -> list:
        try:
            from . import games

            found = games.discover()
            if isinstance(found, dict):
                found = found.get("games") or found.get("items") or []
            return [g for g in list(found or [])][:12]
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def _insights() -> list:
        try:
            from . import server

            return server.insights() or []
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def _ui() -> dict:
        return store.STORE.settings

    @staticmethod
    def _applied() -> dict:
        return store.STORE.data.get("applied", {}) or {}

    def _is_on(self, feature: dict) -> bool:
        if feature.get("kind") == "setting" and feature.get("setting"):
            return bool(self._ui().get(feature["setting"]))
        return feature["id"] in self._applied()

    def _tool_id(self, *candidates) -> str:
        ids = [f["id"] for f in catalog.FEATURES if f.get("kind") == "tool"]
        for cand in candidates:
            if cand in ids:
                return cand
        for cand in candidates:
            for tid in ids:
                if cand in tid:
                    return tid
        return ""

    def _view_ids(self):
        return {r[0] for r in RAIL}

    # ── shell ───────────────────────────────────────────────────────────
    def _build(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.rail = tk.Canvas(self, width=66, bg=T["bg"], highlightthickness=0, bd=0)
        self.rail.grid(row=0, column=0, sticky="ns")

        self.main = tk.Frame(self, bg=T["bg"])
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(1, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

        self.top = tk.Canvas(self.main, height=56, bg=T["bg2"], highlightthickness=0, bd=0)
        self.top.grid(row=0, column=0, sticky="ew")

        body = tk.Frame(self.main, bg=T["bg"])
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        self.body = body

        self.cv = tk.Canvas(body, bg=T["bg"], highlightthickness=0, bd=0)
        self.cv.grid(row=0, column=0, sticky="nsew")
        self.sb = tk.Scrollbar(body, orient="vertical", command=self.cv.yview, width=9,
                               bg="#17171f", troughcolor=T["bg"], activebackground="#2a2a34",
                               borderwidth=0, relief="flat", highlightthickness=0,
                               elementborderwidth=0)
        self.sb.grid(row=0, column=1, sticky="ns")
        self.cv.configure(yscrollcommand=self.sb.set)

        self.search = tk.Entry(self.top, bg="#101016", fg=T["txt"], insertbackground=T["txt"],
                               relief="flat", bd=0, highlightthickness=0, font=self.F["body"])
        self.search.bind("<KeyRelease>", self._on_search)
        self.search.bind("<Return>", self._on_search)
        self.search.bind("<FocusIn>", lambda e: self._draw_top())
        self.search.bind("<FocusOut>", lambda e: self._draw_top())
        self._search_win = self.top.create_window(0, 28, window=self.search, width=340,
                                                  height=30, anchor="w")

        self.cv.bind("<Configure>", self._on_resize)
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Control-k>", lambda e: self.search.focus_set())

    # ── rail ────────────────────────────────────────────────────────────
    def _draw_rail(self):
        c = self.rail
        c.delete("all")
        height = max(640, self.winfo_height())
        c.create_line(65, 0, 65, height, fill=T["line"])

        # brand tile (violet gradient, like the web logo)
        rrect(c, 14, 12, 52, 50, 11, "#6d28d9")
        rrect(c, 14, 12, 52, 38, 11, "#8b5cf6")
        c.create_text(33, 31, text="Z", font=self.F["brand"], fill="#ffffff")

        y = 62
        for vid, icon, tip in RAIL:
            active = self.view == vid
            tag = f"rail_{vid}"
            if active:
                rrect(c, 12, y, 54, y + 40, 11, mix(T["accent"], T["bg"], 0.84), tags=(tag,))
                rrect(c, 0, y + 9, 3, y + 31, 2, T["accent"], tags=(tag,))
            draw_icon(c, icon, 33, y + 20, 19, "#ffffff" if active else T["dim"], tags=(tag,))
            c.tag_bind(tag, "<Button-1>", lambda e, v=vid: self.show(v))
            c.tag_bind(tag, "<Enter>", lambda e, v=vid, t=tip, yy=y: self._rail_enter(v, t, yy))
            c.tag_bind(tag, "<Leave>", lambda e: self._rail_leave())
            y += 43

        c.create_line(18, height - 46, 48, height - 46, fill=T["line"])
        draw_icon(c, "power", 33, height - 26, 17, T["dim"], tags=("rail_power",))
        c.tag_bind("rail_power", "<Button-1>", lambda e: self.on_close(force=True))
        c.tag_bind("rail_power", "<Enter>", lambda e: self._rail_enter("__exit", "Exit Zyoon",
                                                                      height - 46))

    def _rail_enter(self, vid, tip, y):
        c = self.rail
        c.delete("tip")
        txt = self.F["small"]
        w = txt.measure(tip) + 18
        rrect(c, 58, y + 9, 58 + w, y + 33, 8, "#1b1b23", T["line2"], 1, tags=("tip",))
        c.create_text(67, y + 21, text=tip, font=txt, anchor="w", fill=T["txt"], tags=("tip",))
        if vid == "__exit":
            return
        c.tag_raise("tip")

    def _rail_leave(self):
        self.rail.delete("tip")

    # ── top bar ─────────────────────────────────────────────────────────
    def _draw_top(self):
        c = self.top
        c.delete("topdyn")  # never "all": the search entry is a window item
        before = set(c.find_all())
        w = max(640, self.top.winfo_width())
        c.create_rectangle(0, 0, w, 56, fill=T["bg2"], outline="")
        c.create_line(0, 55, w, 55, fill=T["line"])

        m = self.snap or {}
        paused = bool(self._ui().get("paused"))
        mode = m.get("game_mode")
        dot = T["warn"] if paused else (T["accent2"] if mode else T["ok"])
        c.create_oval(18, 24, 26, 32, fill=dot, outline="")
        c.create_oval(16, 22, 28, 34, outline=mix(dot, T["bg2"], 0.75), width=1)
        label = "Paused" if paused else (f"Game mode · {(m.get('game') or {}).get('label', 'on')}"
                                        if mode else "System healthy")
        c.create_text(34, 28, text=label, anchor="w", font=self.F["small"], fill=T["txt2"])

        pill_x = 34 + self.F["small"].measure(label) + 14
        pill_w = 0
        if mode:
            self._pill_at(c, pill_x, 28, "game mode", "violet")
        elif config.is_admin():
            pill_w = self._pill_at(c, pill_x, 28, "live · admin", "ok")
        else:
            pill_w = self._pill_at(c, pill_x, 28, "not elevated", "warn")
        if self._ui().get("unlimited_boost"):
            self._pill_at(c, pill_x + pill_w + 8, 28, "unlimited · 24/7", "violet")
        if self._job_title:
            phase = (time.time() * 1.6) % 1.0
            bar_w = max(120.0, w * 0.22)
            bx = (w + bar_w) * phase - bar_w
            c.create_rectangle(max(0.0, bx), 54, min(w, bx + bar_w), 56, fill=T["accent"],
                               outline="")

        # search box
        sw = min(430, max(220, int(w * 0.34)))
        sx = (w - sw) / 2
        rrect(c, sx, 12, sx + sw, 44, 10, "#101016", T["line"], 1)
        draw_icon(c, "search", sx + 17, 28, 14, T["dim"])
        c.create_text(sx + sw - 12, 28, text="Ctrl K", anchor="e", font=self.F["tiny"],
                      fill=T["dim"])
        if not self.search.get() and self.focus_get() is not self.search:
            c.create_text(sx + 32, 28, text="Search tweaks, tools and fixes…", anchor="w",
                          font=self.F["small"], fill=T["dim"])
        try:
            self.top.coords(self._search_win, sx + 30, 28)
            self.top.itemconfigure(self._search_win, width=max(80, sw - 76))
        except Exception:  # noqa: BLE001
            pass

        # live chips + actions
        x = w - 16
        x -= self._icon_btn(c, x, 28, "sliders", lambda: self.show("settings"))
        x -= self._icon_btn(c, x, 28, "bolt", self.action_boost)
        x -= 8
        self._chips = {}
        for key, text in (("temp", f"{(m.get('temp') or 0):.0f}°C"),
                          ("ram", f"ram {(m.get('ram') or {}).get('pct', 0):.0f}%"),
                          ("cpu", f"cpu {(m.get('cpu') or 0):.0f}%")):
            font = self.F["tiny"]
            tw = font.measure(text) + 16
            x -= tw
            rrect(c, x, 17, x + tw, 39, 11, T["card2"], T["line"], 1)
            self._chips[key] = c.create_text(x + tw / 2, 28, text=text, font=font, fill=T["mut"])

        for item in set(c.find_all()) - before:
            c.addtag_withtag("topdyn", item)

    def _pill_at(self, c, x, cy, text, kind):
        font = self.F["pill"]
        w = font.measure(text) + 18
        colors = {"violet": (mix(T["accent"], T["bg2"], .84), mix(T["accent"], T["bg2"], .55), T["violet_tx"]),
                  "ok": (mix(T["ok"], T["bg2"], .86), mix(T["ok"], T["bg2"], .68), T["ok_tx"]),
                  "warn": (mix(T["warn"], T["bg2"], .86), mix(T["warn"], T["bg2"], .68), T["warn_tx"])}
        bg, line, fg = colors.get(kind, (T["card2"], T["line2"], T["txt2"]))
        rrect(c, x, cy - 11, x + w, cy + 11, 11, bg, line, 1)
        c.create_text(x + w / 2, cy, text=text, font=font, fill=fg)
        return w

    def _icon_btn(self, c, right, cy, icon, cmd):
        tag = f"ib_{icon}_{right:.0f}"
        rrect(c, right - 32, cy - 16, right, cy + 16, 9, T["bg2"], "", 0, tags=(tag,))
        draw_icon(c, icon, right - 16, cy, 16, T["mut"], tags=(tag,))
        c.tag_bind(tag, "<Button-1>", lambda e: cmd())
        c.tag_bind(tag, "<Enter>", lambda e: c.itemconfigure(tag, fill=T["raise"]))
        c.tag_bind(tag, "<Leave>", lambda e: c.itemconfigure(tag, fill=T["bg2"]))
        return 40

    # ── scrolling / resizing ────────────────────────────────────────────
    def _on_wheel(self, event):
        try:
            widget = self.winfo_containing(event.x_root, event.y_root)
        except Exception:  # noqa: BLE001
            widget = None
        if widget is None:
            return
        if str(widget).startswith(str(self.cv)):
            self.cv.yview_scroll(int(-event.delta / 120) * 3, "units")

    def _on_resize(self, event):
        if abs(event.width - self._last_width) < 4:
            return
        self._last_width = event.width
        if hasattr(self, "_resize_job") and self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except Exception:  # noqa: BLE001
                pass
        self._resize_job = self.after(120, lambda: self.render())

    def _on_search(self, event=None):
        text = (self.search.get() or "").strip()
        self.query = text
        if not text:
            if self.view == "search":
                self.show("overview")
            else:
                self._draw_top()
            return
        self.view = "search"
        self.render(keep_scroll=False)
        self._draw_top()

    # ── navigation & rendering ──────────────────────────────────────────
    def show(self, vid: str):
        if vid == self.view:
            return
        self.view = vid
        if vid != "search":
            self.query = ""
            self.search.delete(0, "end")
        self.render(keep_scroll=False)
        self.cv.yview_moveto(0)

    def render(self, keep_scroll: bool = True):
        if not self.alive or self._rendering:
            return
        _shot_trace(f"render enter {self.view}")
        self._rendering = True
        try:
            try:
                pos = self.cv.yview()[0] if keep_scroll else 0.0
            except Exception:  # noqa: BLE001
                pos = 0.0
            self.snap = self._snapshot()
            self.insights = self._insights()
            width = max(760, self.cv.winfo_width() or (self.winfo_width() - 90))
            self.cv.delete("all")
            first_item = set(self.cv.find_all())
            p = P(self, self.cv, width)
            inner = min(1180, width - 48)
            p.x = (width - inner) / 2
            p.y = 22
            p.w = inner
            self._live_metrics = {}
            self._sphere = None
            self._render_view(p)
            for item in set(self.cv.find_all()) - first_item:
                self.cv.addtag_withtag("content", item)
            self._paint_backdrop(p, width, p.y + 70)
            self.cv.configure(scrollregion=(0, 0, width, p.y + 70))
            self._last_auto_render = time.time()
            self._animate_rise()
            self._sphere_gen = getattr(self, "_sphere_gen", 0) + 1
            reduced = bool((self._ui().get("ui") or {}).get("reduced_motion"))
            if self._sphere and self.view == "overview" and reduced:
                gen = self._sphere_gen
                self.after(120, lambda: self._sphere_tick(gen, once=True))
            elif self._sphere and self.view == "overview":
                gen = self._sphere_gen
                self.after(150, lambda: self._sphere_tick(gen))
            try:
                self.cv.yview_moveto(pos)
            except Exception:  # noqa: BLE001
                pass
        except Exception:
            if self.strict:
                raise
            import traceback

            self.cv.delete("all")
            tb = traceback.format_exc()
            self.cv.create_text(40, 40, text="This screen hit a problem", anchor="nw",
                                font=self.F["h1"], fill=T["bad"])
            self.cv.create_text(40, 80, text=tb[-1400:], anchor="nw", font=self.F["mono"],
                                fill=T["mut"], width=max(400, self.cv.winfo_width() - 80))
            self.cv.configure(scrollregion=(0, 0, self.cv.winfo_width(), 400))
        finally:
            self._rendering = False
        self._draw_rail()
        self._draw_top()
        _shot_trace(f"render leave {self.view}")

    def _render_view(self, p: P):
        vid = self.view
        if vid == "search":
            return self._v_search(p)
        if vid == "overview":
            return self._v_dashboard(p)
        if vid == "games":
            return self._v_games(p)
        if vid == "install":
            return self._v_install(p)
        if vid == "settings":
            return self._v_settings(p)
        if vid == "logs":
            return self._v_logs(p)
        sec = next((s for s in config_sections() if s["id"] == vid), None)
        if sec:
            return self._v_section(p, sec)
        return self._v_dashboard(p)

    # ── backdrop: obsidian depth + film grain ───────────────────────────
    def _paint_backdrop(self, p: P, width: float, height: float):
        c = p.c
        c.create_rectangle(0, 0, width, height, fill=T["bg"], outline="", tags=("backdrop",))
        for i in range(11, 0, -1):  # violet ambient light, top-right
            r = i * 74
            c.create_oval(width - 300 - r, -150 - r, width - 300 + r, -150 + r,
                          fill=mix(T["bg"], T["accent"], 0.006 + 0.06 * (1 - i / 11) ** 2),
                          outline="", tags=("backdrop",))
        for i in range(7, 0, -1):  # cyan ambient light, mid-left
            r = i * 66
            c.create_oval(150 - r, 560 - r, 150 + r, 560 + r,
                          fill=mix(T["bg"], T["accent2"], 0.004 + 0.034 * (1 - i / 7) ** 2),
                          outline="", tags=("backdrop",))
        rnd = random.Random(20261228)
        span = int(min(height, 1500))
        count = min(420, max(200, int(width * span / 5200)))
        for _ in range(count):
            gx, gy = rnd.randrange(0, int(width)), rnd.randrange(0, max(2, span))
            tone = rnd.random()
            col = mix(T["bg"], "#ffffff", 0.05) if tone > 0.42 else mix(T["bg"], "#000000", 0.4)
            c.create_rectangle(gx, gy, gx + 1, gy + 1, fill=col, outline="", tags=("backdrop",))
        c.tag_lower("backdrop")

    def _animate_rise(self):
        """80 ms rise-in: content slides up while the shell stays put."""
        if not self.alive:
            return
        try:
            self.cv.move("content", 0, 12)
        except tk.TclError:
            return

        def step(i=0):
            if not self.alive or i >= 6:
                return
            try:
                self.cv.move("content", 0, -2)
            except tk.TclError:
                return
            self.after(16, lambda: step(i + 1))

        step()

    # ── 3D dotted sphere + equalizer ────────────────────────────────────
    def _build_sphere(self, p: P, cx: float, cy: float, radius: float) -> dict:
        c = p.c
        dots = []
        rings = 22
        for i in range(rings):
            lat = -math.pi / 2 + math.pi * (i + 0.5) / rings
            y = math.sin(lat)
            r = math.cos(lat)
            count = max(4, int(round(7 * r)) + 3)
            for j in range(count):
                lon = 2 * math.pi * j / count + (i % 2) * 0.5
                dots.append((r * math.cos(lon), y, r * math.sin(lon),
                             c.create_oval(0, 0, 0, 0, fill=T["accent"], outline="")))
        eq = [c.create_line(0, 0, 0, 0, fill=T["accent"], width=2, state="hidden")
              for _ in range(30)]
        badges = []
        for i, label in enumerate(("CPU", "RAM", "GPU", "PING")):
            badges.append({
                "oval": c.create_oval(0, 0, 0, 0, fill=T["glass_hi"], outline=T["edge"]),
                "text": c.create_text(0, 0, text=label, font=p.F["tiny"], fill=T["mut"]),
                "phase": i * math.pi / 2, "label": label,
            })
        core = c.create_oval(cx - radius * .36, cy - radius * .36, cx + radius * .36,
                             cy + radius * .36, fill=mix(T["accent"], T["card"], 0.22),
                             outline=mix(T["violet_tx"], T["card"], 0.4))
        palette = [mix(mix(T["bg"], T["accent"], 0.18), lighten(T["accent"], .45), i / 7.0)
                   for i in range(8)]
        return {"dots": dots, "eq": eq, "badges": badges, "core": core, "palette": palette,
                "cx": cx, "cy": cy, "r": radius, "a": 0.0, "frame": 0}

    def _sphere_tick(self, gen: int, once: bool = False):
        sp = getattr(self, "_sphere", None)
        if not self.alive or not sp or gen != getattr(self, "_sphere_gen", 0):
            return
        c = self.cv
        sp["a"] += 0.050  # 1.5x speed
        sp["frame"] += 1
        frame = sp["frame"]
        ca, sa = math.cos(sp["a"]), math.sin(sp["a"])
        tilt = 0.44
        ct, st = math.cos(tilt), math.sin(tilt)
        R, cx, cy = sp["r"], sp["cx"], sp["cy"]
        recolor = frame % 3 == 0
        try:
            for x, y, z, item in sp["dots"]:
                rx = x * ca - z * sa
                rz = x * sa + z * ca
                ry = y * ct - rz * st
                rz2 = y * st + rz * ct
                persp = 1.0 / (1.45 + rz2 * 0.45)
                px, py = cx + rx * R * persp * 1.9, cy + ry * R * persp * 1.9
                size = max(0.8, 2.0 * persp * 1.15)
                c.coords(item, px - size, py - size, px + size, py + size)
                if recolor:
                    idx = int(((rz2 + 1) / 2) * 7)
                    c.itemconfigure(item, fill=sp["palette"][idx if idx < 8 else 7])
            boosting = bool(self._ui().get("unlimited_boost")) or bool(self._job_title)
            now = time.time()
            rays = sp["eq"]
            for i, item in enumerate(rays):
                if not boosting:
                    c.itemconfigure(item, state="hidden")
                    continue
                ang = i * (2 * math.pi / len(rays))
                inner = R + 16
                height = 5 + 17 * abs(math.sin(now * 2.4 + i * 0.55))
                x1, y1 = cx + math.cos(ang) * inner, cy + math.sin(ang) * inner
                x2, y2 = cx + math.cos(ang) * (inner + height), cy + math.sin(ang) * (inner + height)
                c.coords(item, x1, y1, x2, y2)
                if frame % 3 == 0:
                    c.itemconfigure(item, state="normal",
                                    fill=mix(T["accent"], T["accent2"], (i % 10) / 10))
            if frame % 3 == 0:
                snap = self.snap or {}
                values = {"CPU": f"{float(snap.get('cpu') or 0):.0f}%",
                          "RAM": f"{float((snap.get('ram') or {}).get('pct') or 0):.0f}%",
                          "GPU": f"{float((snap.get('gpu') or {}).get('util') or 0):.0f}%",
                          "PING": f"{float(snap.get('timer_ms') or 15.6):.1f}ms"}
                for badge in sp["badges"]:
                    ang = sp["a"] * 0.55 + badge["phase"]
                    bx = cx + math.cos(ang) * (R + 46)
                    by = cy + math.sin(ang) * (R + 46) * 0.86
                    c.coords(badge["oval"], bx - 25, by - 9, bx + 25, by + 9)
                    c.coords(badge["text"], bx, by)
                    c.itemconfigure(badge["text"],
                                    text=f"{badge['label']} {values.get(badge['label'], '')}")
            if boosting and frame % 4 == 0:
                c.coords(sp["core"], cx - R * .30, cy - R * .30, cx + R * .30, cy + R * .30)
            elif not boosting and frame % 4 == 0:
                c.coords(sp["core"], cx - R * .36, cy - R * .36, cx + R * .36, cy + R * .36)
        except tk.TclError:
            return
        if not once:
            self.after(50, lambda: self._sphere_tick(gen))

    # ── shared pieces ───────────────────────────────────────────────────
    def _section_label(self, p: P, text: str):
        p.text(p.x, p.y, text.upper(), "label", T["dim"])
        p.y += 26

    def _view_head(self, p: P, title: str, sub: str, buttons=()):
        x, y, w = p.x, p.y, p.w
        p.text(x, y, title, "h1", T["txt"])
        p.text(x, y + 26, sub, "small", T["mut"], width=max(220, w - 300))
        bx = x + w
        for label, kind, cmd, icon in reversed(list(buttons)):
            font = p.F["btn"]
            bw = font.measure(label) + 26 + (18 if icon else 0)
            bx -= bw
            p.button(bx, y + 2, label, cmd, kind, w=bw, h=32, icon=icon)
            bx -= 8
        p.y = y + 58

    def _eyebrow(self, p: P, x, y, text, icon):
        font = p.F["pill"]
        w = font.measure(text.upper()) + 34
        rrect(p.c, x, y, x + w, y + 24, 12, mix(T["accent"], T["card"], 0.87),
              mix(T["accent"], T["card"], 0.62), 1)
        draw_icon(p.c, icon, x + 14, y + 12, 12, T["violet_tx"])
        p.c.create_text(x + 24, y + 12, text=text.upper(), anchor="w", font=font,
                        fill=T["violet_tx"])

    def _clip_outside(self, p: P, x, y, w, h):
        """Paints page background around a card so the halo overdraw is clipped."""
        c = p.c
        cw = max(p.w + 2 * p.x, self.cv.winfo_width(), 800)
        c.create_rectangle(0, 0, cw, y, fill=T["bg"], outline="")
        c.create_rectangle(0, y + h, cw, y + h + 2400, fill=T["bg"], outline="")
        c.create_rectangle(0, y, x, y + h, fill=T["bg"], outline="")
        c.create_rectangle(x + w, y, cw + 40, y + h, fill=T["bg"], outline="")

    # ── hero: 3D dotted sphere + unlimited booster ──────────────────────
    def _hero(self, p: P, x, y, w, h):
        p.card(x, y, w, h, 20, T["card"], T["line"], glow=mix(T["accent"], T["bg"], 0.6))
        if w > 820:  # the sphere needs room; below that the copy owns the card
            ocx, ocy, radius = x + w - 158, y + 124, 86
            for i in range(24, 0, -1):  # inner halo
                r = i * 7.4
                p.c.create_oval(ocx - r, ocy - r, ocx + r, ocy + r, outline="",
                                fill=mix(T["card"], T["accent"], 0.008 + 0.10 * (1 - i / 24) ** 2))
            for r, colour in ((radius + 44, mix(T["accent"], T["card"], .82)),
                              (radius + 28, mix(T["accent2"], T["card"], .90))):
                p.c.create_oval(ocx - r, ocy - r, ocx + r, ocy + r, outline=colour, width=1)
            self._sphere = self._build_sphere(p, ocx, ocy, radius)
            self._clip_outside(p, x, y, w, h)
            p.c.create_oval(ocx - radius - 7, ocy - radius - 7, ocx + radius + 7,
                            ocy + radius + 7, outline=mix(T["violet_tx"], T["card"], .62),
                            dash=(2, 6))
            draw_icon(p.c, "bolt", ocx, ocy, 24, "#ffffff", width=2.4, shadow=True)
            self._unlimited_button(p, ocx - 128, y + h - 60, 256, 40)

        px = x + 28
        self._eyebrow(p, px, y + 24, "One-click engine", "sparkles")
        p.text(px, y + 58, "Let Zyoon take care of everything.", "hero", T["txt"],
               width=min(440, w * 0.60))
        p.text(px, y + 108,
               "RAM, thermals, background apps, GPU scheduling and network — all watched 24/7 "
               "from the tray. Games get the machine automatically; everything else steps aside.",
               "small", T["mut"], width=min(430, w * 0.55))

        by = y + h - 122
        bx = px
        bx += p.button(bx, by, "Boost now", self.action_boost, "primary", h=40,
                       font="btn_lg", icon="bolt") + 10
        bx += p.button(bx, by, "Analyze my PC", self.action_analyze, "default", h=40,
                       font="btn_lg", icon="gauge") + 10
        p.button(bx, by, "Automation", lambda: self.show("daemon"), "ghost", h=40,
                 font="btn_lg", icon="rocket")

        ty = y + h - 42
        tx = px
        for icon, label in (("shield", "Restore point first"),
                            ("history", "Every tweak revertible"),
                            ("eye", "Full action log")):
            draw_icon(p.c, icon, tx + 6, ty + 7, 13, T["mut"], shadow=True)
            p.c.create_text(tx + 18, ty + 7, text=label, anchor="w", font=p.F["tiny"],
                            fill=T["dim"])
            tx += 18 + p.F["tiny"].measure(label) + 18

    def _unlimited_button(self, p: P, x, y, w, h):
        """The 24/7 booster switch — glowing when armed, never times out."""
        active = bool(self._ui().get("unlimited_boost"))
        c = p.c
        if active:
            fill = mix(T["ok"], T["card"], .80)
            edge = mix(T["ok"], T["card"], .52)
            fg = "#eafff5"
            text = "UNLIMITED BOOST ACTIVE  •  24/7"
            glow = mix(T["ok"], T["card"], .62)
        else:
            fill = mix(T["accent"], "#0b0716", 0.12)
            edge = lighten(T["accent"], .28)
            fg = "#ffffff"
            text = "ACTIVATE UNLIMITED BOOST"
            glow = mix(T["accent"], T["card"], .5)
        tag = p.tag("unl")
        rrect(c, x - 2, y - 2, x + w + 2, y + h + 2, 13, "", glow, 1, tags=(tag,))
        body = rrect(c, x, y, x + w, y + h, 12, fill, edge, 1, tags=(tag,))
        c.create_line(x + 20, y + 2, x + w - 20, y + 2, fill=lighten(fill, .30), tags=(tag,))
        if active:
            c.create_oval(x + 15, y + h / 2 - 3.5, x + 22, y + h / 2 + 3.5, fill="#ffffff",
                          outline="", tags=(tag,))
            icon_x = x + 36
        else:
            icon_x = x + 26
        draw_icon(c, "bolt", icon_x, y + h / 2, 13, fg, tags=(tag,), shadow=True)
        c.create_text(icon_x + 12, y + h / 2, text=text, anchor="w", font=p.F["btn"], fill=fg,
                      tags=(tag,))
        if p.app.alive:
            c.tag_bind(tag, "<Button-1>", lambda e: self.toggle_unlimited())
            c.tag_bind(tag, "<Enter>", lambda e: c.itemconfigure(body,
                                                                fill=lighten(fill, .08)))
            c.tag_bind(tag, "<Leave>", lambda e: c.itemconfigure(body, fill=fill))

    # ── metric cards ────────────────────────────────────────────────────
    def _metric_card(self, p: P, x, y, w, h, key, label, color, unit, foot, value, pct):
        p.card(x, y, w, h, 16, T["card"], T["line"])
        p.text(x + 16, y + 14, label.upper(), "label", T["dim"])
        val_txt = f"{value:.0f}" if isinstance(value, (int, float)) else "—"
        val_id = p.text(x + 16, y + 28, val_txt, "metric", T["txt"])
        unit_id = p.text(x + 16 + p.F["metric"].measure(val_txt) + 3, y + 41, unit, "small", T["mut"])
        spark_values = ((self.snap or {}).get("history") or {}).get(key) or []
        spark_id = p.spark(x + 16, y + h - 44, w - 32, 28, spark_values, color)
        p.text(x + 16, y + h - 14, foot, "tiny", T["dim"], width=w - 32)
        self._live_metrics[key] = {
            "p": p, "value": val_id, "unit": unit_id, "x": x + 16, "y": y + 41,
            "spark": spark_id, "sx": x + 16, "sy": y + h - 44, "sw": w - 32, "sh": 28,
            "color": color, "gauge": None, "unit_label": unit,
            "scale": 100.0 if key != "temp" else float((self._ui().get("thermal_limit") or 82)),
        }
        g = p.gauge(x + w - 40, y + 44, 21, pct, color, f"{pct * 100:.0f}%")
        self._live_metrics[key]["gauge"] = g

    def _update_metrics(self):
        if not self._live_metrics:
            return
        m = self.snap or {}
        ram = m.get("ram") or {}
        gpu = m.get("gpu") or {}
        values = {"cpu": float(m.get("cpu") or 0), "ram": float(ram.get("pct") or 0),
                  "gpu": float(gpu.get("util") or 0), "temp": float(m.get("temp") or 0)}
        for key, ref in list(self._live_metrics.items()):
            v = values.get(key, 0.0)
            try:
                txt = f"{v:.0f}"
                self.cv.itemconfigure(ref["value"], text=txt)
                self.cv.coords(ref["unit"], ref["x"] + self.F["metric"].measure(txt) + 3, ref["y"])
                hist = (m.get("history") or {}).get(key) or []
                if ref.get("spark"):
                    self.cv.delete(ref["spark"])
                ref["spark"] = self._spark(ref["p"], ref["sx"], ref["sy"], ref["sw"], ref["sh"],
                                           hist, ref["color"])
                if ref.get("gauge"):
                    arc, label = ref["gauge"]
                    frac = v / ref.get("scale", 100.0)
                    if arc:
                        self.cv.itemconfigure(arc, extent=-359.9 * max(0.0, min(1.0, frac)))
                    self.cv.itemconfigure(label, text=f"{v:.0f}%")
            except Exception:  # noqa: BLE001
                self._live_metrics.pop(key, None)

    @staticmethod
    def _spark(p: P, x, y, w, h, values, color):
        return p.spark(x, y, w, h, values, color)

    # ── dashboard cards ─────────────────────────────────────────────────
    def _live_status(self, p: P, x, y, w) -> float:
        s = self._ui()
        m = self.snap or {}
        game = m.get("game") or {}
        rows = [
            ("Unlimited boost", "ACTIVE · 24/7 · no auto-off" if self._ui().get("unlimited_boost")
             else "Off", bool(self._ui().get("unlimited_boost"))),
            ("Game mode", (game.get("label") or game.get("exe") or "On") if m.get("game_mode") else "Standby",
             bool(m.get("game_mode"))),
            ("RAM guard", f"Armed · trims above {s.get('ram_threshold', 90)}%" if s.get("ram_guard") else "Off",
             bool(s.get("ram_guard"))),
            ("Game detector", "Scanning every 2 s" if s.get("game_detector") else "Off",
             bool(s.get("game_detector"))),
            ("EcoQoS throttler", f"{m.get('throttled', 0)} idle app(s) throttled" if s.get("ecoqos") else "Off",
             bool(s.get("ecoqos"))),
            ("Thermal guard", f"Balances at {s.get('thermal_limit', 82)}°C" if s.get("thermal_balancer") else "Off",
             bool(s.get("thermal_balancer"))),
            ("Timer resolution", f"{m.get('timer_ms', 15.6)} ms locked" if m.get("timer_locked")
             else f"{m.get('timer_ms', 15.6)} ms default", bool(m.get("timer_locked"))),
            ("Auto-start", "Silent scheduled task" if s.get("autostart") else "Not registered",
             bool(s.get("autostart"))),
            ("Tray daemon", f"Running · {m.get('uptime', 0)}s uptime" if s.get("tray_daemon") else "Off",
             bool(s.get("tray_daemon"))),
        ]
        h = 50 + len(rows) * 29 + 8
        p.card(x, y, w, h, 16, T["card"], T["line"])
        p.icon("gauge", x + 22, y + 22, 15, T["mut"])
        p.text(x + 36, y + 14, "Live status", "title", T["txt"])
        ry = y + 46
        for label, value, ok in rows:
            p.text(x + 16, ry, label, "small", T["txt2"])
            p.text(x + w - 16, ry, value, "tiny", T["ok_tx"] if ok else T["dim"], anchor="ne")
            ry += 29
        return h

    def _insight_action(self, action):
        table = {
            "autostart": ("Register", lambda: self.toggle_setting("autostart")),
            "timer": ("Lock timer", lambda: self.toggle_setting("timer_lock")),
            "apply_core": ("Apply core four", self.action_quick_apply),
            "enable_ram_guard": ("Arm guard", lambda: self.toggle_setting("ram_guard")),
            "cleaner": ("Open cleaner", lambda: self.show("cleaner")),
            "restore_point": ("Create", self.action_restore_point),
        }
        return table.get(action, (None, None))

    def _notices(self, p: P, x, y, w) -> float:
        items = (self.insights or [])[:3]
        inner = w - 32
        blocks = []
        for it in items:
            th = p.text_h(it.get("text", ""), "tiny", inner)
            label, _ = self._insight_action(it.get("action"))
            blocks.append(22 + th + (33 if label else 0) + 12)
        h = 50 + (sum(blocks) if blocks else 34) + 8
        p.card(x, y, w, h, 16, T["card"], T["line"])
        p.icon("sparkles", x + 22, y + 22, 15, T["mut"])
        p.text(x + 36, y + 14, "What Zyoon noticed", "title", T["txt"])
        ry = y + 46
        if not blocks:
            p.text(x + 16, ry, "Nothing needs your attention.", "small", T["dim"])
            return h
        for it, block in zip(items, blocks):
            level = it.get("level")
            col = T["warn"] if level == "warn" else (T["bad"] if level == "error" else T["accent2"])
            p.c.create_oval(x + 17, ry + 4, x + 24, ry + 11, fill=col, outline="")
            p.text(x + 32, ry, it.get("title", ""), "small", T["txt"], width=inner - 16)
            p.text(x + 16, ry + 21, it.get("text", ""), "tiny", T["mut"], width=inner)
            label, cmd = self._insight_action(it.get("action"))
            if label and cmd:
                bw = p.F["btn_sm"].measure(label) + 22
                p.button(x + 16, ry + 24 + p.text_h(it.get("text", ""), "tiny", inner), label, cmd,
                         "default", w=bw, h=27, font="btn_sm")
            ry += block
        return h

    def _machine(self, p: P, x, y, w) -> float:
        sysinfo_ = self.sysinfo or {}
        applied = len(self._applied())
        stats = store.STORE.data.get("stats") or {}
        freed = stats.get("ram_freed_mb") or 0
        rows = [
            ("Host", f"{sysinfo_.get('host', '—')} · {sysinfo_.get('user', '—')}"),
            ("OS", f"{sysinfo_.get('os', '—')}"),
            ("CPU", f"{sysinfo_.get('cpu', '—')}"),
            ("GPU", f"{sysinfo_.get('gpu', '—')}"),
            ("Memory", f"{sysinfo_.get('ram_gb', '—')} GB"),
            ("Disk C:", f"{self.disk.get('free_gb', '—')} GB free" if self.disk else "—"),
            ("Tweaks applied", f"{applied} of {len(catalog.FEATURES)}"),
            ("RAM reclaimed", f"{freed / 1024:.2f} GB" if freed > 1024 else f"{freed:.0f} MB"),
            ("Mode", "Live · elevated" if config.is_admin() else "Live · not elevated"),
        ]
        heights = [12 + p.text_h(str(v)[:60], "small", w - 32) + 6 for _, v in rows]
        h = 48 + sum(heights) + 12 + 44
        p.card(x, y, w, h, 16, T["card"], T["line"])
        p.icon("cpu", x + 22, y + 22, 15, T["mut"])
        p.text(x + 36, y + 14, "This machine", "title", T["txt"])
        ry = y + 44
        for (label, value), row_h in zip(rows, heights):
            p.text(x + 16, ry, label, "tiny", T["dim"])
            p.text(x + 16, ry + 11, str(value)[:60], "small", T["txt2"], width=w - 32)
            ry += row_h
        p.hr(x + 16, ry + 2, w - 32)
        bw = (w - 32 - 8) / 2
        p.button(x + 16, ry + 14, "Compatibility", lambda: self._run_tool_by("safe_checks", "compat"),
                 "default", w=bw, h=27, font="btn_sm")
        p.button(x + 16 + bw + 8, ry + 14, "Restore point",
                 lambda: self._run_tool_by("safe_restore", "restore"), "default", w=bw, h=27,
                 font="btn_sm")
        return h

    def _recent(self, p: P):
        entries = list(reversed(logbus.tail(6)))
        h = 46 + len(entries) * 24 + 40
        p.card(p.x, p.y, p.w, h, 16, T["card"], T["line"])
        p.text(p.x + 16, p.y + 14, "Recent activity", "title", T["txt"])
        ry = p.y + 42
        for e in entries:
            colours = {"ok": T["ok_tx"], "warn": T["warn_tx"], "error": T["bad_tx"]}
            p.text(p.x + 16, ry, str(e.get("time", "")), "mono", T["dim"])
            p.text(p.x + 76, ry, str(e.get("msg", ""))[:110], "tiny",
                   colours.get(str(e.get("level")), T["txt2"]))
            ry += 24
        if not entries:
            p.text(p.x + 16, ry, "Nothing has happened yet.", "small", T["dim"])
        p.button(p.x + 16, p.y + h - 34, "Open full log", lambda: self.show("logs"), "ghost",
                 h=27, font="btn_sm", icon="arrow")
        p.y += h + 16

    # ── feature cards ───────────────────────────────────────────────────
    def _feature_card(self, p: P, x, y, w, f: dict) -> float:
        kind = f.get("kind")
        on = self._is_on(f)
        has_switch = f.get("kind") == "setting" and f.get("setting")
        inner = w - (108 if has_switch else 62)
        title_h = p.text_h(f.get("title", ""), "feat", inner)
        desc_h = p.text_h(f.get("desc", ""), "tiny", inner)
        badges = []
        if f.get("impact") == "High":
            badges.append(("high impact", "violet"))
        if f.get("restart"):
            badges.append(("reboot", "warn"))
        if f.get("danger"):
            badges.append(("caution", "bad"))
        if f.get("depth"):
            badges.append((f"{str(f['depth']).lower()} fix", ""))
        h = 14 + title_h + 6 + desc_h + 10 + (24 if badges else 0) + 10 + 27 + 14

        p.card(x, y, w, h, 16,
               mix(T["accent"], T["card"], 0.94) if on else T["card"], T["line"])
        # number chip
        num = str(f.get("num", "")).zfill(2)
        rrect(p.c, x + 16, y + 15, x + 16 + 22, y + 31, 6, "", T["line"], 1)
        p.c.create_text(x + 27, y + 23, text=num, font=p.F["mono"], fill=T["dim"])
        tx = x + 46
        p.text(tx, y + 14, f.get("title", ""), "feat", T["txt"], width=inner)

        if kind == "setting" and f.get("setting"):
            p.switch(x + w - 54, y + 16, on, lambda k=f["setting"]: self.toggle_setting(k))

        dy = y + 20 + title_h
        p.text(tx, dy, f.get("desc", ""), "tiny", T["mut"], width=inner)
        by = dy + desc_h + 10
        bx = tx
        for label, kindb in badges:
            bx += p.pill(bx, by, label, kindb) + 6

        # footer
        fy = y + h - 27 - 12
        status = ("on" if on else "off") if kind == "setting" else ("active" if on else "not applied")
        if kind == "tool":
            last = store.STORE.data.get("last_run", {}).get(f["id"])
            status = "ran" if last else "ready"
        p.pill(x + 16, fy + 2, status, "ok" if on or status == "ran" else "", font="pill")

        buttons = []
        if kind == "tool":
            buttons.append((f.get("default_action") or "Run", "primary",
                            lambda fid=f["id"]: self.run_feature_tool(fid), "bolt"))
        elif kind == "tweak":
            if on:
                buttons.append(("Revert", "default", lambda ff=f: self.revert_feature(ff), "refresh"))
            else:
                buttons.append(("Apply", "primary", lambda ff=f: self.apply_feature(ff), "bolt"))
        if f.get("action"):
            act = f["action"]
            buttons.append((act.get("label", "Run"), "ghost",
                            lambda a=act: self._run_tool_by(a.get("id", "")), None))
        buttons.append(("Details", "ghost", lambda ff=f: self.show_details(ff), None))

        bx = x + w - 16
        for label, kindb, cmd, icon in reversed(buttons):
            font = p.F["btn_sm"]
            bw = font.measure(label) + 22 + (16 if icon else 0)
            bx -= bw
            p.button(bx, fy, label, cmd, kindb, w=bw, h=27, font="btn_sm", icon=icon)
            bx -= 6
        return h

    def _feature_grid(self, p: P, feats, cols: int = 2):
        gap = 12
        cw = (p.w - gap * (cols - 1)) / cols
        row: list = []
        for f in feats:
            row.append(f)
            if len(row) == cols:
                hs = [self._feature_card(p, p.x + i * (cw + gap), p.y, cw, ff)
                      for i, ff in enumerate(row)]
                p.y += max(hs) + gap
                row = []
        if row:
            hs = [self._feature_card(p, p.x + i * (cw + gap), p.y, cw, ff)
                  for i, ff in enumerate(row)]
            p.y += max(hs) + gap

    # ── views ───────────────────────────────────────────────────────────
    def _v_dashboard(self, p: P):
        s = self._ui()
        m = self.snap or {}
        ram = m.get("ram") or {}
        gpu = m.get("gpu") or {}
        x, w = p.x, p.w

        self._hero(p, x, p.y, w, 320)
        p.y += 320 + 14

        gap = 12
        cw = (w - 3 * gap) / 4
        used = (ram.get("used_mb") or 0) / 1024
        total = (ram.get("total_mb") or 0) / 1024
        metrics = [
            ("cpu", "Processor", T["accent"], "%", f"{self.sysinfo.get('cores', '—')} threads",
             float(m.get("cpu") or 0)),
            ("ram", "Memory", T["accent2"], "%", f"{used:.1f} of {total:.0f} GB",
             float(ram.get("pct") or 0)),
            ("gpu", "Graphics", T["accent3"], "%", str(gpu.get("name") or "GPU")[:24],
             float(gpu.get("util") or 0)),
            ("temp", "Thermals", T["warn"], "°C",
             f"limit {s.get('thermal_limit', 82)}°C" if s.get("thermal_balancer") else "monitor off",
             float(m.get("temp") or 0)),
        ]
        limit = float(s.get("thermal_limit", 82) or 82)
        for i, (key, label, colour, unit, foot, value) in enumerate(metrics):
            pct = value / limit if key == "temp" else value / 100.0
            self._metric_card(p, x + i * (cw + gap), p.y, cw, 138, key, label, colour, unit, foot,
                              value, pct)
        p.y += 138 + 14

        col_w = (w - 24) / 3
        top_y = p.y
        h1 = self._live_status(p, x, top_y, col_w)
        h2 = self._notices(p, x + col_w + 12, top_y, col_w)
        h3 = self._machine(p, x + (col_w + 12) * 2, top_y, col_w)
        p.y = top_y + max(h1, h2, h3) + 18

        self._section_label(p, "Biggest wins for this PC")
        quick = [f for f in catalog.FEATURES if f.get("quick")][:6]
        self._feature_grid(p, quick)
        p.y += 4
        self._section_label(p, "Recent activity")
        self._recent(p)

    def _v_section(self, p: P, sec: dict):
        feats = [f for f in catalog.FEATURES if f.get("section") == sec["id"]]
        active = sum(1 for f in feats if self._is_on(f))
        buttons = []
        if any(f.get("kind") in ("tweak", "setting") for f in feats):
            buttons.append(("Apply recommended", "primary",
                            lambda sid=sec["id"]: self.action_apply_section(sid), "bolt"))
        self._view_head(p, sec.get("title", ""),
                        f"{sec.get('sub', '')} · {active} of {len(feats)} active", buttons)
        p.y += 6
        self._feature_grid(p, feats)
        p.y += 8

    def _load_games(self):
        """Launcher scan runs in the background — it can be slow on big drives."""
        if self._games_loading or self._games_loaded:
            return
        self._games_loading = True

        def work():
            try:
                found = self._games()
            except Exception:  # noqa: BLE001
                found = []
            self.games_list = found
            self._games_loaded = True
            self._games_loading = False
            self.events.put(("rerender",))

        threading.Thread(target=work, name="zyoon-games", daemon=True).start()

    def _v_games(self, p: P):
        m = self.snap or {}
        self._load_games()
        game = m.get("game") or {}
        self._view_head(p, "Games", "Detect titles, switch profiles, keep the frame rate honest.",
                        [("Scan now", "default", lambda: self._run_tool_by("detect", "game"), "search")])
        col = (p.w - 12) / 2
        y0 = p.y
        h = 196
        p.card(p.x, y0, col, h, 16, T["card"], T["line"])
        p.icon("play", p.x + 22, y0 + 22, 15, T["mut"])
        p.text(p.x + 36, y0 + 14, "Game mode", "title", T["txt"])
        p.text(p.x + 16, y0 + 44, "Active" if m.get("game_mode") else "Standby", "hero",
               T["accent2"] if m.get("game_mode") else T["txt2"])
        p.text(p.x + 16, y0 + 80, game.get("label") or game.get("exe") or "No game detected",
               "small", T["mut"], width=col - 32)
        p.text(p.x + 16, y0 + 100,
               f"{m.get('paused_services', 0)} services paused · {m.get('freed_mb', 0)} MB freed",
               "tiny", T["dim"])
        bw = (col - 40) / 2
        p.button(p.x + 16, y0 + 130, "Leave game mode" if m.get("game_mode") else "Enter game mode",
                 self.action_game_mode, "primary" if not m.get("game_mode") else "default",
                 w=bw, h=32)
        p.button(p.x + 24 + bw, y0 + 130, "Boost now", self.action_boost, "default", w=bw, h=32)

        titles = self.games_list
        h2 = 50 + max(1, len(titles)) * 30 + 16
        p.card(p.x + col + 12, y0, col, max(h, h2), 16, T["card"], T["line"])
        p.icon("layers", p.x + col + 34, y0 + 22, 15, T["mut"])
        p.text(p.x + col + 48, y0 + 14, "Detected titles", "title", T["txt"])
        ry = y0 + 46
        for item in titles[:8]:
            name = item.get("name") if isinstance(item, dict) else str(item)
            p.c.create_oval(p.x + col + 30, ry + 4, p.x + col + 36, ry + 10, fill=T["ok"], outline="")
            p.text(p.x + col + 44, ry, str(name)[:34], "small", T["txt2"])
            ry += 30
        if not titles:
            p.text(p.x + col + 28, ry, "No launcher titles found on this PC.", "tiny", T["dim"])
            p.button(p.x + col + 28, ry + 24, "Scan for games",
                     lambda: self._run_tool_by("detect", "game"), "default", h=28, font="btn_sm",
                     icon="search")
        p.y = y0 + max(h, h2) + 18

        self._section_label(p, "Game mode tweaks")
        game_feats = [f for f in catalog.FEATURES
                      if "game" in (f.get("tags") or []) or "game" in f["id"]][:6]
        self._feature_grid(p, game_feats or [f for f in catalog.FEATURES if f.get("quick")][:4])

    def _v_install(self, p: P):
        info = installer.summary()
        self._view_head(p, "Install", "Put Zyoon on this PC, repair the shortcuts, or take it away again.")
        col = (p.w - 12) / 2
        y0 = p.y
        h = 214
        p.card(p.x, y0, col, h, 16, T["card"], T["line"])
        p.icon("install", p.x + 22, y0 + 22, 15, T["mut"])
        p.text(p.x + 36, y0 + 14, "Installation", "title", T["txt"])
        p.pill(p.x + col - 96, y0 + 14, "installed" if info.get("installed") else "portable",
               "ok" if info.get("installed") else "")
        p.text(p.x + 16, y0 + 48, info.get("root", ""), "tiny", T["mut"], width=col - 32)
        running = info.get("running_from_install")
        p.text(p.x + 16, y0 + 70,
               "Running from the install folder." if running else "Running as a portable copy.",
               "small", T["txt2"])
        bw = (col - 40) / 2
        p.button(p.x + 16, y0 + 100, "Install on this PC", self.do_install, "primary", w=col - 32, h=34)
        p.button(p.x + 16, y0 + 142, "Repair shortcuts", self.do_repair, "default", w=bw, h=32)
        p.button(p.x + 24 + bw, y0 + 142, "Uninstall", self.do_uninstall, "danger", w=bw, h=32)

        p.card(p.x + col + 12, y0, col, h, 16, T["card"], T["line"])
        p.icon("power", p.x + col + 34, y0 + 22, 15, T["mut"])
        p.text(p.x + col + 48, y0 + 14, "Start with Windows", "title", T["txt"])
        on = bool(self._ui().get("autostart"))
        p.switch(p.x + col * 2 - 42, y0 + 14, on, lambda: self.toggle_setting("autostart"))
        p.text(p.x + col + 28, y0 + 48,
               "A silent Task Scheduler entry with highest privileges — the guards start from boot "
               "with no UAC prompt.", "tiny", T["mut"], width=col - 56)
        p.text(p.x + col + 28, y0 + 96, "Data folder", "tiny", T["dim"])
        p.text(p.x + col + 28, y0 + 108, config.DATA_DIR, "small", T["txt2"], width=col - 56)
        p.button(p.x + col + 28, y0 + 140, "Open folder", lambda: self.open_folder(config.DATA_DIR),
                 "default", w=120, h=30, font="btn_sm", icon="arrow")
        p.button(p.x + col + 156, y0 + 140, "Open log", lambda: self.show("logs"), "ghost",
                 w=110, h=30, font="btn_sm")
        p.y = y0 + h + 18

        self._section_label(p, "Setup steps")
        for i, (title, text) in enumerate((
                ("1 · Install", "Copies Zyoon into %LOCALAPPDATA%\\Programs\\Zyoon and adds the "
                 "uninstall entry, so it appears in Apps & features."),
                ("2 · Shortcuts", "Desktop and Start Menu shortcuts are created through WScript.Shell — "
                 "no administrator rights needed."),
                ("3 · Auto-start", "Optional silent task runs at logon with highest privileges, so the "
                 "guards work without a UAC click."))):
            p.card(p.x, p.y, p.w, 74, 14, T["card"], T["line"])
            p.text(p.x + 16, p.y + 14, title, "title", T["txt"])
            p.text(p.x + 16, p.y + 36, text, "tiny", T["mut"], width=p.w - 32)
            p.y += 82
        p.y += 6

    def _v_settings(self, p: P):
        self._view_head(p, "Settings", "Thresholds, guards and behaviour. Saved the moment you flip them.")
        col = (p.w - 12) / 2
        y0 = p.y
        # guards
        h = 50 + len(GUARDS) * 40 + 12
        p.card(p.x, y0, col, h, 16, T["card"], T["line"])
        p.icon("shield", p.x + 22, y0 + 22, 15, T["mut"])
        p.text(p.x + 36, y0 + 14, "Guards", "title", T["txt"])
        ry = y0 + 46
        for key, title, note in GUARDS:
            on = bool(self._ui().get(key))
            p.text(p.x + 16, ry, title, "small", T["txt"])
            p.text(p.x + 16, ry + 15, note, "tiny", T["dim"], width=col - 80)
            p.switch(p.x + col - 54, ry + 2, on, lambda k=key: self.toggle_setting(k))
            ry += 40

        # thresholds
        h2 = 50 + 4 * 52 + 12
        x2 = p.x + col + 12
        p.card(x2, y0, col, h2, 16, T["card"], T["line"])
        p.icon("sliders", x2 + 22, y0 + 22, 15, T["mut"])
        p.text(x2 + 36, y0 + 14, "Thresholds", "title", T["txt"])
        nums = [("ram_threshold", "RAM trim threshold", "%", 50, 99),
                ("thermal_limit", "Thermal limit", "°C", 55, 95),
                ("ram_interval", "Guard interval", "s", 1, 30),
                ("clean_interval", "Cleaner interval", "min", 15, 240)]
        ry = y0 + 48
        for key, label, unit, lo, hi in nums:
            value = int(self._ui().get(key, lo) or lo)
            p.text(x2 + 16, ry, label, "small", T["txt"])
            p.text(x2 + 16, ry + 16, f"current {value} {unit}", "tiny", T["dim"])
            bw = 26
            p.button(x2 + col - 96, ry + 4, "-", lambda k=key, l=lo, hh=hi: self.bump_setting(k, -1, l, hh),
                     "default", w=bw, h=26, font="btn_sm")
            p.text(x2 + col - 58, ry + 16, f"{value}", "mono", T["txt2"], anchor="e")
            p.button(x2 + col - 48, ry + 4, "+", lambda k=key, l=lo, hh=hi: self.bump_setting(k, 1, l, hh),
                     "default", w=bw, h=26, font="btn_sm")
            ry += 52
        p.y = y0 + max(h, h2) + 18

        self._section_label(p, "Behaviour")
        behaviour = [("unlimited_boost", "Unlimited Boost · 24/7, never times out"),
                     ("start_minimized", "Start minimised to tray"),
                     ("close_to_tray", "Closing the window keeps guards running"),
                     ("timer_lock", "Lock the 0.5 ms system timer while running"),
                     ("game_auto_boost", "Boost automatically when a game starts")]
        bh = 50 + len(behaviour) * 40 + 12
        p.card(p.x, p.y, p.w, bh, 16, T["card"], T["line"])
        ry = p.y + 46
        for key, label in behaviour:
            on = bool(self._ui().get(key))
            p.text(p.x + 16, ry, label, "small", T["txt"])
            p.switch(p.x + p.w - 54, ry + 2, on, lambda k=key: self.toggle_setting(k))
            ry += 40
        p.y += bh + 18

        p.button(p.x, p.y, "Reset everything to Windows defaults", self.action_revert_all, "danger",
                 h=34, icon="refresh")
        p.y += 52

    def _v_logs(self, p: P):
        entries = list(reversed(logbus.tail(160)))
        self._view_head(p, "Activity log", f"{len(entries)} recent entries · everything Zyoon did, in order.",
                        [("Export", "default", self.export_logs, "download")])
        h = 46 + max(1, len(entries)) * 24 + 16
        p.card(p.x, p.y, p.w, h, 16, T["card"], T["line"])
        ry = p.y + 16
        colours = {"ok": T["ok_tx"], "warn": T["warn_tx"], "error": T["bad_tx"]}
        for e in entries:
            level = str(e.get("level"))
            p.text(p.x + 16, ry, str(e.get("time", "")), "mono", T["dim"])
            p.pill(p.x + 76, ry - 3, level[:6], "ok" if level == "ok" else ("warn" if level == "warn" else
                                                                          ("bad" if level == "error" else "")))
            p.text(p.x + 160, ry, str(e.get("msg", ""))[:120], "tiny",
                   colours.get(level, T["txt2"]))
            ry += 24
        if not entries:
            p.text(p.x + 16, ry + 8, "No activity yet.", "small", T["dim"])
        p.y += h + 16

    def _v_search(self, p: P):
        q = (self.query or "").strip().lower()
        hits = []
        for f in catalog.FEATURES:
            hay = f"{f.get('title', '')} {f.get('desc', '')} {' '.join(f.get('tags') or [])}".lower()
            if q and q in hay:
                hits.append(f)
        self._view_head(p, "Search", f"{len(hits)} result(s) for “{self.query}”" if q else "Type to search",
                        [("Clear", "ghost", lambda: self.show("overview"), None)])
        if not hits:
            p.text(p.x, p.y + 10, "Nothing matched. Try “ram”, “timer”, “dns” or “restore”.",
                   "small", T["mut"])
            p.y += 60
            return
        for f in hits[:24]:
            h = 62
            p.card(p.x, p.y, p.w, h, 14, T["card"], T["line"])
            p.text(p.x + 16, p.y + 12, f"{str(f.get('num','')).zfill(2)} · {f.get('title','')}",
                   "small", T["txt"], width=p.w - 140)
            p.text(p.x + 16, p.y + 34, str(f.get("desc", ""))[:120], "tiny", T["mut"], width=p.w - 200)
            sec = next((s for s in config_sections() if s["id"] == f.get("section")), None)
            p.button(p.x + p.w - 108, p.y + 16, sec.get("title", "Open")[:14], lambda s=f.get("section"): self.show(s or "overview"),
                     "default", w=92, h=28, font="btn_sm")
            p.y += h + 10
        p.y += 8

    # ── actions ─────────────────────────────────────────────────────────
    def run_task(self, title: str, fn):
        if self._job_title:
            self.toast("Another action is still running", "warn")
            return
        self._job_title = title
        self._job_started = time.time()
        self._draw_top()

        def runner():
            try:
                result = fn() or {}
            except Exception as exc:  # noqa: BLE001
                result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            self.events.put(("done", title, result))

        threading.Thread(target=runner, name="zyoon-task", daemon=True).start()

    def _pump(self):
        if not self.alive:
            return
        repaint = False
        try:
            while True:
                item = self.events.get_nowait()
                kind = item[0]
                if kind == "done":
                    _, title, result = item
                    self._job_title = ""
                    ok = bool(result.get("ok", True))
                    msg = result.get("message") or result.get("error") or ("Done" if ok else "Failed")
                    self.toast(f"{title} — {str(msg)[:90]}", "ok" if ok else "bad")
                    repaint = True
                elif kind == "tray":
                    self._on_tray(item[1])
                elif kind == "rerender":
                    repaint = True
        except queue.Empty:
            pass
        except Exception:  # noqa: BLE001
            pass
        if repaint:
            self._last_auto_render = time.time()
            self.render()
        self.after(180, self._pump)

    def _on_tray(self, action: str):
        if action == "open":
            self.deiconify()
            self.lift()
            self.focus_force()
        elif action == "boost":
            self.action_boost()
        elif action == "game_mode":
            self.action_game_mode()
        elif action == "unlimited_boost":
            self.toggle_unlimited()
        elif action == "flush":
            self.action_flush()
        elif action == "pause":
            self.action_pause()
        elif action == "logs":
            self.show("logs")
            self.deiconify()
        elif action == "exit":
            self.on_close(force=True)

    def toggle_unlimited(self):
        """Arms / disarms the 24/7 booster. There is no timer and no auto-off."""
        now = time.time()
        if getattr(self, "_unl_busy", False) or now - getattr(self, "_unl_click", 0.0) < 0.7:
            return  # a click while the switch is in flight must never stack sweeps
        self._unl_click = now
        want = not bool(self._ui().get("unlimited_boost"))
        store.STORE.patch_settings({"unlimited_boost": want})  # instant, cheap
        self._unl_busy = True
        self._draw_top()
        # Hand the click back to the event loop first, then repaint: the window must
        # never look frozen while a booster switch is being flipped.
        self.after(30, lambda: self.render(keep_scroll=True))
        self.toast("Unlimited Boost on · 24/7" if want else "Unlimited Boost off",
                   "ok" if want else "warn")

        def work():
            try:
                return monitor.MONITOR.set_unlimited(want, sweep=False)
            finally:
                self._unl_busy = False

        threading.Thread(target=work, name="zyoon-unlimited", daemon=True).start()

    def action_boost(self):
        self.run_task("Boost", lambda: monitor.MONITOR.boost_now())

    def action_analyze(self):
        tid = self._tool_id("safe_checks", "compat")
        if not tid:
            self.toast("Compatibility check is not in this build", "warn")
            return
        self._run_tool_by(tid)

    def action_flush(self):
        self._run_tool_by("flush", "dns", "net")

    def action_restore_point(self):
        self._run_tool_by("safe_restore", "restore_point", "restore")

    def action_pause(self):
        now = bool(self._ui().get("paused"))

        def work():
            store.STORE.patch_settings({"paused": not now})
            return {"ok": True, "message": "guards paused" if not now else "guards resumed"}

        self.run_task("Pause" if not now else "Resume", work)

    def action_game_mode(self):
        active = bool((self.snap or {}).get("game_mode"))

        def work():
            if active:
                monitor.MONITOR._leave_game_mode()  # noqa: SLF001
                return {"ok": True, "message": "game mode off"}
            monitor.MONITOR._enter_game_mode(monitor.MONITOR.game or {})  # noqa: SLF001
            return {"ok": True, "message": "game mode on"}

        self.run_task("Game mode", work)

    def action_quick_apply(self):
        quick = [f for f in catalog.FEATURES if f.get("quick") and f.get("kind") == "tweak"][:4]

        def work():
            done = [f["id"] for f in quick if engine.apply(f["id"]).get("ok")]
            return {"ok": True, "message": f"{len(done)} tweak(s) applied"}

        self.run_task("Apply core four", work)

    def action_apply_section(self, section_id: str):
        feats = [f for f in catalog.FEATURES
                 if f.get("section") == section_id and f.get("kind") == "tweak"]

        def work():
            ok = sum(1 for f in feats if engine.apply(f["id"]).get("ok"))
            return {"ok": True, "message": f"{ok} of {len(feats)} applied"}

        self.run_task("Apply recommended", work)

    def action_revert_all(self):
        self.run_task("Restore Windows defaults", engine.revert_all)

    def toggle_setting(self, key: str):
        current = bool(self._ui().get(key))

        def work():
            if key == "unlimited_boost":
                return monitor.MONITOR.set_unlimited(not current)
            store.STORE.patch_settings({key: not current})
            note = ""
            if key == "autostart":
                from . import autostart

                res = autostart.install() if not current else autostart.remove()
                note = " · task registered" if not current else " · task removed"
                store.STORE.patch_settings({"autostart": bool(not current and res is not None)})
            if key == "timer_lock":
                from . import winapi

                if not current:
                    winapi.TIMER.lock(0.5)
                    note = " · timer locked"
                else:
                    getattr(winapi.TIMER, "restore", lambda: None)()
                    note = " · timer restored"
            return {"ok": True, "message": f"{key} {'on' if not current else 'off'}{note}"}

        self.run_task(key.replace("_", " "), work)

    def bump_setting(self, key: str, delta: int, lo: int, hi: int):
        current = int(self._ui().get(key, lo) or lo)
        new = max(lo, min(hi, current + delta))
        store.STORE.patch_settings({key: new})
        self.render()

    def apply_feature(self, feature: dict):
        def work():
            if feature.get("kind") == "setting" and feature.get("setting"):
                store.STORE.patch_settings({feature["setting"]: True})
                return {"ok": True, "message": f"{feature['title']} on"}
            return engine.apply(feature["id"])

        self.run_task(feature.get("title", "Apply"), work)

    def revert_feature(self, feature: dict):
        def work():
            if feature.get("kind") == "setting" and feature.get("setting"):
                store.STORE.patch_settings({feature["setting"]: False})
                return {"ok": True, "message": f"{feature['title']} off"}
            return engine.revert(feature["id"])

        self.run_task(f"Revert {feature.get('title', '')}", work)

    def run_feature_tool(self, fid: str):
        def work():
            job = tools.run_tool(fid, {})
            return {"ok": bool(job), "message": f"{fid} started" if job else "tool missing"}

        self.run_task(fid.replace("_", " "), work)

    def _run_tool_by(self, *candidates):
        tid = self._tool_id(*candidates)
        if not tid:
            self.toast("That tool is not in this build", "warn")
            return None
        self.run_feature_tool(tid)
        return tid

    def do_install(self):
        self.run_task("Install", lambda: installer.install(desktop=True, start_menu=True))

    def do_repair(self):
        self.run_task("Repair shortcuts", installer.repair)

    def do_uninstall(self):
        self.run_task("Uninstall", lambda: installer.uninstall(keep_files=False))

    def open_folder(self, path: str):
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            self.toast(f"{path}", "warn")

    def export_logs(self):
        path = os.path.join(config.DATA_DIR, time.strftime("zyoon-log-%Y%m%d-%H%M%S.txt"))
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(logbus.export_text())
            self.toast(f"Saved {os.path.basename(path)}", "ok")
            self.open_folder(config.DATA_DIR)
        except Exception as exc:  # noqa: BLE001
            self.toast(f"Export failed: {exc}", "bad")

    def show_details(self, feature: dict):
        win = tk.Toplevel(self)
        win.title(feature.get("title", "Details"))
        win.configure(bg=T["card"])
        win.geometry("640x560")
        win.transient(self)
        head = tk.Frame(win, bg=T["card"])
        head.pack(fill="x", padx=20, pady=(18, 6))
        tk.Label(head, text=str(feature.get("num", "")).zfill(2), bg=T["card"], fg=T["dim"],
                 font=self.F["mono"]).pack(side="left", padx=(0, 10))
        tk.Label(head, text=feature.get("title", ""), bg=T["card"], fg=T["txt"],
                 font=self.F["title"], wraplength=520, justify="left").pack(side="left")
        body = tk.Text(win, bg=T["card"], fg=T["txt2"], relief="flat", bd=0, wrap="word",
                       font=self.F["small"], padx=20, pady=8, insertwidth=0)
        body.pack(fill="both", expand=True, padx=0, pady=(4, 0))
        parts = [feature.get("desc", "")]
        why = feature.get("why")
        if why:
            parts.append("\nWHY IT WORKS\n" + str(why))
        steps = feature.get("steps")
        if steps:
            parts.append("\nWHAT CHANGES\n" + "\n".join(f"· {s}" for s in steps))
        meta = " · ".join(filter(None, [
            f"risk {feature.get('risk')}" if feature.get("risk") else "",
            f"impact {feature.get('impact')}" if feature.get("impact") else "",
            "needs reboot" if feature.get("restart") else "",
            "needs admin" if feature.get("admin") else "",
        ]))
        if meta:
            parts.append("\n" + meta.upper())
        body.insert("1.0", "\n".join(parts))
        body.configure(state="disabled")
        bar = tk.Frame(win, bg=T["card"])
        bar.pack(fill="x", padx=20, pady=14)
        if feature.get("kind") != "setting":
            label = "Revert" if self._is_on(feature) else "Apply"
            action = (lambda: (self.revert_feature(feature), win.destroy())) if self._is_on(feature) \
                else (lambda: (self.apply_feature(feature), win.destroy()))
            tk.Button(bar, text=label, command=action, bg="#ffffff", fg="#0a0a0d", relief="flat",
                      font=self.F["btn"], padx=16, pady=6, cursor="hand2").pack(side="right")
        tk.Button(bar, text="Close", command=win.destroy, bg=T["hi"], fg=T["txt"], relief="flat",
                  font=self.F["btn"], padx=16, pady=6, cursor="hand2").pack(side="right", padx=8)
        win.bind("<Escape>", lambda e: win.destroy())

    # ── toasts & tray ───────────────────────────────────────────────────
    def toast(self, message: str, kind: str = "ok"):
        try:
            if getattr(self, "_toast", None) is not None and self._toast.winfo_exists():
                self._toast.destroy()
        except Exception:  # noqa: BLE001
            pass
        if not self.alive or not self.winfo_viewable():
            return
        colour = {"ok": T["ok"], "warn": T["warn"], "bad": T["bad"]}.get(kind, T["accent"])
        win = tk.Toplevel(self)
        win.overrideredirect(True)
        win.configure(bg=colour)
        frame = tk.Frame(win, bg=T["card2"])
        frame.pack(fill="both", expand=True, padx=(3, 0))
        tk.Label(frame, text=str(message)[:160], bg=T["card2"], fg=T["txt"], font=self.F["small"],
                 wraplength=330, justify="left", padx=12, pady=9).pack()
        win.update_idletasks()
        w, h = win.winfo_width(), win.winfo_height()
        x = self.winfo_rootx() + self.winfo_width() - w - 26
        y = self.winfo_rooty() + self.winfo_height() - h - 26
        win.geometry(f"+{max(0, x)}+{max(0, y)}")
        try:
            win.attributes("-topmost", True)
        except Exception:  # noqa: BLE001
            pass
        self._toast = win
        self.after(4000, lambda: win.destroy() if win.winfo_exists() else None)

    def _start_tray(self):
        if not self.with_tray:
            return
        try:
            from .tray import Tray

            self._tray = Tray({key: (lambda k=key: self.events.put(("tray", k)))
                               for key in ("open", "boost", "game_mode", "flush_network", "pause",
                                           "logs", "exit", "unlimited_boost")})
            if not self._tray.start():
                self._tray = None
        except Exception as exc:  # noqa: BLE001
            logbus.warn(f"Tray icon unavailable: {exc}", "ui")
            self._tray = None

    # ── clock ───────────────────────────────────────────────────────────
    def _signature(self):
        s = self._ui()
        m = self.snap or {}
        try:
            cursor = logbus.cursor()
        except Exception:  # noqa: BLE001
            cursor = 0
        # Live numbers and the log cursor change constantly: they must not rebuild the
        # page (that is what made the window feel frozen when a booster was switched on).
        return hash((tuple(sorted((str(k), str(v)) for k, v in s.items())), len(self._applied()),
                     m.get("game_mode"), m.get("paused"), self.view,
                     len(logbus.since(cursor - 6, 6))))

    def _tick(self):
        if not self.alive:
            return
        try:
            self.snap = self._snapshot()
            self._update_metrics()
            sig = self._signature()
            now = time.time()
            if sig != self._sig and now - getattr(self, "_last_auto_render", 0.0) >= 4.0:
                self._sig = sig
                self._last_auto_render = now
                self.render()
            elif sig != self._sig:
                self._sig = sig  # remember it; the next idle tick will repaint
                self._draw_top()
            else:
                self._draw_top()
        except Exception:  # noqa: BLE001
            pass
        self.after(1500, self._tick)

    def on_close(self, force: bool = False):
        if self._closed:
            return
        if not force and self._tray is not None:
            self.withdraw()
            try:
                note = ("Unlimited Boost is still running 24/7."
                        if self._ui().get("unlimited_boost") else "Guards are still active.")
                self._tray.notify("Zyoon Optimizer", f"Minimised to the tray — {note}")
            except Exception:  # noqa: BLE001
                pass
            return
        self._closed = True
        self.alive = False
        try:
            if self._tray:
                self._tray.stop()
        except Exception:  # noqa: BLE001
            pass
        try:
            monitor.MONITOR.stop()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.destroy()
        except Exception:  # noqa: BLE001
            pass


# ── entry points ──────────────────────────────────────────────────────────
def launch(start_section: str = "overview", with_tray: bool = True) -> int:
    """Starts the real window. Returns the process exit code."""
    app = ZyoonDesktop(start_section=start_section, with_tray=with_tray)
    app.after(180, app._pump)  # noqa: SLF001
    try:
        app.mainloop()
    finally:
        if not app._closed:  # noqa: SLF001
            app.on_close(force=True)
    return 0


def ui_selftest(verbose: bool = True) -> int:
    """Builds every screen once (hidden) and reports what it found — used by CI."""
    views = ["overview"] + [s["id"] for s in config_sections()] + ["games", "install",
                                                                   "settings", "logs"]
    problems: list[str] = []
    lines: list[str] = []
    try:
        app = ZyoonDesktop(start_section="overview", with_tray=False)
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] window: {type(exc).__name__}: {exc}", flush=True)
        return 1
    try:
        app.withdraw()
        app.strict = True
        app.update()
        lines.append(f"[ OK ] window: {app.title()}")
        for vid in views:
            app.view = vid
            app.render(keep_scroll=False)
            app.update()
            items = len(app.cv.find_all())
            lines.append(f"[ OK ] view {vid:<10} {items:4d} items")
            if items < 6:
                problems.append(f"{vid} rendered almost nothing ({items} items)")
        app.view = "overview"
        app.render(keep_scroll=False)
        app.update()
        if app.rail.winfo_width() < 40:
            problems.append("icon rail is too narrow")
        lines.append(f"[ OK ] icon rail {app.rail.winfo_width()}px · {len(RAIL)} destinations")
        app.search.insert(0, "timer")
        app._on_search(None)  # noqa: SLF001
        app.update()
        lines.append(f"[ OK ] search results {len(app.cv.find_all())} items")
        app.query = ""
        app.search.delete(0, "end")
    except Exception as exc:  # noqa: BLE001
        import traceback

        problems.append(f"{type(exc).__name__}: {exc}")
        lines.append(traceback.format_exc())
    finally:
        try:
            app.alive = False
            app.destroy()
        except Exception:  # noqa: BLE001
            pass

    ok = not problems
    if verbose:
        for line in lines:
            print(line, flush=True)
        for problem in problems:
            print(f"[FAIL] {problem}", flush=True)
        print("RESULT: " + ("PASS" if ok else "FAIL"), flush=True)
    try:
        path = os.path.join(config.LOG_DIR, "ui-selftest.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines + [f"[FAIL] {p}" for p in problems]))
            fh.write("\nRESULT: " + ("PASS" if ok else "FAIL") + "\n")
    except OSError:
        pass
    return 0 if ok else 1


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
    head.biHeight = -height  # top-down DIB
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


_SHOT_LOG = False


def _shot_trace(message: str) -> None:
    """Screenshot runs append to a trace file so a hang can be located from CI."""
    if not _SHOT_LOG:
        return
    try:
        line = f"{time.strftime('%H:%M:%S')} {message}\n"
        with open(os.path.join(config.LOG_DIR, "shot-trace.txt"), "a", encoding="utf-8") as fh:
            fh.write(line)
        print(f"[shot] {message}", flush=True)
    except Exception:  # noqa: BLE001
        pass


def screenshot(path: str, view: str = "overview") -> int:
    """`Zyoon.exe --ui-screenshot out.bmp` — CI uses this to eyeball the real window."""
    if not config.IS_WINDOWS:
        print("[skip] screenshots need Windows", flush=True)
        return 0
    global _SHOT_LOG
    _SHOT_LOG = True
    try:
        os.remove(os.path.join(config.LOG_DIR, "shot-trace.txt"))
    except OSError:
        pass
    _shot_trace(f"start view={view} path={path}")
    try:
        monitor.MONITOR.start()
    except Exception:  # noqa: BLE001
        pass
    try:
        app = ZyoonDesktop(start_section=view, with_tray=False)
        _shot_trace("window built")
        app.update_idletasks()
        app.update()
        app.view = view
        app.render(keep_scroll=False)
        _shot_trace("first render done")
        app.after(700, app.render)
    except Exception as exc:  # noqa: BLE001
        import traceback

        _shot_trace(f"FAILED to build: {type(exc).__name__}: {exc}\n{traceback.format_exc()}")
        return 1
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
        _shot_trace("capturing")
        result["ok"] = _capture(hwnd, width, height, path)
        _shot_trace(f"capture {'ok' if result['ok'] else 'failed'} {width}x{height}")
        print(f"[{'OK' if result['ok'] else 'FAIL'}] screenshot {width}x{height} -> {path}",
              flush=True)
        app.after(50, lambda: app.on_close(force=True))

    app.after(2600, grab)
    app.after(22000, lambda: app.on_close(force=True))  # watchdog: never hang CI
    app.mainloop()
    _shot_trace("mainloop returned")
    code = 0 if result["ok"] else 1
    # Hard exit: a background scan must never keep the shot process alive.
    sys.stdout.flush()
    os._exit(code)
