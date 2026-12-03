"""Reports, CI workflow generation and persisted settings."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...core.models import TestRun, WorkflowSpec
from ...services.actions_gen import generate_workflow, preview_path, write_workflow
from ...services.reports import ReportError, export_html, export_json, export_pdf
from ..context import ForgeContext
from ..widgets.log_view import ConsoleView
from ..widgets.panels import Card, Chip, StatTile, make_button


class ReportsView(QWidget):
    title = "Reports"
    subtitle = "Export run reports, generate CI and tune FORGE's preferences"
    key = "reports"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Reports & automation")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Reports are generated from the last real run; CI workflows come from your project's own layout.")
        self.hint.setObjectName("PageHint")
        self.hint.setWordWrap(True)
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.status_chip = Chip("ready", "neutral")
        header.addWidget(self.status_chip)
        outer.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 6, 0)
        body_layout.setSpacing(10)

        # ------------------------------------------------------------- report card
        report_card = Card()
        report_card.add_heading("Run report")
        self.report_summary = QLabel("Run a test suite to enable report exports.")
        self.report_summary.setObjectName("Small")
        self.report_summary.setWordWrap(True)
        report_card.layout().addWidget(self.report_summary)

        tiles = QHBoxLayout()
        tiles.setSpacing(8)
        self.total_tile = StatTile("Cases")
        self.pass_tile = StatTile("Passed")
        self.fail_tile = StatTile("Failed")
        self.coverage_tile = StatTile("Coverage")
        self.lint_tile = StatTile("Lint issues")
        for tile in (self.total_tile, self.pass_tile, self.fail_tile, self.coverage_tile, self.lint_tile):
            tiles.addWidget(tile)
        report_card.layout().addLayout(tiles)

        export_row = QHBoxLayout()
        export_row.addWidget(QLabel("Export as"))
        self.json_button = make_button("JSON", quiet=True)
        self.html_button = make_button("HTML", quiet=True)
        self.pdf_button = make_button("PDF", primary=True, icon="report")
        export_row.addWidget(self.json_button)
        export_row.addWidget(self.html_button)
        export_row.addWidget(self.pdf_button)
        export_row.addStretch(1)
        self.report_dir_label = QLabel("saved under reports/")
        self.report_dir_label.setToolTip(str(self.ctx.paths.report_dir))
        self.report_dir_label.setObjectName("Mono")
        export_row.addWidget(self.report_dir_label)
        report_card.layout().addLayout(export_row)
        body_layout.addWidget(report_card)

        # ----------------------------------------------------------------- CI card
        ci_card = Card()
        ci_card.add_heading("GitHub Actions")
        ci_grid = QHBoxLayout()
        ci_left = QVBoxLayout()
        ci_left.setSpacing(6)
        self.ci_hint = QLabel("Preview is generated for the open project; writing creates .github/workflows/ci.yml.")
        self.ci_hint.setObjectName("Small")
        self.ci_hint.setWordWrap(True)
        ci_left.addWidget(self.ci_hint)
        self.ci_path_label = QLabel("")
        self.ci_path_label.setObjectName("Mono")
        ci_left.addWidget(self.ci_path_label)

        row_one = QHBoxLayout()
        row_one.addWidget(QLabel("Python versions"))
        self.versions_edit = QLineEdit(", ".join(self.ctx.settings.get("python_versions", ["3.11", "3.12"])))
        self.versions_edit.setMaximumWidth(150)
        row_one.addWidget(self.versions_edit)
        row_one.addSpacing(10)
        row_one.addWidget(QLabel("Runners"))
        self.os_combo = QComboBox()
        self.os_combo.addItems(["ubuntu-latest", "ubuntu + windows", "ubuntu + windows + macos"])
        row_one.addWidget(self.os_combo)
        row_one.addStretch(1)
        ci_left.addLayout(row_one)

        row_two = QHBoxLayout()
        self.lint_check = QCheckBox("Ruff lint step")
        self.lint_check.setChecked(True)
        self.coverage_check = QCheckBox("Coverage step")
        self.coverage_check.setChecked(True)
        self.schedule_edit = QLineEdit()
        self.schedule_edit.setPlaceholderText("Cron (optional), e.g. 0 6 * * 1")
        self.schedule_edit.setMaximumWidth(280)
        row_two.addWidget(self.lint_check)
        row_two.addWidget(self.coverage_check)
        row_two.addSpacing(10)
        row_two.addWidget(self.schedule_edit)
        row_two.addStretch(1)
        ci_left.addLayout(row_two)

        action_row = QHBoxLayout()
        self.preview_button = make_button("Refresh preview", quiet=True, icon="refresh")
        self.write_button = make_button("Write workflow", primary=True, icon="bolt")
        self.overwrite_check = QCheckBox("Overwrite existing")
        action_row.addWidget(self.preview_button)
        action_row.addWidget(self.write_button)
        action_row.addWidget(self.overwrite_check)
        action_row.addStretch(1)
        ci_left.addLayout(action_row)
        ci_grid.addLayout(ci_left, 1)
        self.ci_preview = ConsoleView(max_lines=200)
        self.ci_preview.setMinimumWidth(320)
        ci_grid.addWidget(self.ci_preview, 1)
        ci_card.layout().addLayout(ci_grid)
        body_layout.addWidget(ci_card)

        # ----------------------------------------------------------- settings card
        settings_card = Card()
        settings_card.add_heading("Preferences")
        settings_grid = QHBoxLayout()
        settings_left = QVBoxLayout()
        settings_left.setSpacing(6)
        args_row = QHBoxLayout()
        args_row.addWidget(QLabel("Default pytest args"))
        self.args_edit = QLineEdit(self.ctx.settings.get("pytest_args", "-q"))
        args_row.addWidget(self.args_edit)
        settings_left.addLayout(args_row)

        timeout_row = QHBoxLayout()
        timeout_row.addWidget(QLabel("Run timeout"))
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(10, 7200)
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.setValue(int(self.ctx.settings.get("timeout_s", 900)))
        timeout_row.addWidget(self.timeout_spin)
        timeout_row.addSpacing(12)
        timeout_row.addWidget(QLabel("Console lines"))
        self.lines_spin = QSpinBox()
        self.lines_spin.setRange(200, 50_000)
        self.lines_spin.setSingleStep(500)
        self.lines_spin.setValue(int(self.ctx.settings.get("max_output_lines", 3000)))
        timeout_row.addWidget(self.lines_spin)
        settings_left.addLayout(timeout_row)

        source_row = QHBoxLayout()
        source_row.addWidget(QLabel("Coverage source"))
        self.source_combo = QComboBox()
        self.source_combo.addItems(["auto", "src", "app", "lib", "."])
        self.source_combo.setCurrentText(str(self.ctx.settings.get("coverage_source", "auto")))
        source_row.addWidget(self.source_combo)
        source_row.addSpacing(12)
        self.auto_lint_check = QCheckBox("Suggest lint after each run")
        self.auto_lint_check.setChecked(bool(self.ctx.settings.get("auto_lint", True)))
        source_row.addWidget(self.auto_lint_check)
        settings_left.addLayout(source_row)

        settings_right = QVBoxLayout()
        settings_right.setSpacing(6)
        data_row = QHBoxLayout()
        data_row.addWidget(QLabel("Data folder"))
        data_label = QLabel(self.ctx.paths.root.name or str(self.ctx.paths.root))
        data_label.setObjectName("Mono")
        data_label.setToolTip(str(self.ctx.paths.root))
        data_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        data_row.addWidget(data_label, 1)
        settings_right.addLayout(data_row)
        history_row = QHBoxLayout()
        self.save_button = make_button("Save preferences", primary=True, icon="check")
        self.clear_history_button = make_button("Clear run history", quiet=True, danger=True)
        history_row.addWidget(self.save_button)
        history_row.addWidget(self.clear_history_button)
        history_row.addStretch(1)
        settings_right.addLayout(history_row)
        settings_right.addStretch(1)
        settings_grid.addLayout(settings_left, 2)
        settings_grid.addLayout(settings_right, 1)
        settings_card.layout().addLayout(settings_grid)
        body_layout.addWidget(settings_card)
        body_layout.addStretch(1)

        scroll.setWidget(body)
        self.scroll = scroll
        outer.addWidget(scroll, 1)

        for button, exporter in (
            (self.json_button, export_json),
            (self.html_button, export_html),
            (self.pdf_button, export_pdf),
        ):
            button.clicked.connect(lambda _checked=False, fn=exporter: self._export(fn))
        self.preview_button.clicked.connect(self._refresh_ci)
        self.write_button.clicked.connect(self._write_workflow)
        self.save_button.clicked.connect(self._save_settings)
        self.clear_history_button.clicked.connect(self._clear_history)
        for signal in (
            self.versions_edit.textChanged,
            self.os_combo.currentTextChanged,
            self.lint_check.toggled,
            self.coverage_check.toggled,
            self.schedule_edit.textChanged,
        ):
            signal.connect(self._refresh_ci)

        self.ctx.controller.projectChanged.connect(lambda _project: self._on_project())
        self.ctx.controller.runFinished.connect(lambda _run: self._refresh_summary())
        self.ctx.controller.coverageReady.connect(lambda _summary: self._refresh_summary())
        self.ctx.controller.lintReady.connect(lambda _issues: self._refresh_summary())
        self._on_project()
        self._refresh_summary()

    # ------------------------------------------------------------------ reports
    def _on_project(self) -> None:
        project = self.ctx.controller.project
        if project is not None:
            self.ci_hint.setText(
                f"Preview generated for {project.name}. Writing creates .github/workflows/ci.yml inside the project."
            )
        self._refresh_ci()
        self._refresh_summary()

    def _refresh_summary(self) -> None:
        run: TestRun | None = self.ctx.controller.last_run
        coverage = self.ctx.controller.coverage
        lint = self.ctx.controller.lint_issues
        if run is None or not run.results:
            self.report_summary.setText("Run a test suite to enable report exports.")
            for tile in (self.total_tile, self.pass_tile, self.fail_tile):
                tile.set_value("—")
            self.coverage_tile.set_value("—", "not measured")
            self.lint_tile.set_value("—", "not run")
            for button in (self.json_button, self.html_button, self.pdf_button):
                button.setEnabled(False)
            return
        for button in (self.json_button, self.html_button, self.pdf_button):
            button.setEnabled(True)
        self.report_summary.setText(
            f"{run.project_name} · {run.total} cases in {run.duration_ms / 1000:.2f}s · "
            f"run at {__import__('time').strftime('%d %b %Y %H:%M', __import__('time').localtime(run.started_at))}"
        )
        self.total_tile.set_value(str(run.total), "test cases")
        self.pass_tile.set_value(str(run.passed), "passed")
        self.fail_tile.set_value(str(run.failed + run.errors), "failed")
        self.coverage_tile.set_value(f"{coverage.percent:.1f}%" if coverage else "—", "coverage.py" if coverage else "not measured")
        self.lint_tile.set_value(str(len(lint)) if lint else "0", "ruff")

    def _export(self, exporter) -> None:
        run = self.ctx.controller.last_run
        if run is None or not run.results:
            self.ctx.notify("No completed run to export yet", "amber")
            return
        suffix = {"export_json": "json", "export_html": "html", "export_pdf": "pdf"}.get(exporter.__name__, "txt")
        default = Path(self.ctx.paths.report_dir) / f"{run.project_name or 'run'}-report.{suffix}"
        path, _filter = QFileDialog.getSaveFileName(
            self, "Export report", str(default), f"{suffix.upper()} files (*.{suffix})"
        )
        if not path:
            return
        try:
            target = exporter(run, path, self.ctx.controller.coverage, self.ctx.controller.lint_issues)
        except ReportError as exc:
            self.ctx.notify(str(exc), "red")
            return
        except Exception as exc:  # pragma: no cover - defensive
            self.ctx.notify(f"Export failed: {exc}", "red")
            return
        self.ctx.notify(f"Report saved: {target}", "green")

    # ----------------------------------------------------------------------- CI
    def _spec(self) -> WorkflowSpec:
        project = self.ctx.controller.project
        name = project.name if project else "project"
        install = "pip install pytest ruff coverage"
        if project is not None:
            root = Path(project.path)
            if (root / "requirements-dev.txt").exists():
                install = "pip install -r requirements-dev.txt"
            elif (root / "requirements.txt").exists():
                install = "pip install -r requirements.txt"
        runners = {
            "ubuntu-latest": ["ubuntu-latest"],
            "ubuntu + windows": ["ubuntu-latest", "windows-latest"],
            "ubuntu + windows + macos": ["ubuntu-latest", "windows-latest", "macos-latest"],
        }.get(self.os_combo.currentText(), ["ubuntu-latest"])
        versions = [item.strip() for item in self.versions_edit.text().split(",") if item.strip()] or ["3.12"]
        return WorkflowSpec(
            project_name=name,
            python_versions=versions,
            install_command=install,
            test_command="python -m pytest -q",
            lint=self.lint_check.isChecked(),
            coverage=self.coverage_check.isChecked(),
            schedule=self.schedule_edit.text().strip(),
            os_matrix=runners,
        )

    def _refresh_ci(self) -> None:
        spec = self._spec()
        self.ci_preview.setPlainText(generate_workflow(spec))
        project = self.ctx.controller.project
        if project is not None:
            path = preview_path(project.path)
            self.ci_path_label.setText(
                str(path) + ("" if path.exists() else "  (not written yet)")
            )
        else:
            self.ci_path_label.setText("Open a project to generate a workflow for it.")

    def _write_workflow(self) -> None:
        project = self.ctx.controller.project
        if project is None:
            self.ctx.notify("Open a project first", "amber")
            return
        try:
            target = write_workflow(
                project.path, self._spec(), force=self.overwrite_check.isChecked()
            )
        except FileExistsError:
            self.ctx.notify("ci.yml already exists — tick Overwrite existing to replace it", "amber")
            return
        except OSError as exc:
            self.ctx.notify(f"Could not write workflow: {exc}", "red")
            return
        self.ctx.settings.set("python_versions", self._spec().python_versions)
        self.ctx.notify(f"Workflow written to {target}", "green")
        self._refresh_ci()

    # ----------------------------------------------------------------- settings
    def _save_settings(self) -> None:
        self.ctx.settings.update(
            {
                "pytest_args": self.args_edit.text().strip() or "-q",
                "timeout_s": int(self.timeout_spin.value()),
                "max_output_lines": int(self.lines_spin.value()),
                "auto_lint": self.auto_lint_check.isChecked(),
                "coverage_source": self.source_combo.currentText(),
                "python_versions": self._spec().python_versions,
            }
        )
        self.ctx.notify("Preferences saved", "green")
        self._refresh_ci()

    def _clear_history(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        answer = QMessageBox.question(
            self,
            "Clear run history",
            "Delete every stored run for all projects? API history is kept.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self.ctx.store.clear_runs()
        self.ctx.notify(f"Cleared {removed} run(s)", "green")
        self._refresh_summary()

    def on_show(self) -> None:
        self._refresh_summary()
        self._refresh_ci()
