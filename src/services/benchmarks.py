"""Measured FORGE benchmarks (discovery, pytest, coverage, lint, reports).

Run with ``python main.py --benchmark``. Every number is measured on the bundled
sample project in the current process; nothing is estimated.
"""

from __future__ import annotations

import json
import os
import platform
import resource
import statistics
import sys
import time
from pathlib import Path

from ..core.logging_setup import get_logger
from ..core.models import WorkflowSpec
from .actions_gen import generate_workflow
from .coverage_service import CoverageService
from .lint_service import LintService
from .project import discover_project
from .reports import export_html, export_json, export_pdf
from .runner import run_inline

log = get_logger("benchmark")

FORGE_ROOT = Path(__file__).resolve().parents[2]
SAMPLE = FORGE_ROOT / "sample_project"


def _median(function, repeats: int = 3) -> float:
    samples = []
    for _ in range(repeats):
        started = time.perf_counter()
        function()
        samples.append((time.perf_counter() - started) * 1000.0)
    return round(statistics.median(samples), 2)


def _rss_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return usage / 1024 if sys.platform != "darwin" else usage / 1024 / 1024


def run_benchmark(window, ready_ms: float, paths, settings, store, ctx) -> str:
    discovery_ms = _median(lambda: discover_project(SAMPLE), repeats=5)
    info = discover_project(SAMPLE)

    run_started = time.perf_counter()
    run = run_inline(SAMPLE, timeout=180)
    pytest_ms = round((time.perf_counter() - run_started) * 1000.0, 2)

    coverage = CoverageService()
    coverage_started = time.perf_counter()
    try:
        summary, coverage_run = coverage.run(SAMPLE, timeout=300)
        coverage_ms = round((time.perf_counter() - coverage_started) * 1000.0, 2)
        coverage_percent = round(summary.percent, 2)
        coverage_files = len(summary.files)
    except Exception as exc:  # pragma: no cover - environment dependent
        log.warning("coverage benchmark failed: %s", exc)
        summary = None
        coverage_percent = None
        coverage_files = 0
        coverage_ms = None

    lint = LintService()
    lint_started = time.perf_counter()
    try:
        issues = lint.run(SAMPLE)
        lint_ms = round((time.perf_counter() - lint_started) * 1000.0, 2)
        lint_count = len(issues)
    except Exception as exc:  # pragma: no cover
        log.warning("lint benchmark failed: %s", exc)
        issues = []
        lint_ms = None
        lint_count = None

    report_dir = Path(paths.report_dir)
    json_started = time.perf_counter()
    json_path = export_json(run, report_dir / "benchmark-run.json", summary, issues)
    json_ms = round((time.perf_counter() - json_started) * 1000.0, 2)
    html_started = time.perf_counter()
    html_path = export_html(run, report_dir / "benchmark-run.html", summary, issues)
    html_ms = round((time.perf_counter() - html_started) * 1000.0, 2)
    pdf_started = time.perf_counter()
    pdf_path = export_pdf(run, report_dir / "benchmark-run.pdf", summary, issues)
    pdf_ms = round((time.perf_counter() - pdf_started) * 1000.0, 2)

    workflow_started = time.perf_counter()
    workflow = generate_workflow(WorkflowSpec(project_name=info.name))
    workflow_ms = round((time.perf_counter() - workflow_started) * 1000.0, 2)

    report = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "qt_platform": os.environ.get("QT_QPA_PLATFORM", "default"),
            "cpu_count": os.cpu_count(),
        },
        "startup": {
            "bootstrap_to_window_shown_ms": round(ready_ms, 1),
            "max_rss_mb": round(_rss_mb(), 1),
            "window_visible": bool(window is not None and window.isVisible()),
        },
        "sample_project": {
            "path": str(SAMPLE),
            "test_files": len(info.test_files),
            "discovered_tests": info.total_tests,
            "python_files": info.python_files,
            "lines": info.total_lines,
        },
        "discovery_ms": discovery_ms,
        "pytest": {
            "wall_ms": pytest_ms,
            "tests": run.total,
            "passed": run.passed,
            "failed": run.failed + run.errors,
            "skipped": run.skipped,
            "exit_code": run.exit_code,
        },
        "coverage": {
            "percent": coverage_percent,
            "files": coverage_files,
            "wall_ms": coverage_ms,
        },
        "lint": {"issues": lint_count, "wall_ms": lint_ms},
        "reports": {
            "json_ms": json_ms,
            "json_kb": round(json_path.stat().st_size / 1024, 1),
            "html_ms": html_ms,
            "html_kb": round(html_path.stat().st_size / 1024, 1),
            "pdf_ms": pdf_ms,
            "pdf_kb": round(pdf_path.stat().st_size / 1024, 1),
            "workflow_generation_ms": workflow_ms,
            "workflow_lines": len(workflow.splitlines()),
        },
        "notes": [
            "Measured against FORGE/sample_project (13 tests, one intentional failure).",
            "pytest and coverage run in subprocesses with a cold interpreter each time.",
            "Headless Qt (offscreen) in a Linux container; Windows and macOS were not measured.",
        ],
    }

    docs = FORGE_ROOT / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "benchmarks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    log.info("benchmark written to %s", docs / "benchmarks.json")
    return json.dumps(report, indent=2)
