#!/usr/bin/env bash
# =============================================================================
#  Zyon Optimizer 3 - EXE builder (Linux / macOS / WSL / GitHub Actions)
#
#  Cross-compiles the Windows setup + tray launcher with Zig (no Windows PC
#  needed) and embeds the whole app/ folder inside it.
#
#  Output:
#      release/ZyonSetup.exe             <- give this file to people
#      release/ZyoonFreeOptimizer.exe    <- identical copy, old download link
#
#  Requirements: python3 and zig  (`pip3 install ziglang`)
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

echo "[1/4] app icon (app/assets/zyoon.ico)"
if python3 -c "import PIL" >/dev/null 2>&1; then
    python3 tools/make-icon.py
else
    echo "      Pillow not installed - using the icon already in app/assets/"
fi

echo "[2/4] packing app/ into launcher/payload.h"
python3 tools/gen_payload.py

echo "[3/4] compiling resources (icon, version info, admin manifest)"
"$ZIG" rc /fo launcher/app.res launcher/app.rc

echo "[4/4] linking ZyonSetup.exe"
"$ZIG" cc \
    -target x86_64-windows-gnu \
    -O2 -s \
    -Wl,--subsystem,windows \
    -o release/ZyonSetup.exe \
    launcher/zyon.c launcher/app.res \
    -lole32 -lshell32 -luser32 -lgdi32 -ladvapi32

# keep the old download name working - same bytes, different file name
cp -f release/ZyonSetup.exe release/ZyoonFreeOptimizer.exe

echo
ls -la release/ZyonSetup.exe release/ZyoonFreeOptimizer.exe
python3 - <<'PY'
import struct
for name in ('release/ZyonSetup.exe',):
    data = open(name, 'rb').read()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    subsystem = struct.unpack_from('<H', data, pe + 24 + 68)[0]
    print()
    print('file      : %s' % name)
    print('size      : %d bytes (%.1f MB)' % (len(data), len(data) / 1048576.0))
    print('format    : PE32+ x86_64 (Windows)')
    print('subsystem : %s' % ('GUI' if subsystem == 2 else 'console'))
PY
