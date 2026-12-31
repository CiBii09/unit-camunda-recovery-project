from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from src.global_quota_service import (
    GlobalQuotaService,
    QuotaConfigurationError,
    QuotaReservationError,
)


def make_service(tmp_path, limit=10, window=60, clock=None):
    return GlobalQuotaService(
        quota_limit=limit,
        window_seconds=window,
        db_path=tmp_path / "quota.db",
        clock=clock,
    )


def test_from_env_requires_both_quota_settings(monkeypatch, tmp_path):
    monkeypatch.delenv("GLOBAL_SMS_QUOTA_LIMIT", raising=False)
    monkeypatch.delenv("GLOBAL_SMS_QUOTA_WINDOW_SECONDS", raising=False)

    with pytest.raises(QuotaConfigurationError):
        GlobalQuotaService.from_env(db_path=tmp_path / "quota.db")


@pytest.mark.parametrize(
    "limit,window",
    [
        (0, 60),
        (-1, 60),
        (10, 0),
        (10, -1),
        (True, 60),
        (10, True),
    ],
)
def test_invalid_quota_configuration_is_rejected(tmp_path, limit, window):
    with pytest.raises(QuotaConfigurationError):
        make_service(tmp_path, limit=limit, window=window)


def test_from_env_rejects_non_integer_configuration(monkeypatch, tmp_path):
    monkeypatch.setenv("GLOBAL_SMS_QUOTA_LIMIT", "abc")
    monkeypatch.setenv("GLOBAL_SMS_QUOTA_WINDOW_SECONDS", "60")

    with pytest.raises(QuotaConfigurationError):
        GlobalQuotaService.from_env(db_path=tmp_path / "quota.db")


def test_reservation_is_denied_when_global_quota_is_full(tmp_path):
    service = make_service(tmp_path, limit=2)

    first = service.reserve("dispatch-001")
    second = service.reserve("dispatch-002")
    third = service.reserve("dispatch-003")

    assert first["allowed"] is True
    assert second["allowed"] is True
    assert third["allowed"] is False
    assert third["status"] == "QUOTA_EXCEEDED"
    assert service.get_usage()["used"] == 2


def test_same_idempotency_key_does_not_create_second_reservation(tmp_path):
    service = make_service(tmp_path, limit=5)

    first = service.reserve("dispatch-same")
    second = service.reserve("dispatch-same")

    assert first["created"] is True
    assert second["created"] is False
    assert first["id"] == second["id"]
    assert service.get_usage()["used"] == 1


def test_expired_reservation_does_not_consume_quota(tmp_path):
    now = [1000.0]
    service = make_service(tmp_path, limit=1, clock=lambda: now[0])

    first = service.reserve("dispatch-expire")
    assert first["status"] == service.RESERVED

    now[0] += 5

    expired = service.get_reservation("dispatch-expire")
    assert expired["status"] == service.EXPIRED
    assert service.get_usage()["used"] == 0

    second = service.reserve("dispatch-next")
    assert second["allowed"] is True


def test_in_flight_reservation_does_not_expire_automatically(tmp_path):
    now = [1000.0]
    service = make_service(tmp_path, limit=1, clock=lambda: now[0])

    service.reserve("dispatch-in-flight")
    service.mark_in_flight("dispatch-in-flight")

    now[0] += 100

    reservation = service.get_reservation("dispatch-in-flight")

    assert reservation["status"] == service.IN_FLIGHT
    assert service.get_usage()["used"] == 1


def test_consumed_reservation_expires_from_rolling_window(tmp_path):
    now = [1000.0]
    service = make_service(
        tmp_path,
        limit=2,
        window=60,
        clock=lambda: now[0],
    )

    service.reserve("dispatch-consumed")
    service.mark_in_flight("dispatch-consumed")
    service.mark_consumed("dispatch-consumed")

    assert service.get_usage()["used"] == 1

    now[0] += 61

    assert service.get_usage()["used"] == 0


def test_reconciliation_required_remains_counted(tmp_path):
    now = [1000.0]
    service = make_service(
        tmp_path,
        limit=1,
        window=60,
        clock=lambda: now[0],
    )

    service.reserve("dispatch-unknown")
    service.mark_in_flight("dispatch-unknown")
    service.require_reconciliation("dispatch-unknown")

    now[0] += 120

    assert service.get_usage()["used"] == 1

    denied = service.reserve("dispatch-another")
    assert denied["allowed"] is False


def test_release_is_allowed_only_before_send_starts(tmp_path):
    service = make_service(tmp_path)

    service.reserve("dispatch-release")
    released = service.release("dispatch-release")

    assert released["status"] == service.RELEASED

    service.reserve("dispatch-sent")
    service.mark_in_flight("dispatch-sent")

    with pytest.raises(QuotaReservationError):
        service.release("dispatch-sent")


