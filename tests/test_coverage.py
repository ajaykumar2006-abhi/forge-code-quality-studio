"""coverage.py integration and JSON parsing."""

from __future__ import annotations

from pathlib import Path

from src.services.coverage_service import CoverageService, detect_source, parse_coverage_json


def test_parse_coverage_json_percentages() -> None:
    payload = {
        "totals": {"num_statements": 40, "covered_lines": 30, "missing_lines": 10, "percent_covered": 75.0},
        "files": {
            "src/a.py": {
                "summary": {"num_statements": 20, "covered_lines": 20, "missing_lines": 0, "percent_covered": 100.0}
            },
            "src/b.py": {
                "summary": {"num_statements": 20, "covered_lines": 10, "missing_lines": 10, "percent_covered": 50.0}
            },
        },
    }
    summary = parse_coverage_json(payload, source="src")
    assert summary.percent == 75.0
    assert summary.total_statements == 40
    assert summary.covered_statements == 30
    assert [file.path for file in summary.files] == ["src/a.py", "src/b.py"]
    assert summary.weakest(1)[0].path == "src/b.py"


def test_parse_coverage_empty_payload() -> None:
    summary = parse_coverage_json({})
    assert summary.percent == 0.0
    assert summary.files == []


def test_detect_source_prefers_src(tmp_path: Path) -> None:
    assert detect_source(tmp_path) == "."
    (tmp_path / "app").mkdir()
    assert detect_source(tmp_path) == "app"
    (tmp_path / "src").mkdir()
    assert detect_source(tmp_path) == "src"


def test_coverage_run_produces_real_numbers(sample_project: Path) -> None:
    summary, run = CoverageService().run(sample_project, timeout=180)
    assert summary.percent > 70.0
    assert summary.total_statements > 50
    assert run.total == 13
    assert run.coverage_percent == summary.percent
    assert any(file.path == "calculator.py" for file in summary.files)
    assert summary.command[1:4] == ["-m", "coverage", "run"]
