"""FORGE's own SQLite store: run history, regression series and API calls."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from ..core.logging_setup import get_logger
from ..core.models import ApiCall, RegressionPoint, TestRun

log = get_logger("history")

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL NOT NULL,
    project     TEXT NOT NULL,
    project_name TEXT NOT NULL DEFAULT '',
    total       INTEGER NOT NULL DEFAULT 0,
    passed      INTEGER NOT NULL DEFAULT 0,
    failed      INTEGER NOT NULL DEFAULT 0,
    skipped     INTEGER NOT NULL DEFAULT 0,
    duration_ms REAL NOT NULL DEFAULT 0,
    pass_rate   REAL NOT NULL DEFAULT 0,
    coverage    REAL,
    exit_code   INTEGER NOT NULL DEFAULT 0,
    payload     TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_runs_project ON runs (project, ts DESC);

CREATE TABLE IF NOT EXISTS api_calls (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    ts               REAL NOT NULL,
    method           TEXT NOT NULL,
    url              TEXT NOT NULL,
    status_code      INTEGER NOT NULL DEFAULT 0,
    duration_ms      REAL NOT NULL DEFAULT 0,
    request_headers  TEXT NOT NULL DEFAULT '{}',
    request_body     TEXT NOT NULL DEFAULT '',
    response_headers TEXT NOT NULL DEFAULT '{}',
    response_body    TEXT NOT NULL DEFAULT '',
    error            TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_api_ts ON api_calls (ts DESC);
"""


class HistoryStore:
    """Thread-safe metadata store, separate from any project under test."""

    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)
        self._lock = threading.RLock()
        self._local = threading.local()
        self._initialise()

    def _connection(self) -> sqlite3.Connection:
        connection = getattr(self._local, "connection", None)
        if connection is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(str(self._path), timeout=10.0, check_same_thread=False)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=NORMAL")
            self._local.connection = connection
        return connection

    def _initialise(self) -> None:
        with self._lock:
            connection = self._connection()
            connection.executescript(SCHEMA)
            connection.commit()

    def close(self) -> None:
        connection = getattr(self._local, "connection", None)
        if connection is not None:
            try:
                connection.close()
            finally:
                self._local.connection = None

    # -------------------------------------------------------------------- runs
    def add_run(self, run: TestRun) -> int:
        with self._lock:
            connection = self._connection()
            cursor = connection.execute(
                "INSERT INTO runs (ts, project, project_name, total, passed, failed, skipped, "
                "duration_ms, pass_rate, coverage, exit_code, payload) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run.started_at,
                    run.project,
                    run.project_name,
                    run.total,
                    run.passed,
                    run.failed + run.errors,
                    run.skipped,
                    run.duration_ms,
                    run.pass_rate,
                    run.coverage_percent,
                    run.exit_code,
                    json.dumps(run.to_dict(), default=str),
                ),
            )
            connection.commit()
            run.run_id = int(cursor.lastrowid)
            return run.run_id

    def list_runs(self, project: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        query = "SELECT * FROM runs"
        params: list[Any] = []
        if project:
            query += " WHERE project = ?"
            params.append(project)
        query += " ORDER BY ts DESC LIMIT ?"
        params.append(int(limit))
        rows = self._connection().execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def get_run(self, run_id: int) -> dict[str, Any] | None:
        row = self._connection().execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        return dict(row) if row else None

    def regression(self, project: str, limit: int = 40) -> list[RegressionPoint]:
        rows = self._connection().execute(
            "SELECT * FROM runs WHERE project=? ORDER BY ts DESC LIMIT ?", (project, int(limit))
        ).fetchall()
        points = [
            RegressionPoint(
                ts=float(row["ts"]),
                run_id=int(row["id"]),
                total=int(row["total"]),
                passed=int(row["passed"]),
                failed=int(row["failed"]),
                skipped=int(row["skipped"]),
                duration_ms=float(row["duration_ms"]),
                pass_rate=float(row["pass_rate"]),
                coverage_percent=float(row["coverage"]) if row["coverage"] is not None else None,
            )
            for row in rows
        ]
        return list(reversed(points))

    def stats(self) -> dict[str, Any]:
        row = self._connection().execute(
            "SELECT COUNT(*) AS runs, AVG(pass_rate) AS avg_rate, SUM(total) AS tests, "
            "AVG(coverage) AS avg_coverage FROM runs"
        ).fetchone()
        apis = self._connection().execute("SELECT COUNT(*) AS calls FROM api_calls").fetchone()
        return {
            "runs": int(row["runs"] or 0),
            "avg_pass_rate": float(row["avg_rate"] or 0.0),
            "tests_executed": int(row["tests"] or 0),
            "avg_coverage": float(row["avg_coverage"]) if row["avg_coverage"] is not None else None,
            "api_calls": int(apis["calls"] or 0),
        }

    def clear_runs(self) -> int:
        with self._lock:
            connection = self._connection()
            cursor = connection.execute("DELETE FROM runs")
            connection.commit()
            return cursor.rowcount

    # --------------------------------------------------------------- api calls
    def add_api_call(self, call: ApiCall) -> int:
        with self._lock:
            connection = self._connection()
            cursor = connection.execute(
                "INSERT INTO api_calls (ts, method, url, status_code, duration_ms, request_headers, "
                "request_body, response_headers, response_body, error) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    call.ts or time.time(),
                    call.method,
                    call.url,
                    call.status_code,
                    call.duration_ms,
                    json.dumps(call.request_headers, sort_keys=True),
                    call.request_body,
                    json.dumps(call.response_headers, sort_keys=True),
                    call.response_body,
                    call.error,
                ),
            )
            connection.commit()
            return int(cursor.lastrowid)

    def list_api_calls(self, limit: int = 100, search: str = "") -> list[dict[str, Any]]:
        query = "SELECT * FROM api_calls"
        params: list[Any] = []
        if search:
            query += " WHERE url LIKE ? OR method LIKE ?"
            params.extend([f"%{search}%", f"%{search}%"])
        query += " ORDER BY ts DESC LIMIT ?"
        params.append(int(limit))
        rows = self._connection().execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def delete_api_call(self, call_id: int) -> int:
        with self._lock:
            connection = self._connection()
            cursor = connection.execute("DELETE FROM api_calls WHERE id=?", (call_id,))
            connection.commit()
            return cursor.rowcount

    def clear_api_calls(self) -> int:
        with self._lock:
            connection = self._connection()
            cursor = connection.execute("DELETE FROM api_calls")
            connection.commit()
            return cursor.rowcount
