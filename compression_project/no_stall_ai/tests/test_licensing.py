"""Tests for licensing utilities and API endpoints."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from no_stall.licensing import LicenseManager
import no_stall.server as server
from no_stall.logger import StateLogger


@pytest.fixture(name="license_test_context")
def fixture_license_test_context(tmp_path: Path):
    """Provide an isolated license manager and API client for tests."""
    original_manager = server.license_manager
    original_logger = server.logger
    original_router_logger = server.router.logger
    original_recovery_logger = server.router.recovery_handler.logger
    original_watchdog_logger = server.watchdog.logger
    original_safe_mode_flag = server._SAFE_MODE_EVENT_LOGGED
    watchdog_thread = server.watchdog._thread  # pylint: disable=protected-access
    was_watchdog_running = bool(watchdog_thread and watchdog_thread.is_alive())

    license_path = tmp_path / "license.json"
    initial_payload = {
        "key": "initial-test-key",
        "expires": (date.today() + timedelta(days=10)).isoformat(),
        "last_check": None,
    }
    license_path.write_text(json.dumps(initial_payload), encoding="utf-8")

    server.watchdog.stop()
    manager = LicenseManager(license_path)
    log_path = tmp_path / "events.enc"
    test_logger = StateLogger(log_path, encryption_key=manager.encryption_key)

    server.license_manager = manager
    server.logger = test_logger
    server.router.logger = test_logger
    server.router.recovery_handler.logger = test_logger
    server.watchdog.logger = test_logger
    server._SAFE_MODE_EVENT_LOGGED = False

    client = TestClient(server.app)
    try:
        yield manager, client
    finally:
        client.close()
        server.watchdog.stop()
        server.license_manager = original_manager
        server.logger = original_logger
        server.router.logger = original_router_logger
        server.router.recovery_handler.logger = original_recovery_logger
        server.watchdog.logger = original_watchdog_logger
        server._SAFE_MODE_EVENT_LOGGED = original_safe_mode_flag
        if was_watchdog_running:
            server.watchdog.start()


def test_license_manager_update_persists_and_sets_status(tmp_path: Path):
    license_file = tmp_path / "license.json"
    manager = LicenseManager(license_file)
    future = date.today() + timedelta(days=5)

    status = manager.update(key="demo-key", expires=future)
    assert status.valid is True
    assert status.safe_mode is False
    assert manager.path.read_text(encoding="utf-8")

    reloaded = LicenseManager(license_file)
    assert reloaded.status.key == "demo-key"
    assert reloaded.status.expires == future


def test_license_api_update_and_verify(license_test_context):
    manager, client = license_test_context
    future = date.today() + timedelta(days=15)

    response = client.put(
        "/api/license",
        json={"key": "rotated-key", "expires": future.isoformat()},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert payload["safe_mode"] is False
    assert payload["key"] == "rotated-key"

    get_response = client.get("/api/license")
    assert get_response.status_code == 200
    body = get_response.json()
    assert body["key"] == "rotated-key"

    verify_response = client.post("/api/license/verify")
    assert verify_response.status_code == 200
    verification = verify_response.json()
    assert verification["last_check"] == date.today().isoformat()
    assert manager.status.last_check == date.today()


def test_license_api_rejects_invalid_payload(license_test_context):
    _, client = license_test_context
    expired = date.today() - timedelta(days=1)

    bad_key = client.put(
        "/api/license",
        json={"key": "", "expires": (date.today() + timedelta(days=1)).isoformat()},
    )
    assert bad_key.status_code == 422

    expired_resp = client.put(
        "/api/license",
        json={"key": "expired", "expires": expired.isoformat()},
    )
    assert expired_resp.status_code == 200
    body = expired_resp.json()
    assert body["valid"] is False
    assert body["safe_mode"] is True
    assert body["reason"] == "license expired"
