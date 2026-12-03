"""Shared FORGE UI atoms: cards, chips, stat tiles, charts, toasts."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import theme


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, *, raised: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("PanelFlat" if raised else "Panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

    def add_heading(self, text: str, *, trailing: QWidget | None = None) -> QLabel:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        label = QLabel(text.upper())
        label.setObjectName("SectionTitle")
        row.addWidget(label)
        row.addStretch(1)
        if trailing is not None:
            row.addWidget(trailing)
        self.layout().addLayout(row)
        return label


class Chip(QLabel):
    TONES = {
        "neutral": (theme.TEXT_MUTED, theme.SURFACE_3, theme.BORDER),
        "amber": (theme.AMBER, theme.AMBER_SOFT, "#5B421B"),
        "green": (theme.GREEN, theme.GREEN_SOFT, "#1E4B3A"),
        "red": (theme.RED, theme.RED_SOFT, "#5C262B"),
        "blue": (theme.BLUE, "#16202E", "#2B3E57"),
        "purple": (theme.PURPLE, "#201A2E", "#3B3059"),
    }

    def __init__(self, text: str = "", tone: str = "neutral", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(20)
        self.set_tone(tone)

    def set_tone(self, tone: str) -> None:
        fg, bg, border = self.TONES.get(tone, self.TONES["neutral"])
        self.setStyleSheet(
            f"color: {fg}; background-color: {bg}; border: 1px solid {border};"
            "border-radius: 9px; padding: 1px 8px; font-size: 10px; font-weight: 600;"
        )

    def set_status(self, text: str, tone: str) -> None:
        self.setText(text)
        self.set_tone(tone)


class StatTile(QFrame):
    def __init__(self, label: str, value: str = "—", note: str = "", tone: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PanelFlat")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 10)
        layout.setSpacing(1)
        self._label = QLabel(label.upper())
        self._label.setObjectName("SectionTitle")
        self._value = QLabel(value)
        self._value.setObjectName("Metric")
        if tone:
            self._value.setStyleSheet(f"color: {tone}; font-family: 'JetBrains Mono'; font-size: 24px; font-weight: 600;")
        self._note = QLabel(note)
        self._note.setObjectName("Small")
        self._note.setWordWrap(True)
        layout.addWidget(self._label)
        layout.addWidget(self._value)
        layout.addWidget(self._note)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, value: str, note: str | None = None) -> None:
        self._value.setText(value)
        if note is not None:
            self._note.setText(note)

    @property
    def value_text(self) -> str:
        return self._value.text()


class EmptyState(QWidget):
    def __init__(self, title: str, message: str = "", glyph: str = "◇", action: QPushButton | None = None) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 26, 24, 26)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = QLabel(glyph)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 26px; background: transparent;")
        icon.setMinimumHeight(38)
        heading = QLabel(title)
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet(f"color: {theme.TEXT}; font-size: 13px; font-weight: 600; background: transparent;")
        body = QLabel(message)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.setWordWrap(True)
        body.setObjectName("Muted")
        layout.addWidget(icon)
        layout.addWidget(heading)
        layout.addWidget(body)
        if action is not None:
            layout.addSpacing(6)
            layout.addWidget(action, 0, Qt.AlignmentFlag.AlignCenter)

    def set_message(self, title: str, message: str) -> None:
        labels = self.findChildren(QLabel)
        if len(labels) >= 3:
            labels[1].setText(title)
            labels[2].setText(message)


class ProgressStrip(QWidget):
    """Thin pass/fail proportion bar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._segments: list[tuple[float, str]] = []
        self.setFixedHeight(8)

    def set_segments(self, segments: list[tuple[float, str]]) -> None:
        total = sum(value for value, _ in segments) or 1.0
        self._segments = [(value / total, color) for value, color in segments if value > 0]
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.SURFACE_3))
        painter.drawRoundedRect(QRectF(0, 1, self.width(), 6), 3, 3)
        x = 0.0
        for fraction, color in self._segments:
            width = max(2.0, self.width() * fraction)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(QRectF(x, 1, width, 6), 3, 3)
            x += width
        painter.end()


