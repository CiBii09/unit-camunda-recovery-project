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
    assert sent.json()["applicationRef"].startswith("REF-")
    assert sent.json()["attemptNumber"] == 2
    assert "APP-OPAQUE-7" not in sent.text
    assert "idempotencyKey" not in sent.json()
    assert failed_duplicate.status_code == 200
    assert failed_duplicate.json()["status"] == "SENT"
    assert failed_duplicate.json()["applicationRef"] == sent.json()["applicationRef"]
    assert listing.json()["count"] == 1
    assert listing.json()["statuses"][0]["applicationRef"] == sent.json()["applicationRef"]
    assert "APP-OPAQUE-7" not in listing.text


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


def test_existing_status_rows_receive_opaque_refs_after_schema_upgrade(tmp_path):
    db_path = tmp_path / "legacy-delivery-status.db"
    service = CamundaDeliveryStatusService(db_path)

    with service._connect() as connection:
        connection.execute(
            """
            INSERT INTO camunda_delivery_status (
                idempotency_key, process_instance_key, application_id,
                attempt_number, status, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "701:dispatch-sms-task:1",
                701,
                "LEGACY-APPLICATION-ID",
                1,
                "SUPPRESSED",
                "2026-12-26T00:00:00+00:00",
            ),
        )
        connection.execute("DROP TABLE camunda_application_refs")

    upgraded = CamundaDeliveryStatusService(db_path).list_statuses()

    assert len(upgraded) == 1
    assert upgraded[0]["applicationRef"].startswith("REF-")
    assert "LEGACY-APPLICATION-ID" not in str(upgraded)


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

    class ExperimentService:
        def add_opt_out(self, applicant_key):
            assert applicant_key == "APPLICANT-OPAQUE-2"
            return True

    monkeypatch.setattr(api, "camunda_stop_publisher", Publisher())
    monkeypatch.setattr(api, "get_experiment_service", ExperimentService)
    event = {
        "event_id": "EVT-OPAQUE-2",
        "event_type": "CONTACT_PREFERENCE_UPDATED",
        "application_id": "APP-OPAQUE-7",
        "applicant_key": "APPLICANT-OPAQUE-2",
    }

    api._publish_stop_if_accepted(event, {"status": "ACCEPTED"})
    event["opt_out"] = True
    api._publish_stop_if_accepted(event, {"status": "ACCEPTED"})

    assert len(published) == 1
    assert published[0]["stop_reason"] == "CONTACT_OPT_OUT"


def test_opt_out_is_not_published_when_suppression_persistence_fails(monkeypatch):
    published = []

    class Publisher:
        def publish_stop(self, **kwargs):
            published.append(kwargs)

    class ExperimentService:
        def add_opt_out(self, applicant_key):
            return False

    monkeypatch.setattr(api, "camunda_stop_publisher", Publisher())
    monkeypatch.setattr(api, "get_experiment_service", ExperimentService)
    event = {
        "event_id": "EVT-OPAQUE-5",
        "event_type": "CONTACT_PREFERENCE_UPDATED",
        "application_id": "APP-OPAQUE-7",
        "applicant_key": "APPLICANT-OPAQUE-5",
        "opt_out": True,
    }

    try:
        api._publish_stop_if_accepted(event, {"status": "ACCEPTED"})
    except api.HTTPException as exc:
        assert exc.status_code == 503
    else:
        raise AssertionError("Opt-out persistence failure must not be accepted")

    assert published == []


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
