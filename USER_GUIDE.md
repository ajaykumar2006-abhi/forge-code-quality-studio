# FORGE — user guide

A practical manual for installing FORGE and running a real test suite with it.
Written for someone who has used `pytest` once, or not at all.

- **Time to first run:** about four minutes (the bundled sample project needs no setup).
- **Offline:** yes, apart from HTTP requests you send yourself from the API lab.

> **Read this first:** running a test suite executes code from the selected
> project. FORGE has no sandbox. Only open projects you trust.

---

## 1. What you need

| Requirement | Detail |
| --- | --- |
| Python | 3.11, 3.12 or 3.13 (3.12 recommended), with **Add python.exe to PATH** on Windows. |
| Disk | ~300 MB for the environment. |
| Display | 1280×720 minimum; 1366×768 recommended. |
| Target project | Any Python project with `tests/`. The bundled `sample_project` works out of the box. |
| Target project tools | `pytest`, `coverage` and `ruff` must be installed in the interpreter FORGE uses (they are in `requirements-dev.txt`). |

Check Python:

```powershell
py --version
```

## 2. Get the files

Unzip `FORGE_Final_Release.zip` to a folder you own, for example
`C:\Users\<you>\Projects\forge-testing-studio`.

## 3. Install (Windows 11, PowerShell)

```powershell
cd "$HOME\Projects\forge-testing-studio"
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` adds pytest, coverage and Ruff so FORGE can analyse the
sample project and your own projects from the same interpreter. If you prefer shell
activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Or simply double-click **`setup.bat`** once, then **`run.bat`** each time;
**`test.bat`** runs the test suite, coverage report and lint check.

### macOS / Linux

```bash
cd forge-testing-studio
./setup_linux.sh
./launch_linux.sh
```

## 4. Launch

```powershell
cd "$HOME\Projects\forge-testing-studio"
.\.venv\Scripts\python.exe main.py
```

| Flag | Purpose |
| --- | --- |
| `--project .\sample_project` | Open a project on startup. |
| `--data-dir .\demo-data` | Isolated profile for settings, history and reports. |
| `--screenshot out.png --view tests` | Capture a screen headlessly and exit (used for docs). |
| `--benchmark` | Measure real timings, write `docs\benchmarks.json`, exit. |
| `--version` | Print the version and exit. |

## 5. Five-minute demonstration

1. **Start.** The dashboard opens with an empty state and an **Open sample project**
   button. Click it. Discovery lists 13 tests without executing anything.
2. **Tests → Run all** (`F5`). Output streams into the console; the tree fills in.
   The run finishes with 12 passed and 1 failed — the failure is intentional, so you
   can see the diagnostics.
3. **Results → failed.** Select the failing case: the traceback is pytest's real
   output, with the assertion and the file/line.
4. **Coverage → Measure coverage.** Read the overall percentage, then open the
   weakest file. Missing line numbers are highlighted in the source viewer.
5. **Lint → Run lint.** The sample contains one unused import; the violation shows
   its rule, file, line and source context.
6. **Reports → Export PDF.** Open the file: run summary, results, coverage and lint.
   Export HTML too and note it is self-contained.
7. **Reports → Preview workflow → Write workflow.** With confirmation, FORGE writes
   `.github/workflows/ci.yml` into the project.
8. **Regression.** Run the suite once more (`F5`), then open Regression: two points
   of pass rate and duration for this project path.

## 6. Screen-by-screen reference

### Dashboard

Project name and path, counts by status, pass rate, coverage and lint totals, a
pass/fail strip of the last run, recent failures and quick actions (run, coverage,
lint, reports).

### Tests

The discovery tree grouped by file. Statuses update live. Selection drives **Run
selected**; **Run failures** re-runs only previous failures. The arguments box
accepts extra pytest flags (for example `-k "api"` or `--maxfail=1`). The console is
colour-coded and bounded; **Stop** cancels the process.

### Results

