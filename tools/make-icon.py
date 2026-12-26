#!/usr/bin/env python3
"""Draw the Zyon Optimizer app icon.

Run:  python3 tools/make-icon.py
Writes app/assets/zyoon.ico, app/assets/logo.png and app/assets/logo-64.png.
Needs Pillow (pip install pillow).
"""

import os
import struct

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "app", "assets")
S = 1024  # master size, downscaled later


def rounded_mask(size, radius):
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def draw_master():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # soft dark body with a faint vertical gradient
    for y in range(S):
        f = y / float(S)
        c = (int(18 + 12 * (1 - f)), int(18 + 12 * (1 - f)), int(24 + 16 * (1 - f)), 255)
        d.line([(0, y), (S, y)], fill=c)

    # white Z mark
    k = S / 256.0
    top = 74 * k
    bot = 182 * k
    bar = 30 * k
    left = 66 * k
    right = 190 * k

    white = (255, 255, 255, 255)

    # thick diagonal, clipped to the mark box so no caps poke out
    diag = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dd = ImageDraw.Draw(diag)
    dd.line(
        [
            (right - bar * 0.1, top + bar * 0.5),
            (left + bar * 0.1, bot - bar * 0.5),
        ],
        fill=white,
        width=int(bar * 1.06),
    )
    clip = Image.new("L", (S, S), 0)
    ImageDraw.Draw(clip).rectangle([left, top, right, bot], fill=255)
    img.paste(diag, (0, 0), clip)
    d.rectangle([left, top, right, top + bar], fill=white)
    d.rectangle([left, bot - bar, right, bot], fill=white)

    # thin inner ring to give the tile a finished edge
    d.rounded_rectangle(
        [10 * k, 10 * k, S - 10 * k, S - 10 * k],
        radius=int(0.21 * S),
        outline=(255, 255, 255, 40),
        width=max(2, int(5 * k)),
    )

    # apply the rounded corner mask
    mask = rounded_mask(S, int(0.22 * S))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def make_sizes(master, sizes):
    out = {}
    for size in sizes:
        out[size] = master.resize((size, size), Image.LANCZOS)
    return out


def write_ico(path, images, sizes):
    """Write a PNG-framed ICO (Vista+ supports PNG frames at every size)."""
    frames = []
    for size in sizes:
        tmp = os.path.join(OUT, "_frame_%d.png" % size)
        images[size].save(tmp, format="PNG")
        with open(tmp, "rb") as fh:
            frames.append((size, fh.read()))
        os.remove(tmp)

    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = b""
    body = b""
    for size, data in frames:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        body += data

    with open(path, "wb") as fh:
        fh.write(header + entries + body)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    master = draw_master()
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = make_sizes(master, sizes)

    write_ico(os.path.join(OUT, "zyoon.ico"), images, sizes)
    images[256].save(os.path.join(OUT, "logo.png"), format="PNG")
    images[64].save(os.path.join(OUT, "logo-64.png"), format="PNG")

    for name in ("zyoon.ico", "logo.png", "logo-64.png"):
        p = os.path.join(OUT, name)
        print("%-14s %7d bytes" % (name, os.path.getsize(p)))


if __name__ == "__main__":
    main()
