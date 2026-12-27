"""System tray icon and menu (pystray + Pillow).

The app is tray-only: closing or minimising the window hides it, and the
booster keeps running. Quit lives in this menu.
"""

from __future__ import annotations

import threading

APP_NAME = "Zyon PC Optimizer"


def make_icon():
    """Monochrome tray icon: rounded tile + three rings + centre dot."""
    from PIL import Image, ImageDraw

    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        [3, 3, size - 4, size - 4],
        radius=14,
        fill=(10, 10, 13, 255),
        outline=(255, 255, 255, 110),
        width=2,
    )
    centre = size / 2
    for radius in (10, 16, 22):
        draw.ellipse(
            [centre - radius, centre - radius, centre + radius, centre + radius],
            outline=(255, 255, 255, 235),
            width=1,
        )
    draw.ellipse([centre - 2, centre - 2, centre + 2, centre + 2], fill=(255, 255, 255, 255))
    return image


def start(api):
    """Create the tray icon; returns the icon or None when pystray is missing."""
    try:
        import pystray
        from pystray import Menu, MenuItem
    except Exception as err:  # pystray is optional on non-Windows dev boxes
        print(f"[tray] pystray not available: {err}")
        return None

    def booster_label(item=None):
        return "Background booster: " + ("ON" if api.booster.on else "OFF")

    def toggle_booster(item=None):
        state = api.booster_toggle()
        try:
            icon.title = f"{APP_NAME} - booster {'ON' if state.get('on') else 'OFF'}"
        except Exception:
            pass

    def open_window(item=None):
        api.show_window()

    def quit_app(item=None):
        api.quit_app()

    menu = Menu(
        MenuItem("Open Zyon Optimizer", open_window, default=True),
        MenuItem(booster_label, toggle_booster),
        MenuItem("Analyze my PC", open_window),
        Menu.SEPARATOR,
        MenuItem("Quit", quit_app),
    )

    icon = pystray.Icon("zyon-optimizer", make_icon(), APP_NAME, menu)
    api.icon = icon
    threading.Thread(target=icon.run, name="zyon-tray", daemon=True).start()
    return icon
