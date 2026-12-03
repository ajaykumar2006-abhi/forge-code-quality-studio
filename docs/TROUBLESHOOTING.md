# Troubleshooting FORGE

## No tests are discovered

- Discovery looks for `test_*.py` / `*_test.py` and `Test*` classes/functions under
  the project root, skipping `.venv`, `node_modules`, caches and build output.
- A syntax error is reported per file in the tree; fix it and refresh the project.
- Test files outside the selected folder are not scanned. Reopen the parent folder.
- `unittest` suites are only visible if pytest can collect them.

## A run fails immediately

Open the streamed console: it contains the real pytest output. Common causes are a
missing dependency in the project's environment, a wrong `pytest.ini`/`pyproject`
configuration, or pytest not installed for the interpreter. FORGE uses the Python
interpreter that runs FORGE; install the project's requirements into that
environment or launch FORGE from the project's virtual environment.

## Cancellation does not stop the process

Cancellation terminates the pytest subprocess tree. A child process started by a
test may outlive it; check your test's cleanup. Runs also stop at the configured
timeout (`Settings → Test timeout`).

## Coverage looks wrong or reports "No source"

Coverage runs `coverage run --source=…` in a temporary data file and then
`coverage json -i`. `-i` ignores unreadable third-party source shims instead of
failing the report. If your layout is unusual (`app/` instead of `src/`), set the
coverage source in Preferences. Branch coverage is not measured.

## Ruff shows no findings

Confirm Ruff is installed in FORGE's environment (`python -m ruff --version`) and
that the project has a Ruff configuration if you expect specific rules. FORGE runs
`ruff check --output-format json --no-cache --exit-zero`; it never applies fixes.

## API request fails

- Check the URL scheme (`http://` or `https://`) and the timeout setting.
- TLS verification is on by default; use the toggle only for a trusted local
  server with a self-signed certificate.
- Redirects are followed. The response pane shows status, headers, body and the real
  duration; non-2xx responses are displayed, not treated as errors.
- Credentials are redacted in history; a secret in a raw body is not masked.

## CI workflow is not written

FORGE refuses to overwrite an existing `.github/workflows/ci.yml` without
confirmation. Check the path shown in the preview and confirm the overwrite, or
rename the existing file.

## Qt fails to start on Linux

Install `libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0`, or run with
`QT_QPA_PLATFORM=offscreen` for tests. On macOS, reinstall PySide6 inside the venv
if the Cocoa plugin is missing.

## Report a bug

Include OS, Python, PySide6, pytest/coverage/Ruff versions, the command, the console
output and whether the project is public or a minimal reproduction. Never attach
credentials or private source code.
