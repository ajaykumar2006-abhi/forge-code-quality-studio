"""Capture real FORGE screenshots from live runs against the bundled sample project.

Usage::

    python tools/make_screenshots.py

The tool opens FORGE headlessly, runs the sample suite twice, measures coverage,
runs Ruff and captures every screen after the real data has arrived.
"""

from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402

from src.app import build_window  # noqa: E402

DATA_DIR = ROOT / ".screenshot-data"
SHOTS = ROOT / "screenshots"
SCREENS = [
    ("01-dashboard.png", "dashboard"),
    ("02-tests.png", "tests"),
    ("03-results.png", "results"),
    ("04-coverage.png", "coverage"),
    ("05-lint.png", "lint"),
    ("06-api.png", "api"),
    ("07-regression.png", "regression"),
    ("08-reports.png", "reports"),
]


def wait_for(signal, timeout_ms: int = 180_000) -> bool:
    loop = QEventLoop()
    state = {"done": False}

    def done(*_args) -> None:
        state["done"] = True
        loop.quit()

    connection = signal.connect(done)
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(timeout_ms)
    loop.exec()
    signal.disconnect(connection)
    return state["done"]


def pump(app, ms: int = 250) -> None:
    deadline = time.monotonic() + ms / 1000.0
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)


def main() -> int:
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    SHOTS.mkdir(parents=True, exist_ok=True)
    app, window = build_window(str(DATA_DIR), autoload=False)
    window.resize(1500, 950)
    window.show()
    pump(app, 400)

    window.open_sample()
    pump(app, 300)

    window.navigate("tests")
    for index in range(2):
        window.controller.run_tests()
        if not wait_for(window.controller.runFinished):
            print(f"test run {index + 1} timed out", file=sys.stderr)

    window.controller.run_coverage()
    if not wait_for(window.controller.coverageReady):
        print("coverage timed out", file=sys.stderr)
    window.controller.run_lint()
    if not wait_for(window.controller.lintReady):
        print("lint timed out", file=sys.stderr)

    import http.server
    import threading

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = b'{"service": "forge-local-api", "status": "ok", "items": [1, 2, 3]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window.navigate("api")
    window.views["api"].view.url_edit.setText("http://127.0.0.1:8765/health?token=demo-secret")
    window.views["api"].view._send()
    wait_for(window.api.finished, timeout_ms=30_000)
    pump(app, 300)
    server.shutdown()

    for name, key in SCREENS:
        window.navigate(key)
        window.toasts.clear()
        pump(app, 450)
        target = SHOTS / name
        window.grab().save(str(target))
        print(f"captured {target.name} ({target.stat().st_size // 1024} KiB)")

    window.close()
    print(f"{len(SCREENS)} screenshots written to {SHOTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
