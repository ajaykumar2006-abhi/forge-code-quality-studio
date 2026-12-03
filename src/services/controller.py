"""Application controller: the current project, the last run and its artefacts."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..core.config import SettingsManager
from ..core.logging_setup import get_logger
from ..core.models import CoverageSummary, LintIssue, ProjectInfo, TestRun
from .coverage_service import CoverageError, CoverageService
from .history_store import HistoryStore
from .lint_service import LintError, LintService
from .project import ProjectError, discover_project
from .runner import TestRunner

log = get_logger("controller")

FORGE_ROOT = Path(__file__).resolve().parents[2]


class ProjectController(QObject):
    """Owns discovery, runs and the artefacts produced by them."""

    projectChanged = Signal(object)
    runStarted = Signal()
    runOutput = Signal(str)
    runFinished = Signal(object)
    runFailed = Signal(str)
    coverageStarted = Signal()
    coverageReady = Signal(object)
    coverageFailed = Signal(str)
    lintStarted = Signal()
    lintReady = Signal(object)
    lintFailed = Signal(str)
    busyChanged = Signal(bool)

    def __init__(self, settings: SettingsManager, store: HistoryStore, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.store = store
        self.project: ProjectInfo | None = None
        self.last_run: TestRun | None = None
        self.coverage: CoverageSummary | None = None
        self.lint_issues: list[LintIssue] = []
        self.runner = TestRunner(self)
        self.coverage_service = CoverageService()
        self.lint_service = LintService()
        self._coverage_thread: threading.Thread | None = None
        self._lint_thread: threading.Thread | None = None

        self.runner.started.connect(self.runStarted.emit)
        self.runner.output.connect(self.runOutput.emit)
        self.runner.finished.connect(self._on_run_finished)
        self.runner.failed.connect(self.runFailed.emit)

    # ------------------------------------------------------------------ project
    @property
    def project_path(self) -> Path | None:
        return Path(self.project.path) if self.project else None

    def open_project(self, path: str | Path) -> ProjectInfo:
        info = discover_project(path)
        self.project = info
        self.last_run = None
        self.coverage = None
        self.lint_issues = []
        self.settings.add_recent_project(info.path)
        self.projectChanged.emit(info)
        log.info("opened project %s", info.path)
        return info

    def sample_project(self) -> ProjectInfo:
        return self.open_project(FORGE_ROOT / "sample_project")

    def reopen_last(self) -> ProjectInfo | None:
        candidates = [self.settings.get("last_project", "")] + list(self.settings.get("recent_projects", []))
        for candidate in candidates:
            if not candidate or not Path(candidate).is_dir():
                continue
            try:
                return self.open_project(candidate)
            except ProjectError:
                continue
        return None

    # ---------------------------------------------------------------------- runs
    @property
    def running(self) -> bool:
        return self.runner.running

    def run_tests(self, extra_args: list[str] | None = None) -> None:
        if self.project is None:
            self.runFailed.emit("Open a project folder first.")
            return
        if self.runner.running:
            self.runFailed.emit("A test run is already in progress.")
            return
        args = extra_args if extra_args is not None else (self.settings.get("pytest_args", "-q") or "-q").split()
        self.runner.start(
            self.project.path,
            extra_args=args,
            timeout=float(self.settings.get("timeout_s", 900)),
            junit_dir=Path(self.settings.paths.artifact_dir),
        )
        self.busyChanged.emit(True)

    def cancel(self) -> None:
        self.runner.cancel()

    def _on_run_finished(self, run: TestRun) -> None:
        self.last_run = run
        if run.results:
            self.store.add_run(run)
        self.runFinished.emit(run)
        self.busyChanged.emit(self.running)

    # ------------------------------------------------------------------ coverage
    def run_coverage(self) -> None:
        if self.project is None:
            self.coverageFailed.emit("Open a project folder first.")
            return
        if self._coverage_thread is not None and self._coverage_thread.is_alive():
            return
        self.coverageStarted.emit()
        self.busyChanged.emit(True)
        project = self.project.path
        args = (self.settings.get("pytest_args", "-q") or "-q").split()
        source = self.settings.get("coverage_source", "auto")

        def work() -> None:
            try:
                summary, run = self.coverage_service.run(
                    project, extra_args=args, timeout=float(self.settings.get("timeout_s", 900)), source=source
                )
            except CoverageError as exc:
                self.coverageFailed.emit(str(exc))
                self.busyChanged.emit(self.running)
                return
            except Exception as exc:  # pragma: no cover - defensive
                self.coverageFailed.emit(f"Coverage failed: {exc}")
                self.busyChanged.emit(self.running)
                return
            self.coverage = summary
            if run.results:
                self.last_run = run
                self.store.add_run(run)
                self.runFinished.emit(run)
            self.coverageReady.emit(summary)
            self.busyChanged.emit(self.running)

        self._coverage_thread = threading.Thread(target=work, name="forge-coverage", daemon=True)
        self._coverage_thread.start()

    @property
    def coverage_busy(self) -> bool:
        return self._coverage_thread is not None and self._coverage_thread.is_alive()

    # ---------------------------------------------------------------------- lint
    def run_lint(self) -> None:
        if self.project is None:
            self.lintFailed.emit("Open a project folder first.")
            return
        if self._lint_thread is not None and self._lint_thread.is_alive():
            return
        self.lintStarted.emit()
        self.busyChanged.emit(True)
        project = self.project.path

        def work() -> None:
            try:
                issues = self.lint_service.run(project)
            except LintError as exc:
                self.lintFailed.emit(str(exc))
                self.busyChanged.emit(self.running)
                return
            self.lint_issues = issues
            self.lintReady.emit(issues)
            self.busyChanged.emit(self.running)

        self._lint_thread = threading.Thread(target=work, name="forge-lint", daemon=True)
        self._lint_thread.start()

    @property
    def lint_busy(self) -> bool:
        return self._lint_thread is not None and self._lint_thread.is_alive()
