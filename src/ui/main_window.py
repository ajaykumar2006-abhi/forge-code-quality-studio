"""FORGE main window: top bar, horizontal navigation, screens and status bar."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.config import APP_SUBTITLE, APP_VERSION, AppPaths, SettingsManager
from ..services.api_lab import ApiService
from ..services.controller import ProjectController
from ..services.history_store import HistoryStore
from . import theme
from .context import ForgeContext
from .views.api import ApiView
from .views.coverage import CoverageView
from .views.dashboard import DashboardView
from .views.lint import LintView
from .views.regression import RegressionView
from .views.reports import ReportsView
from .views.results import ResultsView
from .views.tests import TestsView
from .widgets.panels import Chip, ToastHost, make_button

NAV = [
    ("dashboard", "Dashboard", "chart"),
    ("tests", "Tests", "terminal"),
    ("results", "Results", "check"),
    ("coverage", "Coverage", "coverage"),
    ("lint", "Lint", "lint"),
    ("api", "API lab", "api"),
    ("regression", "Regression", "bolt"),
    ("reports", "Reports", "report"),
]


class CommandPalette(QDialog):
    def __init__(self, commands: list[tuple[str, str, callable]], parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setModal(True)
        self._commands = commands
        self.setFixedWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Type a command…")
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.setMinimumHeight(170)
        layout.addWidget(self.list)
        self.search.textChanged.connect(self._filter)
        self.list.itemActivated.connect(self._run)
        self.search.returnPressed.connect(self._run_current)
        self._filter("")
        self.search.setFocus()

    def _filter(self, needle: str) -> None:
        needle = needle.strip().lower()
        self.list.clear()
        for label, hint, callback in self._commands:
            if needle and needle not in label.lower() and needle not in hint.lower():
                continue
            item = QListWidgetItem(f"{label}    {hint}")
            item.setData(Qt.ItemDataRole.UserRole, callback)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _run_current(self) -> None:
        item = self.list.currentItem()
        if item is not None:
            self._run(item)

    def _run(self, item: QListWidgetItem) -> None:
        callback = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if callable(callback):
            callback()


class MainWindow(QMainWindow):
    ready = Signal()

    def __init__(
        self,
        paths: AppPaths,
        settings: SettingsManager,
        store: HistoryStore,
        parent: QWidget | None = None,
        *,
        autoload: bool = True,
    ) -> None:
        super().__init__(parent)
        self.paths = paths
        self.settings = settings
        self.store = store
        self.api = ApiService(self)
        self.controller = ProjectController(settings, store, self)
        self.toasts = ToastHost(self)
        self.started_at = time.perf_counter()

        self.setWindowTitle(f"FORGE {APP_VERSION} · {APP_SUBTITLE}")
        self.setWindowIcon(theme.app_icon())
        geometry = settings.get("window", {})
        self.resize(int(geometry.get("width", 1500)), int(geometry.get("height", 950)))

        self.ctx = ForgeContext(
            settings=settings,
            paths=paths,
            store=store,
            controller=self.controller,
            api=self.api,
            notify=self.notify,
            navigate=self.navigate,
        )

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_top_bar())
        root_layout.addWidget(self._build_nav())
        self.stack = QStackedWidget()
        self.views: dict[str, QWidget] = {}
        for key, _label, _icon in NAV:
            view = self._make_view(key)
            self.views[key] = view
            self.stack.addWidget(view)
        root_layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self._build_menus()
        self._build_status_bar()
        self._install_shortcuts()

        self.controller.projectChanged.connect(self._on_project_changed)
        self.controller.busyChanged.connect(self._on_busy)
        self.controller.runStarted.connect(lambda: self.status_message("Running pytest…"))
        self.controller.runFinished.connect(self._on_run_finished)
        self.controller.runFailed.connect(lambda message: self.notify(message, "red"))
        self.controller.coverageFailed.connect(lambda message: self.notify(message, "red"))
        self.controller.coverageReady.connect(lambda _summary: self.refresh_coverage_pill())
        self.controller.lintReady.connect(lambda _issues: self.refresh_lint_pill())
        self.controller.lintFailed.connect(lambda message: self.notify(message, "red"))

        self._label_table_headers()
        self.navigate("dashboard")
        if autoload:
            self._autoload_project()
        self.ready.emit()

    # ------------------------------------------------------------------ building
    def _build_top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(58)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(theme.app_logo(30))
        logo.setFixedSize(30, 30)
        layout.addWidget(logo)
        name_column = QVBoxLayout()
        name_column.setSpacing(0)
        name = QLabel("FORGE")
        name.setStyleSheet(f"color: {theme.TEXT}; font-size: 16px; font-weight: 700; letter-spacing: 0.16em;")
        tagline = QLabel("TEST AUTOMATION STUDIO")
        tagline.setStyleSheet(f"color: {theme.AMBER}; font-size: 9px; font-weight: 600; letter-spacing: 0.18em;")
        name_column.addWidget(name)
        name_column.addWidget(tagline)
        layout.addLayout(name_column)

        layout.addSpacing(18)
        self.project_chip = Chip("no project", "neutral")
        layout.addWidget(self.project_chip)
        self.project_label = QLabel("Open a Python project to begin")
        self.project_label.setObjectName("Small")
        self.project_label.setMinimumWidth(0)
        layout.addWidget(self.project_label, 1)

        self.coverage_pill = Chip("— coverage", "neutral")
        self.lint_pill = Chip("— lint", "neutral")
        layout.addWidget(self.coverage_pill)
        layout.addWidget(self.lint_pill)

        self.open_button = make_button("Open", quiet=True, icon="folder")
        self.run_button = make_button("Run suite", primary=True, icon="play")
        self.run_button.setMinimumWidth(120)
        self.stop_button = make_button("Stop", quiet=True, danger=True, icon="stop")
        self.stop_button.setEnabled(False)
        layout.addWidget(self.open_button)
        layout.addWidget(self.run_button)
        layout.addWidget(self.stop_button)

        self.open_button.clicked.connect(self.open_project_dialog)
        self.run_button.clicked.connect(self.controller.run_tests)
        self.stop_button.clicked.connect(self.controller.cancel)
        return bar

    def _build_nav(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("NavBar")
        bar.setFixedHeight(44)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(2)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label, icon in NAV:
            button = QPushButton(f"  {label}")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setIcon(theme.make_icon(icon, theme.TEXT_MUTED, 15))
            button.setIconSize(QSize(15, 15))
            button.setStyleSheet(
                f"""
                QPushButton {{ background: transparent; border: none; border-bottom: 2px solid transparent;
                               color: {theme.TEXT_MUTED}; padding: 10px 12px; font-size: 12px; text-align: left; }}
                QPushButton:hover {{ color: {theme.TEXT}; }}
                QPushButton:checked {{ color: {theme.AMBER}; border-bottom: 2px solid {theme.AMBER};
                                       font-weight: 600; }}
                """
            )
            button.clicked.connect(lambda _checked=False, target=key: self.navigate(target))
            self.nav_group.addButton(button)
            self.nav_buttons[key] = button
            layout.addWidget(button)
        layout.addStretch(1)
        palette_hint = QLabel("⌘K  commands")
        palette_hint.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
        layout.addWidget(palette_hint)
        return bar

    def _make_view(self, key: str) -> QWidget:
        mapping = {
            "dashboard": DashboardView,
            "tests": TestsView,
            "results": ResultsView,
            "coverage": CoverageView,
            "lint": LintView,
            "api": ApiView,
            "regression": RegressionView,
            "reports": ReportsView,
        }
        view = mapping[key](self.ctx)
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.addWidget(view)
        wrapper.view = view  # type: ignore[attr-defined]
        wrapper.key = key  # type: ignore[attr-defined]
        return wrapper

    def _build_menus(self) -> None:
        menu = self.menuBar()
        file_menu = menu.addMenu("&File")
        open_action = QAction("Open project…", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self.open_project_dialog)
        sample_action = QAction("Open sample project", self)
        sample_action.triggered.connect(self.open_sample)
        quit_action = QAction("Quit", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(open_action)
        file_menu.addAction(sample_action)
        file_menu.addSeparator()
        file_menu.addAction(quit_action)

        run_menu = menu.addMenu("&Run")
        run_action = QAction("Run test suite", self)
        run_action.setShortcut("Ctrl+R")
        run_action.triggered.connect(self.controller.run_tests)
        coverage_action = QAction("Measure coverage", self)
        coverage_action.setShortcut("Ctrl+Shift+C")
        coverage_action.triggered.connect(self.controller.run_coverage)
        lint_action = QAction("Run Ruff", self)
        lint_action.setShortcut("Ctrl+L")
        lint_action.triggered.connect(self.controller.run_lint)
        cancel_action = QAction("Cancel run", self)
        cancel_action.setShortcut("Ctrl+.")
        cancel_action.triggered.connect(self.controller.cancel)
        for action in (run_action, coverage_action, lint_action):
            run_menu.addAction(action)
        run_menu.addSeparator()
        run_menu.addAction(cancel_action)

        view_menu = menu.addMenu("&View")
        for index, (key, label, _icon) in enumerate(NAV):
            action = QAction(label, self)
            action.setShortcut(f"Ctrl+{index + 1}")
            action.triggered.connect(lambda _checked=False, target=key: self.navigate(target))
            view_menu.addAction(action)
        view_menu.addSeparator()
        palette_action = QAction("Command palette", self)
        palette_action.setShortcut("Ctrl+K")
        palette_action.triggered.connect(self.show_palette)
        view_menu.addAction(palette_action)

        help_menu = menu.addMenu("&Help")
        about_action = QAction("About FORGE", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def _build_status_bar(self) -> None:
        bar = self.statusBar()
        self.status_text = QLabel("Ready")
        self.status_text.setObjectName("Small")
        bar.addWidget(self.status_text, 1)
        self.project_status = QLabel("no project")
        self.project_status.setObjectName("Mono")
        self.busy_status = QLabel("")
        self.busy_status.setObjectName("Mono")
        self.py_status = QLabel(f"python {sys.version_info.major}.{sys.version_info.minor}")
        self.py_status.setObjectName("Mono")
        bar.addPermanentWidget(self.project_status)
        bar.addPermanentWidget(self.busy_status)
        bar.addPermanentWidget(self.py_status)

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence("F5"), self, activated=self.controller.run_tests)
        QShortcut(QKeySequence("Escape"), self, activated=self.controller.cancel)

    # ------------------------------------------------------------------- actions
    def _label_table_headers(self) -> None:
        """Give tables, their headers and tab bars accessible names.

        Qt exposes header views and internal tab-bar buttons as separate
        accessible objects; without a name a screen reader announces only
        "table" or "button".
        """

        from PySide6.QtWidgets import QAbstractButton, QTableView, QTabWidget

        for view in self.findChildren(QTableView):
            header = view.horizontalHeader()
            if header is not None and not header.accessibleName():
                header.setAccessibleName(f"{view.accessibleName() or 'Data'} columns")
            vertical = view.verticalHeader()
            if vertical is not None and not vertical.accessibleName():
                vertical.setAccessibleName("Row numbers")
        for tabs in self.findChildren(QTabWidget):
            bar = tabs.tabBar()
            if bar is not None and not bar.accessibleName():
                bar.setAccessibleName(tabs.accessibleName() or "Tabs")
            for button in tabs.findChildren(QAbstractButton):
                if not button.accessibleName():
                    button.setAccessibleName("Close tab")
                    button.setToolTip("Close this tab")

    def navigate(self, key: str) -> None:
        if key not in self.views:
            return
        wrapper = self.views[key]
        self.stack.setCurrentWidget(wrapper)
        button = self.nav_buttons.get(key)
        if button is not None and not button.isChecked():
            button.setChecked(True)
        view = getattr(wrapper, "view", None)
        if view is not None and hasattr(view, "on_show"):
            view.on_show()

    def notify(self, message: str, tone: str = "amber") -> None:
        self.toasts.show(message, tone)
        self.status_message(message)

    def status_message(self, message: str) -> None:
        self.status_text.setText(message)

    def open_project_dialog(self) -> None:
        start = self.controller.project.path if self.controller.project else str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "Open Python project", start)
        if path:
            self.open_project(path)

    def open_project(self, path: str) -> None:
        try:
            project = self.controller.open_project(path)
        except Exception as exc:
            self.notify(str(exc), "red")
            return
        self.notify(f"Project opened: {project.name}", "green")

    def open_sample(self) -> None:
        project = self.controller.sample_project()
        self.notify(f"Sample project opened: {project.name}", "amber")

    def show_palette(self) -> None:
        commands: list[tuple[str, str, callable]] = []
        for key, label, _icon in NAV:
            commands.append((f"Go to {label}", key, lambda target=key: self.navigate(target)))
        commands += [
            ("Run test suite", "Ctrl+R", lambda: self.controller.run_tests()),
            ("Run failed tests", "again", self._run_failed),
            ("Measure coverage", "Ctrl+Shift+C", lambda: self.controller.run_coverage()),
            ("Run Ruff", "Ctrl+L", lambda: self.controller.run_lint()),
            ("Open project…", "Ctrl+O", self.open_project_dialog),
            ("Open sample project", "bundled", self.open_sample),
            ("Write CI workflow", "GitHub Actions", lambda: self.navigate("reports")),
        ]
        palette = CommandPalette(commands, self)
        palette.move(self.geometry().center().x() - 260, self.geometry().top() + 140)
        palette.exec()

    def _run_failed(self) -> None:
        run = self.controller.last_run
        if run is None:
            self.notify("Run the suite first", "amber")
            return
        nodeids = [result.nodeid for result in run.failures()]
        if nodeids:
            self.navigate("tests")
            self.controller.run_tests([*self.controller.settings.get("pytest_args", "-q").split(), *nodeids])
        else:
            self.notify("No failing tests in the last run", "green")

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "About FORGE",
            f"<h3>FORGE {APP_VERSION}</h3>"
            f"<p>{APP_SUBTITLE}</p>"
            "<p style='color:#A1A1AA'>pytest runs, coverage, Ruff analysis, API lab, "
            "regression tracking and report export — all executed locally with real "
            "subprocesses and a SQLite history.</p>"
            f"<p style='color:#71717A'>Data folder: {self.paths.root}</p>",
        )

    # ------------------------------------------------------------------- signals
    def _autoload_project(self) -> None:
        try:
            project = self.controller.reopen_last()
        except Exception:
            project = None
        if project is not None:
            self.notify(f"Reopened {project.name}", "amber")

    def _on_project_changed(self, project) -> None:
        if project is None:
            self.project_chip.set_status("no project", "neutral")
            self.project_label.setText("Open a Python project to begin")
            self.project_status.setText("no project")
            return
        self.project_chip.set_status(project.name, "amber")
        self.project_label.setText(f"{project.path}  ·  {project.total_tests} tests")
        self.project_status.setText(f"{project.total_tests} tests")
        self.refresh_coverage_pill()
        self.refresh_lint_pill()
        self.status_message(f"Opened {project.name}")

    def _on_run_finished(self, run) -> None:
        tone = "green" if run.failed + run.errors == 0 else "red"
        self.notify(
            f"Run complete: {run.passed}/{run.total} passed in {run.duration_ms / 1000:.2f}s",
            tone,
        )
        self.status_message(
            f"pytest finished · {run.passed} passed · {run.failed + run.errors} failed · {run.duration_ms / 1000:.2f}s"
        )
        self.stop_button.setEnabled(False)

    def _on_busy(self, busy: bool) -> None:
        self.busy_status.setText("● working" if busy else "")
        self.stop_button.setEnabled(busy and self.controller.running)
        self.run_button.setEnabled(not busy or not self.controller.running)

    def refresh_lint_pill(self) -> None:
        if self.controller.project is None:
            self.lint_pill.set_status("— lint", "neutral")
            return
        issues = self.controller.lint_issues
        if not issues:
            self.lint_pill.set_status("0 lint", "green")
        else:
            self.lint_pill.set_status(f"{len(issues)} lint", "amber")

    def refresh_coverage_pill(self) -> None:
        coverage = self.controller.coverage
        if coverage is not None:
            tone = "green" if coverage.percent >= 80 else ("amber" if coverage.percent >= 60 else "red")
            self.coverage_pill.set_status(f"{coverage.percent:.0f}% coverage", tone)

    # --------------------------------------------------------------------- close
    def closeEvent(self, event) -> None:
        try:
            self.settings.set(
                "window",
                {
                    "width": self.width(),
                    "height": self.height(),
                    "maximized": self.isMaximized(),
                },
            )
        except Exception:
            pass
        self.controller.cancel()
        self.store.close()
        super().closeEvent(event)


def run() -> int:  # pragma: no cover - manual entry
    app = QApplication(sys.argv)
    from ..core.config import build_paths

    paths = build_paths().ensure()
    settings = SettingsManager(paths)
    store = HistoryStore(paths.metadata_db)
    window = MainWindow(paths, settings, store)
    window.show()
    return app.exec()
