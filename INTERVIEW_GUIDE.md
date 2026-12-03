# FORGE — technical interview guide

Grounded in this repository: `src/services/runner.py`, `project.py`,
`coverage_service.py`, `lint_service.py`, `reports.py`, `actions_gen.py`,
`controller.py`, and the 67-test suite. Numbers come from `docs/benchmarks.json`
and `docs/TESTING.md`.

---

## Project brief

**Problem statement.** A terminal test run is a stream, not a record. Once the
scrollback is gone you cannot say which cases failed, how long they took, what
coverage and lint reported, or whether this run is better or worse than the last
one. CI solves that for shared branches, but a developer working locally, a student
learning pytest, or a reviewer running someone else's project usually has nothing.

**Objectives.**

- Discover tests from source without executing the project.
- Run pytest with machine-readable output and show per-case results and timings.
- Collect coverage and Ruff lint with the same report model.
- Keep a local run history so regressions are visible across runs.
- Exercise HTTP endpoints and record redacted requests and responses.
- Export evidence (JSON, HTML, PDF) and generate a CI workflow.
- Be explicit that running tests executes project code; there is no sandbox.

**Technologies and libraries.**

| Layer | Choice | Why |
| --- | --- | --- |
| Language | Python 3.11+ | Typing, `ast`, `subprocess`, bundled SQLite. |
| UI | PySide6 / Qt 6 | IDE-like tree, table and console layout. |
| Runner | pytest + JUnit XML | Standard runner with structured results. |
| Coverage | coverage.py JSON | Real measured coverage of the project under test. |
| Lint | Ruff JSON | Fast, machine-readable diagnostics. |
| HTTP | requests | Simple, ubiquitous client for the API lab. |
| Reports | ReportLab | Vector PDF with no system dependency. |
| History | SQLite (stdlib) | Runs and API calls in one local file. |

**System architecture.** `src/app.py` builds the window and one `ProjectController`;
the layers are:

- `core/` — settings, models (`TestRun`, `TestCaseResult`, `CoverageSummary`,
  `LintIssue`, `ApiCall`), formatting and logging.
- `services/` — `project.py` (AST discovery), `runner.py` (pytest subprocess and
  JUnit parsing), `coverage_service.py`, `lint_service.py`, `history_store.py`,
  `reports.py`, `actions_gen.py`, `api_lab.py` and the controller.
- `ui/` — `MainWindow`, eight views and the test tree, log view and panel widgets.

The controller owns long-running work and emits results; views never spawn a
subprocess or open SQLite themselves.

**Frontend and backend.** The frontend is an IDE-style Qt window: a project header,
a left tree of discovered tests, a tabbed work area (Dashboard, Tests, Results,
Coverage, Lint, API Lab, Regression, Reports) and a shared log console. The backend
runs pytest, coverage and Ruff as child processes, parses their machine-readable
output, and persists each run and API call in SQLite.

**End-to-end workflow.**

1. The user opens a project folder; `discover_project()` walks the tree, filters
   test paths and parses them with `ast` — no import, no execution.
2. `Runner` builds a pytest command with `--junitxml` and runs it in a subprocess
   with the project's environment, streaming output to the console.
3. `parse_junit_xml()` turns the XML into per-case results and a `TestRun`.
4. Coverage and lint run through their services, each normalised into the same
   report model.
5. `HistoryStore` records the run; the regression view charts pass rate and
   coverage against previous runs for the same project path.
6. Reports export JSON, HTML or PDF; the workflow generator writes a CI YAML file.

**Core functions and algorithms.**

- `discover_project()` — `ast.parse` per file, test-path filtering and case
  collection without importing code.
- `build_command()` / `run_inline()` — argument building, environment setup,
  timeout and exit-code handling.
- `parse_junit_xml()` — tolerant XML parsing into normalised case results.
- `CoverageService` / `parse_coverage_json()` — coverage.py JSON normalisation and
  source detection.