Filter buttons (all, failed, passed, skipped, slowest) and a table with status,
case id, duration and file. The right panel shows the traceback for the selected
case. Sorting by duration is the fastest way to find the slow test.

### Coverage

Overall percentage and statement counts, then a weakest-first file table. Selecting
a file opens a numbered source view with missing lines marked. Coverage is measured
by running the project's suite under `coverage`, so it reflects real execution.

### Lint

Totals, distinct rule count, and violations grouped by file with the offending
source line. Powered by `ruff check --output-format json`.

### API lab

Method, URL, headers, body and timeout. The response panel shows status, headers,
body (pretty-printed for JSON) and elapsed time. History stores the **redacted**
request: `Authorization`, cookies, API-key headers and token-like query parameters
are masked before storage. A secret in a raw body is not detected — do not paste
production secrets.

### Regression

Pass-rate and duration over stored runs for the current project path, plus the run
table. History is local and per project path; moving the project starts a new
series. History can be inspected here and the database lives in the app data folder.

### Reports

- **JSON** — structured payload for tooling.
- **HTML** — one self-contained file, all output escaped.
- **PDF** — summary, results, coverage and lint sections.
- **CI workflow** — preview first, then write; existing files are not overwritten
  without confirmation.

## 7. Using your own project

1. Install your project's own dependencies in the interpreter FORGE uses, or point
   FORGE at an interpreter that has them. FORGE runs `python -m pytest` with its own
   interpreter.
2. **Open project** and select the folder containing `pyproject.toml` or
   `pytest.ini`.
3. Check the discovered count matches what you expect. If it is zero, the folder is
   probably wrong or the tests do not follow pytest naming conventions.
4. Run all, then iterate with **Run failures**.
5. Measure coverage and lint; export a report if you need to share evidence.

## 8. Where your data lives

| OS | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\ForgeStudio` |
| macOS | `~/Library/Application Support/ForgeStudio` |
| Linux | `~/.local/share/forge-studio` |

Contents: `settings.json`, `forge.db` (runs and API history), `logs\`, `reports\`.
Override with `--data-dir` or `FORGE_DATA_DIR`. Target projects are not modified,
except a CI workflow you explicitly write.

## 9. Keyboard reference

| Shortcut | Action |
| --- | --- |
| `Ctrl+K` | Command palette |
| `Ctrl+1` … `Ctrl+8` | Switch screen |
| `F5` | Run suite |
| `Ctrl+Shift+F` | Run failures only |
| `Esc` | Close overlays |

## 10. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| "No tests discovered" | Wrong folder, or tests are not named `test_*.py` / `*_test.py`. Check the path and pytest conventions. |
| "pytest not found" / `No module named pytest` | Install `requirements-dev.txt` in the same interpreter FORGE runs with. |
| Run fails immediately with no tests | pytest configuration error. The captured output is in the console; run the same command in a terminal to see it. |
| Coverage unavailable | The suite failed before coverage could finish, or the target has no importable package. Run the tests first. |
| Lint shows absolute paths | Paths are normalised relative to the project; if the project path changed, reopen the folder. |
| Run hangs | Use **Stop**; the subprocess is terminated. Check whether a test is waiting on input. |
| Timeout on a slow suite | Raise the run timeout in Reports → preferences, or run a subset. |
| API request fails instantly | Invalid URL (validated before sending) or no network. Check the status text. |
| PDF export fails | The target file is open in a PDF viewer, or the folder is read-only. |
| History looks empty after moving the project | Regression history is keyed by project path. |

## 11. Closing safely

Close the window or press `Ctrl+Q`. Any running subprocess is terminated and reaped;
SQLite is closed; window geometry is saved. Do not kill FORGE from Task Manager while
a test run is active — the child pytest process may survive it.

## 12. Uninstalling

Delete the app folder and the per-user data folder from section 8. FORGE installs no
service, writes no registry keys and makes no system-wide changes.
