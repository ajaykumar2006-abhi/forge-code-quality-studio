"""Run pytest in a subprocess and parse its JUnit XML report.

The GUI never blocks: output is streamed line by line, the process can be
cancelled, and the structured result is built from the XML pytest writes.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..core.logging_setup import get_logger
from ..core.models import TestCaseResult, TestRun

log = get_logger("runner")


def parse_junit_xml(path: Path, project: str = "") -> list[TestCaseResult]:
    """Parse a pytest JUnit XML file into results (statuses normalised)."""

    if not path.exists():
        raise FileNotFoundError(f"JUnit report not found: {path}")
    tree = ET.parse(path)
    root = tree.getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    results: list[TestCaseResult] = []
    for suite in suites:
        suite_name = suite.get("name", "")
        for case in suite.findall("testcase"):
            status = "passed"
            message = ""
            details = ""
            for child in case:
                if child.tag in ("failure", "error", "skipped"):
                    status = {"failure": "failed", "error": "error", "skipped": "skipped"}[child.tag]
                    message = (child.get("message") or (child.text or "").strip().split("\n")[0])[:500]
                    details = (child.text or "")[:8000]
                    break
            duration = float(case.get("time", "0") or 0) * 1000.0
            classname = case.get("classname", "")
            name = case.get("name", "")
            nodeid = f"{classname.replace('.', '/')}.py::{name}" if classname else name
            results.append(
                TestCaseResult(
                    nodeid=nodeid,
                    name=name,
                    suite=suite_name,
                    status=status,
                    duration_ms=duration,
                    message=message,
                    details=details,
                )
            )
    return results


def build_command(project_path: Path, junit_path: Path, extra_args: list[str] | None = None) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "pytest",
        f"--junit-xml={junit_path}",
        "-p",
        "no:cacheprovider",
    ]
    if extra_args:
        command.extend(extra_args)
    else:
        command.append("-q")
    return command


def run_inline(
    project: str | Path,
    extra_args: list[str] | None = None,
    timeout: float = 300.0,
    on_output: Callable[[str], None] | None = None,
    env_extra: dict[str, str] | None = None,
    workspace: Path | None = None,
) -> TestRun:
    """Run pytest synchronously (used by tests and benchmarks)."""

    project_path = Path(project).resolve()
    workdir = Path(workspace or tempfile.mkdtemp(prefix="forge-run-"))
    workdir.mkdir(parents=True, exist_ok=True)
    junit_path = workdir / "junit.xml"
    command = build_command(project_path, junit_path, extra_args)
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(project_path), env.get("PYTHONPATH", "")]))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    if env_extra:
        env.update(env_extra)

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
        deadline = time.time() + timeout
        for line in process.stdout:
            collected.append(line.rstrip("\n"))
            if on_output:
                on_output(line.rstrip("\n"))
            if time.time() > deadline:
                process.kill()
                break
        exit_code = process.wait(timeout=max(5.0, deadline - time.time()))
    except subprocess.TimeoutExpired:
        process.kill()
        exit_code = -9
    duration_ms = (time.time() - started) * 1000.0

    results: list[TestCaseResult] = []
    if junit_path.exists():
        results = parse_junit_xml(junit_path, str(project_path))
    run = TestRun(
        project=str(project_path),
        project_name=project_path.name,
        duration_ms=duration_ms,
        command=command,
        exit_code=exit_code,
        results=results,
        stdout="\n".join(collected[-2000:]),
    )
    log.info("run finished: %s tests, exit %s, %.0f ms", run.total, exit_code, duration_ms)
    return run


class TestRunner(QObject):
    """Qt wrapper that runs pytest on a worker thread."""

    started = Signal()
    output = Signal(str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._process: subprocess.Popen | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(
        self,
        project: str | Path,
        extra_args: list[str] | None = None,
        timeout: float = 900.0,
        junit_dir: Path | None = None,
    ) -> None:
        if self.running:
            raise RuntimeError("A test run is already in progress")
        self._cancel.clear()
        self._thread = threading.Thread(
            target=self._run,
            args=(Path(project), extra_args, float(timeout), junit_dir),
            name="forge-pytest",
            daemon=True,
        )
        self.started.emit()
        self._thread.start()

    def cancel(self) -> None:
        self._cancel.set()
        process = self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass

    def _run(self, project: Path, extra_args: list[str] | None, timeout: float, junit_dir: Path | None) -> None:
        workdir = Path(junit_dir or tempfile.mkdtemp(prefix="forge-run-"))
        workdir.mkdir(parents=True, exist_ok=True)
        junit_path = workdir / "junit.xml"
        if junit_path.exists():
            junit_path.unlink()
        command = build_command(project, junit_path, extra_args)
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(project), env.get("PYTHONPATH", "")]))
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.setdefault("QT_QPA_PLATFORM", "offscreen")

        started = time.time()
        collected: list[str] = []
        exit_code = -1
        try:
            self._process = subprocess.Popen(
                command,
                cwd=str(project),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                bufsize=1,
            )
        except OSError as exc:
            self.failed.emit(f"Could not start pytest: {exc}")
            return

        deadline = time.time() + timeout
        assert self._process.stdout is not None
        try:
            for line in self._process.stdout:
                text = line.rstrip("\n")
                collected.append(text)
                self.output.emit(text)
                if self._cancel.is_set() or time.time() > deadline:
                    self._process.kill()
                    break
            exit_code = self._process.wait(timeout=15)
        except (subprocess.TimeoutExpired, ValueError):
            exit_code = -9
        duration_ms = (time.time() - started) * 1000.0
        self._process = None

        results: list[TestCaseResult] = []
        if junit_path.exists():
            try:
                results = parse_junit_xml(junit_path, str(project))
            except ET.ParseError as exc:
                log.warning("could not parse junit xml: %s", exc)
        if not results and not self._cancel.is_set() and exit_code not in (0,):
            self.failed.emit(
                "pytest produced no JUnit report. Check the project's pytest configuration "
                "and the captured output."
            )
        run = TestRun(
            project=str(project),
            project_name=project.name,
            duration_ms=duration_ms,
            command=command,
            exit_code=exit_code,
            results=results,
            stdout="\n".join(collected[-2000:]),
        )
        if self._cancel.is_set():
            run.exit_code = -2
        shutil.rmtree(workdir, ignore_errors=True) if junit_dir is None else None
        self.finished.emit(run)