- `LintService` / `parse_ruff_json()` — Ruff JSON to `LintIssue`, with paths made
  relative to the project.
- `perform_request()` — HTTP with header and body redaction, size limits and
  timing.
- `compare` logic in the regression view — deltas against the last run for the same
  project.
- `generate_workflow()` — deterministic CI YAML from a `WorkflowSpec`.

**Database structure.** FORGE's own SQLite file has two tables: `runs` (`id`, `ts`,
`project`, `project_name`, `total`, `passed`, `failed`, `skipped`, `duration_ms`,
`pass_rate`, `coverage`, `exit_code`, `payload`, indexed on `project, ts DESC`) and
`api_calls` (`id`, `ts`, `method`, `url`, `status_code`, `duration_ms`, request and
response headers and bodies, `error`, indexed on `ts DESC`). The project under test
is never modified; only its reported results are stored here.

**Important source files.**

| File | Responsibility |
| --- | --- |
| `src/services/project.py` | Static AST discovery, README and workflow suggestion. |
| `src/services/runner.py` | Command building, subprocess execution, JUnit parsing. |
| `src/services/coverage_service.py` | coverage.py invocation and JSON parsing. |
| `src/services/lint_service.py` | Ruff invocation and JSON parsing. |
| `src/services/history_store.py` | Run and API-call persistence, regression queries. |
| `src/services/reports.py` | JSON, HTML and PDF reports. |
| `src/services/actions_gen.py` | CI workflow generation. |
| `src/ui/main_window.py` | Navigation, controller wiring and shutdown. |

---

## 1. The 30-second introduction

> FORGE is a Python desktop QA workstation built with PySide6. It discovers a
> pytest suite statically, runs it in a cancellable subprocess, parses the JUnit XML,
> measures coverage with coverage.py, lints with Ruff, exercises HTTP endpoints, and
> stores every run in SQLite so pass-rate and duration trends are a chart rather
> than a memory. It exports JSON, HTML and PDF reports and can generate a GitHub
> Actions workflow. It is 67 tests at 91 % coverage and it ran against a real
> 13-test sample project in the end-to-end check.

## 2. The one-minute explanation

> The problem: running pytest is one command, but knowing what happened is not.
> Which test is flaky, is this run slower than last week, which file drags coverage
> down, what did the linter flag yesterday — that evidence is spread across five
> tools and disappears when the terminal closes.
>
> FORGE keeps the loop in one place. Discovery uses Python's `ast` module, so opening
> a project never imports or executes it. Execution is a real subprocess with an
> argument list, a timeout and cancellation; results come from the JUnit XML that
> pytest writes, not from parsing console text. The run is stored in SQLite and
> broadcast to every screen as one immutable object, so the dashboard, results,
> regression and reports cannot disagree.
>
> The important honesty point: running tests executes the project's code, and FORGE
> says so. Subprocesses are a reliability boundary, not a sandbox — that limitation is
> in the UI and the security policy.

## 3. The three-minute technical explanation

