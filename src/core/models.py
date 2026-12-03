"""Typed data structures shared across FORGE."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class TestCaseResult:
    nodeid: str
    name: str
    suite: str = ""
    status: str = "passed"  # passed | failed | error | skipped
    duration_ms: float = 0.0
    message: str = ""
    details: str = ""

    @property
    def file(self) -> str:
        return self.nodeid.split("::")[0]


@dataclass(slots=True)
class TestRun:
    project: str = ""
    project_name: str = ""
    started_at: float = field(default_factory=time.time)
    duration_ms: float = 0.0
    command: list[str] = field(default_factory=list)
    exit_code: int = 0
    results: list[TestCaseResult] = field(default_factory=list)
    stdout: str = ""
    coverage_percent: float | None = None
    lint_issues: int | None = None
    run_id: int | None = None

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for result in self.results if result.status == "passed")

    @property
    def failed(self) -> int:
        return sum(1 for result in self.results if result.status == "failed")

    @property
    def errors(self) -> int:
        return sum(1 for result in self.results if result.status == "error")

    @property
    def skipped(self) -> int:
        return sum(1 for result in self.results if result.status == "skipped")

    @property
    def pass_rate(self) -> float:
        executed = self.total - self.skipped
        return (self.passed / executed * 100.0) if executed else 0.0

    @property
    def slowest(self) -> list[TestCaseResult]:
        return sorted(self.results, key=lambda result: result.duration_ms, reverse=True)

    def failures(self) -> list[TestCaseResult]:
        return [result for result in self.results if result.status in ("failed", "error")]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "project": self.project,
            "project_name": self.project_name,
            "started_at": self.started_at,
            "duration_ms": self.duration_ms,
            "command": self.command,
            "exit_code": self.exit_code,
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "errors": self.errors,
            "skipped": self.skipped,
            "pass_rate": round(self.pass_rate, 2),
            "coverage_percent": self.coverage_percent,
            "lint_issues": self.lint_issues,
            "results": [
                {
                    "nodeid": result.nodeid,
                    "name": result.name,
                    "suite": result.suite,
                    "status": result.status,
                    "duration_ms": round(result.duration_ms, 3),
                    "message": result.message,
                    "details": result.details,
                }
                for result in self.results
            ],
        }


@dataclass(slots=True)
class CoverageFile:
    path: str
    statements: int = 0
    missing: int = 0
    covered: int = 0
    percent: float = 0.0


@dataclass(slots=True)
class CoverageSummary:
    files: list[CoverageFile] = field(default_factory=list)
    percent: float = 0.0
    total_statements: int = 0
    covered_statements: int = 0
    generated_at: float = field(default_factory=time.time)
    command: list[str] = field(default_factory=list)
    source: str = ""

    def weakest(self, limit: int = 10) -> list[CoverageFile]:
        return sorted(self.files, key=lambda item: item.percent)[:limit]


@dataclass(slots=True)
class LintIssue:
    code: str
    message: str
    file: str
    line: int = 0
    column: int = 0
    url: str = ""

    @property
    def location(self) -> str:
        return f"{self.file}:{self.line}:{self.column}" if self.line else self.file


@dataclass(slots=True)
class TestFile:
    path: str
    test_count: int = 0
    cases: list[str] = field(default_factory=list)
    syntax_error: str = ""


@dataclass(slots=True)
class ProjectInfo:
    path: str
    name: str
    test_files: list[TestFile] = field(default_factory=list)
    source_files: list[str] = field(default_factory=list)
    config_files: list[str] = field(default_factory=list)
    python_files: int = 0
    total_lines: int = 0
    total_tests: int = 0
    framework: str = "pytest"
    has_requirements: bool = False
    has_git: bool = False
    readme: str = ""

    def to_row(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "test_files": len(self.test_files),
            "tests": self.total_tests,
            "python_files": self.python_files,
            "lines": self.total_lines,
            "framework": self.framework,
        }


@dataclass(slots=True)
class ApiCall:
    id: int | None = None
    ts: float = field(default_factory=time.time)
    method: str = "GET"
    url: str = ""
    status_code: int = 0
    duration_ms: float = 0.0
    request_headers: dict[str, str] = field(default_factory=dict)
    request_body: str = ""
    response_headers: dict[str, str] = field(default_factory=dict)
    response_body: str = ""
    error: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 400 and not self.error


@dataclass(slots=True)
class RegressionPoint:
    ts: float
    run_id: int
    total: int
    passed: int
    failed: int
    skipped: int
    duration_ms: float
    pass_rate: float
    coverage_percent: float | None = None


@dataclass(slots=True)
class WorkflowSpec:
    project_name: str
    python_versions: list[str] = field(default_factory=lambda: ["3.11", "3.12"])
    install_command: str = "pip install -r requirements-dev.txt"
    test_command: str = "pytest"
    lint: bool = True
    coverage: bool = True
    schedule: str = ""
    os_matrix: list[str] = field(default_factory=lambda: ["ubuntu-latest"])
