"""Static analysis through Ruff's JSON output."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from ..core.logging_setup import get_logger
from ..core.models import LintIssue

log = get_logger("lint")


class LintError(RuntimeError):
    """Raised when Ruff cannot be executed."""


def parse_ruff_json(payload: str, project: str | Path | None = None) -> list[LintIssue]:
    """Parse ``ruff check --output-format json`` output."""

    text = payload.strip() or "[]"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LintError(f"Ruff returned invalid JSON: {exc}") from exc
    root = Path(project).resolve() if project else None
    issues: list[LintIssue] = []
    for item in data:
        filename = str(item.get("filename", ""))
        if root is not None:
            try:
                filename = str(Path(filename).resolve().relative_to(root))
            except ValueError:
                pass
        location = item.get("location", {}) if isinstance(item.get("location"), dict) else {}
        issues.append(
            LintIssue(
                code=str(item.get("code") or ""),
                message=str(item.get("message", "")),
                file=filename,
                line=int(location.get("row", 0) or 0),
                column=int(location.get("column", 0) or 0),
                url=str(item.get("url") or ""),
            )
        )
    return issues


class LintService:
    """Runs Ruff against a project folder."""

    def __init__(self, python: str | None = None) -> None:
        self.python = python or sys.executable

    def run(self, project: str | Path, timeout: float = 120.0) -> list[LintIssue]:
        project_path = Path(project).resolve()
        command = [
            self.python,
            "-m",
            "ruff",
            "check",
            ".",
            "--output-format",
            "json",
            "--no-cache",
            "--exit-zero",
        ]
        try:
            completed = subprocess.run(
                command,
                cwd=str(project_path),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LintError(str(exc)) from exc
        issues = parse_ruff_json(completed.stdout, project_path)
        log.info("ruff reported %s issue(s) for %s", len(issues), project_path.name)
        return issues
