# Installing FORGE

FORGE supports Python 3.11–3.13 and requires PySide6, requests and ReportLab.
pytest, coverage and Ruff are installed as development dependencies because FORGE
uses them to analyse target projects.

## Windows 11

1. Install Python 3.12 (python.org) with PATH enabled.
2. Unzip FORGE anywhere (spaces and Unicode paths are supported).
3. Run `setup.bat` — creates `.venv` and installs requirements plus test tools.
4. Run `run.bat`. Open the sample project from the dashboard.

`test.bat` runs FORGE's own suite with coverage and lint.
`build_windows.bat` builds `dist/FORGE/FORGE.exe` using `forge.spec`.

## Linux

```bash
sudo apt install python3-venv libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
cd FORGE
./setup_linux.sh
./launch_linux.sh
```

Headless CI and screenshots use `QT_QPA_PLATFORM=offscreen`.

## macOS

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python main.py
```

Use a native arm64 Python on Apple Silicon so Qt and pandas wheels match.

## Manual installation

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python main.py --project /path/to/project
```

Sanity check: `python -c "import PySide6, requests, reportlab, pytest, coverage, ruff; print('ok')"`.
Ruff is a binary package; on unusual platforms install `ruff` separately.

## Standalone executable

```bash
pip install -r requirements-dev.txt
pyinstaller forge.spec
```

Build on the target OS. FORGE still needs a Python interpreter and pytest available
to analyse projects; the bundled executable contains its own interpreter for the UI
but target projects are analysed with the configured interpreter. Keep
`sample_project/` beside the source if you want the demo to work after building.

## Data locations

| OS | Default folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\ForgeStudio` |
| macOS | `~/Library/Application Support/ForgeStudio` |
| Linux | `~/.local/share/forge-studio` |

Override with `--data-dir` or `FORGE_DATA_DIR`. FORGE writes its own history,
settings, logs and reports there; it never writes into the target project except a
CI workflow you explicitly generate.

## Updating and uninstalling

Replace the source folder and rerun setup to update. Uninstall by deleting the
application folder, `.venv` and the data folder. No services or registry keys are
created.

## Verified environment

Verified on Linux (Python 3.12.3, PySide6 6.12, pytest 9.2, coverage 7.18,
Ruff 0.17.6, offscreen Qt) in a clean virtual environment. Windows/macOS execution
and executable builds are pending; see `WINDOWS_VALIDATION_REPORT.md`.
