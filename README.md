# FORGE — Test Automation & Quality Intelligence Studio

FORGE is a native desktop QA workbench for Python projects. It discovers pytest suites
statically, runs them in subprocesses with streamed output, measures coverage, audits code
with Ruff, exercises HTTP endpoints, tracks regressions over time and exports reports and
CI workflows — all from one dark, amber-accented window.

Built with **Python 3.11+**, **PySide6**, **pytest**, **coverage.py**, **Ruff** and **SQLite**.
No cloud account, no telemetry, no mocked data: every number you see in FORGE comes from a
real subprocess, a real coverage report, a real HTTP response or a real SQLite row.

![Quality dashboard](screenshots/01-dashboard.png)

## Highlights

- **Eight connected screens** — Dashboard, Tests, Results, Coverage, Lint, API lab, Regression, Reports.
- **Static discovery first.** Tests are located with Python's `ast` module; opening a project never imports or executes it.
- **Real pytest execution** — streamed line-by-line with colour, JUnit XML parsing, cancellation, per-run history.
- **Coverage that measures the target project** — runs `coverage run` + `coverage json` in a temporary workspace, so the project's own `.coverage` is never touched.
- **Ruff analysis** — violations grouped by rule and file with a source excerpt around each line.
- **API lab** — GET/POST/PUT/PATCH/DELETE/HEAD, header editor, JSON-or-raw bodies, TLS toggle, redacted history (Authorization, Cookie, API keys and token query parameters never reach SQLite in clear text).
- **Regression tracking** — pass-rate and duration trends across every stored run, per project path.
- **Reports** — JSON, self-contained HTML and real PDF (ReportLab) built from the last run, its coverage and its lint findings.
- **CI generation** — writes `.github/workflows/ci.yml` with a Python/OS matrix, lint, coverage and artifact upload, derived from the project's own requirements files.
- **Command palette** — `Ctrl+K` for navigation and actions; `Ctrl+1…8` jumps between screens; `F5` runs the suite.

## Screens

| Screen | What it does |
| --- | --- |
| Dashboard | Project summary, six health tiles, pass/fail strip, recent runs, failures in the last run, quick actions |
| Tests | Discovery tree with live statuses, run all / selected / failed, pytest argument field, streamed console |
| Results | Filterable table (all, failed, passed, skipped, slowest) with metrics and full traceback per case |
| Coverage | Overall percentage, statement counts, weakest files, numbered source viewer |
| Lint | Ruff totals, distinct rules, grouped violations and inline source context |
| API lab | Request composer, response body/headers, redacted, searchable request history |
| Regression | Pass-rate and duration trend chart plus stored run table |
| Reports | Report export, CI workflow preview/write, persisted preferences |

| | |
| --- | --- |
| ![Tests](screenshots/02-tests.png) | ![Results](screenshots/03-results.png) |
| ![Coverage](screenshots/04-coverage.png) | ![Lint](screenshots/05-lint.png) |
| ![API lab](screenshots/06-api.png) | ![Regression](screenshots/07-regression.png) |

![Reports](screenshots/08-reports.png)

All screenshots were captured headlessly (`QT_QPA_PLATFORM=offscreen`) from a live session
against the bundled sample project, after real pytest, coverage and Ruff runs. No mock-ups.

## Quick start

```bash
# Linux / macOS
cd FORGE
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python main.py
```

Windows: double-click `setup.bat` once, then `run.bat` to start the app or
`test.bat` to run the suite, coverage report and lint check.

Linux also needs the usual Qt runtime libraries (`libgl1`, `libegl1`, `libxkbcommon-x11-0`,
`libxcb-cursor0`); `setup_linux.sh` prints the exact list.

### Try it immediately

Click **Open sample project** on the dashboard. `sample_project/` contains 13 real pytest
tests with exactly one intentional failure (`divide` raises `ZeroDivisionError` where the test
expects `ValueError`) and one intentional Ruff finding (an unused `os` import), so every screen
has something to show on the first run.

## Commands

| Command | Purpose |
| --- | --- |
| `python main.py` | Launch the desktop application |
| `python main.py --project PATH` | Launch with a project folder already open |
| `python main.py --data-dir PATH` | Isolate settings, history and reports (useful for demos/tests) |
| `python main.py --screenshot out.png --view coverage` | Headless capture of one screen |
| `python main.py --benchmark` | Measure discovery, pytest, coverage, lint and report timings; writes `docs/benchmarks.json` |
| `python tools/make_screenshots.py` | Regenerate all eight screenshots from live runs |
| `python tools/make_icons.py` | Re-render the application icon set |
| `python -m pytest -q` | Run FORGE's own test suite (67 tests) |
| `python -m coverage run -m pytest -q && python -m coverage report` | Tests with coverage |
| `python -m ruff check src tests tools main.py` | Lint the application |

