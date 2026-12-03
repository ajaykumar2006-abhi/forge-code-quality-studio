"""Test explorer: discovered tests, run controls and live pytest output."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ...core.models import TestRun
from ..context import ForgeContext
from ..widgets.log_view import ConsoleView
from ..widgets.panels import Card, Chip, EmptyState, make_button
from ..widgets.test_tree import TestExplorer


class TestsView(QWidget):
    title = "Tests"
    subtitle = "Discovered pytest tests, selection and live execution"
    key = "tests"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._last_failed: list[str] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Test explorer")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Tests are found with Python's AST; nothing is imported or executed until you run a suite.")
        self.hint.setObjectName("PageHint")
        self.hint.setWordWrap(True)
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.status_chip = Chip("idle", "neutral")
        header.addWidget(self.status_chip)
        layout.addLayout(header)

        controls = Card()
        row = QHBoxLayout()
        row.setSpacing(8)
        self.run_all_button = make_button("Run all", primary=True, icon="play")
        self.run_selected_button = make_button("Run selected", quiet=True)
        self.run_failed_button = make_button("Re-run failed", quiet=True)
        self.cancel_button = make_button("Cancel", quiet=True, danger=True)
        self.cancel_button.setEnabled(False)
        row.addWidget(self.run_all_button)
        row.addWidget(self.run_selected_button)
        row.addWidget(self.run_failed_button)
        row.addWidget(self.cancel_button)
        row.addSpacing(10)
        row.addWidget(QLabel("pytest args"))
        self.args_edit = QLineEdit(self.ctx.settings.get("pytest_args", "-q"))
        self.args_edit.setMaximumWidth(200)
        row.addWidget(self.args_edit)
        row.addStretch(1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedWidth(160)
        self.progress.hide()
        row.addWidget(self.progress)
        controls.layout().addLayout(row)
        layout.addWidget(controls)

        self.empty = EmptyState(
            "No project open",
            "Open a project from the dashboard; its test files will be listed here.",
            "⚒",
        )
        layout.addWidget(self.empty, 1)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)

        tree_card = Card()
        tree_card.add_heading("Discovered tests")
        self.explorer = TestExplorer()
        tree_card.layout().addWidget(self.explorer, 1)
        self.splitter.addWidget(tree_card)

        console_card = Card()
        console_row = QHBoxLayout()
        heading = QLabel("PYTEST OUTPUT")
        heading.setObjectName("SectionTitle")
        console_row.addWidget(heading)
        console_row.addStretch(1)
        self.summary_label = QLabel("No run yet")
        self.summary_label.setObjectName("Small")
        console_row.addWidget(self.summary_label)
        self.clear_button = make_button("Clear", quiet=True)
        console_row.addWidget(self.clear_button)
        console_card.layout().addLayout(console_row)
        self.console = ConsoleView()
        console_card.layout().addWidget(self.console, 1)
        self.splitter.addWidget(console_card)
        self.splitter.setSizes([480, 780])
        layout.addWidget(self.splitter, 1)

        self.run_all_button.clicked.connect(self._run_all)
        self.run_selected_button.clicked.connect(self._run_selected)
        self.run_failed_button.clicked.connect(self._run_failed)
        self.cancel_button.clicked.connect(self.ctx.controller.cancel)
        self.clear_button.clicked.connect(self.console.clear)
        self.args_edit.editingFinished.connect(self._save_args)

        controller = self.ctx.controller
        controller.projectChanged.connect(self._on_project)
        controller.runStarted.connect(self._on_started)
        controller.runOutput.connect(self.console.append_line)
        controller.runFinished.connect(self._on_finished)
        controller.runFailed.connect(self._on_failed)
        self._on_project(controller.project)

    # ------------------------------------------------------------------ actions
    def _save_args(self) -> None:
        self.ctx.settings.set("pytest_args", self.args_edit.text().strip() or "-q")

    def _run_all(self) -> None:
        self._save_args()
        self.ctx.controller.run_tests()

    def _run_selected(self) -> None:
        nodeids = self.explorer.selected_nodeids()
        if not nodeids:
            self.ctx.notify("Select test cases or a file first", "amber")
            return
        self._save_args()
        self.ctx.controller.run_tests([*self._args(), *nodeids])

    def _run_failed(self) -> None:
        if not self._last_failed:
            self.ctx.notify("No failed tests to re-run", "amber")
            return
        self.ctx.controller.run_tests([*self._args(), *self._last_failed])

    def _args(self) -> list[str]:
        return (self.args_edit.text().strip() or "-q").split()

    # ------------------------------------------------------------------ signals
    def _on_project(self, project) -> None:
        self.empty.setVisible(project is None)
        self.splitter.setVisible(project is not None)
        self.explorer.set_project(project)
        if project is not None:
            self.hint.setText(f"{project.name} · {project.total_tests} tests in {len(project.test_files)} files")
            run = self.ctx.controller.last_run
            if run is not None:
                self.explorer.apply_results(run)
                self._last_failed = [result.nodeid for result in run.failures()]
                self._set_summary(run)

    def _on_started(self) -> None:
        self.console.clear()
        self.status_chip.set_status("running", "amber")
        self.progress.show()
        for button in (self.run_all_button, self.run_selected_button, self.run_failed_button):
            button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.ctx.notify("pytest started", "amber")

    def _on_finished(self, run: TestRun) -> None:
        self.progress.hide()
        for button in (self.run_all_button, self.run_selected_button, self.run_failed_button):
            button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.explorer.apply_results(run)
        self._last_failed = [result.nodeid for result in run.failures()]
        tone = "green" if run.failed + run.errors == 0 and run.total else "red"
        self.status_chip.set_status(
            "passed" if tone == "green" else f"{run.failed + run.errors} failed", tone
        )
        self._set_summary(run)
        self.console.append_line(
            f"\n{run.passed} passed · {run.failed + run.errors} failed · {run.skipped} skipped "
            f"in {run.duration_ms / 1000:.2f}s (exit {run.exit_code})"
        )

    def _set_summary(self, run: TestRun) -> None:
        self.summary_label.setText(
            f"{run.passed}/{run.total} passed · {run.duration_ms / 1000:.2f}s"
        )

    def _on_failed(self, message: str) -> None:
        self.progress.hide()
        for button in (self.run_all_button, self.run_selected_button, self.run_failed_button):
            button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.status_chip.set_status("error", "red")
        self.ctx.notify(message, "red")

    def on_show(self) -> None:
        run = self.ctx.controller.last_run
        if run is not None:
            self.explorer.apply_results(run)
