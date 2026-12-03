"""Discovered-test tree with live run statuses."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.models import ProjectInfo, TestRun
from .. import theme
from .panels import make_button


class TestExplorer(QWidget):
    """Static test discovery tree, updated with results after each run."""

    caseSelected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter tests…")
        self.search.setClearButtonEnabled(True)
        self.expand_button = make_button("Expand", quiet=True)
        self.collapse_button = make_button("Collapse", quiet=True)
        search_row.addWidget(self.search, 1)
        search_row.addWidget(self.expand_button)
        search_row.addWidget(self.collapse_button)
        layout.addLayout(search_row)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(False)
        self.tree.setHeaderLabels(["Test", "Status"])
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(16)
        self.tree.setAlternatingRowColors(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.tree.setColumnWidth(1, 96)
        layout.addWidget(self.tree, 1)

        self.summary = QLabel("No project open")
        self.summary.setObjectName("Small")
        layout.addWidget(self.summary)

        self.search.textChanged.connect(self._filter)
        self.expand_button.clicked.connect(self.tree.expandAll)
        self.collapse_button.clicked.connect(self.tree.collapseAll)
        self.tree.currentItemChanged.connect(self._on_current)

    # ---------------------------------------------------------------- populate
    def set_project(self, project: ProjectInfo | None) -> None:
        self.tree.clear()
        if project is None:
            self.summary.setText("No project open")
            return
        for test_file in project.test_files:
            file_item = QTreeWidgetItem([test_file.path, "pending"])
            file_item.setData(0, Qt.ItemDataRole.UserRole, None)
            file_item.setIcon(0, theme.make_icon("folder", theme.TEXT_MUTED, 14))
            file_item.setForeground(1, QColor(theme.TEXT_DIM))
            if test_file.syntax_error:
                file_item.setToolTip(0, f"Syntax error: {test_file.syntax_error}")
                file_item.setForeground(0, QColor(theme.RED))
            for case in test_file.cases:
                nodeid = f"{test_file.path}::{case}"
                case_item = QTreeWidgetItem([case.split("::")[-1], "pending"])
                case_item.setData(0, Qt.ItemDataRole.UserRole, nodeid)
                case_item.setIcon(0, theme.make_icon("play", theme.TEXT_DIM, 12))
                case_item.setForeground(1, QColor(theme.TEXT_DIM))
                file_item.addChild(case_item)
            self.tree.addTopLevelItem(file_item)
        synced = sum(1 for test_file in project.test_files if test_file.test_count)
        self.summary.setText(
            f"{len(project.test_files)} test files · {project.total_tests} tests · "
            f"{project.python_files} python files · {project.total_lines:,} lines"
            + (f" · {synced} files discovered by AST" if synced else "")
        )
        self.tree.expandToDepth(0)
        self._filter(self.search.text())

    def apply_results(self, run: TestRun) -> None:
        status_by_nodeid = {result.nodeid: result.status for result in run.results}
        for index in range(self.tree.topLevelItemCount()):
            file_item = self.tree.topLevelItem(index)
            statuses = []
            for child_index in range(file_item.childCount()):
                child = file_item.child(child_index)
                nodeid = child.data(0, Qt.ItemDataRole.UserRole)
                status = status_by_nodeid.get(nodeid, "pending")
                statuses.append(status)
                child.setText(1, status)
                child.setForeground(1, QColor(theme.STATUS_COLORS.get(status, theme.TEXT_DIM)))
                child.setIcon(0, theme.make_icon(_icon_for(status), theme.STATUS_COLORS.get(status, theme.TEXT_DIM), 12))
            if statuses:
                failed = any(status in ("failed", "error") for status in statuses)
                passed = all(status in ("passed", "skipped") for status in statuses)
                label = "failed" if failed else ("passed" if passed else "partial")
                file_item.setText(1, label)
                file_item.setForeground(1, QColor(theme.STATUS_COLORS.get(label, theme.TEXT_DIM)))

    def selected_nodeids(self) -> list[str]:
        nodeids = []
        for item in self.tree.selectedItems():
            nodeid = item.data(0, Qt.ItemDataRole.UserRole)
            if nodeid:
                nodeids.append(str(nodeid))
            else:
                for index in range(item.childCount()):
                    child = item.child(index)
                    child_nodeid = child.data(0, Qt.ItemDataRole.UserRole)
                    if child_nodeid:
                        nodeids.append(str(child_nodeid))
        return nodeids

    def _on_current(self, current, _previous) -> None:
        if current is None:
            return
        nodeid = current.data(0, Qt.ItemDataRole.UserRole)
        if nodeid:
            self.caseSelected.emit(str(nodeid))

    def _filter(self, text: str) -> None:
        needle = text.strip().lower()
        for index in range(self.tree.topLevelItemCount()):
            file_item = self.tree.topLevelItem(index)
            file_match = needle in file_item.text(0).lower()
            any_child = False
            for child_index in range(file_item.childCount()):
                child = file_item.child(child_index)
                match = file_match or needle in child.text(0).lower()
                child.setHidden(bool(needle) and not match)
                any_child = any_child or match
            file_item.setHidden(bool(needle) and not any_child)
            if needle and any_child:
                file_item.setExpanded(True)


def _icon_for(status: str) -> str:
    return {"passed": "check", "failed": "x", "error": "x", "skipped": "x"}.get(status, "play")
