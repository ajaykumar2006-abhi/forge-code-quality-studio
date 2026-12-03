# Security policy — FORGE

## Supported versions

| Version | Supported |
| --- | --- |
| 1.1.x | Yes |
| 1.0.x | Security fixes only |

Report vulnerabilities privately to the maintainer in `pyproject.toml`. Do not
attach secrets, private source code or captured API credentials. Acknowledgement
within seven days.

## The most important fact

**Running a test suite executes code from the selected project.** FORGE warns
before the first run and states this in the UI. Subprocesses are a reliability
boundary, not a security sandbox: a malicious test can read the user's files, use
the network and modify anything the user can. Only open projects you trust, ideally
inside a virtual machine or container when evaluating unknown code.

## Execution model

- pytest, coverage and Ruff are started with **argument lists**, never a shell
  string, so project paths containing spaces, quotes or shell metacharacters cannot
  inject commands.
- The Python interpreter is the one running FORGE; the working directory is the
  selected project.
- Runs have a configurable timeout, can be cancelled, and their subprocess is
  terminated and reaped. Temporary JUnit/coverage files live in a private temporary
  directory and are deleted afterwards.
- FORGE never edits the target project. The only file it can create is
  `.github/workflows/ci.yml`, and only after an explicit write action; existing
  files are not overwritten unless the user confirms.
- Discovery uses Python's `ast` parser, so opening a project does not import or run
  it.

## Credentials and redaction

- The API lab redacts `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key` and
  similar headers, API-key/token/password query parameters, and JSON fields whose
  names look secret before anything is stored.
- Stored history contains the redacted request, never the raw header values.
  Reports and screenshots use the same redacted records.
- A secret embedded in a raw (non-JSON) request body is **not** detected — do not
  paste production secrets into the API lab.
- FORGE does not send telemetry and makes no network requests except the API
  requests the user explicitly sends.

## Reports and workflow generation

- HTML reports escape all captured output; no external assets are embedded.
- PDF and JSON reports contain test names, tracebacks and paths. Review them before
  sharing; they can reveal source structure and user names.
- Generated CI YAML is derived from the project's own requirements files and
  contains no credentials.

## Local data

Settings, the SQLite history (`runs`, `api_calls`), logs and reports live in the
per-user data directory (Windows `%LOCALAPPDATA%\ForgeStudio`, macOS
`~/Library/Application Support/ForgeStudio`, Linux `~/.local/share/forge-studio`).
API history can be deleted from the API screen. Data is unencrypted; rely on OS
account permissions.

## Known boundaries

- No sandboxing, containerisation or privilege dropping for executed tests.
- Redaction is key-based, not content-based; arbitrary secrets in free text are not
  found.
- Windows/macOS execution is pending verification (see
  `WINDOWS_VALIDATION_REPORT.md`).
