from fastapi.testclient import TestClient
from urllib.error import URLError

from src import api
from src.camunda_delivery_status_service import CamundaDeliveryStatusService
from src.camunda_stop_publisher import (
    CamundaStopPublisher,
    CamundaStopPublishError,
)


def report(status="SENT"):
    return {
        "idempotencyKey": "700:dispatch-sms-task:2",
        "processInstanceKey": 700,
        "applicationId": "APP-OPAQUE-7",
        "attemptNumber": 2,
        "status": status,
        "gatewayStatus": "ACCEPTED" if status == "SENT" else None,
    }


def test_status_callback_is_authenticated_idempotent_and_preserves_success(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("WORKER_API_TOKEN", "worker-test-token")
    monkeypatch.setattr(
        api,
        "camunda_delivery_status_service",
        CamundaDeliveryStatusService(tmp_path / "delivery-status.db"),
    )
    client = TestClient(api.app)
    headers = {"Authorization": "Bearer worker-test-token"}

    sent = client.post(
        "/api/v1/camunda/status", json=report("SENT"), headers=headers
    )
    failed_duplicate = client.post(
        "/api/v1/camunda/status", json=report("FAILED"), headers=headers
    )
    listing = client.get("/api/v1/camunda/status")

    assert sent.status_code == 200
    assert sent.json()["idempotencyKey"] == "700:dispatch-sms-task:2"
    assert sent.json()["attemptNumber"] == 2
    assert failed_duplicate.status_code == 200
    assert failed_duplicate.json()["status"] == "SENT"
    assert listing.json()["count"] == 1
    assert listing.json()["statuses"][0]["applicationId"] == "APP-OPAQUE-7"


def test_status_callback_rejects_missing_or_invalid_worker_credentials(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("WORKER_API_TOKEN", "worker-test-token")
    monkeypatch.setattr(
        api,
        "camunda_delivery_status_service",
        CamundaDeliveryStatusService(tmp_path / "delivery-status.db"),
    )
    client = TestClient(api.app)

    response = client.post("/api/v1/camunda/status", json=report())

    assert response.status_code == 401


def test_stop_publisher_only_receives_accepted_stop_events(monkeypatch):
    published = []

    class Publisher:
        def publish_stop(self, **kwargs):
            published.append(kwargs)

    monkeypatch.setattr(api, "camunda_stop_publisher", Publisher())
    event = {
        "event_id": "EVT-OPAQUE-1",
        "event_type": "APPLICATION_COMPLETED",
        "application_id": "APP-OPAQUE-7",
    }

    api._publish_stop_if_accepted(event, {"status": "SAFE_HOLD"})
    api._publish_stop_if_accepted(event, {"status": "ACCEPTED"})

    assert published == [
        {
            "application_id": "APP-OPAQUE-7",
            "stop_event_id": "EVT-OPAQUE-1",
            "stop_reason": "APPLICATION_COMPLETED",
        }
    ]


def test_contact_preference_stop_requires_explicit_opt_out(monkeypatch):
    published = []

    class Publisher:
        def publish_stop(self, **kwargs):
            published.append(kwargs)

    monkeypatch.setattr(api, "camunda_stop_publisher", Publisher())
    event = {
        "event_id": "EVT-OPAQUE-2",
        "event_type": "CONTACT_PREFERENCE_UPDATED",
        "application_id": "APP-OPAQUE-7",
    }

    api._publish_stop_if_accepted(event, {"status": "ACCEPTED"})
    event["opt_out"] = True
    api._publish_stop_if_accepted(event, {"status": "ACCEPTED"})

    assert len(published) == 1
    assert published[0]["stop_reason"] == "CONTACT_OPT_OUT"


def test_stop_publisher_persists_and_publishes_with_event_idempotency(
    tmp_path, monkeypatch
):
    requests = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return Response()

    monkeypatch.setattr("src.camunda_stop_publisher.urlopen", fake_urlopen)
    publisher = CamundaStopPublisher(
        base_url="http://worker:8083",
        api_token="worker-test-token",
        db_path=tmp_path / "stop-outbox.db",
    )

    publisher.publish_stop("APP-OPAQUE-7", "EVT-OPAQUE-3", "APPLICATION_BLOCKED")
    publisher.publish_stop("APP-OPAQUE-7", "EVT-OPAQUE-3", "APPLICATION_BLOCKED")

    assert len(requests) == 1
    assert requests[0][0].full_url == "http://worker:8083/internal/camunda/stop"
    assert requests[0][0].get_header("Authorization") == "Bearer worker-test-token"


def test_stop_publisher_retries_persisted_pending_events(tmp_path, monkeypatch):
    calls = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def fake_urlopen(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise URLError("worker is restarting")
        return Response()

    monkeypatch.setattr("src.camunda_stop_publisher.urlopen", fake_urlopen)
    publisher = CamundaStopPublisher(
        base_url="http://worker:8083",
        api_token="worker-test-token",
        db_path=tmp_path / "retry-outbox.db",
    )

    try:
        publisher.publish_stop("APP-OPAQUE-7", "EVT-OPAQUE-4", "STEP_SUBMITTED")
    except CamundaStopPublishError:
        pass
    else:
        raise AssertionError("Expected the unavailable worker to leave a pending outbox item")

    publisher.publish_stop("APP-OPAQUE-7", "EVT-OPAQUE-4", "STEP_SUBMITTED")

    assert len(calls) == 2
