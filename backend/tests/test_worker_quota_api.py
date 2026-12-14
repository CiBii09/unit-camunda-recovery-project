from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.api import app
import src.worker_quota_api as quota_api
from src.global_quota_service import QuotaReservationError


API_KEY = "test-worker-api-key-at-least-32-bytes"
BASE_URL = "/api/v1/worker/quota"


@pytest.fixture
def worker_api(monkeypatch):
    monkeypatch.setenv("WORKER_INTERNAL_API_KEY", API_KEY)

    service = MagicMock()

    monkeypatch.setattr(
        quota_api,
        "_get_service",
        lambda: service,
    )
    monkeypatch.setattr(
        quota_api,
        "_check_dispatch_window",
        lambda: None,
    )

    return TestClient(app), service


def valid_reservation():
    return {
        "reservation_key": "request-001:attempt:1",
        "request_id": "request-001",
        "attempt": 1,
        "bank": "BANK_A",
        "application_id": "APP_001",
    }


def auth_headers():
    return {"X-Worker-API-Key": API_KEY}


def test_reserve_success(worker_api):
    client, service = worker_api
    request = valid_reservation()

    service.reserve.return_value = {
        "allowed": True,
        "status": "RESERVED",
        "metadata": {
            "request_id": request["request_id"],
            "attempt": request["attempt"],
            "bank": request["bank"],
            "application_id": request["application_id"],
        },
        "created": True,
        "expires_at": "2026-12-14T10:00:05+07:00",
    }

    response = client.post(
        f"{BASE_URL}/reserve",
        json=request,
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["allowed"] is True
    assert response.json()["status"] == "RESERVED"
    assert response.json()["reservation_key"] == request["reservation_key"]
    assert response.json()["created"] is True


def test_reserve_denied_by_global_quota(worker_api):
    client, service = worker_api
    request = valid_reservation()

    service.reserve.return_value = {
        "allowed": False,
        "status": "QUOTA_EXCEEDED",
        "metadata": {
            "request_id": request["request_id"],
            "attempt": request["attempt"],
            "bank": request["bank"],
            "application_id": request["application_id"],
        },
    }

    response = client.post(
        f"{BASE_URL}/reserve",
        json=request,
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["allowed"] is False
    assert response.json()["status"] == "QUOTA_EXCEEDED"


def test_reserve_rejects_different_metadata_for_same_key(worker_api):
    client, service = worker_api
    request = valid_reservation()

    service.reserve.return_value = {
        "allowed": True,
        "status": "RESERVED",
        "metadata": {
            "request_id": "another-request",
            "attempt": 1,
            "bank": "BANK_A",
            "application_id": "APP_001",
        },
    }

    response = client.post(
        f"{BASE_URL}/reserve",
        json=request,
        headers=auth_headers(),
    )

    assert response.status_code == 409


def test_reserve_rejects_unexpected_fields(worker_api):
    client, service = worker_api
    request = valid_reservation()
    request["unexpected"] = "value"

    response = client.post(
        f"{BASE_URL}/reserve",
        json=request,
        headers=auth_headers(),
    )

    assert response.status_code == 422
    service.reserve.assert_not_called()


def test_reserve_rejects_invalid_reservation_key(worker_api):
    client, service = worker_api
    request = valid_reservation()
    request["reservation_key"] = "invalid key with spaces"

    response = client.post(
        f"{BASE_URL}/reserve",
        json=request,
        headers=auth_headers(),
    )

    assert response.status_code == 422
    service.reserve.assert_not_called()


def test_missing_worker_api_key_returns_401(worker_api):
    client, service = worker_api

    response = client.post(
        f"{BASE_URL}/reserve",
        json=valid_reservation(),
    )

    assert response.status_code == 401
    service.reserve.assert_not_called()


def test_invalid_worker_api_key_returns_401(worker_api):
    client, service = worker_api

    response = client.post(
        f"{BASE_URL}/reserve",
        json=valid_reservation(),
        headers={"X-Worker-API-Key": "wrong-api-key"},
    )

    assert response.status_code == 401
    service.reserve.assert_not_called()


def test_missing_worker_api_secret_returns_503(worker_api, monkeypatch):
    client, service = worker_api
    monkeypatch.delenv("WORKER_INTERNAL_API_KEY")

    response = client.post(
        f"{BASE_URL}/reserve",
        json=valid_reservation(),
        headers=auth_headers(),
    )

    assert response.status_code == 503
    service.reserve.assert_not_called()


def test_reserve_outside_dispatch_window_returns_423(worker_api, monkeypatch):
    client, service = worker_api

    def reject_dispatch_window():
        raise HTTPException(
            status_code=423,
            detail="SMS dispatch is outside the allowed window",
        )

    monkeypatch.setattr(
        quota_api,
        "_check_dispatch_window",
        reject_dispatch_window,
    )

    response = client.post(
        f"{BASE_URL}/reserve",
        json=valid_reservation(),
        headers=auth_headers(),
    )

    assert response.status_code == 423
    service.reserve.assert_not_called()


def test_mark_in_flight_success(worker_api):
    client, service = worker_api

    service.get_reservation.return_value = {
        "reservation_key": "request-001:attempt:1",
        "status": "RESERVED",
    }
    service.mark_in_flight.return_value = {
        "reservation_key": "request-001:attempt:1",
        "status": "IN_FLIGHT",
    }

    response = client.post(
        f"{BASE_URL}/request-001:attempt:1/in-flight",
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "IN_FLIGHT"
    service.mark_in_flight.assert_called_once_with(
        "request-001:attempt:1"
    )


def test_mark_in_flight_missing_reservation_returns_404(worker_api):
    client, service = worker_api
    service.get_reservation.return_value = None

    response = client.post(
        f"{BASE_URL}/unknown-reservation/in-flight",
        headers=auth_headers(),
    )

    assert response.status_code == 404
    service.mark_in_flight.assert_not_called()


def test_mark_in_flight_conflict_returns_409(worker_api):
    client, service = worker_api

    service.get_reservation.return_value = {
        "reservation_key": "request-001:attempt:1",
        "status": "CONSUMED",
    }
    service.mark_in_flight.side_effect = QuotaReservationError(
        "Reservation cannot transition from CONSUMED"
    )

    response = client.post(
        f"{BASE_URL}/request-001:attempt:1/in-flight",
        headers=auth_headers(),
    )

    assert response.status_code == 409


def test_mark_consumed_is_idempotent(worker_api):
    client, service = worker_api

    service.get_reservation.return_value = {
        "reservation_key": "request-001:attempt:1",
        "status": "CONSUMED",
    }

    response = client.post(
        f"{BASE_URL}/request-001:attempt:1/consumed",
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CONSUMED"
    service.mark_consumed.assert_not_called()


def test_release_missing_reservation_returns_404(worker_api):
    client, service = worker_api
    service.get_reservation.return_value = None

    response = client.post(
        f"{BASE_URL}/unknown-reservation/release",
        headers=auth_headers(),
    )

    assert response.status_code == 404
    service.release.assert_not_called()


def test_release_is_idempotent(worker_api):
    client, service = worker_api

    service.get_reservation.return_value = {
        "reservation_key": "request-001:attempt:1",
        "status": "RELEASED",
    }

    response = client.post(
        f"{BASE_URL}/request-001:attempt:1/release",
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "RELEASED"
    service.release.assert_not_called()


def test_confirm_not_sent_conflict_returns_409(worker_api):
    client, service = worker_api

    service.get_reservation.return_value = {
        "reservation_key": "request-001:attempt:1",
        "status": "CONSUMED",
    }
    service.confirm_not_sent.side_effect = QuotaReservationError(
        "Reservation cannot be confirmed as not sent"
    )

    response = client.post(
        f"{BASE_URL}/request-001:attempt:1/confirm-not-sent",
        headers=auth_headers(),
    )

    assert response.status_code == 409
