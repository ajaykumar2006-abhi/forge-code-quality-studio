"""SQLite history for runs, regression points and API calls."""

from __future__ import annotations

import time

from src.core.models import ApiCall, TestCaseResult, TestRun
from src.services.history_store import HistoryStore


def make_run(project: str, passed: int = 2, failed: int = 1, duration: float = 1200.0) -> TestRun:
    results = [TestCaseResult(nodeid=f"tests/test_x.py::test_{i}", name=f"test_{i}") for i in range(passed)]
    results += [
        TestCaseResult(
            nodeid=f"tests/test_x.py::test_fail_{i}",
            name=f"test_fail_{i}",
            status="failed",
            message="boom",
        )
        for i in range(failed)
    ]
    return TestRun(
        project=project,
        project_name="demo",
        duration_ms=duration,
        results=results,
        exit_code=1 if failed else 0,
    )


def test_add_and_list_runs(store: HistoryStore) -> None:
    run_id = store.add_run(make_run("/tmp/demo"))
    assert run_id > 0
    rows = store.list_runs("/tmp/demo")
    assert len(rows) == 1
    assert rows[0]["passed"] == 2
    assert rows[0]["failed"] == 1
    assert rows[0]["id"] == run_id


def test_runs_are_scoped_per_project(store: HistoryStore) -> None:
    store.add_run(make_run("/tmp/one"))
    store.add_run(make_run("/tmp/two"))
    assert len(store.list_runs("/tmp/one")) == 1
    assert len(store.list_runs()) == 2


def test_regression_points_are_chronological(store: HistoryStore) -> None:
    first = make_run("/tmp/demo", passed=1)
    store.add_run(first)
    time.sleep(0.02)
    second = make_run("/tmp/demo", passed=3, failed=0)
    store.add_run(second)
    points = store.regression("/tmp/demo")
    assert [point.passed for point in points] == [1, 3]
    assert points[-1].pass_rate == 100.0


def test_stats_aggregate(store: HistoryStore) -> None:
    store.add_run(make_run("/tmp/demo", passed=2, failed=0))
    store.add_run(make_run("/tmp/demo", passed=1, failed=1))
    stats = store.stats()
    assert stats["runs"] == 2
    assert stats["tests_executed"] == 4
    assert 0 < stats["avg_pass_rate"] <= 100


def test_clear_runs(store: HistoryStore) -> None:
    store.add_run(make_run("/tmp/demo"))
    assert store.clear_runs() == 1
    assert store.list_runs() == []


def test_api_calls_crud_and_search(store: HistoryStore) -> None:
    call = ApiCall(method="GET", url="https://example.com/a", status_code=200, duration_ms=5.0)
    call_id = store.add_api_call(call)
    assert call_id > 0
    rows = store.list_api_calls()
    assert rows[0]["url"] == "https://example.com/a"
    assert store.list_api_calls(search="nomatch") == []
    assert store.delete_api_call(call_id) == 1
    store.add_api_call(call)
    assert store.clear_api_calls() == 1
