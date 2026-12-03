"""FORGE design tokens, stylesheet, fonts and painted icons."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

_ASSETS = Path(__file__).resolve().parents[2] / "assets"
_ICONS = _ASSETS / "icons"

BG = "#18181B"
SURFACE = "#202023"
SURFACE_2 = "#27272A"
SURFACE_3 = "#303035"
BORDER = "#3F3F46"
BORDER_SOFT = "#2C2C31"
TEXT = "#F4F4F5"
TEXT_MUTED = "#A1A1AA"
TEXT_DIM = "#8B8B95"
AMBER = "#F59E0B"
AMBER_DARK = "#B45309"
AMBER_SOFT = "#2A2114"
GREEN = "#34D399"
GREEN_SOFT = "#11291F"
RED = "#F87171"
RED_SOFT = "#2A1518"
BLUE = "#60A5FA"
PURPLE = "#A78BFA"

UI_FAMILY = "Space Grotesk"
MONO_FAMILY = "JetBrains Mono"

STATUS_COLORS = {
    "passed": GREEN,
    "failed": RED,
    "error": RED,
    "skipped": TEXT_MUTED,
    "ok": GREEN,
    "warn": AMBER,
    "info": BLUE,
}


def ui_font(size_px: int = 13, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(UI_FAMILY)
    font.setPixelSize(size_px)
    font.setWeight(weight)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    if not font.exactMatch():
        font.setFamily("DejaVu Sans")
    return font


def mono_font(size_px: int = 12, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(MONO_FAMILY)
    font.setPixelSize(size_px)
    font.setWeight(weight)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    if not font.exactMatch():
        font.setFamily("DejaVu Sans Mono")
    return font


def load_fonts(assets_dir: Path) -> dict[str, str]:
    loaded: dict[str, str] = {}
    fonts_dir = assets_dir / "fonts"
    if not fonts_dir.exists():
        return loaded
    for path in sorted(fonts_dir.glob("*.ttf")):
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                loaded[path.name] = families[0]
    return loaded


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(palette.ColorRole.Window, QColor(BG))
    palette.setColor(palette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(palette.ColorRole.Base, QColor(SURFACE))
    palette.setColor(palette.ColorRole.AlternateBase, QColor(SURFACE_2))
    palette.setColor(palette.ColorRole.Text, QColor(TEXT))
    palette.setColor(palette.ColorRole.Button, QColor(SURFACE_2))
    palette.setColor(palette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(palette.ColorRole.Highlight, QColor(AMBER_DARK))
    palette.setColor(palette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(palette.ColorRole.ToolTipBase, QColor(SURFACE_3))
    palette.setColor(palette.ColorRole.ToolTipText, QColor(TEXT))
    app.setPalette(palette)
    app.setStyleSheet(STYLESHEET + FOCUS_STYLESHEET)
    base = ui_font(13)
    app.setFont(base)


STYLESHEET = f"""
QWidget {{
    color: {TEXT};
    background-color: transparent;
    font-family: '{UI_FAMILY}', 'DejaVu Sans';
    font-size: 13px;
}}
QMainWindow, QDialog {{ background-color: {BG}; }}
QToolTip {{
    background-color: {SURFACE_3};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 4px 7px;
    border-radius: 4px;
}}
QLabel#PageTitle {{ font-size: 22px; font-weight: 600; color: {TEXT}; letter-spacing: -0.3px; }}
QLabel#PageHint {{ font-size: 12px; color: {TEXT_MUTED}; }}
QLabel#SectionTitle {{ font-size: 10px; font-weight: 600; color: {TEXT_MUTED}; letter-spacing: 0.14em; }}
QLabel#Metric {{ font-family: '{MONO_FAMILY}', monospace; font-size: 24px; font-weight: 600; color: {TEXT}; }}
QLabel#Mono {{ font-family: '{MONO_FAMILY}', monospace; font-size: 11px; color: {TEXT_MUTED}; }}
QLabel#Small {{ font-size: 11px; color: {TEXT_MUTED}; }}
QLabel#Muted {{ color: {TEXT_MUTED}; }}
QFrame#Panel, QFrame#PanelFlat {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_SOFT};
    border-radius: 8px;
}}
QFrame#PanelFlat {{ background-color: {SURFACE_2}; border-color: {BORDER_SOFT}; }}
QFrame#TopBar, QFrame#NavBar {{
    background-color: {BG};
    border: none;
    border-bottom: 1px solid {BORDER_SOFT};
}}
QFrame#TopBar {{ border-bottom: 1px solid {BORDER}; }}
QFrame#Divider {{ background-color: {BORDER_SOFT}; border: none; }}
QPushButton {{
    background-color: {SURFACE_2};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 6px 12px;
    font-size: 12px;
}}
QPushButton:hover {{ border-color: {AMBER}; color: {AMBER}; }}
QPushButton:disabled {{ color: {TEXT_DIM}; border-color: {BORDER_SOFT}; background-color: {SURFACE}; }}
QPushButton[primary="true"] {{
    background-color: {AMBER};
    border: 1px solid {AMBER};
    color: #18181B;
    font-weight: 600;
}}
QPushButton[primary="true"]:hover {{ background-color: #FBBF24; border-color: #FBBF24; color: #18181B; }}
QPushButton[primary="true"]:disabled {{ background-color: {AMBER_SOFT}; color: {TEXT_DIM}; border-color: {BORDER_SOFT}; }}
QPushButton[quiet="true"] {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {TEXT_MUTED};
}}
QPushButton[quiet="true"]:hover {{ color: {TEXT}; border-color: {BORDER}; }}
QPushButton[danger="true"] {{ color: {RED}; border-color: {BORDER}; }}
QPushButton[danger="true"]:hover {{ border-color: {RED}; color: {RED}; }}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit, QTextBrowser {{
    background-color: {BG};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 6px 8px;
    color: {TEXT};
    selection-background-color: {AMBER_DARK};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {AMBER}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{
    image: url({_ICONS / "chevron-down.svg"});
    width: 10px;
    height: 10px;
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url({_ICONS / "chevron-up.svg"});
    width: 9px;
    height: 9px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url({_ICONS / "chevron-down.svg"});
    width: 9px;
    height: 9px;
}}
QComboBox QAbstractItemView {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER};
    selection-background-color: {SURFACE_3};
    selection-color: {AMBER};
}}
QCheckBox {{ spacing: 7px; font-size: 12px; color: {TEXT}; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {BORDER}; border-radius: 3px; background: {BG}; }}
QCheckBox::indicator:checked {{ background: {AMBER}; border-color: {AMBER}; }}
QTableView, QTreeView, QListView {{
    background-color: {SURFACE};
    alternate-background-color: {SURFACE_2};
    border: 1px solid {BORDER_SOFT};
    border-radius: 4px;
    gridline-color: {BORDER_SOFT};
    selection-background-color: {SURFACE_3};
    selection-color: {TEXT};
    outline: 0;
}}
QTableView::item, QTreeView::item, QListView::item {{ padding: 4px 6px; }}
QTableView::item:selected, QTreeView::item:selected, QListView::item:selected {{ background: {SURFACE_3}; color: {AMBER}; }}
QHeaderView::section {{
    background-color: {SURFACE_2};
    color: {TEXT_MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 6px 8px;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}}
QTableCornerButton::section {{ background-color: {SURFACE_2}; border: none; }}
QTabWidget::pane {{ border: 1px solid {BORDER_SOFT}; border-radius: 4px; background: {SURFACE}; top: -1px; }}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_MUTED};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 6px 12px;
    font-size: 12px;
}}
QTabBar::tab:selected {{ color: {AMBER}; border-bottom-color: {AMBER}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QSplitter::handle {{ background-color: {BORDER_SOFT}; }}
QSplitter::handle:hover {{ background-color: {AMBER_DARK}; }}
QScrollBar:vertical {{ background: {BG}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; min-height: 24px; border-radius: 5px; }}
QScrollBar::handle:vertical:hover {{ background: {TEXT_DIM}; }}
QScrollBar:horizontal {{ background: {BG}; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; min-width: 24px; border-radius: 5px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QStatusBar {{
    background-color: {BG};
    border-top: 1px solid {BORDER_SOFT};
    color: {TEXT_MUTED};
    font-size: 11px;
}}
QStatusBar::item {{ border: none; }}
QMenuBar {{ background-color: {BG}; color: {TEXT_MUTED}; }}
QMenuBar::item:selected {{ background: {SURFACE_2}; color: {TEXT}; }}
QMenu {{ background-color: {SURFACE_2}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 5px 18px; border-radius: 3px; }}
QMenu::item:selected {{ background: {SURFACE_3}; color: {AMBER}; }}
QProgressBar {{ background: {SURFACE_2}; border: none; border-radius: 3px; height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {AMBER}; border-radius: 3px; }}
QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER_SOFT}; }}
"""


def _pen(color: str, width: float = 1.6) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def make_icon(name: str, color: str = TEXT_MUTED, size: int = 18) -> QIcon:
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / 24.0, size / 24.0)
    painter.setPen(_pen(color, 1.7))

    if name == "play":
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        points = [QPointF(8, 5), QPointF(19, 12), QPointF(8, 19)]
        painter.drawPolygon(points)
    elif name == "stop":
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)
    elif name == "refresh":
        painter.drawArc(QRectF(4.5, 4.5, 15, 15), 45 * 16, 300 * 16)
        painter.drawLine(17, 4, 19.5, 8)
        painter.drawLine(17, 4, 13, 5.5)
    elif name == "folder":
        painter.drawPath(_folder_path())
    elif name == "check":
        painter.drawLine(5, 12.5, 10, 17.5)
        painter.drawLine(10, 17.5, 19, 6.5)
    elif name == "x":
        painter.drawLine(6, 6, 18, 18)
        painter.drawLine(18, 6, 6, 18)
    elif name == "terminal":
        painter.drawRoundedRect(QRectF(3, 5, 18, 14), 2, 2)
        painter.drawLine(7, 10, 10, 12.5)
        painter.drawLine(10, 12.5, 7, 15)
        painter.drawLine(12.5, 15.5, 17, 15.5)
    elif name == "chart":
        painter.drawLine(4, 19, 20, 19)
        painter.drawLine(6.5, 19, 6.5, 12)
        painter.drawLine(11.5, 19, 11.5, 7)
        painter.drawLine(16.5, 19, 16.5, 14)
    elif name == "coverage":
        painter.drawEllipse(QRectF(4, 4, 16, 16))
        painter.drawArc(QRectF(4, 4, 16, 16), 90 * 16, -250 * 16)
        painter.drawEllipse(QRectF(10.5, 10.5, 3, 3))
    elif name == "lint":
        painter.drawLine(12, 3, 21, 20)
        painter.drawLine(21, 20, 3, 20)
        painter.drawLine(3, 20, 12, 3)
        painter.drawLine(12, 10, 12, 15)
        painter.drawPoint(QPointF(12, 17.5))
    elif name == "api":
        painter.drawEllipse(QRectF(3, 8, 6, 6))
        painter.drawEllipse(QRectF(15, 8, 6, 6))
        painter.drawLine(9, 11, 15, 11)
        painter.drawArc(QRectF(6, 11, 12, 8), 200 * 16, 140 * 16)
    elif name == "report":
        painter.drawRoundedRect(QRectF(5, 3, 14, 18), 2, 2)
        painter.drawLine(8.5, 8, 15.5, 8)
        painter.drawLine(8.5, 12, 15.5, 12)
        painter.drawLine(8.5, 16, 13, 16)
    elif name == "settings":
        painter.drawEllipse(QRectF(9, 9, 6, 6))
        for angle in range(0, 360, 45):
            import math

            radians = math.radians(angle)
            painter.drawLine(
                QPointF(12 + math.cos(radians) * 7.2, 12 + math.sin(radians) * 7.2),
                QPointF(12 + math.cos(radians) * 9.6, 12 + math.sin(radians) * 9.6),
            )
    elif name == "search":
        painter.drawEllipse(QRectF(4, 4, 12, 12))
        painter.drawLine(15, 15, 20.5, 20.5)
    elif name == "clock":
        painter.drawEllipse(QRectF(3.5, 3.5, 17, 17))
        painter.drawLine(12, 7, 12, 12)
        painter.drawLine(12, 12, 15.5, 14)
    elif name == "plus":
        painter.drawLine(12, 5, 12, 19)
        painter.drawLine(5, 12, 19, 12)
    elif name == "trash":
        painter.drawLine(4, 7, 20, 7)
        painter.drawRoundedRect(QRectF(6.5, 7, 11, 13), 1, 1)
        painter.drawLine(9.5, 4.5, 14.5, 4.5)
    elif name == "copy":
        painter.drawRoundedRect(QRectF(8, 8, 12, 12), 1.5, 1.5)
        painter.drawLine(4.5, 9, 4.5, 16.5)
        painter.drawLine(4.5, 16.5, 12, 16.5)
    elif name == "shield":
        painter.drawPath(_shield_path())
    elif name == "bolt":
        painter.setBrush(QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        points = [QPointF(13, 2), QPointF(5, 13.5), QPointF(11, 13.5), QPointF(9.5, 22), QPointF(19, 10), QPointF(12.5, 10)]
        painter.drawPolygon(points)
    else:
        painter.drawEllipse(QRectF(6, 6, 12, 12))
    painter.end()
    return QIcon(pixmap)


def _folder_path():
    from PySide6.QtGui import QPainterPath

    path = QPainterPath(QPointF(3.5, 7))
    path.lineTo(9, 7)
    path.lineTo(11, 9.5)
    path.lineTo(20.5, 9.5)
    path.lineTo(20.5, 18.5)
    path.lineTo(3.5, 18.5)
    path.closeSubpath()
    return path


def _shield_path():
    from PySide6.QtGui import QPainterPath

    path = QPainterPath(QPointF(12, 3))
    path.lineTo(19.5, 6)
    path.lineTo(19.5, 12)
    path.cubicTo(19.5, 17, 15.5, 20, 12, 21.5)
    path.cubicTo(8.5, 20, 4.5, 17, 4.5, 12)
    path.lineTo(4.5, 6)
    path.closeSubpath()
    return path


def app_logo(size: int = 34) -> QPixmap:
    """FORGE mark: an amber anvil silhouette with a spark."""

    ratio = 2
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(QColor(AMBER))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(1, 1, size - 2, size - 2), size * 0.22, size * 0.22)

    painter.setBrush(QColor("#18181B"))
    # Anvil: body, waist, base
    body = QRectF(size * 0.22, size * 0.40, size * 0.56, size * 0.16)
    painter.drawRoundedRect(body, size * 0.03, size * 0.03)
    painter.drawRect(QRectF(size * 0.40, size * 0.56, size * 0.20, size * 0.14))
    painter.drawRoundedRect(QRectF(size * 0.30, size * 0.69, size * 0.40, size * 0.10), size * 0.02, size * 0.02)
    # Spark
    painter.setBrush(QColor("#FFFFFF"))
    points = [
        QPointF(size * 0.68, size * 0.20),
        QPointF(size * 0.73, size * 0.29),
        QPointF(size * 0.82, size * 0.33),
        QPointF(size * 0.73, size * 0.37),
        QPointF(size * 0.68, size * 0.46),
        QPointF(size * 0.63, size * 0.37),
        QPointF(size * 0.54, size * 0.33),
        QPointF(size * 0.63, size * 0.29),
    ]
    painter.drawPolygon(points)
    painter.end()
    return pixmap


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(app_logo(size))
    return icon

#: Explicit keyboard focus ring for every focusable control.
FOCUS_STYLESHEET = f"""
QPushButton:focus, QToolButton:focus, QCheckBox:focus, QRadioButton:focus {{
    border: 1px solid {AMBER};
    border-radius: 4px;
}}
QTableView:focus, QTableWidget:focus, QTreeView:focus, QListView:focus, QListWidget:focus {{
    border: 1px solid {AMBER};
}}
QTabBar:focus {{
    border-bottom: 2px solid {AMBER};
}}
"""
