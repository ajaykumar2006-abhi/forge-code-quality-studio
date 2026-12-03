"""Ruff execution and JSON parsing."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.services.lint_service import LintError, LintService, parse_ruff_json


def test_parse_ruff_json_maps_fields(tmp_path: Path) -> None:
    payload = f"""
    [
      {{"code": "F401", "message": "unused import", "filename": "{tmp_path}/pkg/mod.py",
       "location": {{"row": 3, "column": 1}}, "url": "https://docs.astral.sh/ruff/rules/unused-import"}}
    ]
    """
    issues = parse_ruff_json(payload, tmp_path)
    assert len(issues) == 1
    assert issues[0].code == "F401"
    assert issues[0].file == "pkg/mod.py"
    assert issues[0].location == "pkg/mod.py:3:1"
    assert issues[0].url.startswith("https://")


def test_parse_ruff_absolute_path_outside_root(tmp_path: Path) -> None:
    payload = '[{"code": "E501", "message": "long", "filename": "/elsewhere/x.py", "location": {"row": 1, "column": 1}}]'
    issues = parse_ruff_json(payload, tmp_path)
    assert issues[0].file == "/elsewhere/x.py"


def test_parse_ruff_invalid_json() -> None:
    with pytest.raises(LintError, match="invalid JSON"):
        parse_ruff_json("not json")


def test_lint_sample_project_reports_unsorted_import(sample_project: Path) -> None:
    issues = LintService().run(sample_project)
    assert len(issues) == 1
    assert issues[0].code == "F401"
    assert issues[0].file == "stringops.py"


def test_lint_missing_project_raises(tmp_path: Path) -> None:
    with pytest.raises(LintError):
        LintService().run(tmp_path / "missing")
