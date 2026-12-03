"""Application paths and persisted preferences for FORGE."""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

APP_NAME = "FORGE"
APP_VERSION = "1.0.0"
APP_SUBTITLE = "Test Automation & Quality Intelligence Studio"


def _platform_data_dir() -> Path:
    override = os.environ.get("FORGE_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "ForgeStudio"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ForgeStudio"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "forge-studio"


@dataclass(frozen=True)
class AppPaths:
    root: Path

    @property
    def settings_file(self) -> Path:
        return self.root / "settings.json"

    @property
    def metadata_db(self) -> Path:
        return self.root / "forge-history.db"

    @property
    def log_dir(self) -> Path:
        return self.root / "logs"

    @property
    def report_dir(self) -> Path:
        return self.root / "reports"

    @property
    def artifact_dir(self) -> Path:
        return self.root / "artifacts"

    def ensure(self) -> AppPaths:
        for directory in (self.root, self.log_dir, self.report_dir, self.artifact_dir):
            directory.mkdir(parents=True, exist_ok=True)
        return self


def default_settings() -> dict[str, Any]:
    return {
        "version": 1,
        "last_project": "",
        "recent_projects": [],
        "pytest_args": "-q",
        "timeout_s": 900,
        "max_output_lines": 2000,
        "auto_lint": True,
        "coverage_source": "auto",
        "python_versions": ["3.11", "3.12"],
        "api_timeout_s": 20,
        "api_history_limit": 100,
        "theme_accent": "#F59E0B",
        "window": {"width": 1500, "height": 950, "maximized": False},
        "splitter": {"left": 300, "bottom": 260},
    }


class SettingsManager:
    """Thread-safe JSON preferences with atomic writes."""

    def __init__(self, paths: AppPaths) -> None:
        self._paths = paths
        self._lock = threading.RLock()
        self._listeners: list[Callable[[dict[str, Any]], None]] = []
        self._data: dict[str, Any] = default_settings()
        self.load()

    def load(self) -> dict[str, Any]:
        with self._lock:
            data = default_settings()
            try:
                raw = json.loads(self._paths.settings_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for key, value in raw.items():
                        if isinstance(value, dict) and isinstance(data.get(key), dict):
                            data[key] = {**data[key], **value}
                        else:
                            data[key] = value
            except FileNotFoundError:
                pass
            except (OSError, ValueError):
                pass
            data["timeout_s"] = max(10, min(7200, int(data.get("timeout_s", 900))))
            data["max_output_lines"] = max(200, min(50_000, int(data.get("max_output_lines", 2000))))
            data["api_timeout_s"] = max(1, min(300, int(data.get("api_timeout_s", 20))))
            data["api_history_limit"] = max(10, min(1000, int(data.get("api_history_limit", 100))))
            if not isinstance(data.get("recent_projects"), list):
                data["recent_projects"] = []
            if not isinstance(data.get("python_versions"), list):
                data["python_versions"] = ["3.11", "3.12"]
            self._data = data
            return copy.deepcopy(self._data)

    def save(self) -> None:
        with self._lock:
            payload = json.dumps(self._data, indent=2, sort_keys=True)
            self._paths.root.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(self._paths.root), prefix="settings-", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload)
                os.replace(tmp, self._paths.settings_file)
            finally:
                if os.path.exists(tmp):
                    try:
                        os.unlink(tmp)
                    except OSError:
                        pass

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return copy.deepcopy(self._data.get(key, default))

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            snapshot = copy.deepcopy(self._data)
        self.save()
        self._notify(snapshot)

    def update(self, mapping: dict[str, Any]) -> None:
        with self._lock:
            self._data.update(mapping)
            snapshot = copy.deepcopy(self._data)
        self.save()
        self._notify(snapshot)

    def as_dict(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def reset(self) -> None:
        with self._lock:
            self._data = default_settings()
        self.save()
        self._notify(self.as_dict())

    def on_change(self, callback: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        with self._lock:
            self._listeners.append(callback)

        def unsubscribe() -> None:
            with self._lock:
                if callback in self._listeners:
                    self._listeners.remove(callback)

        return unsubscribe

    def _notify(self, snapshot: dict[str, Any]) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(snapshot)
            except Exception:  # pragma: no cover
                continue

    def add_recent_project(self, path: str) -> None:
        recent = [item for item in self.get("recent_projects", []) if item != path]
        recent.insert(0, path)
        self.set("recent_projects", recent[:10])
        self.set("last_project", path)

    @property
    def paths(self) -> AppPaths:
        return self._paths


def build_paths(root: Path | None = None) -> AppPaths:
    return AppPaths(root or _platform_data_dir()).ensure()
