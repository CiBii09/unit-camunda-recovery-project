
from datetime import datetime, timedelta, timezone

from src.event_inbox_service import EventInboxService
from src.event_processor import EventProcessor
from src.episode_evidence_service import EpisodeEvidenceService


def make_event(event_id, sequence, event_type="APPLICATION_STARTED"):
    event = {
        "bank": "BANK001",
        "applicant_key": "APP-USER-001",
        "application_id": "APPLICATION-001",
        "event_id": event_id,
        "event_type": event_type,
        "source": "integration-test",
        "schema_version": "1.0",
        "event_time": "2026-12-23T10:00:00Z",
        "ingestion_time": "2026-12-23T10:00:05Z",
        "sequence": sequence,
    }
    if event_type == "EVIDENCE_ACCEPTED":
        event["documentRef"] = f"DOC-{event_id}"
        event["evidenceCategory"] = "IDENTITY"
        event["customMetadata"] = {"test": True}
    return event


def make_processor(tmp_path, evidence_service):
    inbox = EventInboxService(db_path=str(tmp_path / "event_inbox.db"))
    processor = EventProcessor(
        inbox_service=inbox,
        episode_evidence_service=evidence_service,
    )
    now = datetime(2026, 12, 23, 10, 1, 0, tzinfo=timezone.utc)
    status_time = (now - timedelta(seconds=30)).isoformat()
    return processor, inbox, now, status_time


def test_accepted_event_persists_evidence_before_inbox_processed(tmp_path):
    evidence = EpisodeEvidenceService(
        db_path=str(tmp_path / "domain_evidence.db")
    )
    inbox = EventInboxService(db_path=str(tmp_path / "event_inbox.db"))

    class OrderingEvidenceService:
        def record_event(self, event, result):
            assert inbox.get_event(event["event_id"])["state"] == "PROCESSING"
            return evidence.record_event(event, result)

    processor = EventProcessor(
        inbox_service=inbox,
        episode_evidence_service=OrderingEvidenceService(),
    )
    now = datetime(2026, 12, 23, 10, 1, 0, tzinfo=timezone.utc)
    event = make_event("EVT-EVIDENCE-001", 1, "EVIDENCE_ACCEPTED")

    result = processor.process_event(
        event,
        status_time=(now - timedelta(seconds=30)).isoformat(),
        now=now,
    )

    assert result["status"] == "ACCEPTED"
    assert inbox.get_event(event["event_id"])["state"] == "PROCESSED"

    stored = evidence.list_evidence("BANK001", "APP-USER-001", "APPLICATION-001")
    assert len(stored) == 1
    assert stored[0]["event_id"] == event["event_id"]


def test_evidence_persistence_failure_moves_event_to_safe_hold(tmp_path):
    class FailingEvidenceService:
        def record_event(self, event, result):
            raise RuntimeError("simulated database failure")

    processor, inbox, now, status_time = make_processor(
        tmp_path, FailingEvidenceService()
    )

    result = processor.process_event(
        make_event("EVT-FAIL-001", 1),
        status_time=status_time,
        now=now,
    )

    assert result["status"] == "SAFE_HOLD"
    assert result["reason"] == "DOMAIN_EVIDENCE_PERSISTENCE_FAILED"
    assert "simulated database failure" in result["persistence_error"]
    assert inbox.get_event("EVT-FAIL-001")["state"] == "SAFE_HOLD"


def test_replayed_evidence_event_is_persisted_once(tmp_path):
    evidence = EpisodeEvidenceService(
        db_path=str(tmp_path / "domain_evidence.db")
    )
    processor, inbox, now, status_time = make_processor(tmp_path, evidence)

    first = processor.process_event(
        make_event("EVT-001", 1), status_time=status_time, now=now
    )
    third = processor.process_event(
        make_event("EVT-EVIDENCE-003", 3, "EVIDENCE_ACCEPTED"),
        status_time=status_time,
        now=now,
    )
    second = processor.process_event(
        make_event("EVT-002", 2), status_time=status_time, now=now
    )
    retry_third = processor.process_event(
        make_event("EVT-EVIDENCE-003", 3, "EVIDENCE_ACCEPTED"),
        status_time=status_time,
        now=now,
    )

    assert first["status"] == "ACCEPTED"
    assert third["status"] == "SAFE_HOLD"
    assert third["pending_gap"] is True
    assert second["status"] == "ACCEPTED"

    replayed = second["replayed_events"]
    assert len(replayed) == 1
    assert replayed[0]["event"]["event_id"] == "EVT-EVIDENCE-003"
    assert replayed[0]["result"]["status"] == "ACCEPTED"

    assert inbox.get_event("EVT-EVIDENCE-003")["state"] == "PROCESSED"
    assert retry_third["status"] == "DUPLICATE"

    stored = evidence.list_evidence("BANK001", "APP-USER-001", "APPLICATION-001")
    assert len(stored) == 1
    assert stored[0]["event_id"] == "EVT-EVIDENCE-003"
