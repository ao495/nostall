"""Integration tests for the license API routes."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from no_stall.api import license_server
from no_stall.server import app


@pytest.fixture(autouse=True)
def reset_license_state(monkeypatch):
    """Reset in-memory license state and stub logging."""
    license_server._LICENSE_STATE.key = "demo-license-key"
    license_server._LICENSE_STATE.plan = "standard"
    license_server._LICENSE_STATE.expires_at = license_server._utcnow() + license_server._PLAN_EXTENSION["standard"]
    license_server._LICENSE_STATE.last_check = None
    license_server._LICENSE_STATE.safe_mode = False

    class DummyLogger:
        def write(self, event: str, data: dict[str, object]) -> None:  # noqa: D401 - simple stub
            """Do nothing."""
            return None

        def rotate_key(self, fingerprint):  # noqa: D401 - noop rotation stub
            return None

    dummy_logger = DummyLogger()
    monkeypatch.setattr(license_server, "LOGGER", dummy_logger)
    # Also prevent global server logger rotation during tests
    monkeypatch.setattr("no_stall.server.logger", dummy_logger, raising=False)
    yield


async def _async_request(method: str, path: str, **kwargs) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.request(method, path, **kwargs)


def _request(method: str, path: str, **kwargs) -> httpx.Response:
    return asyncio.run(_async_request(method, path, **kwargs))


def test_verify_license_success() -> None:
    headers = {
        "X-License-Key": license_server._LICENSE_STATE.key,
        "X-Client-ID": "test-client",
    }
    response = _request("POST", "/license/verify_license", headers=headers, json={"refresh": False})
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is True


def test_verify_license_invalid_key() -> None:
    headers = {
        "X-License-Key": "wrong-key",
        "X-Client-ID": "test-client",
    }
    response = _request("POST", "/license/verify_license", headers=headers, json={"refresh": False})
    assert response.status_code == 401


def test_renew_license_requires_valid_payment() -> None:
    headers = {
        "X-License-Key": license_server._LICENSE_STATE.key,
        "X-Client-ID": "test-client",
    }
    payload = {"plan": "standard", "payment_token": "fake-token"}
    response = _request("POST", "/license/renew", headers=headers, json=payload)
    assert response.status_code == 402


def test_revoke_license_success() -> None:
    headers = {"X-License-Key": license_server._LICENSE_STATE.key}
    response = _request("POST", "/license/revoke", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["revoked"] is True


def test_openapi_contains_license_tag() -> None:
    response = _request("GET", "/openapi.json")
    assert response.status_code == 200
    openapi = response.json()
    license_tags = openapi["paths"]["/license/verify_license"]["post"].get("tags", [])
    assert "license" in license_tags
