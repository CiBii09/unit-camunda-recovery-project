from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import pytest

from src.application_status import ApplicationStatusProvider


def make_record(version=1, status="STARTED"):
    return {
        "bank": "BANK001",
        "applicant_key": "APP-USER-001",
        "application_id": "APPLICATION-001",
        "status": status,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "version": version,
    }


def test_status_persists_after_provider_recreation(tmp_path):
    db_path = tmp_path / "application_status.db"

    provider1 = ApplicationStatusProvider(db_path=db_path)
    record = make_record()

    provider1.update_status(record)

    provider2 = ApplicationStatusProvider(db_path=db_path)

    stored = provider2.get_status(
        "BANK001",
        "APP-USER-001",
        "APPLICATION-001",
    )

    assert stored == record


def test_two_providers_share_latest_status(tmp_path):
    db_path = tmp_path / "application_status.db"

    provider1 = ApplicationStatusProvider(db_path=db_path)
    provider2 = ApplicationStatusProvider(db_path=db_path)

    provider1.update_status(make_record(version=1))

    updated = make_record(
        version=2,
        status="PROGRESSING",
    )
    provider2.update_status(updated)

    stored = provider1.get_status(
        "BANK001",
        "APP-USER-001",
        "APPLICATION-001",
    )

    assert stored == updated


def test_concurrent_updates_same_version_only_one_succeeds(tmp_path):
    db_path = tmp_path / "application_status.db"

    initial_provider = ApplicationStatusProvider(db_path=db_path)
    initial_provider.update_status(make_record(version=1))

    worker_count = 32
    barrier = Barrier(worker_count)

    providers = [
        ApplicationStatusProvider(db_path=db_path)
        for _ in range(worker_count)
    ]

    def update(provider):
        record = make_record(
            version=2,
            status="PROGRESSING",
        )

        barrier.wait()

        try:
            provider.update_status(record)
            return "SUCCESS"
        except ValueError:
            return "REJECTED"

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(update, providers))

    assert results.count("SUCCESS") == 1
    assert results.count("REJECTED") == worker_count - 1

    final_provider = ApplicationStatusProvider(db_path=db_path)

    stored = final_provider.get_status(
        "BANK001",
        "APP-USER-001",
        "APPLICATION-001",
    )

    assert stored["version"] == 2
    assert stored["status"] == "PROGRESSING"