"""Custom tweak handlers that need more than a declarative step list."""
from __future__ import annotations

import glob
import json
import os
import re

from . import config, logbus, winapi

HANDLERS = {}


def handler(name):
    def deco(fn):
        HANDLERS[name] = fn
        return fn

    return deco


# ── 15 · per-app high performance GPU binding ───────────────────────────────
GPU_PREF_KEY = r"SOFTWARE\Microsoft\DirectX\UserGpuPreferences"


@handler("gpu_bind_games")
def gpu_bind_games(ctx):
    from . import games

    rows = games.known_games()
    if not rows:
        ctx.log("No games found — add one on the Games tab and try again", "warn")
        ctx.ok = False
        return
    for g in rows:
        path = g.get("path")
        if not path:
            continue
        winapi.reg_set("HKLM", GPU_PREF_KEY, path, "GpuPreference=2;", "REG_SZ")
        ctx.log(f"High-performance GPU → {g['name']}", "ok")
    ctx.log(f"{len(rows)} game(s) bound to the dedicated GPU")


@handler("gpu_bind_games_revert")
def gpu_bind_games_revert(ctx):
    from . import games

    for g in games.known_games():
        if g.get("path"):
            winapi.reg_delete("HKLM", GPU_PREF_KEY, g["path"])
    ctx.log("GPU preferences reset to 'Let Windows decide'")


# ── 20 · timer resolution ───────────────────────────────────────────────────
@handler("timer_lock")
def timer_lock(ctx):
    ok = winapi.TIMER.lock(0.5)
    ctx.log(f"Timer resolution locked at {winapi.TIMER.current_ms()} ms" if ok
            else "NtSetTimerResolution was refused", "ok" if ok else "error")
    ctx.ok = ok


@handler("timer_lock_revert")
def timer_lock_revert(ctx):
    winapi.TIMER.release()
    ctx.log("Timer resolution released back to Windows")


# ── 37 · Nagle's algorithm ──────────────────────────────────────────────────
TCPIP_IF = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"


@handler("nagle_off")
def nagle_off(ctx):
    subs = winapi.reg_enum_subkeys("HKLM", TCPIP_IF)
    for sub in subs:
        ctx.reg("HKLM", TCPIP_IF + "\\" + sub, "TcpAckFrequency", 1)
        ctx.reg("HKLM", TCPIP_IF + "\\" + sub, "TCPNoDelay", 1)
        ctx.reg("HKLM", TCPIP_IF + "\\" + sub, "TcpDelAckTicks", 0)
    ctx.log(f"Nagle disabled on {len(subs)} interface(s) — takes effect after a reboot")


@handler("nagle_off_revert")
def nagle_off_revert(ctx):
    for sub in winapi.reg_enum_subkeys("HKLM", TCPIP_IF):
        for name in ("TcpAckFrequency", "TCPNoDelay", "TcpDelAckTicks"):
            winapi.reg_delete("HKLM", TCPIP_IF + "\\" + sub, name)
    ctx.log("Nagle settings removed — Windows defaults restored")


# ── 40 · adapter power saving ───────────────────────────────────────────────
NET_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"


@handler("adapter_power_off")
def adapter_power_off(ctx):
    if config.IS_WINDOWS:
        ctx.cmd("Get-NetAdapter | Disable-NetAdapterPowerManagement -ErrorAction SilentlyContinue",
                ps=True)
    subs = winapi.reg_enum_subkeys("HKLM", NET_CLASS)
    touched = 0
    for sub in subs:
        if not re.fullmatch(r"\d{4}", sub or ""):
            continue
        ctx.reg("HKLM", NET_CLASS + "\\" + sub, "PnPCapabilities", 24)
        touched += 1
    ctx.log(f"Power saving disabled on {touched} adapter slot(s)")


@handler("adapter_power_off_revert")
def adapter_power_off_revert(ctx):
    if config.IS_WINDOWS:
        ctx.cmd("Get-NetAdapter | Enable-NetAdapterPowerManagement -ErrorAction SilentlyContinue",
                ps=True)
    for sub in winapi.reg_enum_subkeys("HKLM", NET_CLASS):
        if re.fullmatch(r"\d{4}", sub or ""):
            winapi.reg_delete("HKLM", NET_CLASS + "\\" + sub, "PnPCapabilities")
    ctx.log("Adapter power management returned to Windows defaults")


# ── helper: current DNS per adapter (for the network card) ──────────────────
DNS_PROFILES = {
    "cloudflare": ("Cloudflare", ["1.1.1.1", "1.0.0.1"]),
    "google": ("Google", ["8.8.8.8", "8.8.4.4"]),
    "quad9": ("Quad9", ["9.9.9.9", "149.112.112.112"]),
}
