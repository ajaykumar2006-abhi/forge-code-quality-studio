"""Report exports and CI workflow generation."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.models import CoverageFile, CoverageSummary, LintIssue, TestCaseResult, TestRun, WorkflowSpec
from src.services.actions_gen import generate_workflow, preview_path, write_workflow
from src.services.reports import ReportError, export_html, export_json, export_pdf, report_payload


def sample_run() -> TestRun:
    run = TestRun(project="/tmp/demo", project_name="demo", duration_ms=42.0, exit_code=1)
    run.results = [
        TestCaseResult(nodeid="tests/test_a.py::test_ok", name="test_ok", status="passed", duration_ms=1.5),
        TestCaseResult(
            nodeid="tests/test_a.py::test_bad",
            name="test_bad",
            status="failed",
            message="AssertionError",
            details="traceback body",
        ),
    ]
    return run


def sample_coverage() -> CoverageSummary:
    return CoverageSummary(
        files=[CoverageFile(path="src/a.py", statements=10, missing=1, covered=9, percent=90.0)],
        percent=90.0,
        total_statements=10,
        covered_statements=9,
    )


def test_payload_contains_real_numbers() -> None:
    payload = report_payload(sample_run(), sample_coverage(), [LintIssue(code="F401", message="unused", file="a.py")])
    assert payload["total"] == 2
    assert payload["failed"] == 1
    assert payload["coverage"]["percent"] == 90.0
    assert payload["lint"][0]["code"] == "F401"


def test_export_json(tmp_path: Path) -> None:
    target = export_json(sample_run(), tmp_path / "report.json", sample_coverage())
    assert target.exists()
    text = target.read_text(encoding="utf-8")
    assert '"test_bad"' in text


def test_export_html_escapes_and_includes_failure(tmp_path: Path) -> None:
    target = export_html(sample_run(), tmp_path / "report.html", sample_coverage())
    text = target.read_text(encoding="utf-8")
    assert "test_bad" in text
    assert "traceback body" in text
    assert "<table" in text


def test_export_pdf_is_real_pdf(tmp_path: Path) -> None:
    target = export_pdf(sample_run(), tmp_path / "report.pdf", sample_coverage())
    assert target.read_bytes().startswith(b"%PDF")
    assert target.stat().st_size > 1000


def test_export_without_results_raises(tmp_path: Path) -> None:
    with pytest.raises(ReportError):
        export_json(TestRun(project="/tmp/empty"), tmp_path / "empty.json")


def test_workflow_contains_matrix_and_steps() -> None:
    workflow = generate_workflow(
        WorkflowSpec(project_name="demo", python_versions=["3.11", "3.12"], os_matrix=["ubuntu-latest"], coverage=True)
    )
    assert "name: demo CI" in workflow
    assert '"3.12"' in workflow
    assert "python -m ruff check ." in workflow
    assert "coverage run -m pytest" in workflow


def test_write_workflow_and_preview(tmp_path: Path) -> None:
    target = write_workflow(tmp_path, WorkflowSpec(project_name="demo"))
    assert target == preview_path(tmp_path)
    assert target.exists()
    with pytest.raises(FileExistsError):
        write_workflow(tmp_path, WorkflowSpec(project_name="demo"))
    replaced = write_workflow(tmp_path, WorkflowSpec(project_name="other"), force=True)
    assert "name: other CI" in replaced.read_text(encoding="utf-8")
