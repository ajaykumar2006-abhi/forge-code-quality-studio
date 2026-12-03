# FORGE — how it works

This document explains FORGE end to end: how a project is discovered without
being executed, how a test run is started and cancelled, how results become a
regression series, and where the trust boundary actually sits. Everything described
here exists under `src/`; nothing is aspirational.

- **Product:** FORGE — Automated Software Testing & Quality Assurance
- **Version:** 1.0.0
- **Stack:** Python 3.11–3.13, PySide6 (Qt 6), pytest, coverage.py, Ruff, requests, SQLite, ReportLab
- **Diagrams:** [architecture](docs/architecture.svg) · [data flow](docs/data-flow.svg)

---

## 1. What it is

FORGE is a desktop QA workbench for Python projects. Point it at a project folder
and it will: discover the pytest suite, run it (all tests, a selection, or only the
failures), parse the results, measure coverage, lint the code with Ruff, exercise
HTTP endpoints, plot pass-rate and duration trends across runs, generate JSON/HTML/
PDF reports, and write a GitHub Actions workflow.

## 2. Why it was built

Running a test suite is one command. Knowing *what happened* is the hard part:
which tests are flaky, whether this run is slower than last week, which file drags
coverage down, which rule the linter keeps flagging, and whether an endpoint is
still returning the shape the tests assume. Those answers normally live in five
different tools and a terminal scrollback, and the history is lost as soon as the
window closes.

FORGE keeps the loop in one place: **discover → configure → run → analyse →
compare → report**, with every run stored so "is this getting worse?" is a chart
rather than a memory.

## 3. Who it is for

Developers who want a local dashboard over their own suite without wiring up a CI
service, students learning how pytest, coverage and lint fit together, and reviewers
who need to run someone else's tests and export the evidence.

## 4. The screens

| Screen | What it shows and does |
| --- | --- |
| **Dashboard** | Project summary, health tiles (tests, pass rate, coverage, lint), a pass/fail strip, recent runs, failures from the last run and quick actions. |
| **Tests** | The discovery tree with live statuses; run all / selected / failed; pytest arguments; streamed console; cancel. |
| **Results** | Filterable table (all, failed, passed, skipped, slowest), duration metrics, and the full traceback of the selected case. |
| **Coverage** | Overall percentage, statement counts, weakest files, and a numbered source viewer with missing lines marked. |
| **Lint** | Ruff totals, distinct rules, violations grouped by file with source context. |
| **API lab** | Method, URL, headers, body and timeout; response status, headers, body and duration; JSON formatting; redacted history. |
| **Regression** | Pass-rate and duration trends across stored runs for the same project path, plus the run table. |
| **Reports** | JSON/HTML/PDF export, CI workflow preview and write, and persisted preferences. |

### What the important controls do

| Control | Effect |
| --- | --- |
| **Open project** | Chooses a folder, runs static discovery, shows counts. Nothing is executed. |
| **Open sample project** | Opens the bundled 13-test project (one intentional failure, one intentional lint finding). |
| **Run all** (`F5`) | Starts pytest on a worker thread with the configured arguments and timeout. |
| **Run selected** | Runs only the cases selected in the discovery tree. |
| **Run failures** (`Ctrl+Shift+F`) | Re-runs only the cases that failed in the last run. |
| **Stop** | Terminates the pytest subprocess and still produces a consistent result. |
| **Measure coverage** | Runs coverage over the project and parses its JSON report. |
| **Run lint** | Runs Ruff and normalises paths to project-relative ones. |
| **Send** (API lab) | Performs one HTTP request on a worker thread with a timeout. |
| **Export** | Writes JSON, self-contained HTML or a vector PDF from the shared report payload. |
| **Write workflow** | Generates `.github/workflows/ci.yml`; refuses to overwrite without confirmation. |

## 5. Inputs, outputs and error states

**Input:** a project folder (with `pyproject.toml`/`pytest.ini`/`tests/`), optional
pytest arguments, an HTTP request.

**Output:** the UI, FORGE's own history database, exported reports and, only on
explicit action, a CI workflow file.

**Error states you will actually meet:**

