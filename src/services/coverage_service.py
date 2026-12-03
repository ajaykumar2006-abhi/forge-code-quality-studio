"""Coverage measurement with coverage.py, driven through a subprocess."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..core.logging_setup import get_logger
from ..core.models import CoverageFile, CoverageSummary, TestRun
from .runner import parse_junit_xml

log = get_logger("coverage")


class CoverageError(RuntimeError):
    """Raised when coverage could not be collected."""


def detect_source(project: Path) -> str:
    """Pick the folder coverage should measure."""

    for candidate in ("src", "app", "lib"):
        if (project / candidate).is_dir():
            return candidate
    return "."


class CoverageService:
    """Runs pytest under coverage.py and reads the JSON report."""

    def __init__(self, python: str | None = None) -> None:
        self.python = python or sys.executable

    def run(
        self,
        project: str | Path,
        extra_args: list[str] | None = None,
        timeout: float = 900.0,
        source: str | None = None,
        on_output=None,
    ) -> tuple[CoverageSummary, TestRun]:
        project_path = Path(project).resolve()
        workspace = Path(tempfile.mkdtemp(prefix="forge-cov-"))
        data_file = workspace / ".coverage"
        json_file = workspace / "coverage.json"
        junit_file = workspace / "junit.xml"
        measured = source or detect_source(project_path)
        if measured == "auto":
            measured = detect_source(project_path)

        command = [
            self.python,
            "-m",
            "coverage",
            "run",
            f"--data-file={data_file}",
            f"--source={measured}",
            "-m",
            "pytest",
            f"--junit-xml={junit_file}",
            "-p",
            "no:cacheprovider",
            *(extra_args or ["-q"]),
        ]
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(project_path), env.get("PYTHONPATH", "")]))
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.setdefault("QT_QPA_PLATFORM", "offscreen")

        started = time.time()
        collected: list[str] = []
        try:
            process = subprocess.Popen(
                command,
                cwd=str(project_path),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                bufsize=1,
            )
            assert process.stdout is not None
            for line in process.stdout:
                text = line.rstrip("\n")
                collected.append(text)
                if on_output:
                    on_output(text)
            exit_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            raise CoverageError(f"Coverage run timed out after {timeout:.0f}s") from exc

        if not json_file.exists():
            report = subprocess.run(
                [
                    self.python,
                    "-m",
                    "coverage",
                    "json",
                    f"--data-file={data_file}",
                    "-o",
                    str(json_file),
                    "-i",
                ],
                cwd=str(project_path),
                capture_output=True,
                text=True,
                timeout=120,
            )
            if report.returncode != 0 or not json_file.exists():
                raise CoverageError(report.stderr.strip() or "coverage produced no report")

        payload = json.loads(json_file.read_text(encoding="utf-8"))
        summary = parse_coverage_json(payload, source=measured)
        summary.command = command

        results = parse_junit_xml(junit_file) if junit_file.exists() else []
        run = TestRun(
            project=str(project_path),
            project_name=project_path.name,
            duration_ms=(time.time() - started) * 1000.0,
            command=command,
            exit_code=exit_code,
            results=results,
            stdout="\n".join(collected[-2000:]),
            coverage_percent=summary.percent,
        )
        log.info("coverage %.1f%% over %s files", summary.percent, len(summary.files))
        return summary, run


def parse_coverage_json(payload: dict, source: str = "") -> CoverageSummary:
    """Convert ``coverage json`` output into a summary."""

    totals = payload.get("totals", {})
    summary = CoverageSummary(
        percent=float(totals.get("percent_covered", 0.0)),
        total_statements=int(totals.get("num_statements", 0)),
        covered_statements=int(totals.get("covered_lines", 0)),
        source=source,
    )
    for path, entry in sorted(payload.get("files", {}).items()):
        file_summary = entry.get("summary", {})
        statements = int(file_summary.get("num_statements", 0))
        missing = int(file_summary.get("missing_lines", 0))
        summary.files.append(
            CoverageFile(
                path=path,
                statements=statements,
                missing=missing,
                covered=max(0, statements - missing),
                percent=float(file_summary.get("percent_covered", 0.0)),
            )
        )
    return summary
