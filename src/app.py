"""FORGE application bootstrap: theme, fonts, main window and CLI modes."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication

from .core.config import APP_NAME, APP_VERSION, SettingsManager, build_paths
from .core.logging_setup import configure_logging
from .services.history_store import HistoryStore
from .ui import theme
from .ui.main_window import MainWindow

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSETS = PROJECT_ROOT / "assets"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="forge", description="FORGE — Test Automation & Quality Intelligence Studio")
    parser.add_argument("--project", help="Project folder to open on startup")
    parser.add_argument("--data-dir", help="Override FORGE's data folder (settings, history, reports)")
    parser.add_argument("--screenshot", help="Capture the window to this PNG path and exit")
    parser.add_argument("--view", default="dashboard", help="Screen to show for --screenshot")
    parser.add_argument("--benchmark", action="store_true", help="Measure real timings and write docs/benchmarks.json")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    return parser.parse_args(argv)


def build_window(data_dir: str | None = None, *, autoload: bool = True) -> tuple[QApplication, MainWindow]:
    paths = build_paths(Path(data_dir) if data_dir else None).ensure()
    configure_logging(paths.log_dir)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("FORGE Studio")
    theme.load_fonts(ASSETS)
    theme.apply_theme(app)
    settings = SettingsManager(paths)
    store = HistoryStore(paths.metadata_db)
    window = MainWindow(paths, settings, store, autoload=autoload)
    window.setWindowIcon(theme.app_icon())
    return app, window


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.data_dir:
        os.environ["FORGE_DATA_DIR"] = str(Path(args.data_dir).resolve())
    started = time.perf_counter()
    app, window = build_window(args.data_dir, autoload=not args.benchmark)
    if args.project:
        try:
            window.open_project(args.project)
        except Exception as exc:  # pragma: no cover - CLI feedback
            print(f"Could not open project: {exc}", file=sys.stderr)
    window.show()
    app.processEvents()
    ready_ms = (time.perf_counter() - started) * 1000.0

    if args.benchmark:
        from .services.benchmarks import run_benchmark
        from .ui.context import ForgeContext

        window.open_sample()
        app.processEvents()
        context = ForgeContext(
            settings=window.settings,
            paths=window.paths,
            store=window.store,
            controller=window.controller,
            api=window.api,
            notify=lambda *_a: None,
            navigate=lambda *_a: None,
        )
        report = run_benchmark(window, ready_ms, window.paths, window.settings, window.store, context)
        print(report)
        window.close()
        return 0

    if args.screenshot:
        window.navigate(args.view)
        for _ in range(6):
            app.processEvents()
        target = Path(args.screenshot).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        window.grab().save(str(target))
        print(f"screenshot saved: {target}")
        window.close()
        return 0

    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
