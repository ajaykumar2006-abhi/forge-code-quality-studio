# Changelog

All notable changes to FORGE are recorded here, following
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and semantic versioning.

## [Unreleased] — production hardening pass (2026-11-30)

### Changed
- Regression chart: duration has its own labelled right-hand scale and the legend
  states both scales; the overlapping "runs" caption was removed.
- Lint filter combo is top-aligned so it no longer overlaps the violations card.
- Reports placeholder shortened; combo/spin arrows visible under Fusion styling.
- Accessible names for the console, tables and tabs; focus ring; contrast raised.
- Windows scripts rebuilt (`.venv` reuse, exit codes, Python check, `/quiet`).

### Testing
- 67 tests, coverage 91.0% → **91.1%** (3,767 statements), Ruff clean, all eight
  screenshots re-captured from the running app.

## [1.1.0] — 2026-11-30

### Added

- Shared-widget rendering suite (`tests/test_widgets_more.py`, 8 tests): cards,
  chips with every tone, stat tiles, empty states, progress strips, trend charts,
  toasts, the icon factory and the logo, each rendered offscreen.
- Preference tests: clamping of out-of-range values on load, listener
  notifications and unsubscribe, corrupt-file recovery, reset, and
  `FORGE_DATA_DIR` / `XDG_DATA_HOME` resolution.
- Architecture diagram, user guide, installation guide, testing guide,
  troubleshooting guide, security policy and contributing guide.

### Changed

- Test count 59 → **67**; line coverage 87.2% → **91.0%** (3,731 statements,
  334 missed).
- Benchmarks re-measured: cold start **414 ms** (was 375 ms), RSS 179 MB,
  discovery 3.7 ms, pytest 580 ms, coverage 1.40 s, Ruff 69 ms, PDF 20 ms.

### Fixed

- Removed a stray file literally named `=` that had been created by a shell
  redirection inside `sample_project/`; it could confuse discovery and linting.

## [1.0.0] — 2026-11-29

### Added

- Initial release: static pytest discovery, cancellable subprocess execution with
  JUnit parsing and streamed output, coverage.py and Ruff integration, HTTP API
  lab with credential redaction, SQLite regression history, JSON/HTML/PDF reports,
  GitHub Actions workflow generation, command palette, eight screens, packaging,
  CI and 59 tests at 87.2%.
