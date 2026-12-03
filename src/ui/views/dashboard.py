"""Quality dashboard: project overview, last run, recent history and failures."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.models import ProjectInfo, TestRun
from .. import theme
from ..context import ForgeContext
from ..widgets.panels import Card, Chip, EmptyState, ProgressStrip, StatTile, make_button


class DashboardView(QWidget):
    title = "Dashboard"
    subtitle = "Project health, last run and the failures that matter"
    key = "dashboard"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Quality dashboard")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Open a Python project to discover its tests, then run them with pytest.")
        self.hint.setObjectName("PageHint")
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.sample_button = make_button("Open sample project", quiet=True)
        self.open_button = make_button("Open project…", primary=True, icon="folder")
        header.addWidget(self.sample_button)
        header.addWidget(self.open_button)
        outer.addLayout(header)

        self.empty = EmptyState(
            "No project open",
            "Choose a folder containing a pytest suite — or open the bundled sample project to explore FORGE.",
            "⚒",
            action=make_button("Open project…", primary=True, icon="folder"),
        )
        outer.addWidget(self.empty, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.body_layout = QVBoxLayout(body)
        self.body_layout.setContentsMargins(0, 0, 6, 0)
        self.body_layout.setSpacing(10)

        self.project_card = Card()
        self.project_name = QLabel("—")
        self.project_name.setStyleSheet(f"color: {theme.TEXT}; font-size: 18px; font-weight: 600;")
        self.project_path = QLabel("")
        self.project_path.setObjectName("Mono")
        self.project_readme = QLabel("")
        self.project_readme.setObjectName("Small")
        self.project_readme.setWordWrap(True)
        heading_row = QHBoxLayout()
        heading_row.addWidget(self.project_name)
        heading_row.addStretch(1)
        self.tooling_chip = Chip("pytest", "amber")
        self.git_chip = Chip("git", "neutral")
        heading_row.addWidget(self.tooling_chip)
        heading_row.addWidget(self.git_chip)
        self.project_card.layout().addLayout(heading_row)
        self.project_card.layout().addWidget(self.project_path)
        self.project_card.layout().addWidget(self.project_readme)
        self.body_layout.addWidget(self.project_card)

        tiles = QHBoxLayout()
        tiles.setSpacing(8)
        self.tiles: dict[str, StatTile] = {}
        for key, label in (
            ("discovered", "Tests discovered"),
            ("pass_rate", "Last pass rate"),
            ("failed", "Failures"),
            ("duration", "Last duration"),
            ("coverage", "Coverage"),
            ("lint", "Lint issues"),
        ):
            tile = StatTile(label)
            self.tiles[key] = tile
            tiles.addWidget(tile)
        self.body_layout.addLayout(tiles)

        progress_row = QHBoxLayout()
        self.progress = ProgressStrip()
        self.progress_caption = QLabel("No run yet")
        self.progress_caption.setObjectName("Small")
        progress_row.addWidget(self.progress, 1)
        progress_row.addWidget(self.progress_caption)
        self.body_layout.addLayout(progress_row)

        columns = QHBoxLayout()
        columns.setSpacing(10)
        history_card = Card()
        history_card.add_heading("Recent runs")
        self.history_container = QWidget()
        self.history_layout = QVBoxLayout(self.history_container)
        self.history_layout.setContentsMargins(0, 0, 0, 0)
        self.history_layout.setSpacing(4)
        history_card.layout().addWidget(self.history_container)
        history_card.layout().addStretch(1)
        columns.addWidget(history_card, 1)

        failures_card = Card()
        failures_card.add_heading("Failures in the last run")
        self.failures_container = QWidget()
        self.failures_layout = QVBoxLayout(self.failures_container)
        self.failures_layout.setContentsMargins(0, 0, 0, 0)
        self.failures_layout.setSpacing(4)
        failures_card.layout().addWidget(self.failures_container)
        failures_card.layout().addStretch(1)
        columns.addWidget(failures_card, 1)
        self.body_layout.addLayout(columns, 1)

        actions_card = Card()
        actions_card.add_heading("Quick actions")
        actions = QHBoxLayout()
        self.run_button = make_button("Run test suite", primary=True, icon="play")
        self.coverage_button = make_button("Measure coverage", quiet=True, icon="coverage")
        self.lint_button = make_button("Lint project", quiet=True, icon="lint")
        self.results_button = make_button("View results", quiet=True, icon="report")
        for button in (self.run_button, self.coverage_button, self.lint_button, self.results_button):
            actions.addWidget(button)
        actions.addStretch(1)
        actions_card.layout().addLayout(actions)
        self.body_layout.addWidget(actions_card)
        self.body_layout.addStretch(1)

        scroll.setWidget(body)
        self.scroll = scroll
        outer.addWidget(scroll, 1)

        self.open_button.clicked.connect(self._open_dialog)
        self.empty.findChildren(type(self.open_button))[0].clicked.connect(self._open_dialog)
        self.sample_button.clicked.connect(self._open_sample)
        self.run_button.clicked.connect(self.ctx.controller.run_tests)
        self.coverage_button.clicked.connect(self.ctx.controller.run_coverage)
        self.lint_button.clicked.connect(self.ctx.controller.run_lint)
        self.results_button.clicked.connect(lambda: self.ctx.navigate("results"))

        self.ctx.controller.projectChanged.connect(self._on_project)
        self.ctx.controller.runFinished.connect(self._on_run)
        self.ctx.controller.coverageReady.connect(lambda _summary: self.refresh())
        self.ctx.controller.lintReady.connect(lambda _issues: self.refresh())
        self.refresh()

    # ------------------------------------------------------------------ actions
    def _open_dialog(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Open Python project", str(Path.home()))
        if not path:
            return
        try:
            self.ctx.controller.open_project(path)
            self.ctx.notify(f"Project opened: {Path(path).name}", "green")
        except Exception as exc:
            self.ctx.notify(str(exc), "red")

    def _open_sample(self) -> None:
        try:
            self.ctx.controller.sample_project()
            self.ctx.notify("Sample project opened (one test fails on purpose)", "amber")
        except Exception as exc:
            self.ctx.notify(str(exc), "red")

    def _on_project(self, project: ProjectInfo) -> None:
        self._on_run(self.ctx.controller.last_run)
        self.refresh()

    def _on_run(self, run: TestRun | None) -> None:
        self.refresh()

    # ------------------------------------------------------------------- render
    def refresh(self) -> None:
        controller = self.ctx.controller
        project = controller.project
        self.empty.setVisible(project is None)
        self.scroll.setVisible(project is not None)
        if project is None:
            return
        self.hint.setText(f"{project.path} · {project.total_tests} tests discovered statically from {project.python_files} Python files")
        self.project_name.setText(project.name)
        self.project_path.setText(project.path)
        readme = (project.readme or "").strip().split("\n\n")[0][:240]
        self.project_readme.setText(readme or "No README found in the project root.")
        self.tooling_chip.set_status(project.framework, "amber")
        self.git_chip.setVisible(project.has_git)
        self.tiles["discovered"].set_value(str(project.total_tests), f"{len(project.test_files)} files")

        run = controller.last_run
        if run is None:
            for key in ("pass_rate", "failed", "duration", "coverage", "lint"):
                self.tiles[key].set_value("—", "run the suite")
            self.progress.set_segments([])
            self.progress_caption.setText("No run yet")
        else:
            self.tiles["pass_rate"].set_value(f"{run.pass_rate:.1f}%", f"{run.passed}/{run.total} passed")
            self.tiles["failed"].set_value(str(run.failed + run.errors), f"{run.skipped} skipped")
            self.tiles["duration"].set_value(f"{run.duration_ms / 1000:.2f}s", time.strftime("%H:%M:%S", time.localtime(run.started_at)))
            self.tiles["coverage"].set_value(
                f"{controller.coverage.percent:.1f}%" if controller.coverage else "—",
                "coverage.py" if controller.coverage else "not measured",
            )
            self.tiles["lint"].set_value(str(len(controller.lint_issues)) if controller.lint_issues else "0" if controller.lint_issues is not None else "—", "ruff")
            self.progress.set_segments(
                [
                    (run.passed, theme.GREEN),
                    (run.failed + run.errors, theme.RED),
                    (run.skipped, theme.TEXT_MUTED),
                ]
            )
            self.progress_caption.setText(f"{run.passed} passed · {run.failed + run.errors} failed · {run.skipped} skipped")

        self._render_history(project)
        self._render_failures(run)

    def _render_history(self, project: ProjectInfo) -> None:
        while self.history_layout.count():
            item = self.history_layout.takeAt(0)
            widget = item.widget() if item else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        runs = self.ctx.store.list_runs(project.path, limit=6)
        if not runs:
            label = QLabel("No runs recorded yet.")
            label.setObjectName("Small")
            self.history_layout.addWidget(label)
            return
        for run in runs:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 2, 0, 2)
            stamp = QLabel(time.strftime("%d %b %H:%M", time.localtime(run["ts"])))
            stamp.setObjectName("Mono")
            stamp.setFixedWidth(110)
            result = QLabel(f"{run['passed']}/{run['total']} passed")
            result.setStyleSheet(f"color: {theme.GREEN if run['failed'] == 0 else theme.RED}; font-size: 12px;")
            duration = QLabel(f"{run['duration_ms'] / 1000:.2f}s")
            duration.setObjectName("Small")
            row_layout.addWidget(stamp)
            row_layout.addWidget(result, 1)
            row_layout.addWidget(duration)
            self.history_layout.addWidget(row)

    def _render_failures(self, run: TestRun | None) -> None:
        while self.failures_layout.count():
            item = self.failures_layout.takeAt(0)
            widget = item.widget() if item else None
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        failures = run.failures() if run else []
        if not failures:
            label = QLabel("No failures in the last run." if run else "Run the suite to see failures here.")
            label.setObjectName("Small")
            self.failures_layout.addWidget(label)
            return
        for result in failures[:6]:
            label = QLabel(f"✕  {result.name}")
            label.setStyleSheet(f"color: {theme.RED}; font-size: 12px;")
            label.setToolTip(result.nodeid)
            self.failures_layout.addWidget(label)
            message = QLabel(result.message[:130])
            message.setObjectName("Small")
            message.setContentsMargins(18, 0, 0, 4)
            message.setWordWrap(True)
            self.failures_layout.addWidget(message)

    def on_show(self) -> None:
        self.refresh()
