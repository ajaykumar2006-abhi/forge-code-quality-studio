# Testing FORGE

## Commands

```bash
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen coverage run -m pytest -q
coverage report --show-missing
ruff check src tests tools main.py
```

## Measured result (2026-11-30)

| Metric | Result |
| --- | --- |
| Tests | **67 passed**, 0 failed, 0 skipped |
| Runtime | 8.9 s |
| Line coverage | **91.1%** of `src/` (3,767 statements, 335 missed) |
| Lint | Ruff clean under `E,F,W,I,UP,B` |
| Critical modules | models 100%, lint service 100%, regression view 100%, history store 98%, reports 96%, API lab 94.7% |

Coverage excludes `src/app.py` (bootstrap/benchmark) and `src/services/benchmarks.py`.

## What is covered

| Area | File |
| --- | --- |
| Static discovery: AST cases, classes, async, syntax errors, skipped dirs | `test_project.py` |
| JUnit parsing, header redaction, URL masking | `test_runner.py` |
| Real pytest subprocess runs, failure parsing, cancellation | `test_runner.py` |
| Coverage JSON parsing and a real coverage run | `test_coverage.py` |
| Ruff JSON parsing and a real Ruff run on the sample project | `test_lint.py` |
| API validation, redaction, a local HTTP server, timeout handling | `test_api.py` |
| JSON/HTML/PDF reports, HTML escaping, PDF header, workflow generation | `test_reports.py` |
| SQLite run/API history, regression series, per-project scoping | `test_history.py` |
| Full window: open project, run, filter, coverage, lint, API, CI, palette | `test_ui.py` |
| Shared widgets, icons, preferences, data-dir resolution | `test_widgets_more.py` |

## Test design rules

- Prefer real subprocesses and real files: the sample project is copied to a
  temporary directory for tests that run pytest, coverage or Ruff.
- API tests never touch the internet; they start a local `http.server` on an
  ephemeral port and assert the actual response body and duration.
- Export tests reopen the artifacts: JSON is parsed, HTML is checked for escaped
  content, PDF must start with `%PDF`.
- UI tests use `qtbot` and an isolated data directory; modal confirmations are
  supplied explicitly.
- Coverage percentages are asserted with tolerances because they depend on the
  sample project's source, which is versioned with FORGE.

## Sample project

`sample_project/` contains 13 real pytest tests with exactly one intentional failure
(`divide` raises `ZeroDivisionError` where the test expects `ValueError`) and one
intentional Ruff finding (an unused `os` import). This makes pass/fail states,
tracebacks, coverage gaps and lint findings observable on first launch. It is test
fixture code, clearly documented as such.

## Screenshots and benchmarks

`tools/make_screenshots.py` opens the sample project, runs pytest twice, measures
coverage and lint, then captures each screen from the live window.
`python main.py --benchmark --data-dir /tmp/forge-bench` measures discovery, pytest,
coverage, Ruff, report generation and workflow generation, and writes
`docs/benchmarks.json`.
