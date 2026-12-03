"""Rendering and preference tests for FORGE's shared widgets."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QPushButton

from src.core.config import SettingsManager, build_paths
from src.ui import theme
from src.ui.widgets.panels import (
    Card,
    Chip,
    EmptyState,
    ProgressStrip,
    StatTile,
    Toast,
    ToastHost,
    TrendChart,
    heading_font,
    hline,
    mono_label,
)


def _render(widget, size=(420, 220)):
    widget.resize(*size)
    widget.show()
    pixmap = widget.grab()
    assert not pixmap.isNull()
    widget.hide()
    return pixmap


def test_card_chip_and_stat_tile(qapp):
    card = Card()
    trailing = Chip("ready", "green")
    heading = card.add_heading("Coverage", trailing=trailing)
    assert heading.text() == "COVERAGE"
    _render(card, (460, 240))
    _render(Card(raised=True), (200, 80))

    chip = Chip()
    chip.set_tone("amber")
    chip.set_status("1 failure", "red")
    assert chip.text() == "1 failure"
    for tone in ("neutral", "amber", "green", "red", "blue", "purple", "unknown"):
        chip.set_tone(tone)
    _render(chip, (110, 28))

    tile = StatTile("Pass rate", "92%", "12 of 13 tests", theme.GREEN)
    tile.set_value("100%", note="all tests passed")
    assert tile.value_text == "100%"
    _render(tile, (220, 110))


def test_empty_state_and_small_helpers(qapp):
    action = QPushButton("Open project")
    empty = EmptyState("No project open", "Choose a folder to begin", "◇", action)
    _render(empty, (420, 220))
    empty.set_message("Still empty", "Open a project to see results")
    assert "Still empty" in [label.text() for label in empty.findChildren(QLabel)]

    _render(mono_label("12 passed", 11, theme.GREEN), (160, 24))
    assert heading_font(14).pointSize() != 0
    assert hline().height() == 1


def test_progress_strip_and_trend_chart_paint(qapp):
    strip = ProgressStrip()
    _render(strip, (360, 10))
    strip.set_segments([(0.9, theme.GREEN), (0.1, theme.RED)])
    _render(strip, (360, 10))

    chart = TrendChart()
    _render(chart, (420, 200))
    chart.set_points([(0.0, 0.8, 0.9), (1.0, 0.85, 0.9), (2.0, 0.7, 0.72)])
    _render(chart, (420, 200))


def test_toast_host_stacks_and_dismisses(qapp):
    host_widget = Card()
    host_widget.resize(600, 400)
    host_widget.show()
    host = ToastHost(host_widget)
    host.show("Tests finished", "green")
    host.show("Coverage ready", "blue")
    assert len(host._active) == 2
    assert host._active[1].y() <= host._active[0].y()
    _render(host._active[0], (320, 80))

    toast = Toast(host_widget, "Short lived", "amber", timeout_ms=900)
    toast.present()
    toast._dismiss()
    host.clear()
    host_widget.close()


def test_theme_icon_factory_and_logo(qapp):
    for name in (
        "api", "bolt", "chart", "check", "clock", "copy", "coverage", "folder",
        "lint", "play", "plus", "refresh", "report", "search", "settings", "shield",
        "stop", "terminal", "trash", "x", "unknown",
    ):
        assert not theme.make_icon(name, theme.AMBER, 20).isNull()
    assert not theme.app_logo(40).isNull()
    assert not theme.app_icon().isNull()
    assert theme.ui_font(13).pointSize() != 0
    assert theme.mono_font(12).pointSize() != 0


def test_settings_load_clamps_and_notifies(paths):
    paths.settings_file.write_text(
        '{"timeout_s": 999999, "max_output_lines": 1, "api_timeout_s": 0, "api_history_limit": 1}',
        encoding="utf-8",
    )
    settings = SettingsManager(paths)
    assert settings.get("timeout_s") == 7200
    assert settings.get("max_output_lines") == 200
    assert settings.get("api_timeout_s") == 1
    assert settings.get("api_history_limit") == 10

    seen: list[dict] = []
    unsubscribe = settings.on_change(seen.append)
    settings.update({"pytest_args": "-q -x"})
    assert seen and seen[-1]["pytest_args"] == "-q -x"
    unsubscribe()
    settings.set("pytest_args", "-q")
    assert len(seen) == 1

    settings.reset()
    assert settings.get("pytest_args") == "-q"


def test_corrupt_settings_file_is_ignored(paths):
    paths.settings_file.write_text("[[[not json", encoding="utf-8")
    settings = SettingsManager(paths)
    assert settings.get("timeout_s") == 900


def test_data_dir_environment_override(tmp_path, monkeypatch):
    target = tmp_path / "custom-forge"
    monkeypatch.setenv("FORGE_DATA_DIR", str(target))
    assert build_paths().root == target.resolve()
    monkeypatch.delenv("FORGE_DATA_DIR")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert build_paths().root == tmp_path / "xdg" / "forge-studio"
