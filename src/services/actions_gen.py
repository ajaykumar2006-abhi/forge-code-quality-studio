"""Generate GitHub Actions CI workflows from the project's real configuration."""

from __future__ import annotations

from pathlib import Path

from ..core.models import WorkflowSpec


def generate_workflow(spec: WorkflowSpec) -> str:
    versions = ", ".join(f'"{version}"' for version in spec.python_versions) or '"3.11"'
    os_matrix = ", ".join(f'"{name}"' for name in spec.os_matrix) or '"ubuntu-latest"'
    safe_name = spec.project_name.strip() or "project"
    lines = [
        f"name: {safe_name} CI",
        "",
        "on:",
        "  push:",
        "    branches: [main, master]",
        "  pull_request:",
        "  workflow_dispatch:",
    ]
    if spec.schedule:
        lines += ["  schedule:", f'    - cron: "{spec.schedule}"']
    lines += [
        "",
        "env:",
        '  PYTHONUNBUFFERED: "1"',
        '  QT_QPA_PLATFORM: "offscreen"',
        "",
        "jobs:",
        "  test:",
        "    name: ${{ matrix.os }} · Python ${{ matrix.python }}",
        "    runs-on: ${{ matrix.os }}",
        "    strategy:",
        "      fail-fast: false",
        "      matrix:",
        f"        os: [{os_matrix}]",
        f"        python: [{versions}]",
        "",
        "    steps:",
        "      - uses: actions/checkout@v4",
        "",
        "      - name: Set up Python",
        "        uses: actions/setup-python@v5",
        "        with:",
        "          python-version: ${{ matrix.python }}",
        "          cache: pip",
        "",
        "      - name: Install dependencies",
        "        run: |",
        "          python -m pip install --upgrade pip",
        *[f"          {command.strip()}" for command in spec.install_command.split("&&")],
    ]
    if spec.lint:
        lines += [
            "",
            "      - name: Lint",
            "        run: python -m ruff check .",
        ]
    if spec.coverage:
        lines += [
            "",
            "      - name: Test with coverage",
            "        run: python -m coverage run -m pytest -q",
            "",
            "      - name: Coverage report",
            "        run: python -m coverage report --show-missing",
        ]
    else:
        lines += [
            "",
            "      - name: Test",
            "        run: python -m pytest -q",
        ]
    lines += [
        "",
        "      - name: Upload test report",
        "        if: always()",
        "        uses: actions/upload-artifact@v4",
        "        with:",
        "          name: test-report-${{ matrix.os }}-${{ matrix.python }}",
        "          path: |",
        "            reports/",
        "            .coverage",
        "          if-no-files-found: ignore",
        "",
    ]
    return "\n".join(lines)


def write_workflow(project: str | Path, spec: WorkflowSpec, *, force: bool = False) -> Path:
    root = Path(project).resolve()
    target = root / ".github" / "workflows" / "ci.yml"
    if target.exists() and not force:
        raise FileExistsError(f"{target} already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(generate_workflow(spec), encoding="utf-8")
    return target


def preview_path(project: str | Path) -> Path:
    return Path(project).resolve() / ".github" / "workflows" / "ci.yml"
