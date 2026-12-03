"""pytest subprocess execution and JUnit XML parsing."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.services.runner import build_command, parse_junit_xml, run_inline

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="4">
    <testcase classname="tests.test_math" name="test_add" time="0.012" />
    <testcase classname="tests.test_math" name="test_sub" time="0.02" />
    <testcase classname="tests.test_math" name="test_div" time="0.03">
      <failure message="ZeroDivisionError: division by zero">traceback line</failure>
    </testcase>
    <testcase classname="tests.test_math" name="test_skip" time="0.0">
      <skipped message="not on this platform" />
    </testcase>
  </testsuite>
</testsuites>
"""


def test_parse_junit_statuses(tmp_path: Path) -> None:
    path = tmp_path / "junit.xml"
    path.write_text(JUNIT, encoding="utf-8")
    results = parse_junit_xml(path)
    assert [result.status for result in results] == ["passed", "passed", "failed", "skipped"]
    assert results[2].message.startswith("ZeroDivisionError")
    assert results[2].duration_ms == pytest.approx(30.0)
    assert results[0].nodeid == "tests/test_math.py::test_add"
    assert results[0].file == "tests/test_math.py"


def test_parse_junit_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        parse_junit_xml(tmp_path / "nope.xml")


def test_build_command_contains_junit_and_args(tmp_path: Path) -> None:
    command = build_command(tmp_path, tmp_path / "junit.xml", ["-k", "calc"])
    assert command[1:3] == ["-m", "pytest"]
    assert "--junit-xml=" + str(tmp_path / "junit.xml") in command
    assert command[-2:] == ["-k", "calc"]


def test_run_inline_executes_sample(sample_project: Path) -> None:
    lines: list[str] = []
    run = run_inline(sample_project, timeout=120, on_output=lines.append)
    assert run.total == 13
    assert run.passed == 12
    assert run.failed == 1
    assert run.exit_code == 1
    assert lines
    assert run.duration_ms > 0
    assert "FAILED" in run.stdout


def test_run_inline_selection(sample_project: Path) -> None:
    run = run_inline(sample_project, extra_args=["tests/test_stringops.py", "-q"], timeout=120)
    assert run.total == 8
    assert run.failed == 0
    assert run.exit_code == 0
    assert run.pass_rate == 100.0


def test_test_runner_emits_signals(qtbot, sample_project: Path) -> None:
    from src.services.runner import TestRunner

    runner = TestRunner()
    started = []
    runner.started.connect(lambda: started.append(True))
    with qtbot.waitSignal(runner.finished, timeout=120_000) as blocker:
        runner.start(sample_project, extra_args=["-q"], timeout=120, junit_dir=sample_project / ".junit")
    run = blocker.args[0]
    assert started == [True]
    assert run.total == 13
    assert not runner.running


def test_test_runner_cancel(qtbot, tmp_path: Path) -> None:
    from src.services.runner import TestRunner

    project = tmp_path / "slow"
    project.mkdir()
    (project / "test_slow.py").write_text(
        "import time\n\ndef test_slow():\n    time.sleep(30)\n", encoding="utf-8"
    )
    runner = TestRunner()
    with qtbot.waitSignal(runner.finished, timeout=30_000) as blocker:
        runner.start(project, extra_args=["-q"], timeout=120, junit_dir=tmp_path / "junit")
        qtbot.wait(400)
        runner.cancel()
    run = blocker.args[0]
    assert run.exit_code != 0
