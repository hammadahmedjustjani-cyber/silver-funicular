#!/usr/bin/env bash
# =============================================================================
#  ZYOON Free Optimizer - EXE builder (Linux / macOS / WSL / GitHub Actions)
#
#  Cross-compiles the native Windows launcher with Zig (no Windows needed) and
#  embeds the whole app/ folder inside it.  Output: release/ZyoonFreeOptimizer.exe
#
#  Requirements: python3 and zig  (installed automatically by GitHub Actions via
#  `pip install ziglang`, or locally with the same command).
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# ----------------------------------------------------------------- zig lookup
ZIG="${ZIG:-}"
if [ -z "$ZIG" ]; then
    if command -v zig >/dev/null 2>&1; then
        ZIG="$(command -v zig)"
    elif [ -x "$ROOT/.cache/zigpkg/ziglang/zig" ]; then
        ZIG="$ROOT/.cache/zigpkg/ziglang/zig"
    elif python3 -c "import ziglang, os, sys; sys.stdout.write(os.path.join(os.path.dirname(ziglang.__file__), 'zig'))" >/dev/null 2>&1; then
        ZIG="$(python3 -c "import ziglang, os, sys; sys.stdout.write(os.path.join(os.path.dirname(ziglang.__file__), 'zig'))")"
    else
        echo "error: zig not found."
        echo "       install it with:  pip3 install ziglang"
        exit 1
    fi
fi
echo "zig: $ZIG  ($("$ZIG" version))"

mkdir -p release

echo "[1/4] rendering icons + logo"
python3 tools/gen_icon.py

echo "[2/4] packing app/ into launcher/payload.h"
python3 tools/gen_payload.py

echo "[3/4] compiling resources (icon, version info, admin manifest)"
"$ZIG" rc /fo launcher/app.res launcher/app.rc

echo "[4/4] linking ZyoonFreeOptimizer.exe"
"$ZIG" cc \
    -target x86_64-windows-gnu \
    -O2 -s \
    -Wl,--subsystem,windows \
    -o release/ZyoonFreeOptimizer.exe \
    launcher/launcher.c launcher/app.res

echo
echo "built: release/ZyoonFreeOptimizer.exe"
ls -la release/ZyoonFreeOptimizer.exe
python3 - <<'PY'
import struct
data = open('release/ZyoonFreeOptimizer.exe', 'rb').read()
pe = struct.unpack_from('<I', data, 0x3c)[0]
subsystem = struct.unpack_from('<H', data, pe + 24 + 68)[0]
print('size      : %d bytes' % len(data))
print('format    : PE32+ x86_64 (Windows)')
print('subsystem : %s' % ('GUI' if subsystem == 2 else 'console'))
PY
