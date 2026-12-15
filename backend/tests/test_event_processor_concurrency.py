from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Lock
from time import sleep
from src.event_processor import EventProcessor


def sample_event(event_id="EVENT-001", sequence=1, application_id="APPLICATION-001"):
    return {
        "bank": "BANK001",
        "applicant_key": "APP-USER-001",
        "application_id": application_id,
        "event_id": event_id,
        "event_type": "APPLICATION_STARTED",
        "source": "mobile_app",
        "schema_version": "1.0",
        "event_time": "2026-11-12T09:00:00Z",
        "ingestion_time": "2026-11-12T09:00:05Z",
        "sequence": sequence,
    }


def test_concurrent_same_event_id_is_processed_only_once():
    processor = EventProcessor()

    worker_count = 32
    barrier = Barrier(worker_count)
    event = sample_event()
    now = datetime.now(timezone.utc)
    fresh_status_time = now.isoformat()

    def process_same_event(_):
        barrier.wait()
        return processor.process_event(
            event,
            status_time=fresh_status_time,
            now=now,
        )

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(process_same_event, range(worker_count)))

    statuses = [result["status"] for result in results]

    assert statuses.count("ACCEPTED") == 1
    assert statuses.count("DUPLICATE") == worker_count - 1
    assert processor.total_processed() == 1


def test_concurrent_different_event_ids_can_all_be_processed():
    processor = EventProcessor()

    worker_count = 100
    barrier = Barrier(worker_count)
    status_time = datetime.now(timezone.utc).isoformat()

    events = [
        sample_event(
            event_id=f"EVENT-{index:03d}",
            sequence=1,
            application_id=f"APPLICATION-{index:03d}",
        )
        for index in range(worker_count)
    ]

    def process_event(event):
        barrier.wait()
        return processor.process_event(
            event,
            status_time=status_time,
        )

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(process_event, events))

    assert all(result["status"] == "ACCEPTED" for result in results)
    assert processor.total_processed() == worker_count


def test_safe_hold_event_can_be_retried_after_status_refresh():
    processor = EventProcessor()

    event = sample_event()
    now = datetime.now(timezone.utc)

    stale_status_time = (
        now - timedelta(seconds=61)
    ).isoformat()

    fresh_status_time = (
        now - timedelta(seconds=10)
    ).isoformat()

    first_result = processor.process_event(
        event,
        status_time=stale_status_time,
        now=now,
    )

    assert first_result["status"] == "SAFE_HOLD"
    assert processor.total_processed() == 0

    second_result = processor.process_event(
        event,
        status_time=fresh_status_time,
        now=now,
    )

    assert second_result["status"] == "ACCEPTED"
    assert processor.total_processed() == 1

def test_different_event_ids_for_same_application_are_serialized():
    processor = EventProcessor()

    original_process = processor._process_validated_event

    active_count = 0
    max_active_count = 0
    guard = Lock()

    def tracked_process(**kwargs):
        nonlocal active_count, max_active_count

        with guard:
            active_count += 1
            max_active_count = max(
                max_active_count,
                active_count,
            )

        try:
            sleep(0.1)
            return original_process(**kwargs)
        finally:
            with guard:
                active_count -= 1

    processor._process_validated_event = tracked_process

    now = datetime.now(timezone.utc)
    status_time = now.isoformat()

    events = [
        sample_event(
            event_id="EVENT-SAME-APP-001",
            sequence=1,
            application_id="APPLICATION-SAME",
        ),
        sample_event(
            event_id="EVENT-SAME-APP-002",
            sequence=2,
            application_id="APPLICATION-SAME",
        ),
    ]

    barrier = Barrier(2)

    def process(event):
        barrier.wait()
        return processor.process_event(
            event,
            status_time=status_time,
            now=now,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(process, events))

    assert max_active_count == 1
    assert all(
        result["status"] in ("ACCEPTED", "SAFE_HOLD")
        for result in results
    )


def test_different_applications_can_be_processed_concurrently():
    processor = EventProcessor()

    barrier = Barrier(2)

    original_process = processor._process_validated_event

    def synchronized_process(**kwargs):
        barrier.wait(timeout=3)
        return original_process(**kwargs)

    processor._process_validated_event = synchronized_process

    now = datetime.now(timezone.utc)
    status_time = now.isoformat()

    events = [
        sample_event(
            event_id="EVENT-APP-A",
            sequence=1,
            application_id="APPLICATION-A",
        ),
        sample_event(
            event_id="EVENT-APP-B",
            sequence=1,
            application_id="APPLICATION-B",
        ),
    ]

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda event: processor.process_event(
                    event,
                    status_time=status_time,
                    now=now,
                ),
                events,
            )
        )

    assert all(result["status"] == "ACCEPTED" for result in results)
from threading import Barrier, Lock
from time import sleep