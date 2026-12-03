"""Static discovery never imports the project under test."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.services.project import ProjectError, discover_project


def test_discovers_sample_project(sample_project: Path) -> None:
    info = discover_project(sample_project)
    assert info.name == "sample_project"
    assert info.python_files >= 5
    assert info.total_tests == 13
    assert len(info.test_files) == 3
    assert info.framework == "pytest"
    assert "pytest.ini" in info.config_files
    assert info.readme.startswith("# Sample project")


def test_collects_case_names_and_sizes(sample_project: Path) -> None:
    info = discover_project(sample_project)
    files = {test_file.path: test_file for test_file in info.test_files}
    assert "tests/test_calculator.py" in files
    assert "test_divide_by_zero_raises_value_error" in files["tests/test_calculator.py"].cases
    assert info.total_lines > 50


def test_class_and_async_tests_are_found(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_classy.py").write_text(
        "class TestWidget:\n    def test_one(self):\n        assert True\n\n    async def test_two(self):\n        assert True\n\n"
        "def test_plain():\n    pass\n",
        encoding="utf-8",
    )
    info = discover_project(tmp_path)
    cases = info.test_files[0].cases
    assert "TestWidget::test_one" in cases
    assert "TestWidget::test_two" in cases
    assert "test_plain" in cases
    assert info.total_tests == 3


def test_syntax_error_is_reported_not_raised(tmp_path: Path) -> None:
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_broken.py").write_text("def test_broken(:\n    pass\n", encoding="utf-8")
    info = discover_project(tmp_path)
    assert info.test_files[0].syntax_error
    assert info.total_tests == 0


def test_skips_virtualenv_and_cache_dirs(tmp_path: Path) -> None:
    (tmp_path / ".venv" / "tests").mkdir(parents=True)
    (tmp_path / ".venv" / "tests" / "test_never.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "test_junk.py").write_text("def test_y():\n    pass\n", encoding="utf-8")
    info = discover_project(tmp_path)
    assert info.total_tests == 0
    assert info.python_files == 0


def test_missing_folder_raises() -> None:
    with pytest.raises(ProjectError, match="does not exist"):
        discover_project("/nonexistent/forge/project")


def test_file_instead_of_folder_raises(tmp_path: Path) -> None:
    target = tmp_path / "not_a_dir.py"
    target.write_text("", encoding="utf-8")
    with pytest.raises(ProjectError, match="Not a folder"):
        discover_project(target)


def test_to_row_shape(sample_project: Path) -> None:
    row = discover_project(sample_project).to_row()
    assert row["tests"] == 13
    assert row["framework"] == "pytest"