> **Discovery.** `discover_project()` walks the tree with skip lists for virtualenvs,
> caches and build output, parses each test file with `ast`, and extracts module-level
> `test_*` functions, `Test*` classes with their methods, and async variants. Each
> case gets a stable id of `relative/path.py::Class::test_name`. Syntax errors are
> reported per file instead of aborting the walk. Nothing is imported.
>
> **Execution.** The runner builds an argument list:
> `python -m pytest <args> --junit-xml=<temp>/junit.xml -p no:cacheprovider`, with the
> working directory set to the project and the interpreter that runs FORGE. An
> argument list means a path with spaces, quotes or `;` cannot inject a command.
> Output streams line by line over a Qt signal into a bounded console. On exit, JUnit
> XML is parsed with `xml.etree` into `TestCaseResult` objects — status, duration,
> failure text — which is what the tree and the tables render.
>
> **Cancellation.** `TestRunner.stop()` terminates the process, waits for it, and
> emits a consistent finished state; a timed-out run is distinguished from a
> cancelled one. Temporary artefacts live in a private temp directory and are
> deleted.
>
> **Coverage and lint.** Coverage runs `coverage run --data-file=… --source=…` then
> `coverage json -i`; the JSON is parsed into per-file statements, missing lines and
> percentages, sorted weakest first. Ruff runs with `--output-format json --no-cache
> --exit-zero`, and absolute filenames are normalised to project-relative paths so the
> UI and the reports agree.
>
> **State.** `ProjectController` owns the open project, the last run, coverage and
> lint results, and is the only object that bridges worker threads to Qt signals.
> `TestRun.to_dict()` is the single payload used by history, JSON, HTML and PDF, so
> the three report formats cannot drift.
>
> **Why it stays responsive.** pytest, coverage, Ruff and HTTP all run off the GUI
> thread; SQLite uses one connection per thread plus WAL; the console is capped so a
> noisy suite cannot grow memory without limit.

## 4. Five-minute live demonstration script

1. **(30 s) Open.** "Open sample project — 13 tests discovered statically with `ast`,
   nothing executed yet. That distinction matters: opening a project is safe."
2. **(60 s) Run.** F5. "The console is pytest's real stdout, streamed. Results come
   from the JUnit XML pytest wrote, not from scraping that text. One failure is
   intentional so you can see the diagnostics."
3. **(50 s) Results.** Filter to failed, select it. "This traceback is pytest's own
   output — no rewriting, no summarising."
4. **(50 s) Coverage.** Measure. "Coverage.py runs the suite again under measurement;
   weakest files first, missing lines highlighted in the source viewer."
5. **(40 s) Lint.** Run. "Ruff JSON output, normalised paths, rule, line and source
   context."
6. **(50 s) Reports.** Export PDF and HTML. "All three formats come from one payload,
   so they cannot disagree. HTML is self-contained and escapes captured output."
7. **(40 s) Regression.** Run again, open Regression. "Pass rate and duration per run,
   stored in SQLite and keyed by project path."
8. **(30 s) Honesty.** "Running tests executes project code; there is no sandbox. That
   is stated in the UI, the README and the security policy."

## 5. Questions and answers

### Project and problem

**1. What is FORGE?**
A local QA workbench for Python projects: discovery, execution, results, coverage,
lint, HTTP testing, regression history, reports and CI generation in one desktop app.

**2. What problem does it solve?**
It preserves the context of a test run — which cases failed, how long they took, what
coverage and lint said, and how this run compares with previous ones — instead of
losing it in terminal scrollback.

**3. Who is it for?**
Developers working locally without a CI dashboard, students learning the Python test
toolchain, and reviewers who need to run someone else's suite and export evidence.

**4. Why is "static discovery" important?**
Opening a project should not execute code. `ast` parsing gives the test tree, classes
and function names without importing a single module, so a hostile or broken project
is safe to inspect.

**5. What is explicitly out of scope?**
Sandboxing untrusted code, non-Python runners, and remote/CI execution. FORGE is a
local workbench, not a build server.

### Technology

**6. Why PySide6?**
Native widgets and a tree/table/console layout that behaves like an IDE, plus the
offscreen platform that makes GUI tests runnable in CI.

**7. Why pytest rather than unittest?**
pytest is the de facto standard for Python projects, has a machine-readable JUnit XML
output, supports selection with `-k` and `--maxfail`, and can run unittest-style tests
too. Building a runner around it covers the most projects with the least glue.

**8. Why parse JUnit XML instead of console output?**
Console text is for humans and changes between versions; JUnit XML is a contract with
status, duration and failure text per case. Parsing the contract is stable, and it
also means a future external CI run could be imported.

**9. Why coverage.py and Ruff as subprocesses?**
They are the tools the ecosystem already trusts, and running them out-of-process
means their versions and configuration belong to the target project. Re-implementing
either would be worse and less accurate.

