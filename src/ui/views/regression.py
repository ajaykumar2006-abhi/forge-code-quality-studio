"""Regression tracking: pass-rate and duration trend across stored runs."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.models import RegressionPoint
from .. import theme
from ..context import ForgeContext
from ..widgets.panels import Card, Chip, EmptyState, StatTile, TrendChart, make_button


class RegressionView(QWidget):
    title = "Regression"
    subtitle = "Pass rate and duration trend from FORGE's own run history"
    key = "regression"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._points: list[RegressionPoint] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("Regression tracker")
        title.setObjectName("PageTitle")
        self.hint = QLabel("Every finished run is stored in FORGE's SQLite history, per project path.")
        self.hint.setObjectName("PageHint")
        intro.addWidget(title)
        intro.addWidget(self.hint)
        header.addLayout(intro, 1)
        self.chip = Chip("no history", "neutral")
        self.refresh_button = make_button("Refresh", quiet=True, icon="refresh")
        header.addWidget(self.chip)
        header.addWidget(self.refresh_button)
        layout.addLayout(header)

        self.empty = EmptyState(
            "No run history yet",
            "Run a test suite on any project and the results become a point on this trend line.",
            "↗",
        )
        layout.addWidget(self.empty, 1)

        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        tiles = QHBoxLayout()
        tiles.setSpacing(8)
        self.runs_tile = StatTile("Recorded runs")
        self.latest_tile = StatTile("Latest pass rate")
        self.best_tile = StatTile("Best pass rate")
        self.duration_tile = StatTile("Median duration")
        self.coverage_tile = StatTile("Latest coverage")
        for tile in (self.runs_tile, self.latest_tile, self.best_tile, self.duration_tile, self.coverage_tile):
            tiles.addWidget(tile)
        content_layout.addLayout(tiles)

        chart_card = Card()
        chart_row = QHBoxLayout()
        heading = QLabel("PASS RATE OVER RUNS")
        heading.setObjectName("SectionTitle")
        legend = QLabel("— pass rate (left)    -- duration (right, own scale)")
        legend.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
        chart_row.addWidget(heading)
        chart_row.addStretch(1)
        chart_row.addWidget(legend)
        chart_card.layout().addLayout(chart_row)
        self.chart = TrendChart()
        chart_card.layout().addWidget(self.chart, 1)
        content_layout.addWidget(chart_card, 1)

        table_card = Card()
        table_card.add_heading("Run history")
        self.table = QTableWidget(0, 7)
        self.table.setAccessibleName("Run history")
        self.table.setHorizontalHeaderLabels(
            ["Run", "When", "Passed", "Failed", "Skipped", "Pass rate", "Duration"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setFixedHeight(210)
        table_card.layout().addWidget(self.table, 1)
        content_layout.addWidget(table_card)
        layout.addWidget(self.content, 1)

        self.refresh_button.clicked.connect(self.refresh)
        self.ctx.controller.runFinished.connect(lambda _run: self.refresh())
        self.ctx.controller.projectChanged.connect(lambda _project: self.refresh())
        self.refresh()

    def refresh(self) -> None:
        project = self.ctx.controller.project
        if project is None:
            self.empty.setVisible(True)
            self.content.setVisible(False)
            self.chip.set_status("no project", "neutral")
            return
        points = self.ctx.store.regression(project.path, limit=40)
        self._points = points
        self.empty.setVisible(not points)
        self.content.setVisible(bool(points))
        self.chip.set_status(f"{len(points)} run{'s' if len(points) != 1 else ''}", "amber" if points else "neutral")
        if not points:
            self.hint.setText(f"{project.name} · no runs stored yet")
            return
        self.hint.setText(f"{project.name} · {len(points)} runs stored for {project.path}")
        latest = points[-1]
        self.runs_tile.set_value(str(len(points)), "in SQLite history")
        self.latest_tile.set_value(f"{latest.pass_rate:.1f}%", f"run #{latest.run_id}")
        self.best_tile.set_value(f"{max(point.pass_rate for point in points):.1f}%", "all runs")
        durations = sorted(point.duration_ms for point in points)
        median = durations[len(durations) // 2]
        self.duration_tile.set_value(f"{median / 1000:.2f}s", "median run")
        covered = [point.coverage_percent for point in points if point.coverage_percent is not None]
        self.coverage_tile.set_value(f"{covered[-1]:.1f}%" if covered else "—", "latest measured")
        self.chart.set_points([(point.ts, point.pass_rate, point.duration_ms / 1000.0) for point in points])

        rows = list(reversed(points))[:40]
        self.table.setRowCount(len(rows))
        for index, point in enumerate(rows):
            values = [
                f"#{point.run_id}",
                time.strftime("%d %b %Y %H:%M", time.localtime(point.ts)),
                str(point.passed),
                str(point.failed),
                str(point.skipped),
                f"{point.pass_rate:.1f}%",
                f"{point.duration_ms / 1000:.2f}s",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column >= 2:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if column == 3 and point.failed:
                    item.setForeground(QColor(theme.RED))
                if column == 5:
                    color = theme.GREEN if point.pass_rate >= 95 else (theme.AMBER if point.pass_rate >= 70 else theme.RED)
                    item.setForeground(QColor(color))
                self.table.setItem(index, column, item)

    def on_show(self) -> None:
        self.refresh()
