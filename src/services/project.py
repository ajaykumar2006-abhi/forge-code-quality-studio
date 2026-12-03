"""Project discovery: locate pytest tests, source files and configuration.

Discovery is static (Python's ``ast``), so it never imports or executes the target
project. Running tests is a separate, explicit step.
"""

from __future__ import annotations

import ast
from pathlib import Path

from ..core.logging_setup import get_logger
from ..core.models import ProjectInfo, TestFile

log = get_logger("project")

SKIP_DIRS = {
    ".git",
    ".hg",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "build",
    "dist",
    ".tox",
    ".nox",
    "site-packages",
}

CONFIG_NAMES = ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "conftest.py", "requirements.txt")


class ProjectError(RuntimeError):
    """Raised when a folder cannot be used as a project."""


def _iter_python_files(root: Path):
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def _is_test_path(path: Path) -> bool:
    name = path.name
    return name.startswith("test_") or name.endswith("_test.py") or "tests" in path.parts


def _collect_cases(tree: ast.Module) -> list[str]:
    cases: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            cases.append(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test"):
                    cases.append(f"{node.name}::{child.name}")
    return cases


def discover_project(path: str | Path) -> ProjectInfo:
    """Inspect a folder and describe the testable project inside it."""

    root = Path(path).expanduser().resolve()
    if not root.exists():
        raise ProjectError(f"Folder does not exist: {root}")
    if not root.is_dir():
        raise ProjectError(f"Not a folder: {root}")

    info = ProjectInfo(path=str(root), name=root.name)
    total_lines = 0
    python_files = 0

    for file_path in _iter_python_files(root):
        relative = file_path.relative_to(root).as_posix()
        try:
            source = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        python_files += 1
        total_lines += source.count("\n") + 1
        try:
            tree = ast.parse(source, filename=str(file_path))
        except SyntaxError as exc:
            if _is_test_path(file_path):
                info.test_files.append(
                    TestFile(path=relative, syntax_error=f"{exc.msg} (line {exc.lineno})")
                )
            continue

        if _is_test_path(file_path):
            cases = _collect_cases(tree)
            info.test_files.append(TestFile(path=relative, test_count=len(cases), cases=cases))
        else:
            info.source_files.append(relative)

    info.python_files = python_files
    info.total_lines = total_lines
    info.total_tests = sum(test_file.test_count for test_file in info.test_files)
    info.config_files = [
        name for name in CONFIG_NAMES if (root / name).exists()
    ]
    info.has_requirements = (root / "requirements.txt").exists() or (root / "pyproject.toml").exists()
    info.has_git = (root / ".git").exists()
    readme = _read_readme(root)
    if readme:
        info.readme = readme
    log.info("discovered %s: %s test files, %s tests", root, len(info.test_files), info.total_tests)
    return info


def _read_readme(root: Path) -> str:
    for name in ("README.md", "README.rst", "README.txt", "readme.md"):
        candidate = root / name
        if candidate.exists():
            try:
                return candidate.read_text(encoding="utf-8")[:4000]
            except (OSError, UnicodeDecodeError):
                return ""
    return ""


def test_directories(info: ProjectInfo) -> list[str]:
    directories = sorted({str(Path(test_file.path).parent) for test_file in info.test_files})
    return [directory for directory in directories if directory not in ("", ".")]


def suggest_workflow(info: ProjectInfo) -> dict[str, object]:
    """Derive sensible CI defaults from what the project actually contains."""

    has_dev_requirements = any(name == "requirements-dev.txt" for name in info.config_files)
    install_parts = ["pip install --upgrade pip"]
    if has_dev_requirements:
        install_parts.append("pip install -r requirements-dev.txt")
    elif info.has_requirements:
        install_parts.append("pip install -r requirements.txt")
    if any(name == "pyproject.toml" for name in info.config_files):
        install_parts.append("pip install pytest coverage ruff")
    return {
        "install_command": " && ".join(install_parts),
        "test_command": "pytest",
        "lint": True,
        "coverage": True,
    }