**10. Why SQLite for history?**
Local, atomic, zero-configuration, and it ships with Python. History is small
structured rows, which is exactly SQLite's strength.

**11. Why three report formats?**
JSON for tooling, HTML for a human-readable artefact that survives being emailed, PDF
for a formal record. All three are generated from one payload so they cannot disagree.

### Architecture

**12. Describe the layers.**
`core` (config, models, logging) → `services` (discovery, runner, coverage, lint, API,
history, reports, CI, controller) → `ui` (theme, widgets, views, window). Services
never import widgets; views never parse tool output.

**13. What does `ProjectController` do?**
It owns application state (project, last run, coverage, lint) and is the single
bridge from worker threads to Qt signals. It persists finished runs and forwards
failures. Views subscribe; they never spawn threads.

**14. How do eight screens stay consistent?**
They all render from the same `TestRun` object delivered by `runFinished`, and
`TestRun.to_dict()` is the shared serialisation. There is no per-screen
recomputation.

**15. What makes the services testable without a GUI?**
They take plain arguments and return dataclasses; only the API service and the
controller use `QObject` for signalling, and the runner has a synchronous
`run_inline` path used by tests and benchmarks.

**16. How would you add another test runner?**
Introduce a runner interface (discover, run, parse) and select an implementation in
the controller. Discovery, coverage, reports and history stay unchanged.

### Python and OOP

**17. How are results modelled?**
`TestCaseResult` (id, name, classname, file, time, status, message) and `TestRun`
(totals, duration, cases, metadata) as dataclasses; `to_dict()` produces the report
and history payload.

**18. How are subprocess arguments built?**
As a list: `[sys.executable, "-m", "pytest", *args, f"--junit-xml={path}",
"-p", "no:cacheprovider"]`. No shell, no string interpolation.

**19. How is settings validation handled?**
`SettingsManager` clamps every numeric preference to a documented range on load and
writes atomically; a corrupt file falls back to defaults.

**20. What is the role of `WorkflowSpec`?**
It is a typed description (name, Python versions, OS list, commands) from which
deterministic YAML is generated, so the workflow is data rather than string
concatenation.

**21. How is the console kept fast?**
`ConsoleView` appends with an explicit cursor and a maximum block count, so inserting
output does not reflow the whole document and memory stays bounded.

### Testing and quality

**22. How is FORGE itself tested?**
67 pytest tests at 91.1 % coverage: unit tests for discovery, parsing, redaction,
report payloads and CI generation; integration tests that run real pytest, coverage
and Ruff against `sample_project`; and pytest-qt GUI tests that drive the real window.

**23. How do you test cancellation?**
Start a deliberately slow run against a fixture project, cancel it, then assert the
process exited, the result is marked cancelled and no orphan remains. Cleanup is
asserted, not assumed.

**24. How are reports verified?**
They are written to `tmp_path` and reopened: JSON is loaded and compared, HTML is
checked for escaped output and self-containment, PDF for its header and page count.

**25. How do you test the API lab without the internet?**
A local `http.server` on a random port serves known responses; tests assert status,
body, elapsed time and that the stored history contains redacted headers.

### Security

**26. What is the security model?**
Honest and limited: test execution is arbitrary code execution by design, so FORGE
warns and provides no sandbox. What it does enforce is safe invocation (argument
lists), bounded execution (timeout, cancel, reaped child), no project mutation, and
credential redaction in stored API history.

**27. Why not claim sandboxing?**
Because it is not implemented. A subprocess with the user's privileges can read files
and use the network. Claiming otherwise would be false and dangerous.

**28. How does redaction work?**
Header names (`Authorization`, `Cookie`, `X-API-Key`, …), query parameters whose
names look secret, and JSON fields with secret-like names are replaced before the
record is stored. It is key-based, so a secret in a raw body is not detected — stated
plainly in the UI and `SECURITY.md`.

