#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Static checks for the Python (pywebview) build in pyapp/.

    python3 tools/check_pyapp.py

Checks:
  1. every id used by web/app.js exists in web/index.html
  2. the monochrome palette rule (no coloured accents in web/style.css)
  3. the locked animation values in web/app.js are exactly the spec numbers
  4. main.py / core modules compile

Exit code 0 = everything matches.
"""

import os
import re
import sys
import py_compile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'pyapp')
HTML = os.path.join(APP, 'web', 'index.html')
CSS = os.path.join(APP, 'web', 'style.css')
JS = os.path.join(APP, 'web', 'app.js')

LOCKED = {
    'RINGS': [68, 94, 122],
    'SPHERE_R': 50,
    'TILT': 0.42,
    'SPHERE_SPEED': 0.0225,
    'BADGE_R': 94,
    'BADGE_SPEED': 0.012,
    'BADGE_SIZE': 26,
    'RAY_COUNT': 84,
    'RAY_MIN': 56,
    'RAY_MAX': 80,
}

failures = []


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def check_ids():
    html = read(HTML)
    js = read(JS)
    ids = set(re.findall(r'id="([A-Za-z0-9_-]+)"', html))
    used = set(re.findall(r"\$\('([A-Za-z0-9_-]+)'\)", js))
    used |= set(re.findall(r"getElementById\('([A-Za-z0-9_-]+)'\)", js))

    missing = sorted(used - ids)
    for name in missing:
        failures.append('app.js uses #%s but index.html has no such id' % name)

    unused = sorted(ids - used)
    print('  ids               : %d in html, %d used by js, %d unused'
          % (len(ids), len(used), len(unused)))
    return ids, used


def check_palette():
    css = read(CSS)
    allowed_hue = 26          # channel spread that still counts as neutral grey
    colours = set(re.findall(r'#([0-9a-fA-F]{6})\b', css))
    offenders = []
    for hexcode in sorted(colours):
        r = int(hexcode[0:2], 16)
        g = int(hexcode[2:4], 16)
        b = int(hexcode[4:6], 16)
        if max(r, g, b) - min(r, g, b) > allowed_hue:
            offenders.append('#' + hexcode)
    for item in offenders:
        failures.append('style.css has a coloured accent %s (monochrome only)' % item)
    print('  palette           : %d hex colours, %d coloured' % (len(colours), len(offenders)))

    for required in ('#0A0A0D', '#111115', '#FFFFFF', '#7E7E8A'):
        if required.lower() not in css.lower():
            failures.append('style.css is missing the locked colour %s' % required)


def check_locked_values():
    js = read(JS)
    for key, expected in LOCKED.items():
        match = re.search(key + r'\s*:\s*([0-9.,\s\[\]]+)', js)
        if not match:
            failures.append('app.js is missing the locked constant %s' % key)
            continue
        raw = match.group(1).strip().rstrip(',')
        if isinstance(expected, list):
            got = [float(p) for p in raw.strip('[]').split(',') if p.strip()]
        else:
            got = float(raw)
        if got != expected:
            failures.append('app.js %s = %s, spec says %s' % (key, got, expected))
    print('  locked values     : %d constants verified' % len(LOCKED))


def check_python():
    files = [os.path.join(APP, 'main.py')]
    for base, _dirs, names in os.walk(os.path.join(APP, 'core')):
        for name in names:
            if name.endswith('.py'):
                files.append(os.path.join(base, name))

    for path in files:
        try:
            py_compile.compile(path, doraise=True)
        except py_compile.PyCompileError as err:
            failures.append('python: %s' % err)
    print('  python files      : %d compiled' % len(files))


def main():
    print('PYAPP CHECK')
    for label, fn in (('ids', check_ids), ('palette', check_palette),
                      ('locked', check_locked_values), ('python', check_python)):
        try:
            fn()
        except Exception as err:      # noqa: BLE001
            failures.append('%s check crashed: %s' % (label, err))

    if failures:
        print('PYAPP CHECK FAILED')
        for item in failures[:20]:
            print('  - ' + item)
        return 1

    print('PYAPP CHECK OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
