"""Run results: filterable table, failure detail and traceback."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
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

from ...core.models import TestCaseResult, TestRun
from .. import theme
from ..context import ForgeContext
from ..widgets.log_view import ConsoleView
from ..widgets.panels import Card, Chip, EmptyState, make_button


def _item(text: str, mono: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
    if mono:
        item.setFont(theme.mono_font(10))
    return item


class ResultsView(QWidget):
    title = "Results"
    subtitle = "Every test case from the last run, with real durations and tracebacks"
    key = "results"

    FILTERS = ("All tests", "Failed only", "Passed only", "Skipped", "Slowest first")

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._rows: list[TestCaseResult] = []
        self._visible: list[TestCaseResult] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Test results")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Run the suite from the Tests screen; results and tracebacks appear here.")
        self.hint.setObjectName("PageHint")
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.run_chip = Chip("no run", "neutral")
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(self.FILTERS)
        self.report_button = make_button("Open reports", quiet=True, icon="report")
        header.addWidget(self.run_chip)
        header.addWidget(self.filter_combo)
        header.addWidget(self.report_button)
        layout.addLayout(header)

        self.empty = EmptyState(
            "No results yet",
            "Run a test suite and FORGE will list every case with its status and duration.",
            "▤",
        )
        layout.addWidget(self.empty, 1)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)

        table_card = Card()
        table_card.add_heading("Cases")
        self.table = QTableWidget(0, 5)
        self.table.setAccessibleName("Test results")
        self.table.setHorizontalHeaderLabels(["Status", "Test", "File", "Duration", "Message"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 90)
        self.table.setColumnWidth(1, 300)
        self.table.setColumnWidth(2, 220)
        self.table.setColumnWidth(3, 100)
        table_card.layout().addWidget(self.table, 1)
        self.splitter.addWidget(table_card)

        detail_card = Card()
        detail_row = QHBoxLayout()
        heading = QLabel("DETAIL")
        heading.setObjectName("SectionTitle")
        self.detail_title = QLabel("Select a test to inspect it")
        self.detail_title.setStyleSheet(f"color: {theme.TEXT}; font-size: 13px; font-weight: 600;")
        self.copy_button = make_button("Copy traceback", quiet=True, icon="copy")
        detail_row.addWidget(heading)
        detail_row.addSpacing(8)
        detail_row.addWidget(self.detail_title, 1)
        detail_row.addWidget(self.copy_button)
        detail_card.layout().addLayout(detail_row)
        self.detail_meta = QLabel("")
        self.detail_meta.setObjectName("Small")
        detail_card.layout().addWidget(self.detail_meta)
        self.traceback = ConsoleView(max_lines=5000)
        detail_card.layout().addWidget(self.traceback, 1)
        self.splitter.addWidget(detail_card)
        self.splitter.setSizes([460, 300])
        layout.addWidget(self.splitter, 1)

        self.filter_combo.currentIndexChanged.connect(self._apply_filter)
        self.table.itemSelectionChanged.connect(self._show_selection)
        self.copy_button.clicked.connect(self._copy)
        self.report_button.clicked.connect(lambda: self.ctx.navigate("reports"))
        self.ctx.controller.runFinished.connect(self._on_run)
        self.ctx.controller.projectChanged.connect(lambda _project: self._on_run(self.ctx.controller.last_run))
        self._on_run(self.ctx.controller.last_run)

    # ------------------------------------------------------------------ render
    def _on_run(self, run: TestRun | None) -> None:
        self.empty.setVisible(run is None or not run.results)
        self.splitter.setVisible(run is not None and bool(run.results))
        if run is None:
            self.run_chip.set_status("no run", "neutral")
            return
        self._rows = list(run.results)
        self.hint.setText(
            f"{run.project_name} · {run.total} cases · {run.duration_ms / 1000:.2f}s · exit code {run.exit_code}"
        )
        tone = "green" if run.failed + run.errors == 0 else "red"
        self.run_chip.set_status(
            f"{run.passed} passed · {run.failed + run.errors} failed · {run.skipped} skipped", tone
        )
        self._apply_filter()

    def _apply_filter(self) -> None:
        mode = self.filter_combo.currentText()
        rows = list(self._rows)
        if mode == "Failed only":
            rows = [row for row in rows if row.status in ("failed", "error")]
        elif mode == "Passed only":
            rows = [row for row in rows if row.status == "passed"]
        elif mode == "Skipped":
            rows = [row for row in rows if row.status == "skipped"]
        elif mode == "Slowest first":
            rows = sorted(rows, key=lambda row: row.duration_ms, reverse=True)
        self._visible = rows
        self.table.setRowCount(len(rows))
        for index, result in enumerate(rows):
            status = _item(result.status.upper())
            status.setForeground(QColor(theme.STATUS_COLORS.get(result.status, theme.TEXT)))
            self.table.setItem(index, 0, status)
            self.table.setItem(index, 1, _item(result.nodeid.split("::", 1)[-1] if "::" in result.nodeid else result.name))
            self.table.setItem(index, 2, _item(result.file, mono=True))
            self.table.setItem(index, 3, _item(f"{result.duration_ms:.1f} ms", mono=True))
            self.table.setItem(index, 4, _item(result.message[:220]))
        if rows:
            self.table.selectRow(0)
            self._show_selection()
        else:
            self.traceback.setPlainText("")
            self.detail_title.setText("No cases match this filter")
            self.detail_meta.setText("")

    def _show_selection(self) -> None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return
        index = rows[0].row()
        if not (0 <= index < len(self._visible)):
            return
        result = self._visible[index]
        self.detail_title.setText(result.nodeid)
        self.detail_meta.setText(
            f"{result.status} · {result.duration_ms:.1f} ms · {result.file}"
            + (f" · {result.message}" if result.message else "")
        )
        details = result.details.strip() if result.details else ""
        if not details:
            details = result.message or "No failure output was captured for this test."
        self.traceback.setPlainText(details)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.traceback.toPlainText())
        self.ctx.notify("Traceback copied", "green")

    def on_show(self) -> None:
        self._on_run(self.ctx.controller.last_run)
