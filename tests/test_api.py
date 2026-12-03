"""HTTP lab: validation, redaction and real local requests."""

from __future__ import annotations

import pytest

from src.services.api_lab import ApiRequestSpec, ApiService, perform_request, redact_headers, redact_url


def test_redact_headers_masks_credentials() -> None:
    headers = {
        "Authorization": "Bearer secret-token",
        "Cookie": "session=abc",
        "X-Api-Key": "k",
        "Accept": "application/json",
    }
    redacted = redact_headers(headers)
    assert redacted["Authorization"] == "[redacted]"
    assert redacted["Cookie"] == "[redacted]"
    assert redacted["X-Api-Key"] == "[redacted]"
    assert redacted["Accept"] == "application/json"
    assert headers["Authorization"] == "Bearer secret-token"


def test_redact_url_only_masks_sensitive_keys() -> None:
    url = "https://example.com/api?token=abc&page=2&api_key=zzz"
    redacted = redact_url(url)
    assert "token=%5Bredacted%5D" in redacted
    assert "page=2" in redacted
    assert "abc" not in redacted
    assert "zzz" not in redacted
    assert redact_url("https://example.com/api") == "https://example.com/api"


@pytest.mark.parametrize(
    "spec, message",
    [
        (ApiRequestSpec(url=""), "URL"),
        (ApiRequestSpec(url="ftp://example.com"), "http"),
        (ApiRequestSpec(url="https:///path"), "host"),
        (ApiRequestSpec(url="https://example.com", method="TRACE"), "Unsupported method"),
    ],
)
def test_spec_validation(spec: ApiRequestSpec, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        spec.validate()


def test_perform_request_get(api_server: str) -> None:
    call = perform_request(ApiRequestSpec(url=f"{api_server}/hello?token=secret&page=1"))
    assert call.status_code == 200
    assert call.ok
    assert call.duration_ms > 0
    assert "redacted" in call.url
    assert "secret" not in call.url
    assert call.response_headers.get("X-Test") == "forge"
    assert '"ok": true' in call.response_body


def test_perform_request_post_body(api_server: str) -> None:
    call = perform_request(
        ApiRequestSpec(
            method="POST",
            url=f"{api_server}/echo",
            headers={"Content-Type": "application/json", "Authorization": "Bearer x"},
            body='{"password": "hunter2", "name": "forge"}',
        )
    )
    assert call.status_code == 201
    assert call.request_headers["Authorization"] == "[redacted]"
    assert "hunter2" not in call.request_body
    assert "[redacted]" in call.request_body
    assert '"name": "forge"' in call.request_body


def test_perform_request_network_error() -> None:
    call = perform_request(ApiRequestSpec(url="http://127.0.0.1:9/nope", timeout=1.0))
    assert call.status_code == 0
    assert call.error
    assert not call.ok


def test_api_service_async(qtbot, api_server: str) -> None:
    service = ApiService()
    with qtbot.waitSignal(service.finished, timeout=15_000) as blocker:
        service.send(ApiRequestSpec(url=f"{api_server}/async"))
    call = blocker.args[0]
    assert call.status_code == 200


def test_api_service_rejects_invalid_url(qapp) -> None:
    service = ApiService()
    errors = []
    service.failed.connect(errors.append)
    service.send(ApiRequestSpec(url="not-a-url"))
    assert errors and "http" in errors[0]