| Situation | Behaviour |
| --- | --- |
| Folder is not a Python project | Discovery finds nothing and reports it; run is disabled. |
| Test file with a syntax error | Captured per file and shown in the tree; the rest still discovers. |
| pytest exits non-zero | Normal: failed tests are parsed from the JUnit XML and shown as failures. |
| No JUnit XML produced | `runFailed` with the captured output — no invented results. |
| Timeout | The subprocess is terminated, the run is marked timed out. |
| Cancelled | The process is killed and reaped; partial output is kept, status is cancelled. |
| Missing pytest/coverage/Ruff in the target environment | A readable error naming the missing tool. |
| Coverage fails or is empty | Reported as unavailable, never as 0 % passed off as a real measurement. |
| Invalid URL | Validated before a request is attempted. |
| Report with nothing to report | `ReportError` instead of an empty file. |

## 6. Internal architecture

```
src/core        configuration, typed models, logging
src/services    discovery, runner, coverage, lint, api_lab, history, reports, CI, controller
src/ui          theme, widgets, eight views, main window, bootstrap
tests           unit + integration + UI end-to-end tests
sample_project  13 real pytest tests (one intentional failure)
```

- `core/models.py` defines `TestCaseResult`, `TestRun`, `CoverageSummary`,
  `CoverageFile`, `LintIssue`, `TestFile`, `ProjectInfo`, `ApiCall`,
  `RegressionPoint` and `WorkflowSpec`. `TestRun.to_dict()` is the single source for
  reports and history.
- `services/controller.ProjectController` is the only bridge between worker threads
  and Qt signals; views never start a thread themselves.
- `ui` renders from models only. No view parses tool output.

### Frontend ↔ backend communication

```
TestsView ──run_tests()──► ProjectController ──► TestRunner (thread)
                                  │                    │
                                  │              pytest subprocess
                                  │                    │
   runOutput(line) ◄──────────────┘◄── streamed lines ─┘
   runFinished(TestRun) ◄───────── parse JUnit XML, persist to SQLite
```

Every screen subscribes to the controller: `projectChanged`, `runStarted`,
`runOutput`, `runFinished`, `runFailed`, `coverageReady`, `lintReady`,
`apiFinished`. A run therefore updates the dashboard, results, regression and
reports from one object, with no screen re-deriving state.

## 7. Data processing

### Discovery (no execution)

`services/project.discover_project()` walks the project with `ast.parse` only:
skip lists exclude virtualenvs, caches and build output; test files are recognised
by path conventions; functions, `Test*` classes and async tests become
`TestCaseResult` entries with a stable `path::case` id. Syntax errors are recorded
per file rather than aborting discovery.

### Execution

```
python -m pytest <args> --junit-xml=<temp>/junit.xml -p no:cacheprovider
```

- Argument **lists**, never a shell string.
- Working directory is the target project; the interpreter is the one running FORGE.
- Output is streamed line by line into a bounded console view.
- On completion the JUnit XML is parsed with the standard library into
  `TestCaseResult` objects: name, classname, time, status, failure text.
- Temporary artefacts live in a private temp directory and are deleted afterwards.

### Coverage and lint

`coverage run --data-file=… --source=…` then `coverage json -i`, parsed into
per-file statements, missing lines and percentages, sorted weakest-first. Ruff runs
as `ruff check . --output-format json --no-cache --exit-zero`, with absolute
filenames normalised to project-relative paths. Neither writes into the target
project.

### History and regression

`services/history_store.py` uses SQLite with WAL and thread-local connections. Two
tables: `runs` (project path, timestamp, totals, duration, payload) and `api_calls`
(redacted request and response metadata). `regression_series()` returns the
chronological pass rate and duration for one project path, which is what the trend
chart draws. Moving a project to a new path starts a new series — stated in the UI.

### Reports and CI

`services/reports.py` builds one `report_payload()` dict and writes three artefacts
from it: JSON, a self-contained HTML file with all output escaped, and a ReportLab
PDF. `services/actions_gen.py` produces deterministic workflow YAML from a
`WorkflowSpec` and writes only `.github/workflows/ci.yml`, refusing to overwrite
unless the user confirms.

## 8. Security and the real trust boundary

