"""Native Windows system-tray icon with the Zyoon quick-control menu.

Pure ctypes — no third-party dependency, so it survives a PyInstaller build and
works from pythonw.exe with no console.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import os
import threading
import time

from . import config, logbus

WM_APP = 0x8000
WM_TRAY = WM_APP + 20
WM_COMMAND = 0x0111
WM_DESTROY = 0x0002
WM_RBUTTONUP = 0x0205
WM_LBUTTONDBLCLK = 0x0203

NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0x0, 0x1, 0x2

MF_STRING, MF_SEPARATOR, MF_GRAYED, MF_CHECKED = 0x0, 0x800, 0x1, 0x8
TPM_RETURNCMD, TPM_RIGHTBUTTON, TPM_NONOTIFY = 0x100, 0x2, 0x80

ID_BOOST, ID_GAME, ID_FLUSH, ID_INFO, ID_PAUSE, ID_OPEN, ID_LOGS, ID_EXIT = range(2001, 2009)
ID_UNLIMITED = 2009


class GUID(ctypes.Structure):
    _fields_ = [("Data1", w.DWORD), ("Data2", w.WORD), ("Data3", w.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
        ("uCallbackMessage", w.UINT), ("hIcon", w.HICON),
        ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD),
        ("szInfo", w.WCHAR * 256), ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64),
        ("dwInfoFlags", w.DWORD), ("guidItem", GUID), ("hBalloonIcon", w.HICON),
    ]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", w.UINT), ("lpfnWndProc", ctypes.c_void_p), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
        ("hCursor", w.HICON), ("hbrBackground", w.HBRUSH), ("lpszMenuName", w.LPCWSTR),
        ("lpszClassName", w.LPCWSTR),
    ]



# ────────────────────────────────────────────────────────────────────────────
# explicit prototypes — mandatory on 64-bit Windows (handles are 8 bytes)
# ────────────────────────────────────────────────────────────────────────────
_libs = {}


def _api():
    if _libs:
        return _libs
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    sh32 = ctypes.WinDLL("shell32", use_last_error=True)

    k32.GetModuleHandleW.argtypes = [w.LPCWSTR]
    k32.GetModuleHandleW.restype = w.HMODULE

    u32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    u32.RegisterClassW.restype = w.ATOM
    u32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU,
                                    w.HINSTANCE, w.LPVOID]
    u32.CreateWindowExW.restype = w.HWND
    u32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u32.DefWindowProcW.restype = ctypes.c_ssize_t
    u32.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
    u32.GetMessageW.restype = w.BOOL
    u32.TranslateMessage.argtypes = [ctypes.POINTER(w.MSG)]
    u32.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
    u32.DispatchMessageW.restype = ctypes.c_ssize_t
    u32.CreatePopupMenu.argtypes = []
    u32.CreatePopupMenu.restype = w.HMENU
    u32.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
    u32.AppendMenuW.restype = w.BOOL
    u32.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   w.HWND, w.LPVOID]
    u32.TrackPopupMenu.restype = w.UINT
    u32.SetForegroundWindow.argtypes = [w.HWND]
    u32.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
    u32.DestroyMenu.argtypes = [w.HMENU]
    u32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u32.PostQuitMessage.argtypes = [ctypes.c_int]
    u32.LoadImageW.argtypes = [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
    u32.LoadImageW.restype = ctypes.c_void_p
    u32.LoadIconW.argtypes = [w.HINSTANCE, w.LPCWSTR]
    u32.LoadIconW.restype = ctypes.c_void_p
    sh32.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    sh32.Shell_NotifyIconW.restype = w.BOOL
    _libs.update({"u32": u32, "k32": k32, "sh32": sh32})
    return _libs


class Tray:
    def __init__(self, callbacks: dict):
        self.cb = callbacks
        self.hwnd = None
        self.hwnd_ref = None
        self._thread = None
        self._updater = None
        self.running = False
        self._icon = None
        self._tip = f"Zyoon Optimizer {config.VERSION} — daemon active"

    # ── public ──────────────────────────────────────────────────────────
    def start(self) -> bool:
        if not config.IS_WINDOWS:
            logbus.info("Tray icon simulated (preview mode)", "tray")
            return False
        if self.running:
            return True
        self._thread = threading.Thread(target=self._run, name="zyoon-tray", daemon=True)
        self._thread.start()
        self._updater = threading.Thread(target=self._tick, name="zyoon-tray-tip", daemon=True)
        self._updater.start()
        self.running = True
        return True

    def stop(self):
        self.running = False
        try:
            if self.hwnd:
                self._nid(NIM_DELETE)
                _api()["u32"].PostMessageW(self.hwnd, WM_DESTROY, 0, 0)
        except Exception:
            pass

    def notify(self, title: str, text: str):
        if not config.IS_WINDOWS or not self.hwnd:
            return
        try:
            nid = self._nid_struct()
            nid.uFlags = NIF_INFO
            nid.szInfo = text[:255]
            nid.szInfoTitle = title[:63]
            nid.dwInfoFlags = 0x1
            _api()["sh32"].Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        except Exception:
            pass

    # ── internals ───────────────────────────────────────────────────────
    def _nid_struct(self) -> NOTIFYICONDATAW:
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self._icon or 0
        nid.szTip = self._tip[:127]
        return nid

    def _nid(self, action: int):
        nid = self._nid_struct()
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        _api()["sh32"].Shell_NotifyIconW(action, ctypes.byref(nid))

    def _load_icon(self):
        user32 = _api()["u32"]
        ico_path = os.path.join(config.UI_DIR, "assets", "zyoon.ico")
        try:
            if os.path.exists(ico_path):
                h = user32.LoadImageW(None, ico_path, 1, 0, 0, 0x10 | 0x8000)
                if h:
                    return h
        except Exception:
            pass
        try:
            return user32.LoadIconW(None, 32512)  # IDI_APPLICATION
        except Exception:
            return 0

    def _run(self):
        try:
            api = _api()
            user32, kernel32 = api["u32"], api["k32"]
            hinst = kernel32.GetModuleHandleW(None)
            self._icon = self._load_icon()

            WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
            self.hwnd_ref = WNDPROC(self._wndproc)

            cls = WNDCLASSW()
            cls.style = 0
            cls.lpfnWndProc = ctypes.cast(self.hwnd_ref, ctypes.c_void_p)
            cls.hInstance = hinst
            cls.lpszClassName = "ZyoonTrayWnd"
            user32.RegisterClassW(ctypes.byref(cls))
            self.hwnd = user32.CreateWindowExW(0, "ZyoonTrayWnd", "Zyoon", 0, 0, 0, 0, 0,
                                               None, None, hinst, None)
            if not self.hwnd:
                logbus.warn("Tray window could not be created", "tray")
                return
            self._nid(NIM_ADD)
            logbus.ok("Tray icon active", "tray")
            msg = w.MSG()
            while self.running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            logbus.warn(f"Tray disabled: {exc}", "tray")
            self.running = False

    def _wndproc(self, hwnd, msg, wparam, lparam):
        user32 = _api()["u32"]
        try:
            if msg == WM_TRAY:
                lparam = int(lparam)
                if lparam == WM_RBUTTONUP:
                    self._show_menu()
                elif lparam == WM_LBUTTONDBLCLK:
                    self._fire("open")
                return 0
            if msg == WM_COMMAND:
                self._dispatch(int(wparam) & 0xFFFF)
                return 0
            if msg == WM_DESTROY:
                self._nid(NIM_DELETE)
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _metrics_line(self) -> str:
        try:
            from .monitor import MONITOR

            snap = MONITOR.snapshot()
            ram = snap.get("ram", {})
            return (f"CPU {snap.get('cpu', 0):.0f}%  ·  RAM {ram.get('pct', 0):.0f}%  ·  "
                    f"{snap.get('temp', 0):.0f}°C")
        except Exception:
            return ""

    def _show_menu(self):
        from .monitor import MONITOR
        from .store import STORE

        user32 = _api()["u32"]
        menu = user32.CreatePopupMenu()
        paused = bool(STORE.settings.get("paused"))
        game_mode = MONITOR.game_mode
        user32.AppendMenuW(menu, MF_STRING, ID_BOOST, "Boost now")
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if game_mode else 0), ID_GAME,
                           "Game mode")
        unlimited = bool(STORE.settings.get("unlimited_boost"))
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if unlimited else 0), ID_UNLIMITED,
                           "Unlimited Boost · 24/7" if unlimited else "Activate Unlimited Boost")
        user32.AppendMenuW(menu, MF_STRING, ID_FLUSH, "Flush network")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        info = self._metrics_line()
        if info:
            user32.AppendMenuW(menu, MF_STRING | MF_GRAYED, ID_INFO, info)
        user32.AppendMenuW(menu, MF_STRING, ID_PAUSE, "Resume guards" if paused else "Pause guards")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, ID_OPEN, "Open Zyoon")
        user32.AppendMenuW(menu, MF_STRING, ID_LOGS, "Activity log")
        user32.AppendMenuW(menu, MF_STRING, ID_EXIT, "Exit Zyoon")

        pt = w.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY,
                                    pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(menu)
        if cmd:
            self._dispatch(int(cmd))

    def _dispatch(self, cmd: int):
        if cmd == ID_BOOST:
            self._fire("boost")
        elif cmd == ID_GAME:
            self._fire("game_mode")
        elif cmd == ID_UNLIMITED:
            self._fire("unlimited_boost")
        elif cmd == ID_FLUSH:
            self._fire("flush_network")
        elif cmd == ID_PAUSE:
            self._fire("pause")
        elif cmd == ID_OPEN:
            self._fire("open")
        elif cmd == ID_LOGS:
            self._fire("logs")
        elif cmd == ID_EXIT:
            self._fire("exit")

    def _fire(self, name: str):
        fn = self.cb.get(name)
        if not fn:
            return
        try:
            threading.Thread(target=fn, name=f"tray-{name}", daemon=True).start()
        except Exception as exc:
            logbus.warn(f"Tray action failed ({name}): {exc}", "tray")

    def _tick(self):
        while self.running:
            try:
                from .monitor import MONITOR

                snap = MONITOR.snapshot()
                ram = snap.get("ram", {})
                self._tip = (f"Zyoon · CPU {snap.get('cpu', 0):.0f}% · RAM {ram.get('pct', 0):.0f}% · "
                             f"{snap.get('temp', 0):.0f}°C")[:127]
                self._nid(NIM_MODIFY)
            except Exception:
                pass
            time.sleep(6)
