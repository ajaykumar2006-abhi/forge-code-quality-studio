# FORGE architecture

FORGE is a layered PySide6 desktop application. The UI never parses tool output itself and the
services never import Qt widgets, so every backend module is testable headlessly.

## Layers

```
src/core        configuration, typed models, logging
src/services    discovery, pytest runner, coverage, Ruff, API lab, history, reports, CI, benchmarks, controller
src/ui          theme, widgets, eight views, main window, app bootstrap
tests           unit + integration + UI end-to-end tests
tools           screenshots and icon generation
sample_project  13 real pytest tests with one intentional failure and one unused import
```

### `src/core`

- `config.py` — `AppPaths` (root, settings, SQLite db, logs, reports, artifacts), `SettingsManager`
  with atomic JSON writes, thread-safe reads and validated ranges for every numeric preference.
- `models.py` — frozen-at-the-edges dataclasses: `TestCaseResult`, `TestRun`, `CoverageFile`,
  `CoverageSummary`, `LintIssue`, `TestFile`, `ProjectInfo`, `ApiCall`, `RegressionPoint`,
  `WorkflowSpec`. `TestRun.to_dict()` is the single source for reports and history payloads.
- `logging_setup.py` — rotating file log plus console handler in the data directory.

### `src/services`

- `project.discover_project` — recursive `ast` walk with skip lists, test case extraction
  (functions, `Test*` classes, async tests), syntax-error capture and README/config detection.
- `runner` — builds `python -m pytest --junit-xml=… -p no:cacheprovider`, runs it
  synchronously (`run_inline`, used by tests/benchmarks) or on a `QThread`-free worker thread
  (`TestRunner` with `started/output/finished/failed` signals), supports cancellation, and
  parses JUnit XML with the standard library.
- `coverage_service` — `coverage run --data-file=… --source=…` then `coverage json -i`; parses
  per-file statements/missing/percent, weakest-first helpers, never writes into the target project.
- `lint_service` — `ruff check . --output-format json --no-cache --exit-zero`, normalises
  absolute filenames to project-relative paths.
- `api_lab` — `ApiRequestSpec.validate()`, `perform_request()` (requests, redirects allowed),
  `redact_headers`, `redact_url`, JSON-body scrubbing, 20k character truncation, and an
  `ApiService(QObject)` that runs the request on a daemon thread and emits Qt signals.
- `history_store` — SQLite (WAL, thread-local connections) with `runs` and `api_calls` tables;
  chronological regression series, aggregate stats, per-project scoping, API CRUD and search.
- `reports` — JSON/HTML/PDF exporters sharing `report_payload`, with HTML escaping and a
  ReportLab canvas/platypus PDF; raises `ReportError` when there is nothing to report.
- `actions_gen` — deterministic GitHub Actions YAML from a `WorkflowSpec`; writes only
  `.github/workflows/ci.yml`, refusing to overwrite unless `force=True`.
- `controller.ProjectController` — owns the open project, the last run, coverage and lint results;
  bridges runner/API threads to Qt signals, persists runs to history and forwards failures.
- `benchmarks` — measures discovery, pytest, coverage, lint, all three report exports and workflow
  generation, then writes `docs/benchmarks.json` (used for the README numbers).

### `src/ui`

- `theme.py` — charcoal `#18181B` surfaces, amber `#F59E0B` accent, Space Grotesk UI font and
  JetBrains Mono for data; one global QSS plus painted SVG-free icons drawn with `QPainter`, so
  the app has no external icon dependency.
- `widgets/` — `Card`, `Chip`, `StatTile`, `EmptyState`, `ProgressStrip`, `TrendChart`, `Toast`
  and `ToastHost`, `ConsoleView` (colour-coded, bounded output), `TestExplorer` (two-column status
  tree with filtering and multi-selection).
- `views/` — one class per screen; each connects to `ForgeContext.controller` signals and renders
  only from real models. Screens expose `on_show()` for cheap refreshes instead of rebuilding.
- `main_window.py` — top bar (logo, project chip, coverage/lint pills, run/stop), horizontal nav,
  stacked screens, menus, status bar, `Ctrl+K` command palette, persisted window geometry.
- `app.py` — argument parsing, theme/fonts, window construction, `--screenshot`, `--benchmark`.

## Data flow of a run

1. The user picks a project → `discover_project` → `projectChanged` → every screen updates its
   empty state and counts.
2. `controller.run_tests()` starts `TestRunner` with the configured args/timeout and the artifact
   directory for JUnit XML.
3. Worker thread streams each line → `runOutput` → `TestsView` console.
4. On finish, the XML is parsed into `TestCaseResult`s; the controller stores the `TestRun` in
   SQLite, then emits `runFinished`.
5. Dashboard, Results, Regression and Reports re-render from that object; the test tree applies
   statuses by matching `path::case` node ids.

## Threading and responsiveness

- pytest, coverage, Ruff and HTTP requests always run off the GUI thread.
- SQLite uses one connection per thread plus WAL, so history writes from worker callbacks are safe.
- Console output is capped (`max_output_lines`, `maximumBlockCount`), text is inserted with an
  explicit cursor to avoid full-document reflow.
- Statistics and tables are recomputed from in-memory models; no file I/O on navigation.

## Failure handling

- Missing project, invalid URL, unreadable file, coverage failure, Ruff failure and report errors
  all surface as toasts and inline states; nothing is swallowed silently.
- `runFailed` is emitted when pytest produces no JUnit report at all (e.g. broken configuration).
- Cancellation terminates the pytest process and still produces a consistent `TestRun`.

## Testing strategy

- Backends are tested directly (including real subprocess runs against `sample_project`).
- UI tests use pytest-qt with an offscreen Qt platform and drive the actual widgets: open a
  project, run the suite, switch filters, measure coverage, lint, send an HTTP request to a local
  server, write the CI workflow and use the command palette.
- Benchmarks and screenshots are generated by scripts that use the same public APIs, so they
  cannot drift into fictional numbers.