class TrendChart(QWidget):
    """Two-series line chart (pass rate % and duration seconds)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._points: list[tuple[float, float, float]] = []  # ts, pass rate, duration s
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_points(self, points: list[tuple[float, float, float]]) -> None:
        self._points = points
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(theme.SURFACE))
        if len(self._points) < 2:
            painter.setPen(QColor(theme.TEXT_MUTED))
            painter.setFont(theme.ui_font(11))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Run the suite at least twice to see a trend")
            painter.end()
            return
        left, right, top, bottom = 44, 16, 16, 28
        plot_w = max(10, self.width() - left - right)
        plot_h = max(10, self.height() - top - bottom)
        painter.setPen(QPen(QColor(theme.BORDER_SOFT), 1))
        for step in range(5):
            y = top + plot_h * step / 4
            painter.drawLine(int(left), int(y), int(left + plot_w), int(y))
            painter.setPen(QColor(theme.TEXT_DIM))
            painter.setFont(theme.mono_font(8))
            painter.drawText(QRectF(0, y - 7, left - 6, 14), Qt.AlignmentFlag.AlignRight, f"{100 - step * 25}%")
            painter.setPen(QPen(QColor(theme.BORDER_SOFT), 1))

        count = len(self._points)
        peaks = max((duration for _ts, _rate, duration in self._points), default=1.0) or 1.0
        rate_path = []
        duration_path = []
        for index, (_ts, rate, duration) in enumerate(self._points):
            x = left + plot_w * (index / (count - 1))
            rate_y = top + plot_h * (1 - rate / 100.0)
            duration_y = top + plot_h * (1 - duration / peaks)
            rate_path.append(QPointF(x, rate_y))
            duration_path.append(QPointF(x, duration_y))

        painter.setPen(QPen(QColor(theme.AMBER), 2))
        for index in range(1, len(rate_path)):
            painter.drawLine(rate_path[index - 1], rate_path[index])
        painter.setPen(QPen(QColor(theme.BLUE), 1.4, Qt.PenStyle.DashLine))
        for index in range(1, len(duration_path)):
            painter.drawLine(duration_path[index - 1], duration_path[index])

        painter.setBrush(QColor(theme.AMBER))
        painter.setPen(Qt.PenStyle.NoPen)
        for point in rate_path:
            painter.drawEllipse(point, 3, 3)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Duration is normalised to its own maximum, so label that scale on the
        # right edge instead of letting the dashed line imply a pass-rate value.
        painter.setPen(QColor(theme.TEXT_DIM))
        painter.setFont(theme.mono_font(8))
        painter.drawText(QRectF(self.width() - 62, top - 7, 58, 14), Qt.AlignmentFlag.AlignRight, f"{peaks:.1f} s")
        painter.drawText(QRectF(self.width() - 62, top + plot_h - 7, 58, 14), Qt.AlignmentFlag.AlignRight, "0 s")
        painter.setPen(QColor(theme.AMBER))
        painter.drawText(QRectF(left, self.height() - 16, plot_w, 14), Qt.AlignmentFlag.AlignLeft, "pass rate")
        painter.setPen(QColor(theme.BLUE))
        painter.drawText(QRectF(left, self.height() - 16, plot_w, 14), Qt.AlignmentFlag.AlignRight, "duration")
        painter.end()


class Toast(QFrame):
    def __init__(self, parent: QWidget, message: str, tone: str = "amber", timeout_ms: int = 3800) -> None:
        super().__init__(parent)
        fg, _bg, border = Chip.TONES.get(tone, Chip.TONES["amber"])
        self.setStyleSheet(
            f"QFrame {{ background-color: {theme.SURFACE_2}; border: 1px solid {border};"
            f" border-left: 3px solid {fg}; border-radius: 5px; }}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 14, 8)
        label = QLabel(message)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {theme.TEXT}; font-size: 12px; background: transparent; border: none;")
        layout.addWidget(label)
        self.setMaximumWidth(430)
        self.adjustSize()
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(150)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutQuad)
        QTimer.singleShot(timeout_ms, self._dismiss)

    def present(self, offset: int = 0) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = parent.width() - self.width() - 22
        y = parent.height() - self.height() - 42 - offset
        self.move(max(0, x), y)
        self.show()
        self.raise_()
        self._fade.start()

    def _dismiss(self) -> None:
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.deleteLater)
        self._fade.start()


class ToastHost:
    def __init__(self, parent: QWidget) -> None:
        self._parent = parent
        self._active: list[Toast] = []

    def show(self, message: str, tone: str = "amber") -> None:
        alive = []
        for toast in self._active:
            try:
                if toast.isVisible():
                    alive.append(toast)
            except RuntimeError:
                continue
        self._active = alive
        toast = Toast(self._parent, message, tone)
        toast.present(offset=len(self._active) * 52)
        self._active.append(toast)

    def clear(self) -> None:
        for toast in self._active:
            try:
                toast.hide()
                toast.deleteLater()
            except RuntimeError:
                continue
        self._active.clear()


def make_button(
    text: str,
    *,
    primary: bool = False,
    quiet: bool = False,
    danger: bool = False,
    icon: str | None = None,
) -> QPushButton:
    button = QPushButton(text)
    if primary:
        button.setProperty("primary", "true")
    if quiet:
        button.setProperty("quiet", "true")
    if danger:
        button.setProperty("danger", "true")
    if icon:
        button.setIcon(theme.make_icon(icon, "#18181B" if primary else theme.TEXT_MUTED, 15))
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def mono_label(text: str, size: int = 11, color: str = theme.TEXT_MUTED) -> QLabel:
    label = QLabel(text)
    label.setFont(theme.mono_font(size))
    label.setStyleSheet(f"color: {color}; background: transparent;")
    return label


def heading_font(size: int = 13) -> QFont:
    return theme.ui_font(size, QFont.Weight.DemiBold)


def hline() -> QFrame:
    frame = QFrame()
    frame.setObjectName("Divider")
    frame.setFixedHeight(1)
    return frame
