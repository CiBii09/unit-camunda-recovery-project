
from fastapi.testclient import TestClient

from src import api
from src.api import app


client = TestClient(app)


def valid_event():
    return {
        "bank": "BANK_A",
        "applicant_key": "APP_001",
        "application_id": "APPLICATION_001",
        "event_id": "EVENT_API_001",
        "event_type": "APPLICATION_STARTED",
        "source": "MOCK_SYSTEM",
        "schema_version": "1.0",
        "event_time": "2026-11-12T12:00:00Z",
        "ingestion_time": "2026-11-12T12:00:05Z",
        "sequence": 1
    }


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_valid_event_without_status_is_safe_hold(signed_event_request):
    request_data = signed_event_request(valid_event())
    response = client.post("/events", **request_data)

    assert response.status_code == 200
    assert response.json()["status"] == "SAFE_HOLD"
    assert response.json()["safe_hold"] is True
    assert response.json()["validation"]["valid"] is True


def test_event_missing_bank_is_rejected(signed_event_request):
    event = valid_event()
    del event["bank"]

    request_data = signed_event_request(event)
    response = client.post("/events", **request_data)

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"
    assert response.json()["validation"]["valid"] is False


def test_unknown_event_type_is_rejected(signed_event_request):
    event = valid_event()
    event["event_type"] = "UNKNOWN_EVENT"

    request_data = signed_event_request(event)
    response = client.post("/events", **request_data)

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"


def test_non_object_request_returns_422(signed_event_request):
    request_data = signed_event_request(["invalid", "event"])
    response = client.post("/events", **request_data)

    assert response.status_code == 422
def test_event_without_signature_returns_401():
    import time

    response = client.post(
        "/events",
        content=b'{"event_id":"NO_SIGNATURE"}',
        headers={
            "Content-Type": "application/json",
            "X-Bank-Timestamp": str(int(time.time())),
        },
    )
    assert response.status_code == 401


def test_event_with_invalid_signature_returns_401(signed_event_request):
    request_data = signed_event_request(valid_event())
    request_data["headers"]["X-Bank-Signature"] = "sha256=" + ("0" * 64)

    response = client.post("/events", **request_data)
    assert response.status_code == 401


def test_event_with_expired_timestamp_returns_401(signed_event_request):
    import time

    request_data = signed_event_request(valid_event())
    request_data["headers"]["X-Bank-Timestamp"] = str(int(time.time()) - 301)

    response = client.post("/events", **request_data)
    assert response.status_code == 401


def test_event_without_webhook_secret_returns_503(
    signed_event_request, monkeypatch
):
    monkeypatch.delenv("BANK_WEBHOOK_SECRET", raising=False)

    request_data = signed_event_request(valid_event())
    response = client.post("/events", **request_data)
    assert response.status_code == 503


def test_event_with_valid_signature_but_invalid_json_returns_400():
    import time
    import hmac
    import hashlib

    from conftest import TEST_BANK_WEBHOOK_SECRET

    raw_body = b'{"event_id":'
    timestamp = str(int(time.time()))
    signed_message = timestamp.encode("ascii") + b"." + raw_body
    signature = hmac.new(
        TEST_BANK_WEBHOOK_SECRET.encode("utf-8"),
        signed_message,
        hashlib.sha256,
    ).hexdigest()

    response = client.post(
        "/events",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-Bank-Timestamp": timestamp,
            "X-Bank-Signature": f"sha256={signature}",
        },
    )
    assert response.status_code == 400


from datetime import datetime, timezone

from src.api import get_experiment_service
from src.application_status import ApplicationStatusProvider
from src.experiment_service import ExperimentService, holdout


def install_test_experiment_service(tmp_path, monkeypatch, arm):
    now = datetime.now(timezone.utc)
    provider = ApplicationStatusProvider()

    applicant_key = None

    for index in range(10000):
        candidate = f"API_TEST_{index}"
        bucket = holdout.hash_bucket(candidate, secret=API_TEST_SECRET)

        if holdout.arm_from_bucket(bucket) == arm:
            applicant_key = candidate
            break

    assert applicant_key is not None

    provider.update_status({
        "bank": "BANK_A",
        "applicant_key": applicant_key,
        "application_id": "APPLICATION_API_TEST",
        "status": "STARTED",
        "consent": True,
        "updated_at": now.isoformat(),
        "version": 1,
    })

    service = ExperimentService(
        status_provider=provider,
        db_path=tmp_path / "api-experiment.db",
        secret=API_TEST_SECRET,
    )

    monkeypatch.setitem(
        app.dependency_overrides,
        get_experiment_service,
        lambda: service,
    )

    return service, applicant_key, now


API_TEST_SECRET = b"api-test-secret-at-least-32-bytes-long"


