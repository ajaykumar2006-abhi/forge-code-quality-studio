"""Lint overview driven by Ruff's JSON output."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.models import LintIssue
from .. import theme
from ..context import ForgeContext
from ..widgets.log_view import ConsoleView
from ..widgets.panels import Card, Chip, EmptyState, StatTile, make_button


class LintView(QWidget):
    title = "Lint"
    subtitle = "Static analysis with Ruff, grouped by rule"
    key = "lint"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._issues: list[LintIssue] = []
        self._visible: list[LintIssue] = []
        self._has_run = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Lint")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Ruff checks the open project without caching or modifying it.")
        self.hint.setObjectName("PageHint")
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.chip = Chip("not run", "neutral")
        self.run_button = make_button("Run Ruff", primary=True, icon="lint")
        header.addWidget(self.chip)
        header.addWidget(self.run_button)
        layout.addLayout(header)

        self.empty = EmptyState(
            "No lint results",
            "Run Ruff on the open project to see rule violations grouped by file and rule.",
            "⚠",
        )
        layout.addWidget(self.empty, 1)

        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        top_row = QHBoxLayout()
        tiles = QHBoxLayout()
        tiles.setSpacing(8)
        self.total_tile = StatTile("Total issues")
        self.files_tile = StatTile("Files affected")
        self.rules_tile = StatTile("Distinct rules")
        self.top_rule_tile = StatTile("Most common")
        for tile in (self.total_tile, self.files_tile, self.rules_tile, self.top_rule_tile):
            tiles.addWidget(tile)
        top_row.addLayout(tiles, 1)
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["All issues", "By rule", "By file"])
        self.filter_combo.setMinimumWidth(130)
        top_row.addWidget(self.filter_combo, 0, Qt.AlignmentFlag.AlignTop)
        content_layout.addLayout(top_row)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)

        table_card = Card()
        table_card.add_heading("Violations")
        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName("Lint findings")
        self.table.setHorizontalHeaderLabels(["Rule", "Location", "Message", "Code"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 90)
        self.table.setColumnWidth(1, 260)
        self.table.setColumnWidth(3, 60)
        table_card.layout().addWidget(self.table, 1)
        self.splitter.addWidget(table_card)

        detail_card = Card()
        self.detail_title = QLabel("Select an issue")
        self.detail_title.setStyleSheet(f"color: {theme.TEXT}; font-size: 13px; font-weight: 600;")
        self.detail_meta = QLabel("")
        self.detail_meta.setObjectName("Small")
        self.detail_meta.setWordWrap(True)
        detail_card.layout().addWidget(self.detail_title)
        detail_card.layout().addWidget(self.detail_meta)
        self.source = ConsoleView(max_lines=200)
        detail_card.layout().addWidget(self.source, 1)
        self.splitter.addWidget(detail_card)
        self.splitter.setSizes([520, 220])
        content_layout.addWidget(self.splitter, 1)
        layout.addWidget(self.content, 1)

        self.run_button.clicked.connect(self.ctx.controller.run_lint)
        self.table.itemSelectionChanged.connect(self._show_issue)
        self.filter_combo.currentIndexChanged.connect(self._apply_filter)
        self.ctx.controller.lintStarted.connect(self._on_started)
        self.ctx.controller.lintFailed.connect(self._on_failed)
        self.ctx.controller.lintReady.connect(self._on_ready)
        self.ctx.controller.projectChanged.connect(lambda _project: self.reset())
        if self.ctx.controller.lint_issues:
            self._on_ready(self.ctx.controller.lint_issues)

    # ------------------------------------------------------------------ signals
    def reset(self) -> None:
        self._issues = []
        self._has_run = False
        self.empty.setVisible(True)
        self.content.setVisible(False)
        self.chip.set_status("not run", "neutral")

    def _on_started(self) -> None:
        self.run_button.setEnabled(False)
        self.chip.set_status("running…", "amber")

    def _on_failed(self, message: str) -> None:
        self.run_button.setEnabled(True)
        self.chip.set_status("failed", "red")
        self.ctx.notify(message, "red")

    def _on_ready(self, issues: list[LintIssue]) -> None:
        self.run_button.setEnabled(True)
        self._render(issues)
        self.ctx.notify(f"Ruff finished: {len(issues)} issue(s)", "green" if not issues else "amber")

    def _render(self, issues: list[LintIssue]) -> None:
        self._issues = list(issues)
        self._has_run = True
        self.empty.setVisible(False)
        self.content.setVisible(True)
        tone = "green" if not issues else "amber"
        self.chip.set_status(f"{len(issues)} issue{'s' if len(issues) != 1 else ''}", tone)
        self._render_tiles()
        self._apply_filter()

    def _render_tiles(self) -> None:
        issues = self._issues
        self.total_tile.set_value(str(len(issues)), "ruff check")
        self.files_tile.set_value(str(len({issue.file for issue in issues})), "source files")
        codes = Counter(issue.code for issue in issues)
        self.rules_tile.set_value(str(len(codes)), "distinct rule codes")
        top = codes.most_common(1)
        self.top_rule_tile.set_value(top[0][0] if top else "—", f"{top[0][1]} occurrences" if top else "clean")

    # ------------------------------------------------------------------- table
    def _apply_filter(self) -> None:
        mode = self.filter_combo.currentText()
        issues = list(self._issues)
        if mode == "By rule":
            issues.sort(key=lambda issue: (issue.code, issue.file, issue.line))
        elif mode == "By file":
            issues.sort(key=lambda issue: (issue.file, issue.line))
        self._visible = issues
        self.table.setRowCount(len(issues))
        for index, issue in enumerate(issues):
            code_item = QTableWidgetItem(issue.code)
            code_item.setForeground(QColor(theme.AMBER))
            self.table.setItem(index, 0, code_item)
            self.table.setItem(index, 1, QTableWidgetItem(issue.location))
            self.table.setItem(index, 2, QTableWidgetItem(issue.message))
            self.table.setItem(index, 3, QTableWidgetItem(str(issue.line)))
        if issues:
            self.table.selectRow(0)
            self._show_issue()
        else:
            self.detail_title.setText("No issues — the project is clean for the configured Ruff rules")
            self.detail_meta.setText("")
            self.source.setPlainText("")

    def _show_issue(self) -> None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return
        index = rows[0].row()
        if not (0 <= index < len(self._visible)):
            return
        issue = self._visible[index]
        self.detail_title.setText(f"{issue.code} · {issue.message}")
        self.detail_meta.setText(
            issue.location + (f" · docs: {issue.url}" if issue.url else "")
        )
        project = self.ctx.controller.project_path
        snippet = ""
        if project is not None:
            try:
                lines = Path(project, issue.file).read_text(encoding="utf-8", errors="replace").splitlines()
                start = max(1, issue.line - 2)
                end = min(len(lines), issue.line + 2)
                snippet = "\n".join(
                    f"{'>' if number == issue.line else ' '} {number:>4}  {lines[number - 1]}"
                    for number in range(start, end + 1)
                )
            except OSError as exc:
                snippet = f"Cannot read source: {exc}"
        self.source.setPlainText(snippet or "No source available for this issue.")

    def on_show(self) -> None:
        if self._has_run:
            self._render(self.ctx.controller.lint_issues)
