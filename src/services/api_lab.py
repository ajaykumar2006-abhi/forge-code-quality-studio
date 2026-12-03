"""HTTP request laboratory with secret-redacting logs.

Requests are executed with ``requests`` on a worker thread. Every header and URL
recorded for history passes through :func:`redact_headers` / :func:`redact_url`
first, so tokens never appear in the history table, reports or logs.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from PySide6.QtCore import QObject, Signal

from ..core.logging_setup import get_logger
from ..core.models import ApiCall

log = get_logger("api")

SENSITIVE_HEADERS = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "api-key",
    "x-auth-token",
    "x-access-token",
    "token",
}
SENSITIVE_QUERY_KEYS = {"token", "access_token", "api_key", "apikey", "key", "secret", "password"}
MAX_BODY_CHARS = 20_000

REDACTED = "[redacted]"


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    """Return a copy with credential-bearing values replaced."""

    redacted: dict[str, str] = {}
    for name, value in headers.items():
        if name.lower() in SENSITIVE_HEADERS:
            redacted[name] = REDACTED
        else:
            redacted[name] = value
    return redacted


def redact_url(url: str) -> str:
    """Mask sensitive query parameters while keeping the URL readable."""

    parts = urlsplit(url)
    if not parts.query:
        return url
    pairs = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        pairs.append((key, REDACTED if key.lower() in SENSITIVE_QUERY_KEYS else value))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(pairs), parts.fragment))


@dataclass
class ApiRequestSpec:
    method: str = "GET"
    url: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    body: str = ""
    timeout: float = 20.0
    verify_tls: bool = True

    def validate(self) -> None:
        if not self.url.strip():
            raise ValueError("Enter a request URL first.")
        parsed = urlsplit(self.url.strip())
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Only http:// and https:// URLs are supported.")
        if not parsed.netloc:
            raise ValueError("The URL is missing a host.")
        if self.method.upper() not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
            raise ValueError(f"Unsupported method: {self.method}")


def perform_request(spec: ApiRequestSpec) -> ApiCall:
    """Execute one request synchronously and return a redacted record."""

    spec.validate()
    method = spec.method.upper()
    headers = {name: value for name, value in spec.headers.items() if name.strip()}
    body = spec.body if method in ("POST", "PUT", "PATCH") else ""
    call = ApiCall(
        method=method,
        url=redact_url(spec.url.strip()),
        request_headers=redact_headers(headers),
        request_body=_redact_body(body, headers),
    )
    started = time.perf_counter()
    try:
        response = requests.request(
            method,
            spec.url.strip(),
            headers=headers,
            data=body.encode("utf-8") if body else None,
            timeout=spec.timeout,
            verify=spec.verify_tls,
            allow_redirects=True,
        )
        call.duration_ms = (time.perf_counter() - started) * 1000.0
        call.status_code = response.status_code
        call.response_headers = redact_headers(dict(response.headers))
        call.response_body = _truncate(response.text)
    except requests.RequestException as exc:
        call.duration_ms = (time.perf_counter() - started) * 1000.0
        call.error = f"{type(exc).__name__}: {exc}"
        log.warning("API request failed: %s", call.error)
    return call


def _redact_body(body: str, headers: dict[str, str]) -> str:
    text = _truncate(body)
    if not text:
        return ""
    content_type = next((value for name, value in headers.items() if name.lower() == "content-type"), "")
    if "json" in content_type.lower():
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return text
        return json.dumps(_scrub(payload), indent=2, default=str)
    return text


def _scrub(value):
    if isinstance(value, dict):
        return {
            key: REDACTED if any(token in key.lower() for token in ("password", "token", "secret", "api_key")) else _scrub(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _truncate(text: str | None, limit: int = MAX_BODY_CHARS) -> str:
    if not text:
        return ""
    return text if len(text) <= limit else text[:limit] + f"\n… truncated ({len(text):,} chars total)"


class ApiService(QObject):
    """Qt wrapper that performs a request on a background thread."""

    finished = Signal(object)
    failed = Signal(str)
    started = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: threading.Thread | None = None

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def send(self, spec: ApiRequestSpec) -> None:
        try:
            spec.validate()
        except ValueError as exc:
            self.failed.emit(str(exc))
            return
        if self.busy:
            self.failed.emit("A request is already running.")
            return
        self._thread = threading.Thread(target=self._run, args=(spec,), name="forge-api", daemon=True)
        self.started.emit()
        self._thread.start()

    def _run(self, spec: ApiRequestSpec) -> None:
        try:
            call = perform_request(spec)
        except Exception as exc:  # pragma: no cover - defensive
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.finished.emit(call)
