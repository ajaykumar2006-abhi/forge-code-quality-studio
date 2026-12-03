"""Shared pytest fixtures for FORGE's own test suite."""

from __future__ import annotations

import http.server
import shutil
import threading
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from src.core.config import AppPaths, SettingsManager, build_paths
from src.services.api_lab import ApiService
from src.services.controller import ProjectController
from src.services.history_store import HistoryStore
from src.ui.context import ForgeContext
from src.ui.main_window import MainWindow

FORGE_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def paths(tmp_path: Path) -> AppPaths:
    return build_paths(tmp_path / "data").ensure()


@pytest.fixture
def settings(paths: AppPaths) -> SettingsManager:
    return SettingsManager(paths)


@pytest.fixture
def store(paths: AppPaths):
    history = HistoryStore(paths.metadata_db)
    yield history
    history.close()


@pytest.fixture
def controller(qapp, settings, store) -> ProjectController:
    return ProjectController(settings, store)


@pytest.fixture
def sample_project(tmp_path: Path) -> Path:
    target = tmp_path / "sample_project"
    shutil.copytree(FORGE_ROOT / "sample_project", target)
    return target


@pytest.fixture
def ctx(qapp, paths, settings, store, controller):
    notifications: list[tuple[str, str]] = []
    context = ForgeContext(
        settings=settings,
        paths=paths,
        store=store,
        controller=controller,
        api=ApiService(),
        notify=lambda message, tone="amber": notifications.append((message, tone)),
        navigate=lambda _key: None,
    )
    context.notifications = notifications  # type: ignore[attr-defined]
    return context


@pytest.fixture
def window(qtbot, paths, settings):
    history = HistoryStore(paths.metadata_db)
    main = MainWindow(paths, settings, history, autoload=False)
    qtbot.addWidget(main)
    yield main
    main.close()


@pytest.fixture
def api_server():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            body = b'{"ok": true, "path": "' + self.path.encode() + b'"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Test", "forge")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            payload = b'{"received": ' + body + b"}"
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