def test_experiment_assign_returns_only_opaque_reference(
    tmp_path, monkeypatch
):
    service, applicant_key, now = install_test_experiment_service(
        tmp_path, monkeypatch, "TREATMENT"
    )

    response = client.post(
        "/experiments/assign",
        json={
            "bank": "BANK_A",
            "applicant_key": applicant_key,
            "application_id": "APPLICATION_API_TEST",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ASSIGNED"
    assert data["assigned"] is True
    assert isinstance(data["assignment_ref"], str)

    assert "applicant_key" not in data
    assert "arm" not in data
    assert "index_application_id" not in data
    assert "hash_bucket" not in data


def test_dispatch_check_allows_treatment(
    tmp_path, monkeypatch
):
    service, applicant_key, now = install_test_experiment_service(
        tmp_path, monkeypatch, "TREATMENT"
    )

    assignment = service.assign_if_eligible(
        "BANK_A",
        applicant_key,
        "APPLICATION_API_TEST",
        now,
    )

    response = client.post(
        "/experiments/dispatch-check",
        json={
            "assignment_ref": assignment["assignment"]["assignment_ref"],
            "bank": "BANK_A",
            "application_id": "APPLICATION_API_TEST",
        },
    )

    assert response.status_code == 200
    assert response.json()["allowed_for_next_gates"] is True
    assert response.json()["reason"] == "ALLOW_PASS_TO_NEXT_GATES"

    assert "applicant_key" not in response.json()
    assert "arm" not in response.json()


def test_dispatch_check_blocks_control(
    tmp_path, monkeypatch
):
    service, applicant_key, now = install_test_experiment_service(
        tmp_path, monkeypatch, "CONTROL"
    )

    assignment = service.assign_if_eligible(
        "BANK_A",
        applicant_key,
        "APPLICATION_API_TEST",
        now,
    )

    response = client.post(
        "/experiments/dispatch-check",
        json={
            "assignment_ref": assignment["assignment"]["assignment_ref"],
            "bank": "BANK_A",
            "application_id": "APPLICATION_API_TEST",
        },
    )

    assert response.status_code == 200
    assert response.json()["allowed_for_next_gates"] is False
    assert response.json()["reason"] == "BLOCK_CONTROL_HOLDOUT"


def test_dispatch_check_blocks_after_opt_out_is_persisted(
    tmp_path, monkeypatch
):
    service, applicant_key, now = install_test_experiment_service(
        tmp_path, monkeypatch, "TREATMENT"
    )
    assignment = service.assign_if_eligible(
        "BANK_A",
        applicant_key,
        "APPLICATION_API_TEST",
        now,
    )

    assert service.add_opt_out(applicant_key, now)

    response = client.post(
        "/experiments/dispatch-check",
        json={
            "assignment_ref": assignment["assignment"]["assignment_ref"],
            "bank": "BANK_A",
            "application_id": "APPLICATION_API_TEST",
        },
    )

    assert response.status_code == 200
    assert response.json()["allowed_for_next_gates"] is False
    assert "BLOCK_SUPPRESSED" in response.json()["reason"]
    assert "OPT_OUT" in response.json()["reason"]
    assert applicant_key not in response.text


def test_opt_out_webhook_persists_suppression_before_stop_and_blocks_dispatch(
    tmp_path, monkeypatch, signed_event_request
):
    service, applicant_key, now = install_test_experiment_service(
        tmp_path, monkeypatch, "TREATMENT"
    )
    assignment = service.assign_if_eligible(
        "BANK_A",
        applicant_key,
        "APPLICATION_API_TEST",
        now,
    )

    class Publisher:
        def publish_stop(self, application_id, stop_event_id, stop_reason):
            assert application_id == "APPLICATION_API_TEST"
            assert stop_event_id == "EVENT_API_OPTOUT"
            assert stop_reason == "CONTACT_OPT_OUT"
            decision = service.check_before_dispatch(
                "BANK_A",
                applicant_key,
                "APPLICATION_API_TEST",
                datetime.now(timezone.utc),
            )
            assert decision["allowed_for_next_gates"] is False
            assert "BLOCK_SUPPRESSED" in decision["reason"]

    event = valid_event()
    event.update({
        "event_id": "EVENT_API_OPTOUT",
        "event_type": "CONTACT_PREFERENCE_UPDATED",
        "application_id": "APPLICATION_API_TEST",
        "applicant_key": applicant_key,
        "opt_out": True,
    })
    monkeypatch.setattr(api, "camunda_stop_publisher", Publisher())
    monkeypatch.setattr(api, "get_experiment_service", lambda: service)
    monkeypatch.setattr(
        api.event_processor,
        "process_event",
        lambda event: {"status": "ACCEPTED"},
    )

    response = client.post(
        "/events",
        **signed_event_request(event),
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ACCEPTED"

    dispatch = client.post(
        "/experiments/dispatch-check",
        json={
            "assignment_ref": assignment["assignment"]["assignment_ref"],
            "bank": "BANK_A",
            "application_id": "APPLICATION_API_TEST",
        },
    )
    assert dispatch.status_code == 200
    assert dispatch.json()["allowed_for_next_gates"] is False
    assert "BLOCK_SUPPRESSED" in dispatch.json()["reason"]
    assert applicant_key not in dispatch.text


def test_dispatch_check_blocks_unknown_reference(
    tmp_path, monkeypatch
):
    install_test_experiment_service(
        tmp_path, monkeypatch, "TREATMENT"
    )

    response = client.post(
        "/experiments/dispatch-check",
        json={
            "assignment_ref": "UNKNOWN_REFERENCE",
            "bank": "BANK_A",
            "application_id": "APPLICATION_API_TEST",
        },
    )

    assert response.status_code == 200
    assert response.json()["allowed_for_next_gates"] is False
    assert response.json()["reason"] == "BLOCK_UNKNOWN_ASSIGNMENT_REF"


def test_experiment_assign_rejects_unexpected_fields(
    tmp_path, monkeypatch
):
    install_test_experiment_service(
        tmp_path, monkeypatch, "TREATMENT"
    )

    response = client.post(
        "/experiments/assign",
        json={
            "bank": "BANK_A",
            "applicant_key": "API_TEST_1",
            "application_id": "APPLICATION_API_TEST",
            "arm": "TREATMENT",
        },
    )

    assert response.status_code == 422