**29. What stops a malicious project path from injecting a command?**
The argument list. There is no shell, so `;`, backticks and quotes in a path are
literal characters. A test covers a path containing spaces and metacharacters.

**30. What does FORGE write into a project?**
Only `.github/workflows/ci.yml`, after an explicit action, and never overwriting an
existing file without confirmation. Temporary JUnit and coverage files are created in
a private temp directory and deleted.

### Performance

**31. What are the measured numbers?**
0.60 s startup, 178 MB after startup and 179 MB after visiting every screen,
report generation 0.6–18.6 ms. The pytest (885 ms) and Ruff (232 ms) figures include
cold interpreter startup in this container, so they measure the environment more than
FORGE.

**32. Why is memory already inside the target?**
FORGE does not import pandas or a plotting library; the trend chart is painted, the
console is bounded and tables use models. There was no large optimisation to make,
which is why the number barely moved from baseline.

**33. How would you handle a suite that prints 500,000 lines?**
The console caps buffered lines and block count; output beyond the cap is dropped from
the view while the run continues. If full logs were required, they would be written to
a file rather than into the widget.

### Challenges and decisions

**34. Hardest part of this project?**
Getting cancellation and result consistency right: a cancelled or timed-out run must
still produce a coherent `TestRun` and a reaped child process. That is now covered by
tests that assert the process state, not just the UI label.

**35. A decision you would defend?**
Refusing to overwrite an existing CI workflow. A QA tool must not silently rewrite a
project's pipeline; a confirmation is the difference between a helper and a hazard.

**36. What would you change?**
I would add flaky-test detection (a case that flips status across runs) because
pass-rate trend alone hides it, and I would consider a Job Object or container for
opt-in isolation.

### Limitations and future

**37. What can FORGE not do?**
Sandbox code, enumerate unittest-only suites in the tree, detect secrets in raw
request bodies, or run on Windows/macOS verified — those runs are still pending.

**38. What would you build next?**
Flaky detection, per-run case-level diff, JUnit import from an external CI run, and
opt-in process isolation.

**39. How would you scale this to a team?**
Move history to a shared store and add authentication; execution would still happen
on the developer's machine or in CI, because that is where the environment lives.

**40. What did you learn building it?**
That the reliability boundary (subprocess lifecycle) matters more than the UI, and
that one shared payload beats three report generators every time.

## 6. Likely follow-up questions

- "Show me where pytest is started." → `services/runner.py` (`_build_command`,
  `run_inline`, `TestRunner.start`).
- "What happens if the JUnit file is missing?" → `runFailed` with captured output;
  no results are invented.
- "How do you know a run was cancelled versus failed?" → Distinct status on the
  `TestRun` and a separate signal path, both tested.
- "Why key history by project path?" → So two different projects cannot pollute one
  regression series; the trade-off (moving a project starts a new series) is stated.
- "How is HTML escaping tested?" → A fixture with `<script>` in captured output is
  exported and the file is searched for the escaped form.
- "What is not verified?" → Windows/macOS execution and a packaged executable.

## 7. Files to read before the interview

| File | Why it matters |
| --- | --- |
| `src/services/project.py` | Static discovery with `ast`; the "safe to open" claim. |
| `src/services/runner.py` | Command construction, streaming, cancellation, JUnit parsing. |
| `src/services/controller.py` | The single thread-to-Qt bridge and state owner. |
| `src/services/reports.py` | One payload, three formats, HTML escaping. |
| `src/services/coverage_service.py` / `lint_service.py` | Real tool invocation and path normalisation. |
| `src/services/api_lab.py` | Request validation, timeouts and key-based redaction. |
| `src/services/history_store.py` | SQLite schema and the regression series query. |
| `src/ui/views/tests.py` | Run controls, selection, console wiring. |
| `tests/test_runner.py` | How subprocess behaviour is pinned down. |
