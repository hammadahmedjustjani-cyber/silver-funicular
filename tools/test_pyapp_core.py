#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Headless checks for the Python engine in pyapp/ (no Windows needed).

    pip install --target .cache/python psutil
    PYTHONPATH=".cache/python:.cache/media" python3 tools/test_pyapp_core.py

On Linux the Windows-only calls (EmptyWorkingSet, powercfg, PowerShell) are
skipped by design, so everything here runs anywhere.
"""

import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pyapp"))

from core import sysinfo, tray            # noqa: E402
from core.booster import Booster         # noqa: E402
from core.drivers import DriverService   # noqa: E402

failures = []


def check(label, condition, extra=""):
    if condition:
        print(f"  ok   {label}")
    else:
        failures.append(label)
        print(f"  FAIL {label}" + (f"  ({extra})" if extra else ""))


def test_sysinfo():
    info = sysinfo.collect()
    expected = {
        "cpu", "cores", "load", "ram_total", "ram_used_pct", "gpu",
        "disk", "disk_free", "os", "processes", "platform",
    }
    check("stats has every key", expected.issubset(info.keys()), str(sorted(info.keys())))
    check("cpu name is not empty", bool(info["cpu"]), repr(info["cpu"]))
    check("memory total is positive", info["ram_total"] > 0, str(info["ram_total"]))
    check("process count is positive", info["processes"] > 0, str(info["processes"]))
    check("disk label is text", isinstance(info["disk"], str) and info["disk"] != "")
    check("load is a percentage", 0 <= info["load"] <= 100, str(info["load"]))


def test_booster():
    booster = Booster()

    idle = booster.state()
    check("booster starts off", idle["on"] is False)
    check("timer starts at zero", idle["seconds"] == 0, str(idle["seconds"]))

    started = booster.toggle()
    check("toggle switches it on", started["on"] is True)
    check("plan is reported", isinstance(started["plan"], str) and started["plan"], started["plan"])
    check("priority is reported", isinstance(started["priority"], str) and started["priority"], started["priority"])

    deadline = time.time() + 3
    cycles = 0
    while time.time() < deadline:
        cycles = booster.state()["cycles"]
        if cycles >= 1:
            break
        time.sleep(0.1)
    check("boost cycles are running", cycles >= 1, str(cycles))

    time.sleep(1.1)
    check("timer counts up", booster.state()["seconds"] >= 1, str(booster.state()["seconds"]))
    check("there is no expiry field anywhere", "limit" not in booster.state())

    stopped = booster.toggle()
    check("toggle switches it off", stopped["on"] is False)
    check("timer resets when off", stopped["seconds"] == 0, str(stopped["seconds"]))
    check("thread is gone", booster._thread is None)


def test_drivers():
    with tempfile.TemporaryDirectory() as tmp:
        service = DriverService(ROOT / "pyapp" / "ps" / "drivers.ps1")
        service.progress_file = pathlib.Path(tmp) / "progress.txt"
        service.report_file = pathlib.Path(tmp) / "report.json"

        started = service.scan()
        if sys.platform != "win32":
            check("scan refuses politely off Windows", started.get("started") is False, str(started))
            lines = service.new_logs(0)["lines"]
            check("reason is logged", any("Windows" in line for line in lines), str(lines))

        written = "\n".join([
            "LOG|scanning PnP drivers",
            "STEP|2|reading Windows Update",
            "PCT|40",
            "DONE|18 drivers checked",
            "",
        ])
        service.progress_file.write_text(written, encoding="utf-8")
        service.logs = []

        offset = service._read_progress(0)
        logs = list(service.logs)
        check("log lines are parsed", "scanning PnP drivers" in logs, str(logs))
        check("step lines are prefixed", any(line.startswith("[2]") for line in logs), str(logs))
        check("percent lines are parsed", "40%" in logs, str(logs))
        check("done lines are parsed", any(line.startswith("finished:") for line in logs), str(logs))
        check("offset advanced", offset == len(written), f"{offset} vs {len(written)}")

        again = service._read_progress(offset)
        check("nothing is replayed", again == offset and len(service.logs) == len(logs))

        payload = service.new_logs(1)
        check("new_logs slices from the cursor", len(payload["lines"]) == len(logs) - 1)
        check("new_logs carries the cursor", payload["next"] == len(logs), str(payload["next"]))

        state = service.state()
        check("state has the shape the UI needs",
              {"running", "action", "items"}.issubset(state.keys()), str(sorted(state.keys())))
        check("no scan is running any more", state["running"] is False)


def test_tray_icon():
    try:
        icon = tray.make_icon()
    except ImportError:
        print("  --   Pillow not installed, icon test skipped")
        return
    check("tray icon is 64x64", icon.size == (64, 64), str(icon.size))
    check("tray icon keeps transparency", icon.mode == "RGBA", icon.mode)

    pixels = [icon.getpixel((x, y)) for x in (4, 32, 60) for y in (4, 32, 60)]
    check("tray icon is monochrome",
          all(max(px[:3]) - min(px[:3]) <= 26 for px in pixels), str(pixels))


def main():
    print("PYAPP CORE TEST")
    for name, fn in (
        ("sysinfo", test_sysinfo),
        ("booster", test_booster),
        ("drivers", test_drivers),
        ("tray", test_tray_icon),
    ):
        print(f"[{name}]")
        try:
            fn()
        except Exception as err:  # noqa: BLE001
            failures.append(f"{name} crashed")
            print(f"  FAIL {name} crashed: {err!r}")

    if failures:
        print("PYAPP CORE TEST FAILED")
        for item in failures:
            print("  - " + item)
        return 1

    print("PYAPP CORE TEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
