import json
import sqlite3

import pytest

from src.episode_evidence_service import (
    EpisodeEvidenceConflict,
    EpisodeEvidenceService,
)


@pytest.fixture
def service(tmp_path):
    db_path = tmp_path / "episode_evidence_test.db"
    return EpisodeEvidenceService(db_path=str(db_path))


def make_event(
    event_id="EVT-001",
    event_type="APPLICATION_STARTED",
    sequence=1,
    **extra,
):
    event = {
        "bank": "BANK001",
        "applicant_key": "APPLICANT001",
        "application_id": "APP001",
        "event_id": event_id,
        "event_type": event_type,
        "source": "TEST",
        "schema_version": "1.0",
        "event_time": "2026-12-22T10:00:00+07:00",
        "ingestion_time": "2026-12-22T10:00:01+07:00",
        "sequence": sequence,
    }
    event.update(extra)
    return event


ACCEPTED = {"status": "ACCEPTED"}


def test_records_accepted_event_and_episode(service):
    event = make_event()

    result = service.record_event(event, ACCEPTED)

    assert result["stored"] is True
    assert result["evidence_recorded"] is False

    episode = service.get_episode(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert episode["current_status"] == "STARTED"
    assert episode["last_sequence"] == 1
    assert episode["last_event_id"] == "EVT-001"

    history = service.list_episode_events(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert len(history) == 1
    assert history[0]["event_id"] == "EVT-001"


def test_evidence_payload_is_preserved(service):
    event = make_event(
        event_id="EVT-EVIDENCE-001",
        event_type="EVIDENCE_ACCEPTED",
        sequence=1,
        documentRef="DOC-001",
        evidenceCategory="IDENTITY",
        customMetadata={"origin": "test", "verified": True},
    )

    result = service.record_event(event, ACCEPTED)

    assert result["stored"] is True
    assert result["evidence_recorded"] is True

    evidence = service.list_evidence(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert len(evidence) == 1

    stored_payload = json.loads(evidence[0]["payload_json"])

    assert stored_payload == event
    assert stored_payload["documentRef"] == "DOC-001"
    assert stored_payload["customMetadata"]["verified"] is True


def test_same_event_is_idempotent(service):
    event = make_event()

    first = service.record_event(event, ACCEPTED)
    second = service.record_event(event, ACCEPTED)

    assert first["stored"] is True
    assert second["stored"] is False
    assert second["duplicate"] is True

    history = service.list_episode_events(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert len(history) == 1


def test_same_event_id_with_different_payload_conflicts(service):
    original = make_event()
    changed = make_event(source="DIFFERENT_SOURCE")

    service.record_event(original, ACCEPTED)

    with pytest.raises(EpisodeEvidenceConflict):
        service.record_event(changed, ACCEPTED)

    history = service.list_episode_events(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert len(history) == 1
    assert history[0]["source"] == "TEST"


def test_old_sequence_does_not_overwrite_latest_episode(service):
    newer = make_event(
        event_id="EVT-002",
        event_type="APPLICATION_COMPLETED",
        sequence=2,
    )
    older = make_event(
        event_id="EVT-001",
        event_type="APPLICATION_STARTED",
        sequence=1,
    )

    service.record_event(newer, ACCEPTED)
    service.record_event(older, ACCEPTED)

    episode = service.get_episode(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert episode["current_status"] == "COMPLETED"
    assert episode["last_sequence"] == 2
    assert episode["last_event_id"] == "EVT-002"

    history = service.list_episode_events(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert [item["sequence"] for item in history] == [1, 2]


def test_sequence_collision_rolls_back_transaction(service):
    first = make_event(event_id="EVT-001", sequence=1)
    conflicting = make_event(event_id="EVT-OTHER", sequence=1)

    service.record_event(first, ACCEPTED)

    with pytest.raises(sqlite3.IntegrityError):
        service.record_event(conflicting, ACCEPTED)

    history = service.list_episode_events(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert len(history) == 1
    assert history[0]["event_id"] == "EVT-001"

    episode = service.get_episode(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert episode["last_sequence"] == 1
    assert episode["last_event_id"] == "EVT-001"


def test_non_accepted_event_is_not_stored(service):
    event = make_event()

    result = service.record_event(
        event,
        {"status": "SAFE_HOLD"},
    )

    assert result["stored"] is False
    assert result["reason"] == "EVENT_NOT_ACCEPTED"

    episode = service.get_episode(
        "BANK001",
        "APPLICANT001",
        "APP001",
    )

    assert episode is None
