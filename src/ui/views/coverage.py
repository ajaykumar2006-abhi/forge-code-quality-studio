"""Coverage: overall percentage, per-file table and source inspection."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.models import CoverageSummary
from .. import theme
from ..context import ForgeContext
from ..widgets.log_view import ConsoleView
from ..widgets.panels import Card, Chip, EmptyState, StatTile, make_button


class CoverageView(QWidget):
    title = "Coverage"
    subtitle = "Line coverage measured with coverage.py"
    key = "coverage"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._files: list = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Coverage")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Runs pytest under coverage.py inside a temporary workspace so your project stays clean.")
        self.hint.setObjectName("PageHint")
        self.hint.setWordWrap(True)
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.chip = Chip("not measured", "neutral")
        self.run_button = make_button("Measure coverage", primary=True, icon="coverage")
        header.addWidget(self.chip)
        header.addWidget(self.run_button)
        layout.addLayout(header)

        self.empty = EmptyState(
            "No coverage data",
            "Measure coverage for the open project. FORGE runs the suite with coverage.py and parses its JSON report.",
            "◔",
        )
        layout.addWidget(self.empty, 1)

        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        tiles = QHBoxLayout()
        tiles.setSpacing(8)
        self.tiles: dict[str, StatTile] = {}
        for key, label in (
            ("percent", "Overall coverage"),
            ("statements", "Statements"),
            ("covered", "Covered"),
            ("missing", "Missed"),
            ("files", "Files measured"),
        ):
            tile = StatTile(label)
            self.tiles[key] = tile
            tiles.addWidget(tile)
        content_layout.addLayout(tiles)

        bar_row = QHBoxLayout()
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setStyleSheet(
            f"QProgressBar {{ background: {theme.SURFACE_3}; border-radius: 4px; }}"
            f"QProgressBar::chunk {{ background: {theme.AMBER}; border-radius: 4px; }}"
        )
        self.bar_caption = QLabel("")
        self.bar_caption.setObjectName("Small")
        bar_row.addWidget(self.bar, 1)
        bar_row.addWidget(self.bar_caption)
        content_layout.addLayout(bar_row)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)

        table_card = Card()
        table_card.add_heading("Files")
        self.table = QTableWidget(0, 4)
        self.table.setAccessibleName("Coverage by file")
        self.table.setHorizontalHeaderLabels(["File", "Statements", "Missing", "Cover"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 90), (2, 80), (3, 70)):
            self.table.setColumnWidth(column, width)
        table_card.layout().addWidget(self.table, 1)
        self.splitter.addWidget(table_card)

        detail_card = Card()
        self.detail_title = QLabel("Select a file")
        self.detail_title.setObjectName("Mono")
        self.detail_meta = QLabel("")
        self.detail_meta.setObjectName("Small")
        detail_card.layout().addWidget(self.detail_title)
        detail_card.layout().addWidget(self.detail_meta)
        self.source = ConsoleView(max_lines=6000)
        detail_card.layout().addWidget(self.source, 1)
        self.splitter.addWidget(detail_card)
        self.splitter.setSizes([480, 720])
        content_layout.addWidget(self.splitter, 1)
        layout.addWidget(self.content, 1)

        self.run_button.clicked.connect(self.ctx.controller.run_coverage)
        self.table.itemSelectionChanged.connect(self._show_file)
        self.ctx.controller.coverageStarted.connect(self._on_started)
        self.ctx.controller.coverageFailed.connect(self._on_failed)
        self.ctx.controller.coverageReady.connect(self._on_ready)
        self.ctx.controller.projectChanged.connect(lambda _project: self.refresh())
        self.refresh()

    # ------------------------------------------------------------------ actions
    def refresh(self) -> None:
        summary = self.ctx.controller.coverage
        self.empty.setVisible(summary is None)
        self.content.setVisible(summary is not None)
        if summary is None:
            self.chip.set_status("not measured", "neutral")
            return
        self._render(summary)

    def _on_started(self) -> None:
        self.run_button.setEnabled(False)
        self.chip.set_status("measuring…", "amber")
        self.ctx.notify("Measuring coverage with coverage.py", "amber")

    def _on_failed(self, message: str) -> None:
        self.run_button.setEnabled(True)
        self.chip.set_status("failed", "red")
        self.ctx.notify(message, "red")

    def _on_ready(self, summary: CoverageSummary) -> None:
        self.run_button.setEnabled(True)
        tone = "green" if summary.percent >= 80 else ("amber" if summary.percent >= 60 else "red")
        self.chip.set_status(f"{summary.percent:.1f}%", tone)
        self._render(summary)
        self.ctx.notify(f"Coverage measured: {summary.percent:.1f}%", tone)

    def _render(self, summary: CoverageSummary) -> None:
        self.tiles["percent"].set_value(f"{summary.percent:.1f}%", "line coverage")
        self.tiles["statements"].set_value(f"{summary.total_statements:,}", "across measured files")
        self.tiles["covered"].set_value(f"{summary.covered_statements:,}", "executed lines")
        self.tiles["missing"].set_value(
            f"{summary.total_statements - summary.covered_statements:,}", "never executed"
        )
        self.tiles["files"].set_value(str(len(summary.files)), f"source: {summary.source}")
        self.bar.setValue(int(summary.percent))
        weakest = summary.weakest(1)
        self.bar_caption.setText(
            f"{summary.percent:.1f}% of {summary.total_statements:,} statements"
            + (f" · weakest: {weakest[0].path} ({weakest[0].percent:.0f}%)" if weakest else "")
        )
        self._files = sorted(summary.files, key=lambda item: item.percent)
        self.table.setRowCount(len(self._files))
        for index, file in enumerate(self._files):
            self.table.setItem(index, 0, QTableWidgetItem(file.path))
            for column, text in ((1, str(file.statements)), (2, str(file.missing))):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(index, column, item)
            percent_item = QTableWidgetItem(f"{file.percent:.1f}%")
            percent_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            color = theme.GREEN if file.percent >= 80 else (theme.AMBER if file.percent >= 60 else theme.RED)
            percent_item.setForeground(QColor(color))
            self.table.setItem(index, 3, percent_item)
        if self._files:
            self.table.selectRow(0)
            self._show_file()

    def _show_file(self) -> None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return
        index = rows[0].row()
        if not (0 <= index < len(self._files)):
            return
        file = self._files[index]
        self.detail_title.setText(file.path)
        self.detail_meta.setText(
            f"{file.percent:.1f}% covered · {file.covered}/{file.statements} statements · {file.missing} missing"
        )
        project = self.ctx.controller.project_path
        if project is None:
            self.source.setPlainText(file.path)
            return
        path = Path(project, file.path)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            self.source.setPlainText(f"Cannot read {path}: {exc}")
            return
        lines = text.splitlines()
        numbered = [f"{number:>4}  {line}" for number, line in enumerate(lines[:800], start=1)]
        self.source.setPlainText("\n".join(numbered))

    def on_show(self) -> None:
        self.refresh()