**Running a test suite executes code from the selected project.** FORGE says this in
the UI before the first run and in `SECURITY.md`. Subprocesses are a *reliability*
boundary, not a sandbox: a malicious test can read files, use the network and modify
anything the user can. Only open projects you trust, ideally in a VM or container.

What is genuinely implemented:

- Argument-list subprocesses, so a path containing spaces, quotes or `;` cannot
  inject a command.
- Timeouts, cancellation, and termination plus reaping of the child process.
- No project mutation, except `.github/workflows/ci.yml` after an explicit action.
- Static discovery via `ast`, so opening a project does not import it.
- API-lab redaction of `Authorization`, `Cookie`, `X-API-Key` and similar headers,
  secret-looking query parameters and JSON fields, applied **before** anything is
  stored.
- HTML reports escape captured output; generated CI YAML contains no credentials.

Known boundaries: no sandboxing or privilege dropping; redaction is key-based, so a
secret pasted into a raw body is not detected; PDF/JSON reports contain test names,
tracebacks and paths.

## 9. Error handling

Missing project, unreadable file, invalid URL, coverage failure, Ruff failure,
timeout, cancellation, unwritable report path and corrupt settings all map to a
typed outcome shown in the UI (toast or inline state) and logged. Nothing is
swallowed: a run that produced no XML is a failure, not a zero-test success.

## 10. Testing methodology

67 tests, 91.1 % line coverage (3,767 statements), Ruff clean.

- **Backends tested directly**, including real subprocess runs against
  `sample_project`, real coverage and Ruff invocations.
- **UI tests** with pytest-qt offscreen: open a project, run the suite, switch
  filters, measure coverage, lint, send a request to a local HTTP server, write a CI
  workflow, use the command palette.
- **Reports** are written and reopened; HTML is checked for escaping, PDF for its
  header and page count.
- **Benchmarks and screenshots** use the same public APIs as the app, so the numbers
  cannot drift away from the product.

## 11. Performance

Measured in this repository's Linux container (2 vCPU, 4 GiB), not on Windows:

| Measurement | Result |
| --- | --- |
| Startup → window shown | 0.27 s |
| Working set after startup | 180 MB |
| Working set after visiting every screen | 179 MB |
| Report generation (JSON/HTML/PDF) | 0.6–18.6 ms |
| pytest on the sample project (cold interpreter) | ~885 ms |
| Ruff run | ~232 ms |

The pytest and Ruff figures are dominated by starting a Python interpreter in this
container, not by FORGE overhead. Idle memory is inside the 200 MB target without
special measures; output buffers and the console are bounded so a noisy suite cannot
grow memory without limit.

## 12. Limitations

- **No sandbox.** Executed tests run with the user's privileges. This is documented,
  not solved.
- Windows and macOS execution is pending verification; all numbers are Linux.
- Target projects need their own environment with pytest, coverage and Ruff.
- Regression history is keyed by project path, so moving a project starts a new
  series.
- API redaction is key-based; a secret in a raw body is not detected.
- Discovery is pytest-oriented; unittest-only suites are not enumerated in the tree
  (pytest can still run them if invoked with the right arguments).

## 13. Future improvements

- Optional sandboxing (container or Windows Job Object) for untrusted projects.
- Flaky-test detection across runs, not just pass rate.
- Row-level history comparison between two runs.
- JUnit import from an external CI run.
- A plugin surface for other runners (unittest, nose-style, non-Python).

## 14. A worked example

1. `python main.py`, then **Open sample project**. Discovery lists 13 tests across
   files; nothing ran yet.
2. Press **F5**. The console streams pytest output; the tree fills in with pass/fail
   as the JUnit XML is parsed. The summary shows 12 passed, 1 failed with a real
   traceback.
3. **Results → failed** shows the failing case; the traceback is pytest's own output.
4. **Coverage → measure** shows the overall percentage and the weakest files; open a
   file to see the missing line numbers.
5. **Lint → run** shows the intentional unused import with its file and line.
6. **Reports → export PDF**, then open it: run summary, results, coverage and lint.
7. **Reports → write workflow** previews the YAML and writes
   `.github/workflows/ci.yml` after confirmation.
8. Run the suite twice more, then open **Regression**: pass rate and duration across
   the three stored runs for this project path.
