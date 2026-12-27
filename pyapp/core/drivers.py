"""Driver updater service.

Wraps ps/drivers.ps1 (PowerShell + WMI + pnputil) and streams its live log to
the UI. The script itself does the real work:

    scan   -> Win32_PnPSignedDriver + Win32_PnPEntity error codes + Windows Update
    update -> restore point -> pnputil /scan-devices -> silent install ->
              verify code 0 / signatures -> repair (clear INF cache, re-register,
              re-enumerate, retry)
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import time

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class DriverService:
    def __init__(self, script: pathlib.Path) -> None:
        self.script = pathlib.Path(script)
        self.lock = threading.Lock()
        self.items: list[dict] = []
        self.logs: list[str] = []
        self.running = False
        self.action = ""
        self.started_at = 0.0

        temp = pathlib.Path(tempfile.gettempdir())
        self.progress_file = temp / "zyon-drv-progress.txt"
        self.report_file = temp / "zyon-drivers.json"

    # ------------------------------------------------------------------ api
    def scan(self) -> dict:
        return self._start("scan")

    def update(self) -> dict:
        return self._start("update")

    def state(self) -> dict:
        with self.lock:
            return {
                "running": self.running,
                "action": self.action,
                "items": list(self.items),
                "platform": "windows" if sys.platform == "win32" else sys.platform,
            }

    def new_logs(self, since: int) -> dict:
        with self.lock:
            start = max(0, min(int(since or 0), len(self.logs)))
            lines = self.logs[start:]
            return {
                "lines": lines,
                "next": len(self.logs),
                "items": list(self.items),
                "running": self.running,
                "action": self.action,
            }

    # -------------------------------------------------------------- internal
    def _start(self, action: str) -> dict:
        if self.running:
            return {"started": False, "reason": "busy"}
        if sys.platform != "win32":
            with self.lock:
                self.logs.append("This build of Zyon only talks to real drivers on Windows.")
            return {"started": False, "reason": "unsupported"}

        self.running = True
        self.action = action
        self.started_at = time.time()

        with self.lock:
            self.logs = []

        try:
            if self.progress_file.exists():
                self.progress_file.unlink()
        except Exception:
            pass

        threading.Thread(target=self._run, args=(action,), name=f"zyon-drv-{action}", daemon=True).start()
        return {"started": True}

    def _run(self, action: str) -> None:
        command = [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(self.script),
            "-Action",
            action,
            "-Progress",
            str(self.progress_file),
        ]

        offset = 0
        process = None
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as err:  # pragma: no cover - depends on the machine
            with self.lock:
                self.logs.append(f"could not start PowerShell: {err}")
                self.running = False
            return

        deadline = time.time() + 20 * 60

        while True:
            offset = self._read_progress(offset)

            if process.poll() is not None:
                self._read_progress(offset)
                break
            if time.time() > deadline:
                try:
                    process.kill()
                except Exception:
                    pass
                with self.lock:
                    self.logs.append("stopped: the driver pipeline took longer than 20 minutes")
                break
            time.sleep(0.35)

        try:
            output = process.stdout.read() if process.stdout else ""
            for line in (output or "").splitlines():
                if line.strip():
                    with self.lock:
                        self.logs.append(line.rstrip())
        except Exception:
            pass

        self._load_report()

        with self.lock:
            self.running = False
            self.logs.append("done.")

    def _read_progress(self, offset: int) -> int:
        try:
            if not self.progress_file.exists():
                return offset
            data = self.progress_file.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return offset

        if len(data) <= offset:
            return offset

        chunk = data[offset:]
        offset = len(data)

        for raw in chunk.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("LOG|"):
                text = line[4:]
            elif line.startswith("STEP|"):
                parts = line.split("|")
                text = f"[{parts[1]}] {' '.join(parts[2:]).strip()}".strip()
            elif line.startswith("PCT|"):
                text = f"{line[4:]}%"
            elif line.startswith("DONE|"):
                text = "finished: " + " ".join(line.split("|")[1:])
            else:
                text = line

            with self.lock:
                if text and (not self.logs or self.logs[-1] != text):
                    self.logs.append(text)

        return offset

    def _load_report(self) -> None:
        try:
            if not self.report_file.exists():
                return
            payload = json.loads(self.report_file.read_text(encoding="utf-8"))
            items = payload.get("items") or []
            if isinstance(items, list):
                with self.lock:
                    self.items = items
        except Exception:
            pass
