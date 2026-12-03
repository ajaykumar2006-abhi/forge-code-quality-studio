# Contributing to FORGE

## Setup

```bash
cd FORGE
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python main.py
# click "Open sample project"
```

Linux needs the Qt runtime libraries (`libgl1`, `libegl1`,
`libxkbcommon-x11-0`, `libxcb-cursor0`); `setup_linux.sh` prints them. Tests and
screenshots use `QT_QPA_PLATFORM=offscreen`.

## Architecture rules

- `src/core` holds configuration, models and logging and must not import Qt
  widgets or services.
- `src/services` performs discovery, execution, coverage, lint, HTTP, history,
  reports and CI generation. Services never render and never import `src.ui`.
- `src/ui` displays state and calls the controller. It must not parse tool output
  or build subprocess commands.
- `ProjectController` is the single bridge between worker threads and the UI;
  communicate with Qt signals, not direct widget access from threads.
- Every subprocess call uses an argument list. Never introduce `shell=True` or
  string concatenation of user-provided paths.
- Never persist or log credentials. New sensitive header/query names must be added
  to the redaction list and covered by a test.
- Do not apply automatic code fixes. Ruff is read-only in FORGE; formatting is a
  preview.
- Never claim sandbox isolation. The UI states that running tests executes project
  code.

## Verifying a change

```bash
QT_QPA_PLATFORM=offscreen coverage run -m pytest -q
coverage report --show-missing
ruff check src tests tools main.py
python main.py --benchmark --data-dir /tmp/forge-bench
python tools/make_screenshots.py        # only if the UI changed
```

Keep coverage at or above 90% and Ruff clean. Changes to execution or coverage
handling must keep the real-subprocess tests passing, not just mocked ones.

## Tests

- Use the bundled `sample_project` (13 tests, one intentional failure, one
  intentional F401) for real runs; copy it to a temp directory when a test may
  modify files.
- API tests use a local `http.server` fixture; never call the public internet.
- Assert parsed results (JUnit rows, coverage percentages, lint codes, exported
  file contents), not only that a signal fired.
- GUI tests use `qtbot`, the `window` fixture and an isolated data directory.

## Pull requests

Describe the user-visible change, the security impact and the commands you ran.
Do not commit `.venv`, caches, `.coverage`, history databases or screenshots that
contain secrets. Contributions are accepted under the MIT licence.
