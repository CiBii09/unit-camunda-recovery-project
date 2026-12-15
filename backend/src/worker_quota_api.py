import hmac
import os
from datetime import datetime, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from src.global_quota_service import (
    GlobalQuotaService,
    QuotaConfigurationError,
    QuotaReservationError,
)

router = APIRouter(prefix="/api/v1/worker/quota", tags=["worker-quota"])

TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")
DISPATCH_START = time(9, 0)
DISPATCH_END = time(18, 0)


class ReserveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reservation_key: str = Field(
        min_length=1,
        max_length=200,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )
    request_id: str = Field(min_length=1, max_length=200)
    attempt: int = Field(ge=0)
    bank: str = Field(min_length=1, max_length=100)
    application_id: str = Field(min_length=1, max_length=200)


def _authorize_worker(api_key: str | None):
    expected = os.getenv("WORKER_INTERNAL_API_KEY")

    if not expected or len(expected.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=503,
            detail="Worker API authentication is not configured",
        )

    if not api_key or not hmac.compare_digest(api_key, expected):
        raise HTTPException(
            status_code=401,
            detail="Worker authentication failed",
        )


def _get_service():
    try:
        return GlobalQuotaService.from_env()
    except (QuotaConfigurationError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Global SMS quota is not configured",
        ) from exc


def _check_dispatch_window():
    now = datetime.now(TIMEZONE).time().replace(tzinfo=None)

    if not (DISPATCH_START <= now < DISPATCH_END):
        raise HTTPException(
            status_code=423,
            detail="SMS dispatch is outside the allowed 09:00-18:00 window",
        )


def _transition(reservation_key: str, target: str, operation_name: str):
    service = _get_service()
    current = service.get_reservation(reservation_key)

    if current is None:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if current["status"] == target:
        return current

    operation = getattr(service, operation_name)

    try:
        return operation(reservation_key)
    except QuotaReservationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/reserve")
def reserve_quota(
    request: ReserveRequest,
    x_worker_api_key: str | None = Header(default=None),
):
    _authorize_worker(x_worker_api_key)
    _check_dispatch_window()

    service = _get_service()

    metadata = {
        "request_id": request.request_id,
        "attempt": request.attempt,
        "bank": request.bank,
        "application_id": request.application_id,
    }

    try:
        result = service.reserve(
            request.reservation_key,
            metadata=metadata,
        )
    except QuotaReservationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    # A reservation key must never identify a different send attempt.
    if result.get("metadata") != metadata:
        raise HTTPException(
            status_code=409,
            detail="Reservation key is already used by a different request or attempt",
        )

    if not result.get("allowed"):
        return result

    return {
        "allowed": True,
        "status": result["status"],
        "reservation_key": request.reservation_key,
        "created": result.get("created", False),
        "expires_at": result.get("expires_at"),
    }


@router.post("/{reservation_key}/in-flight")
def mark_in_flight(
    reservation_key: str,
    x_worker_api_key: str | None = Header(default=None),
):
    _authorize_worker(x_worker_api_key)
    _check_dispatch_window()

    return _transition(
        reservation_key,
        GlobalQuotaService.IN_FLIGHT,
        "mark_in_flight",
    )


@router.post("/{reservation_key}/consumed")
def mark_consumed(
    reservation_key: str,
    x_worker_api_key: str | None = Header(default=None),
):
    _authorize_worker(x_worker_api_key)

    return _transition(
        reservation_key,
        GlobalQuotaService.CONSUMED,
        "mark_consumed",
    )


@router.post("/{reservation_key}/reconciliation")
def require_reconciliation(
    reservation_key: str,
    x_worker_api_key: str | None = Header(default=None),
):
    _authorize_worker(x_worker_api_key)

    return _transition(
        reservation_key,
        GlobalQuotaService.RECONCILIATION_REQUIRED,
        "require_reconciliation",
    )


@router.post("/{reservation_key}/confirm-not-sent")
def confirm_not_sent(
    reservation_key: str,
    x_worker_api_key: str | None = Header(default=None),
):
    _authorize_worker(x_worker_api_key)

    service = _get_service()
    current = service.get_reservation(reservation_key)

    if current is None:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if current["status"] == GlobalQuotaService.RELEASED:
        return current

    try:
        return service.confirm_not_sent(reservation_key)
    except QuotaReservationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{reservation_key}/release")
def release_reservation(
    reservation_key: str,
    x_worker_api_key: str | None = Header(default=None),
):
    _authorize_worker(x_worker_api_key)

    service = _get_service()
    current = service.get_reservation(reservation_key)

    if current is None:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if current["status"] == GlobalQuotaService.RELEASED:
        return current

    try:
        return service.release(reservation_key)
    except QuotaReservationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc