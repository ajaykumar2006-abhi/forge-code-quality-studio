"""End-to-end UI tests: every screen is connected to the live backend."""

from __future__ import annotations

from pathlib import Path

from src.ui.main_window import NAV, CommandPalette
from src.ui.views.coverage import CoverageView
from src.ui.views.dashboard import DashboardView
from src.ui.views.lint import LintView
from src.ui.views.regression import RegressionView
from src.ui.views.reports import ReportsView
from src.ui.views.results import ResultsView
from src.ui.views.tests import TestsView


def test_all_screens_exist_and_navigate(window) -> None:
    assert len(NAV) == 8
    assert set(window.views) == {key for key, _label, _icon in NAV}
    for key, _label, _icon in NAV:
        window.navigate(key)
        assert window.stack.currentWidget() is window.views[key]
        assert window.nav_buttons[key].isChecked()


def test_initial_empty_states(window) -> None:
    assert not window.views["dashboard"].view.empty.isHidden()
    assert not window.views["results"].view.empty.isHidden()
    assert not window.views["coverage"].view.empty.isHidden()
    assert window.controller.project is None
    assert window.project_chip.text() == "no project"


def test_open_project_updates_window_and_dashboard(window, sample_project: Path) -> None:
    window.open_project(str(sample_project))
    project = window.controller.project
    assert project is not None and project.total_tests == 13
    assert window.project_chip.text() == "sample_project"
    assert "13 tests" in window.project_label.text()
    dashboard: DashboardView = window.views["dashboard"].view
    assert dashboard.empty.isHidden()
    assert dashboard.tiles["discovered"].value_text == "13"
    assert "sample_project" in dashboard.project_name.text()


def test_run_suite_end_to_end(window, qtbot, sample_project: Path) -> None:
    window.open_project(str(sample_project))
    with qtbot.waitSignal(window.controller.runFinished, timeout=120_000) as blocker:
        window.controller.run_tests()
    run = blocker.args[0]
    assert run.total == 13
    assert run.failed == 1
    assert window.controller.last_run is run
    assert len(window.store.list_runs(str(sample_project.resolve()))) == 1

    dashboard: DashboardView = window.views["dashboard"].view
    assert dashboard.tiles["pass_rate"].value_text == "92.3%"
    assert dashboard.tiles["failed"].value_text == "1"

    tests_view: TestsView = window.views["tests"].view
    tests_view.explorer.apply_results(run)
    statuses = [
        tests_view.explorer.tree.topLevelItem(index).text(1) for index in range(tests_view.explorer.tree.topLevelItemCount())
    ]
    assert "failed" in statuses

    results: ResultsView = window.views["results"].view
    window.navigate("results")
    assert results.table.rowCount() == 13
    results.filter_combo.setCurrentText("Failed only")
    assert results.table.rowCount() == 1
    assert results.table.item(0, 1).text() == "test_divide_by_zero_raises_value_error"

    regression: RegressionView = window.views["regression"].view
    window.navigate("regression")
    assert regression.table.rowCount() == 1

    reports: ReportsView = window.views["reports"].view
    window.navigate("reports")
    assert reports.total_tile.value_text == "13"
    assert reports.json_button.isEnabled()


def test_coverage_and_lint_from_controller(window, qtbot, sample_project: Path) -> None:
    window.open_project(str(sample_project))
    with qtbot.waitSignal(window.controller.coverageReady, timeout=180_000) as blocker:
        window.controller.run_coverage()
    summary = blocker.args[0]
    assert summary.percent > 70
    coverage_view: CoverageView = window.views["coverage"].view
    window.navigate("coverage")
    assert coverage_view.empty.isHidden()
    assert coverage_view.table.rowCount() == len(summary.files)
    assert coverage_view.tiles["percent"].value_text.endswith("%")

    with qtbot.waitSignal(window.controller.lintReady, timeout=120_000) as lint_blocker:
        window.controller.run_lint()
    issues = lint_blocker.args[0]
    assert len(issues) == 1
    lint_view: LintView = window.views["lint"].view
    window.navigate("lint")
    assert lint_view.table.rowCount() == 1
    assert lint_view.table.item(0, 0).text() == "F401"
    assert window.lint_pill.text() == "1 lint"


def test_api_lab_records_request(window, qtbot, api_server: str) -> None:
    view = window.views["api"].view
    window.navigate("api")
    view.url_edit.setText(f"{api_server}/ui-test?token=secret")
    with qtbot.waitSignal(window.api.finished, timeout=15_000):
        view._send()
    assert view.history_table.rowCount() == 1
    assert view.total_tile.value_text == "1"
    assert view.response_chip.text() == "200"
    assert "redacted" in view.response_meta.text()
    rows = window.store.list_api_calls()
    assert "secret" not in rows[0]["url"]


def test_reports_writes_workflow(window, sample_project: Path) -> None:
    window.open_project(str(sample_project))
    reports: ReportsView = window.views["reports"].view
    window.navigate("reports")
    assert "sample_project CI" in reports.ci_preview.toPlainText()
    reports.overwrite_check.setChecked(True)
    reports._write_workflow()
    target = Path(sample_project) / ".github" / "workflows" / "ci.yml"
    assert target.exists()
    assert "sample_project" in target.read_text(encoding="utf-8")


def test_reports_export_buttons_require_a_run(window) -> None:
    reports: ReportsView = window.views["reports"].view
    assert not reports.pdf_button.isEnabled()
    assert "Run a test suite" in reports.report_summary.text()


def test_command_palette_filters_and_runs(window) -> None:
    commands = [("Go to Tests", "tests", lambda: window.navigate("tests"))]
    palette = CommandPalette(commands, window)
    palette._filter("nope")
    assert palette.list.count() == 0
    palette._filter("tests")
    assert palette.list.count() == 1
    palette._run(palette.list.item(0))
    assert window.stack.currentWidget() is window.views["tests"]


def test_test_explorer_selection_and_filter(window, sample_project: Path) -> None:
    window.open_project(str(sample_project))
    explorer = window.views["tests"].view.explorer
    tree = explorer.tree
    file_item = tree.topLevelItem(1)
    tree.setCurrentItem(file_item.child(0))
    selected = explorer.selected_nodeids()
    assert selected == ["tests/test_calculator.py::test_addition"]
    explorer.search.setText("palindrome")
    visible = []
    for index in range(tree.topLevelItemCount()):
        parent = tree.topLevelItem(index)
        for child_index in range(parent.childCount()):
            child = parent.child(child_index)
            if not child.isHidden():
                visible.append(child.text(0))
    assert visible == ["test_palindrome_ignores_case_and_punctuation"]


def test_api_loads_history_into_composer(window, qtbot, api_server: str) -> None:
    view = window.views["api"].view
    view.url_edit.setText(f"{api_server}/load-me")
    view.method_combo.setCurrentText("GET")
    with qtbot.waitSignal(window.api.finished, timeout=15_000):
        view._send()
    view.history_table.selectRow(0)
    view.url_edit.setText("")
    view._load_selected()
    assert "/load-me" in view.url_edit.text()
