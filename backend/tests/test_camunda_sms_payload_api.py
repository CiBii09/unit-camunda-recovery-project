import pytest
from fastapi.testclient import TestClient

from src import api
from src.sms_payload_service import SmsPayloadUnavailable


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("WORKER_API_TOKEN", "test-worker-token")
    return TestClient(api.app)


def test_sms_payload_requires_worker_authentication(client):
    response = client.post(
        "/api/v1/camunda/sms-payload",
        json={"customerRefId": "CREF-1", "applicationId": "APP-1"},
    )

    assert response.status_code == 401


def test_sms_payload_resolves_by_opaque_refs_and_returns_only_delivery_fields(
    client,
    monkeypatch,
):
    class FakeSmsPayloadService:
        def get_payload(self, customer_ref_id, application_id):
            assert customer_ref_id == "CREF-1"
            assert application_id == "APP-1"
            return {
                "phoneNumber": "+15550000000",
                "messageContent": "Reminder",
                "internalCustomerId": "must-not-be-returned",
            }

    monkeypatch.setattr(api, "sms_payload_service", FakeSmsPayloadService())
    response = client.post(
        "/api/v1/camunda/sms-payload",
        headers={"Authorization": "Bearer test-worker-token"},
        json={"customerRefId": "CREF-1", "applicationId": "APP-1"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "phoneNumber": "+15550000000",
        "messageContent": "Reminder",
    }
    assert response.headers["cache-control"] == "no-store"


def test_sms_payload_lookup_fails_closed_when_contact_provider_is_unavailable(
    client,
    monkeypatch,
):
    class UnavailableSmsPayloadService:
        def get_payload(self, customer_ref_id, application_id):
            raise SmsPayloadUnavailable(
                "Provider failure for +15551234567: CANARY_SMS_BODY"
            )

    monkeypatch.setattr(api, "sms_payload_service", UnavailableSmsPayloadService())
    response = client.post(
        "/api/v1/camunda/sms-payload",
        headers={"Authorization": "Bearer test-worker-token"},
        json={"customerRefId": "CREF-1", "applicationId": "APP-1"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "SMS delivery data is unavailable"
    assert "+15551234567" not in response.text
    assert "CANARY_SMS_BODY" not in response.text