## Measured performance

From `docs/benchmarks.json`, measured on this machine (2 vCPU Linux container, Python 3.12.3,
headless Qt) against the bundled sample project:

| Metric | Value |
| --- | --- |
| Window shown from process start | 272 ms |
| Peak RSS after full benchmark | 180 MB |
| Static discovery | 1.7 ms |
| pytest (13 tests, cold interpreter) | 422 ms |
| coverage run + JSON report | 1.00 s |
| Ruff (whole sample project) | 58 ms |
| HTML report export | 0.23 ms |
| PDF report export | 10.9 ms |
| CI workflow generation | 0.02 ms |

Application startup is deliberately lazy: the SQLite store opens immediately but views are
constructed without touching the filesystem, project discovery only happens when a project is
opened (or restored from settings), and coverage/lint run on worker threads.

## How it works

```
main.py → src/app.py → MainWindow
                         ├── ProjectController  (project, runs, coverage, lint)
                         ├── ForgeContext       (settings, paths, store, API, notifications)
                         ├── 8 screens          (src/ui/views)
                         └── shared widgets     (cards, chips, charts, console, test tree)
```

- **Project discovery** (`src/services/project.py`) parses every `.py` file with `ast`, skipping
  virtualenvs, caches and build output, and records test cases, syntax errors and README text.
- **Execution** (`src/services/runner.py`) spawns `python -m pytest` with `--junit-xml`, streams
  combined stdout/stderr on a thread, supports cancellation and parses results from the XML
  (no fragile console scraping).
- **Coverage** (`src/services/coverage_service.py`) runs coverage in a temporary data file, then
  `coverage json -o … -i` so missing third-party sources cannot hide a valid report.
- **Lint** (`src/services/lint_service.py`) runs `ruff check --output-format json --no-cache`.
- **History** (`src/services/history_store.py`) keeps `runs` and `api_calls` tables in
  `forge-history.db` under the per-user data directory (`~/.local/share/forge-studio` on Linux,
  `%LOCALAPPDATA%\ForgeStudio` on Windows, `~/Library/Application Support/ForgeStudio` on macOS,
  or `FORGE_DATA_DIR`).
- **Reports** (`src/services/reports.py`) build JSON, HTML and PDF from the same structured model;
  HTML escapes all test output and embeds no external assets.

See [ARCHITECTURE.md](ARCHITECTURE.md) for module-by-module details and design decisions.

## Testing

```
67 passed in ~8.9 s
coverage: 91.1% of src (3,767 statements, 335 missed)
ruff: All checks passed
```

The suite covers static discovery (including syntax errors and skipped directories), JUnit
parsing, real pytest subprocess runs, cancellation, coverage JSON math and a real coverage run,
Ruff parsing and a real Ruff run, API validation/redaction/real local HTTP requests, report
exports (including a real PDF header check), workflow generation, SQLite history, and UI
integration tests that open a project, run the suite, filter results, measure coverage, lint,
send an HTTP request, write a CI workflow and drive the command palette.

## Limitations (honest list)

- **Linux-only verification.** Every screenshot, benchmark and test run in this repository was
  produced on Linux with headless Qt. The Windows `.bat` scripts and `forge.spec` are written
  and reviewed but were not executed on Windows.
- **No visual GUI regression testing.** Layout is verified by the captured screenshots; there is
  no image-diff suite.
- **pytest-centric.** Discovery looks for `test_*.py` / `*_test.py` pytest conventions. unittest
  suites run through pytest only if pytest can collect them.
- **Coverage source detection is heuristic** (`src`, `app`, `lib`, then `.`). Projects with
  unusual layouts may need the source folder chosen in Preferences.
- **API lab history is local and unencrypted.** Credentials are redacted by header/query key
  name, but a secret placed in a raw, non-JSON request body is not detected.
- **No remote/CI execution.** FORGE writes workflow files; it does not trigger or read CI runs.
- **Single-user desktop app.** There is no multi-user server mode, sync or authentication.

## Documentation set

| Document | Purpose |
| --- | --- |
| [HOW_IT_WORKS.md](HOW_IT_WORKS.md) | Discovery, execution, coverage, history and the trust boundary. |
| [USER_GUIDE.md](USER_GUIDE.md) | Beginner install, launch and a five-minute walkthrough. |
| [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md) | 40 questions with answers tied to the source. |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module-by-module design and extension points. |
| [docs/architecture.svg](docs/architecture.svg) · [docs/data-flow.svg](docs/data-flow.svg) | Layered architecture and the run pipeline. |
| [docs/TESTING.md](docs/TESTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md) | Verified results, security posture, history. |

## License

MIT — see [LICENSE](LICENSE).