def test_confirm_not_sent_releases_in_flight_reservation(tmp_path):
    service = make_service(tmp_path, limit=1)

    service.reserve("dispatch-confirm")
    service.mark_in_flight("dispatch-confirm")

    released = service.confirm_not_sent("dispatch-confirm")

    assert released["status"] == service.RELEASED
    assert service.get_usage()["used"] == 0


def test_confirmed_not_sent_reservation_can_be_retried_with_same_identity(tmp_path):
    service = make_service(tmp_path, limit=1)
    metadata = _dispatch_metadata("req-confirmed-not-sent", attempt=0)
    key = "req-confirmed-not-sent:attempt:1"

    first = service.reserve(key, metadata=metadata)
    service.mark_in_flight(key)
    service.confirm_not_sent(key)

    retry = service.reserve(key, metadata=metadata)

    assert first["allowed"] is True
    assert retry["allowed"] is True
    assert retry["created"] is False
    assert retry["status"] == service.RESERVED
    assert service.get_usage()["used"] == 1


def test_concurrent_reservations_never_exceed_global_quota(tmp_path):
    worker_count = 32
    quota_limit = 5
    service = make_service(tmp_path, limit=quota_limit)
    barrier = Barrier(worker_count)

    def reserve(index):
        barrier.wait(timeout=15)
        return service.reserve(f"concurrent-{index:03d}")

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(reserve, range(worker_count)))

    allowed = [result for result in results if result["allowed"]]

    assert len(allowed) == quota_limit
    assert service.get_usage()["used"] == quota_limit


def _dispatch_metadata(request_id, attempt=0):
    return {
        "request_id": request_id,
        "attempt": attempt,
        "bank": "BANK_A",
        "application_id": "APP-1",
    }


def test_same_request_id_blocks_new_attempt_while_in_flight(tmp_path):
    service = make_service(tmp_path, limit=10)
    metadata = _dispatch_metadata("req-active", attempt=0)

    first = service.reserve("req-active-attempt-0", metadata=metadata)
    assert first["allowed"] is True

    service.mark_in_flight("req-active-attempt-0")

    retry = service.reserve(
        "req-active-attempt-1",
        metadata=_dispatch_metadata("req-active", attempt=1),
    )

    assert retry["allowed"] is False
    assert retry["status"] == "REQUEST_ALREADY_ACTIVE_OR_SENT"


def test_released_request_allows_only_higher_attempt(tmp_path):
    service = make_service(tmp_path, limit=10)

    first = service.reserve(
        "req-retry-attempt-0",
        metadata=_dispatch_metadata("req-retry", attempt=0),
    )
    assert first["allowed"] is True

    service.release("req-retry-attempt-0")

    same_attempt = service.reserve(
        "req-retry-attempt-0-new-key",
        metadata=_dispatch_metadata("req-retry", attempt=0),
    )
    assert same_attempt["allowed"] is False
    assert same_attempt["status"] == "INVALID_RETRY_ATTEMPT"

    higher_attempt = service.reserve(
        "req-retry-attempt-1",
        metadata=_dispatch_metadata("req-retry", attempt=1),
    )
    assert higher_attempt["allowed"] is True


def test_consumed_request_cannot_be_reserved_again(tmp_path):
    now = [1000.0]
    service = make_service(
        tmp_path,
        limit=10,
        window=60,
        clock=lambda: now[0],
    )

    first = service.reserve(
        "req-consumed-attempt-0",
        metadata=_dispatch_metadata("req-consumed", attempt=0),
    )
    assert first["allowed"] is True

    service.mark_in_flight("req-consumed-attempt-0")
    service.mark_consumed("req-consumed-attempt-0")

    # Even after the rolling quota window, the same requestId
    # must not be sent again.
    now[0] += 61

    retry = service.reserve(
        "req-consumed-attempt-1",
        metadata=_dispatch_metadata("req-consumed", attempt=1),
    )

    assert retry["allowed"] is False
    assert retry["status"] == "REQUEST_ALREADY_ACTIVE_OR_SENT"


def test_concurrent_reservations_for_same_request_id_allow_only_one(tmp_path):
    worker_count = 16
    service = make_service(tmp_path, limit=20)
    barrier = Barrier(worker_count)

    def reserve(index):
        barrier.wait(timeout=15)
        return service.reserve(
            f"same-request-attempt-{index}",
            metadata=_dispatch_metadata("req-concurrent", attempt=0),
        )

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(reserve, range(worker_count)))

    allowed = [result for result in results if result["allowed"]]

    assert len(allowed) == 1
    assert service.get_usage()["used"] == 1
