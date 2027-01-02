import pytest
from fastapi.testclient import TestClient

from src import api
from src.safety_control_service import SafetyControlService


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        api,
        "safety_control_service",
        SafetyControlService(tmp_path / "safety_controls_test.db"),
    )
    return TestClient(api.app)


def test_safety_state_persists_and_kill_switch_forces_queue_pause(client):
    enabled = client.post(
        "/api/v1/safety/kill-switch",
        json={
            "enabled": True,
            "reason": "EMERGENCY_SAFETY_REVIEW",
            "operatorId": "operator-1",
        },
    )

    assert enabled.status_code == 200
    assert enabled.json()["killSwitchActive"] is True
    assert enabled.json()["queuePaused"] is True
    persisted_service = SafetyControlService(api.safety_control_service.db_path)
    persisted_status = persisted_service.get_status()
    assert persisted_status["killSwitchActive"] is True
    assert persisted_status["queuePaused"] is True

    resumed = client.post(
        "/api/v1/safety/queue-pause",
        json={
            "paused": False,
            "reason": "CORE_BANKING_RECONCILIATION",
            "operatorId": "operator-1",
        },
    )

    assert resumed.status_code == 200
    assert resumed.json()["queuePaused"] is True
    assert client.get("/api/v1/safety/status").json()["killSwitchActive"] is True

    reset = client.post(
        "/api/v1/safety/kill-switch",
        json={
            "enabled": False,
            "reason": "SYSTEM_RECOVERY_COMPLETE",
            "operatorId": "operator-1",
        },
    )

    assert reset.status_code == 200
    assert reset.json()["killSwitchActive"] is False
    assert reset.json()["queuePaused"] is True

    queue_resumed = client.post(
        "/api/v1/safety/queue-pause",
        json={
            "paused": False,
            "reason": "SYSTEM_RECOVERY_COMPLETE",
            "operatorId": "operator-1",
        },
    )
    assert queue_resumed.json()["queuePaused"] is False


def test_safety_control_changes_are_audited(client):
    response = client.post(
        "/api/v1/safety/queue-pause",
        json={
            "paused": True,
            "reason": "CORE_BANKING_RECONCILIATION",
            "operatorId": "operator-2",
        },
    )

    audit = client.get("/api/v1/safety/audit-logs")

    assert response.status_code == 200
    assert audit.status_code == 200
    assert audit.json()["total"] == 1
    assert audit.json()["logs"][0]["auditLogId"] == response.json()["auditLogId"]
    assert audit.json()["logs"][0]["actionType"] == "QUEUE_PAUSED"
    assert audit.json()["logs"][0]["reason"] == "CORE_BANKING_RECONCILIATION"


def test_safety_controls_store_only_safe_reason_codes(client):
    response = client.post(
        "/api/v1/safety/queue-pause",
        json={
            "paused": True,
            "reason": "SMS 0901234567: Your payment is overdue",
            "operatorId": "operator-2",
        },
    )

    audit = client.get("/api/v1/safety/audit-logs")

    assert response.status_code == 200
    assert audit.json()["total"] == 1
    assert audit.json()["logs"][0]["reason"] == "OTHER_OPERATIONAL_CONTROL"
    assert "0901234567" not in audit.text
    assert "Your payment is overdue" not in audit.text


def test_safety_controls_store_only_pseudonymous_actor_references(client):
    response = client.post(
        "/api/v1/safety/queue-pause",
        json={
            "paused": True,
            "reason": "CORE_BANKING_RECONCILIATION",
            "operatorId": "qa.person@example.test +15551234567",
        },
    )

    audit = client.get("/api/v1/safety/audit-logs")
    status = client.get("/api/v1/safety/status")

    assert response.status_code == 200
    assert "qa.person@example.test" not in audit.text
    assert "+15551234567" not in audit.text
    assert "qa.person@example.test" not in status.text
    assert "+15551234567" not in status.text
    assert audit.json()["logs"][0]["actor"].startswith("OP-")
    assert status.json()["lastUpdatedBy"].startswith("OP-")


def test_existing_free_text_audit_reasons_are_redacted(tmp_path):
    db_path = tmp_path / "legacy-safety-controls.db"
    service = SafetyControlService(db_path)
    with service._connect() as connection:
        connection.execute(
            """
            INSERT INTO safety_audit_logs (
                audit_log_id, action_type, actor, reason, timestamp
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "AUD-LEGACY",
                "QUEUE_PAUSED",
                "operator-legacy",
                "SMS 0901234567: Your payment is overdue",
                "2026-12-26T00:00:00+00:00",
            ),
        )

    migrated = SafetyControlService(db_path).get_audit_logs()

    assert migrated["logs"][0]["reason"] == "LEGACY_REASON_REDACTED"
    assert migrated["logs"][0]["actor"].startswith("OP-")
    assert "0901234567" not in str(migrated)
    assert "Your payment is overdue" not in str(migrated)


def test_safety_control_rejects_missing_or_invalid_fields(client):
    response = client.post(
        "/api/v1/safety/kill-switch",
        json={"enabled": True, "reason": "Emergency"},
    )

    assert response.status_code == 422
