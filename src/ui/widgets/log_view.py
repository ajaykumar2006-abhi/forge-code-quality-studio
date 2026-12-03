"""Coloured console output for pytest runs."""

from __future__ import annotations

import re

from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QWidget

from .. import theme


class ConsoleView(QPlainTextEdit):
    def __init__(self, parent: QWidget | None = None, max_lines: int = 3000) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setAccessibleName("Console output")
        self.setAccessibleDescription("Read-only log of test, coverage and lint runs")
        self.setFont(theme.mono_font(11))
        self.setMaximumBlockCount(max_lines)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setStyleSheet(
            f"QPlainTextEdit {{ background-color: #0F0F11; color: {theme.TEXT};"
            f" border: 1px solid {theme.BORDER_SOFT}; border-radius: 4px; padding: 6px; }}"
        )

    def append_line(self, text: str) -> None:
        color = theme.TEXT_MUTED
        lowered = text.lower()
        if text.startswith("FAILED") or " error" in lowered or "assertionerror" in lowered:
            color = theme.RED
        elif text.startswith("PASSED") or re.search(r"\bpassed\b", lowered):
            color = theme.GREEN
        elif text.startswith("SKIPPED") or "warning" in lowered:
            color = theme.AMBER
        elif text.startswith("=") or text.startswith("---"):
            color = theme.TEXT_DIM
        elif re.search(r"\b(\d+ passed|\d+ failed|collected)\b", lowered):
            color = theme.AMBER
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        from PySide6.QtGui import QTextCharFormat

        char_format = QTextCharFormat()
        char_format.setForeground(QColor(color))
        cursor.insertText(text + "\n", char_format)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
