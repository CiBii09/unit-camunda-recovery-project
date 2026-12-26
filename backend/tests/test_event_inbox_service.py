import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from src.event_inbox_service import (
    EventInboxConflict,
    EventInboxService,
)


@pytest.fixture
def inbox(tmp_path):
    return EventInboxService(tmp_path / "event_inbox_test.db")


def make_event(event_id, sequence):
    return {
        "bank": "BANK001",
        "applicant_key": "APP-USER-001",
        "application_id": "APPLICATION-001",
        "event_id": event_id,
        "event_type": "APPLICATION_STARTED",
        "source": "mobile_app",
        "schema_version": "1.0",
        "event_time": "2026-11-12T09:00:00Z",
        "ingestion_time": "2026-11-12T09:00:05Z",
        "sequence": sequence,
    }


def claim_and_process(inbox):
    record = inbox.claim_next_ready(
        "BANK001",
        "APP-USER-001",
        "APPLICATION-001",
    )
    if record is not None:
        inbox.mark_processed(record["event_id"])
    return record


def test_store_first_event_as_received(inbox):
    result = inbox.store_event(make_event("EVT-001", 1))

    assert result["created"] is True
    assert result["record"]["state"] == "RECEIVED"


def test_event_with_missing_sequence_is_pending_gap(inbox):
    inbox.store_event(make_event("EVT-001", 1))
    claim_and_process(inbox)

    result = inbox.store_event(make_event("EVT-003", 3))

    assert result["record"]["state"] == "PENDING_GAP"
    assert inbox.claim_next_ready(
        "BANK001", "APP-USER-001", "APPLICATION-001"
    ) is None


def test_missing_sequence_arrival_allows_automatic_ordered_replay(inbox):
    inbox.store_event(make_event("EVT-001", 1))
    claim_and_process(inbox)

    third = inbox.store_event(make_event("EVT-003", 3))
    assert third["record"]["state"] == "PENDING_GAP"

    second = inbox.store_event(make_event("EVT-002", 2))
    assert second["record"]["state"] == "RECEIVED"

    claimed_second = claim_and_process(inbox)
    assert claimed_second["event"]["event_id"] == "EVT-002"

    claimed_third = inbox.claim_next_ready(
        "BANK001", "APP-USER-001", "APPLICATION-001"
    )
    assert claimed_third["event"]["event_id"] == "EVT-003"
    assert claimed_third["state"] == "PROCESSING"

    inbox.mark_processed("EVT-003")
    assert inbox.get_event("EVT-003")["processing_started_at"] is None
    assert inbox.count_by_state("PROCESSED") == 3


def test_same_event_payload_is_idempotent(inbox):
    event = make_event("EVT-001", 1)

    first = inbox.store_event(event)
    second = inbox.store_event(event)

    assert first["created"] is True
    assert second["created"] is False
    assert second["duplicate"] is True


def test_same_event_id_with_different_payload_is_conflict(inbox):
    inbox.store_event(make_event("EVT-001", 1))
    changed = make_event("EVT-001", 2)

    with pytest.raises(EventInboxConflict):
        inbox.store_event(changed)


def test_same_application_sequence_cannot_belong_to_two_events(inbox):
    inbox.store_event(make_event("EVT-001", 1))

    with pytest.raises(EventInboxConflict):
        inbox.store_event(make_event("EVT-OTHER", 1))


def test_safe_hold_requires_explicit_retry(inbox):
    inbox.store_event(make_event("EVT-001", 1))

    claimed = inbox.claim_next_ready(
        "BANK001", "APP-USER-001", "APPLICATION-001"
    )

    assert claimed["event"]["event_id"] == "EVT-001"
    assert claimed["state"] == "PROCESSING"

    inbox.mark_safe_hold("EVT-001", "Status is stale")
    assert inbox.get_event("EVT-001")["processing_started_at"] is None

    assert inbox.claim_next_ready(
        "BANK001", "APP-USER-001", "APPLICATION-001"
    ) is None

    inbox.retry_safe_hold("EVT-001")
    retried = inbox.claim_next_ready(
        "BANK001", "APP-USER-001", "APPLICATION-001"
    )

    assert retried["event"]["event_id"] == "EVT-001"
    assert retried["state"] == "PROCESSING"


def test_inbox_survives_service_recreation(tmp_path):
    db_path = tmp_path / "persistent_inbox.db"

    first_instance = EventInboxService(db_path)
    first_instance.store_event(make_event("EVT-001", 1))

    second_instance = EventInboxService(db_path)
    record = second_instance.get_event("EVT-001")

    assert record is not None
    assert record["state"] == "RECEIVED"
    assert record["event"]["sequence"] == 1


def test_invalid_sequence_is_rejected(inbox):
    with pytest.raises(ValueError):
        inbox.store_event(make_event("EVT-001", 0))

def test_expired_processing_lease_is_recovered(inbox):
    inbox.store_event(make_event("EVT-001", 1))

    claimed = inbox.claim_next_ready(
        "BANK001", "APP-USER-001", "APPLICATION-001"
    )
    assert claimed["state"] == "PROCESSING"

    with sqlite3.connect(inbox.db_path) as connection:
        connection.execute(
            """
            UPDATE event_inbox
            SET processing_started_at = ?
            WHERE event_id = ?
            """,
            ("2000-01-01T00:00:00+00:00", "EVT-001"),
        )

    recovered = inbox.recover_stale_processing(lease_seconds=60)

    assert recovered == ["EVT-001"]
    assert inbox.get_event("EVT-001")["state"] == "RECEIVED"


def test_concurrent_claim_only_returns_event_once(inbox):
    inbox.store_event(make_event("EVT-001", 1))

    def claim():
        return inbox.claim_next_ready(
            "BANK001", "APP-USER-001", "APPLICATION-001"
        )

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(lambda _: claim(), range(10)))

    claimed = [result for result in results if result is not None]

    assert len(claimed) == 1
    assert claimed[0]["event"]["event_id"] == "EVT-001"
    assert inbox.get_event("EVT-001")["state"] == "PROCESSING"

def test_application_progress_tracks_processed_and_missing_sequences(
    tmp_path,
):
    service = EventInboxService(
        db_path=tmp_path / "progress.db"
    )

    event_1 = make_event("EVENT-001", 1)
    event_3 = make_event("EVENT-003", 3)

    service.store_event(event_1)
    service.store_event(event_3)

    claimed = service.claim_next_ready(
        "BANK001",
        "APP-USER-001",
        "APPLICATION-001",
    )

    assert claimed["event"]["event_id"] == "EVENT-001"

    service.mark_processed("EVENT-001")

    progress = service.get_application_progress(
        "BANK001",
        "APP-USER-001",
        "APPLICATION-001",
    )

    assert progress["contiguous_sequence"] == 1
    assert progress["highest_received_sequence"] == 3
    assert progress["missing_sequences"] == [2]