#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZYOON Free Optimizer - icon generator (no third-party dependencies).

Renders the ZYOON brand mark (dark navy -> violet tile + neon lightning bolt)
and writes:

    app/assets/zyoon.ico    multi-size Windows icon (16,24,32,48,64,128,256)
    app/assets/logo.png     256px logo used by the in-app header
    app/assets/logo-64.png  64px logo used by the taskbar / about page

Usage:  python3 tools/gen_icon.py
"""

import math
import os
import struct
import zlib

SS = 4  # supersampling factor (anti-aliasing)

BG_TOP = (10, 18, 50)
BG_BOTTOM = (38, 17, 72)
GLOW = (34, 211, 238)
BOLT_TOP = (64, 246, 255)
BOLT_BOTTOM = (139, 92, 246)
EDGE = (120, 200, 255)

# lightning bolt polygon, normalised 0..1 inside the tile
BOLT = [
    (0.605, 0.115),
    (0.275, 0.560),
    (0.470, 0.560),
    (0.385, 0.885),
    (0.735, 0.430),
    (0.530, 0.430),
]


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (
        lerp(c1[0], c2[0], t),
        lerp(c1[1], c2[1], t),
        lerp(c1[2], c2[2], t),
    )


def rounded_sdf(x, y, w, h, r):
    qx = abs(x - w * 0.5) - (w * 0.5 - r)
    qy = abs(y - h * 0.5) - (h * 0.5 - r)
    ax = qx if qx > 0 else 0.0
    ay = qy if qy > 0 else 0.0
    outside = math.hypot(ax, ay)
    inner = min(max(qx, qy), 0.0)
    return outside + inner - r


def in_poly(px, py, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                inside = not inside
        j = i
    return inside


def scale_poly(pts, s):
    return [(x * s, y * s) for (x, y) in pts]


def render(size):
    """Render one square icon at `size` px, returns RGBA bytes."""
    w = size * SS
    h = size * SS
    buf = bytearray(w * h * 4)

    radius = w * 0.225
    bolt = scale_poly(BOLT, w)
    # soft drop shadow: the same bolt pushed down/right
    shadow = [(x + w * 0.014, y + w * 0.020) for (x, y) in bolt]

    for y in range(h):
        py = y + 0.5
        sy = py / h
        for x in range(w):
            px = x + 0.5
            d = rounded_sdf(px, py, w, h, radius)
            if d > 0.0:
                continue

            # base vertical gradient
            r, g, b = mix(BG_TOP, BG_BOTTOM, sy * sy * 0.75 + sy * 0.25)

            # cyan glow behind the bolt
            gd = math.hypot(px - w * 0.52, py - h * 0.68) / (w * 0.62)
            if gd < 1.0:
                t = (1.0 - gd) ** 2.2 * 0.55
                r = lerp(r, GLOW[0], t)
                g = lerp(g, GLOW[1], t)
                b = lerp(b, GLOW[2], t)

            # violet glow top-right
            gd2 = math.hypot(px - w * 0.85, py - h * 0.18) / (w * 0.55)
            if gd2 < 1.0:
                t = (1.0 - gd2) ** 2.4 * 0.5
                r = lerp(r, 124, t)
                g = lerp(g, 58, t)
                b = lerp(b, 237, t)

            # thin inner edge light
            if d > -w * 0.012:
                t = (d + w * 0.012) / (w * 0.012) * 0.55
                r = lerp(r, EDGE[0], t)
                g = lerp(g, EDGE[1], t)
                b = lerp(b, EDGE[2], t)

            if in_poly(px, py, shadow):
                r, g, b = r * 0.30, g * 0.32, b * 0.55

            if in_poly(px, py, bolt):
                tv = (py / h - 0.10) / 0.80
                tv = min(1.0, max(0.0, tv))
                th = min(1.0, max(0.0, (px / w - 0.25) / 0.55))
                t = min(1.0, tv * 0.72 + th * 0.28)
                r, g, b = mix(BOLT_TOP, BOLT_BOTTOM, t)

            i = (y * w + x) * 4
            buf[i] = int(max(0, min(255, r)))
            buf[i + 1] = int(max(0, min(255, g)))
            buf[i + 2] = int(max(0, min(255, b)))
            buf[i + 3] = 255

    # box-filter downsample -> smooth edges
    out = bytearray(size * size * 4)
    area = SS * SS
    for y in range(size):
        for x in range(size):
            ar = ag = ab = aa = 0
            for oy in range(SS):
                base = ((y * SS + oy) * w + x * SS) * 4
                for ox in range(SS):
                    p = base + ox * 4
                    a = buf[p + 3]
                    ar += buf[p] * a
                    ag += buf[p + 1] * a
                    ab += buf[p + 2] * a
                    aa += a
            o = (y * size + x) * 4
            if aa == 0:
                out[o:o + 4] = b"\x00\x00\x00\x00"
            else:
                out[o] = int(ar / aa)
                out[o + 1] = int(ag / aa)
                out[o + 2] = int(ab / aa)
                out[o + 3] = int(aa / area)
    return bytes(out)


def png_bytes(width, height, rgba):
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def bmp_entry(rgba, width, height):
    header = struct.pack("<IiiHHIIiiII", 40, width, height * 2, 1, 32, 0,
                         width * height * 4, 0, 0, 0, 0)
    rows = []
    for y in range(height - 1, -1, -1):
        row = bytearray()
        for x in range(width):
            i = (y * width + x) * 4
            row += bytes((rgba[i + 2], rgba[i + 1], rgba[i], rgba[i + 3]))
        rows.append(bytes(row))
    stride = ((width + 31) // 32) * 4
    mask = bytearray()
    for y in range(height - 1, -1, -1):
        line = bytearray(stride)
        for x in range(width):
            if rgba[(y * width + x) * 4 + 3] == 0:
                line[x >> 3] |= 0x80 >> (x & 7)
        mask += line
    return header + b"".join(rows) + bytes(mask)


def ico_bytes(sizes):
    images = []
    for s in sizes:
        rgba = render(s)
        # PNG-compressed entries keep the icon small; Vista+ reads them fine
        if s >= 128:
            images.append((s, png_bytes(s, s, rgba)))
        else:
            images.append((s, bmp_entry(rgba, s, s)))
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    blob = b""
    for size, data in images:
        entries += struct.pack("<BBBBHHII", 0 if size >= 256 else size,
                               0 if size >= 256 else size, 0, 0, 1, 32,
                               len(data), offset + len(blob))
        blob += data
    return head + entries + blob


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    assets = os.path.join(here, "..", "app", "assets")
    os.makedirs(assets, exist_ok=True)

    big = render(256)
    with open(os.path.join(assets, "logo.png"), "wb") as f:
        f.write(png_bytes(256, 256, big))
    small = render(64)
    with open(os.path.join(assets, "logo-64.png"), "wb") as f:
        f.write(png_bytes(64, 64, small))
    with open(os.path.join(assets, "zyoon.ico"), "wb") as f:
        f.write(ico_bytes([16, 24, 32, 48, 64, 128, 256]))
    print("wrote app/assets/logo.png, logo-64.png, zyoon.ico")


if __name__ == "__main__":
    main()
