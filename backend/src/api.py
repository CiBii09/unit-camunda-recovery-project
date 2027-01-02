import json
import os
import secrets
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from src.bank_webhook_auth import (
    WebhookAuthenticationError,
    WebhookConfigurationError,
    verify_bank_signature,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from src.application_status import ApplicationStatusProvider
from src.camunda_delivery_status_service import (
    CamundaDeliveryStatusService,
    ReceiptNotFoundError,
)
from src.camunda_stop_publisher import CamundaStopPublishError, CamundaStopPublisher
from src.dashboard_metrics_service import DashboardMetricsService
from src.event_processor import EventProcessor
from src.episode_evidence_service import EpisodeEvidenceService
from src.event_inbox_service import EventInboxService
from src.experiment_service import ExperimentService
from src.help_queue_service import HelpQueueService
from src.safety_control_service import SafetyControlService
from src.sms_payload_service import SmsPayloadService, SmsPayloadUnavailable
from src.worker_quota_api import router as worker_quota_router


app = FastAPI(
    title="UNIT Camunda Recovery - Event Intake API",
    description="API for receiving events and checking experiment eligibility.",
    version="1.2.0",
)

app.include_router(worker_quota_router)

# CORS: allow the React frontend to call this backend.
frontend_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Bank-Signature", "X-Bank-Timestamp"],
)

# Persistent mock provider for local development and testing.
# This is NOT a real bank integration.
application_status_db_path = os.getenv(
    "APPLICATION_STATUS_DB_PATH",
    str(Path(__file__).resolve().parent.parent / "data" / "application_status.db"),
)

application_status_provider = ApplicationStatusProvider(
    db_path=application_status_db_path
)

event_inbox_service = EventInboxService()

domain_evidence_db_path = os.getenv(
    "DOMAIN_EVIDENCE_DB_PATH",
    str(Path(__file__).resolve().parent.parent / "data" / "domain_evidence.db"),
)

episode_evidence_service = EpisodeEvidenceService(
    db_path=domain_evidence_db_path
)

event_processor = EventProcessor(
    status_provider=application_status_provider,
    inbox_service=event_inbox_service,
    episode_evidence_service=episode_evidence_service,
)

# Persistent Sprint 3 services.
help_queue_service = HelpQueueService()
dashboard_metrics_service = DashboardMetricsService()
safety_control_service = SafetyControlService(
    os.getenv("SAFETY_CONTROLS_DB_PATH")
)
sms_payload_service = SmsPayloadService()
camunda_delivery_status_service = CamundaDeliveryStatusService(
    os.getenv("CAMUNDA_DELIVERY_STATUS_DB_PATH")
)
camunda_stop_publisher = CamundaStopPublisher()

_STOP_EVENT_TYPES = {
    "APPLICATION_BLOCKED",
    "APPLICATION_COMPLETED",
    "APPLICATION_EXPIRED",
    "APPLICATION_REJECTED",
    "APPLICATION_WITHDRAWN",
    "EVIDENCE_ACCEPTED",
    "STEP_SUBMITTED",
}


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class ExperimentAssignRequest(StrictRequest):
    bank: str = Field(min_length=1)
    applicant_key: str = Field(min_length=1)
    application_id: str = Field(min_length=1)


class ExperimentDispatchCheckRequest(StrictRequest):
    assignment_ref: str = Field(min_length=1)
    bank: str = Field(min_length=1)
    application_id: str = Field(min_length=1)


class ResolveTaskRequest(StrictRequest):
    action: Literal["RETRY", "CANCEL"]
    note: str = Field(default="", max_length=1000)


class CamundaDeadLetterRequest(StrictRequest):
    process_instance_key: int = Field(gt=0)
    job_key: int = Field(gt=0)
    task_type: str = Field(min_length=1, max_length=128)
    retries_remaining: int = Field(ge=0)


class CamundaSmsPayloadRequest(StrictRequest):
    customer_ref_id: str = Field(alias="customerRefId", min_length=1)
    application_id: str = Field(alias="applicationId", min_length=1)


class CamundaDeliveryStatusRequest(StrictRequest):
    idempotency_key: str = Field(alias="idempotencyKey", min_length=1, max_length=255)
    process_instance_key: int = Field(alias="processInstanceKey", gt=0)
    application_id: str = Field(alias="applicationId", min_length=1, max_length=255)
    attempt_number: int = Field(alias="attemptNumber", ge=0)
    status: Literal["SENT", "FAILED", "SAFE_HOLD", "SUPPRESSED", "DEAD_LETTER"]
    block_reason: str | None = Field(default=None, alias="blockReason", max_length=256)
    gateway_status: str | None = Field(default=None, alias="gatewayStatus", max_length=128)
    gateway_message_id: str | None = Field(
        default=None, alias="gatewayMessageId", max_length=255
    )
    delivery_status: str | None = Field(default=None, alias="deliveryStatus", max_length=128)
    sent_at: str | None = Field(default=None, alias="sentAt", max_length=64)


class CamundaDeliveryReceiptRequest(StrictRequest):
    idempotency_key: str = Field(alias="idempotencyKey", min_length=1, max_length=255)
    process_instance_key: int = Field(alias="processInstanceKey", gt=0)
    attempt_number: int = Field(alias="attemptNumber", ge=0)
    delivery_status: Literal["SENT", "FAILED", "DELIVERED", "OPT_OUT"] = Field(
        alias="deliveryStatus"
    )
    gateway_message_id: str | None = Field(
        default=None, alias="gatewayMessageId", max_length=255
    )


class CamundaProcessStatusRequest(StrictRequest):
    process_instance_key: int = Field(alias="processInstanceKey", gt=0)
    application_id: str = Field(alias="applicationId", min_length=1, max_length=255)
    process_status: Literal["STOPPED"] = Field(alias="processStatus")
    stop_event_id: str = Field(alias="stopEventId", min_length=1, max_length=255)


class KillSwitchRequest(StrictRequest):
    enabled: bool
    reason: str = Field(min_length=1, max_length=1000)
    operator_id: str = Field(alias="operatorId", min_length=1, max_length=128)


class QueuePauseRequest(StrictRequest):
    paused: bool
    reason: str = Field(min_length=1, max_length=1000)
    operator_id: str = Field(alias="operatorId", min_length=1, max_length=128)


@app.get("/api/v1/safety/status")
def get_safety_status():
    return safety_control_service.get_status()


def _worker_authorized(authorization):
    expected_token = os.getenv("WORKER_API_TOKEN", "")
    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="Camunda worker API authentication is not configured",
        )
    if not isinstance(authorization, str) or not secrets.compare_digest(
        authorization, f"Bearer {expected_token}"
    ):
        raise HTTPException(status_code=401, detail="Invalid worker credentials")


@app.post("/api/v1/camunda/sms-payload")
def get_camunda_sms_payload(
    request: CamundaSmsPayloadRequest,
    response: Response,
    authorization: str | None = Header(default=None),
):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    _worker_authorized(authorization)

    try:
        payload = sms_payload_service.get_payload(
            customer_ref_id=request.customer_ref_id,
            application_id=request.application_id,
        )
        return {
            "phoneNumber": payload["phoneNumber"],
            "messageContent": payload["messageContent"],
        }
    except SmsPayloadUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="SMS delivery data is unavailable",
        ) from exc


@app.post("/api/v1/safety/kill-switch")
def set_kill_switch(request: KillSwitchRequest):
    return safety_control_service.set_kill_switch(
        enabled=request.enabled,
        reason=request.reason,
        operator_id=request.operator_id,
    )


@app.post("/api/v1/safety/queue-pause")
def set_queue_pause(request: QueuePauseRequest):
    return safety_control_service.set_queue_paused(
        paused=request.paused,
        reason=request.reason,
        operator_id=request.operator_id,
    )


@app.get("/api/v1/safety/audit-logs")
def get_safety_audit_logs():
    return safety_control_service.get_audit_logs()


def get_experiment_service():
    """
    Create the experiment service using configured environment settings.

    No default secret is generated. Missing configuration fails closed.
    """
    secret = os.getenv("HOLDOUT_SECRET")

    if not secret or len(secret.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=503,
            detail="Experiment service is not configured",
        )

    configured_db_path = os.getenv("EXPERIMENT_DB_PATH")

    if configured_db_path:
        db_path = Path(configured_db_path)
    else:
        db_path = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "experiment.db"
        )

    try:
        return ExperimentService(
            status_provider=application_status_provider,
            db_path=db_path,
            secret=secret,
        )
    except (TypeError, ValueError, OSError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Experiment service configuration is invalid",
        ) from exc


@app.get("/health")
def health_check():
    """Check whether the Backend API is running."""
    return {
        "status": "healthy",
        "service": "UNIT Camunda Recovery Event Intake API",
    }


def _record_event_and_replays(event, result):
    """
    Record metrics and create Help Queue tasks for the event
    and every event automatically replayed by EventProcessor. Stop messages
    are sent only after the backend has accepted the corresponding event.
    """
    stop_events = [(event, result)]
    dashboard_metrics_service.record_event_result(result)

    if (
        result.get("status") == "SAFE_HOLD"
        and not result.get("pending_gap", False)
    ):
        help_queue_service.create_task(event, result)

    replayed_events = result.get("replayed_events", [])

    if isinstance(replayed_events, list):
        for replayed in replayed_events:
            if not isinstance(replayed, dict):
                continue

            replayed_event = replayed.get("event")
            replayed_result = replayed.get("result")

            if not isinstance(replayed_event, dict):
                continue

            if not isinstance(replayed_result, dict):
                continue

            stop_events.append((replayed_event, replayed_result))
            dashboard_metrics_service.record_event_result(
                replayed_result
            )

            if (
                replayed_result.get("status") == "SAFE_HOLD"
                and not replayed_result.get("pending_gap", False)
            ):
                help_queue_service.create_task(
                    replayed_event,
                    replayed_result,
                )

    publish_error = None
    for stop_event, stop_result in stop_events:
        try:
            _publish_stop_if_accepted(stop_event, stop_result)
        except HTTPException as exc:
            publish_error = publish_error or exc
    if publish_error is not None:
        raise publish_error

    return result


def _publish_stop_if_accepted(event, result):
    if result.get("status") not in {"ACCEPTED", "DUPLICATE"}:
        return

    event_type = event.get("event_type")
    stop_reason = None
    if event_type in _STOP_EVENT_TYPES:
        stop_reason = event_type
    elif event_type == "CONTACT_PREFERENCE_UPDATED":
        preference = str(
            event.get("contact_preference")
            or event.get("preference")
            or event.get("sms_preference")
            or ""
        ).strip().upper()
        opted_out = (
            event.get("opt_out") is True
            or event.get("sms_opt_in") is False
            or event.get("allow_contact") is False
            or preference in {"OPT_OUT", "OPT-OUT", "DO_NOT_CONTACT", "NONE"}
        )
        if opted_out:
            stop_reason = "CONTACT_OPT_OUT"
            applicant_key = event.get("applicant_key") or event.get("applicantKey")
            if not isinstance(applicant_key, str) or not applicant_key.strip():
                raise HTTPException(
                    status_code=422,
                    detail="Opt-out event is missing applicant identity",
                )
            try:
                experiment_service = get_experiment_service()
                suppression_saved = experiment_service.add_opt_out(applicant_key)
            except Exception as exc:
                raise HTTPException(
                    status_code=503,
                    detail="Opt-out suppression could not be persisted",
                ) from exc
            if not suppression_saved:
                raise HTTPException(
                    status_code=503,
                    detail="Opt-out suppression could not be persisted",
                )

    if not stop_reason:
        return

    application_id = event.get("application_id") or event.get("applicationId")
    event_id = event.get("event_id") or event.get("eventId")
    try:
        camunda_stop_publisher.publish_stop(
            application_id=application_id,
            stop_event_id=event_id,
            stop_reason=stop_reason,
        )
    except CamundaStopPublishError as exc:
        raise HTTPException(
            status_code=503,
            detail="Accepted event could not be synchronized with Camunda",
        ) from exc


@app.post("/events")
async def receive_event(request: Request):
    """
    Authenticate and process an application event.

    HMAC is verified against the exact raw request body before JSON parsing.
    """
    raw_body = await request.body()

    timestamp = request.headers.get("X-Bank-Timestamp")
    signature = request.headers.get("X-Bank-Signature")

    try:
        verify_bank_signature(
            raw_body=raw_body,
            timestamp=timestamp,
            signature_header=signature,
        )
    except WebhookConfigurationError:
        raise HTTPException(
            status_code=503,
            detail="Bank webhook authentication is not configured",
        )
    except WebhookAuthenticationError:
        raise HTTPException(
            status_code=401,
            detail="Bank webhook authentication failed",
        )

    try:
        event = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON request body",
        )

    if not isinstance(event, dict):
        raise HTTPException(
            status_code=422,
            detail="Event body must be a JSON object",
        )

    result = event_processor.process_event(event=event)
    return _record_event_and_replays(event, result)

@app.get("/api/metrics")
def get_dashboard_metrics():
    """Return aggregated metrics for the frontend Dashboard."""
    return {
        **dashboard_metrics_service.get_metrics(),
        **camunda_delivery_status_service.get_summary(),
    }


@app.get("/api/v1/camunda/status")
def get_camunda_delivery_status(limit: int = 100):
    try:
        statuses = camunda_delivery_status_service.list_statuses(limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"count": len(statuses), "statuses": statuses}


@app.post("/api/v1/camunda/status")
def record_camunda_delivery_status(
    request: CamundaDeliveryStatusRequest,
    authorization: str | None = Header(default=None),
):
    _worker_authorized(authorization)
    try:
        saved = camunda_delivery_status_service.record_status(
            request.model_dump(by_alias=False)
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return saved


@app.post("/api/v1/camunda/receipt")
def record_camunda_delivery_receipt(
    request: CamundaDeliveryReceiptRequest,
    authorization: str | None = Header(default=None),
):
    expected_token = os.getenv("GATEWAY_WEBHOOK_TOKEN", "")
    if not expected_token:
        raise HTTPException(
            status_code=503,
            detail="Gateway webhook authentication is not configured",
        )
    if not isinstance(authorization, str) or not secrets.compare_digest(
        authorization, f"Bearer {expected_token}"
    ):
        raise HTTPException(status_code=401, detail="Invalid gateway credentials")
    try:
        saved = camunda_delivery_status_service.record_receipt(
            request.model_dump(by_alias=False)
        )
    except ValueError as exc:
        if isinstance(exc, ReceiptNotFoundError):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return saved


@app.get("/api/v1/camunda/process-status")
def get_camunda_process_status(limit: int = 100):
    try:
        statuses = camunda_delivery_status_service.list_process_statuses(limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"count": len(statuses), "statuses": statuses}


@app.post("/api/v1/camunda/process-status")
def record_camunda_process_status(
    request: CamundaProcessStatusRequest,
    authorization: str | None = Header(default=None),
):
    _worker_authorized(authorization)
    try:
        return camunda_delivery_status_service.record_process_status(
            request.model_dump(by_alias=False)
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/help-queue")
def get_help_queue(
    status: Literal["OPEN", "RESOLVED", "CANCELLED", "ALL"] = "OPEN",
):
    """Return staff intervention tasks without exposing applicant identity."""
    selected_status = None if status == "ALL" else status
    tasks = help_queue_service.list_tasks(status=selected_status)

    return {
        "count": len(tasks),
        "tasks": tasks,
    }


@app.post("/api/seed-demo")
def seed_demo_help_queue():
    """Create isolated, synthetic Help Queue records for frontend demonstrations."""
    demo_ids = {
        "DEMO-HELP-QUEUE-NORMAL-001",
        "DEMO-HELP-QUEUE-NORMAL-002",
        "DEMO-HELP-QUEUE-OPTOUT-001",
        "DEMO-HELP-QUEUE-STALE-001",
        "DEMO-HELP-QUEUE-WORKER-001",
    }

    existing = help_queue_service.list_tasks(status=None)

    # Seed demo records only when Help Queue is completely empty.
    if len(existing) > 0:
        return {
            "message": "Help Queue already contains records; demo seeding skipped.",
            "count": len(existing),
            "tasks": existing,
        }

    # Preserve existing real tasks.
    # Only block when a reserved demo event_id belongs to a non-demo task.
    for public_task in existing:
        internal = help_queue_service.get_task_internal(public_task["id"])

        if internal is None:
            raise HTTPException(
                status_code=409,
                detail="Unable to verify an existing Help Queue task.",
            )

        existing_event = internal["event"]
        existing_event_id = existing_event.get("event_id")

        if (
            existing_event_id in demo_ids
            and existing_event.get("demo") is not True
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Reserved demo event_id already belongs to a non-demo task: "
                    f"{existing_event_id}"
                ),
            )

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    stale_iso = (now - timedelta(seconds=120)).isoformat()

    definitions = [
        (
            "DEMO-HELP-QUEUE-NORMAL-001",
            "STEP_SUBMITTED",
            "Demo: recent applicant step submitted; staff can test Retry and Cancel.",
            {"event_time": now_iso, "ingestion_time": now_iso},
        ),
        (
            "DEMO-HELP-QUEUE-NORMAL-002",
            "STEP_SUBMITTED",
            "Demo: recent applicant action awaiting staff review; test Retry and Cancel.",
            {"event_time": now_iso, "ingestion_time": now_iso},
        ),
        (
            "DEMO-HELP-QUEUE-OPTOUT-001",
            "CONTACT_PREFERENCE_UPDATED",
            "OPT_OUT_ACTIVE: Demo applicant opted out; retry is prohibited.",
            {
                "event_time": now_iso,
                "ingestion_time": now_iso,
                "opt_out": True,
            },
        ),
        (
            "DEMO-HELP-QUEUE-STALE-001",
            "STEP_SUBMITTED",
            "STALE_DATA: Demo event is older than the allowed freshness window.",
            {"event_time": stale_iso, "ingestion_time": now_iso},
        ),
        (
            "DEMO-HELP-QUEUE-WORKER-001",
            "CAMUNDA_WORKER_FAILURE",
            "Demo worker failure: inspect worker logs before starting a new process.",
            {
                "event_time": now_iso,
                "ingestion_time": now_iso,
                "source": "CAMUNDA",
                "process_instance_key": "DEMO-PROCESS-INSTANCE",
                "job_key": "DEMO-JOB-001",
                "task_type": "demo-task",
                "retries_remaining": 0,
            },
        ),
    ]

    public_tasks = []
    for event_id, event_type, reason, extra in definitions:
        event = {
            "event_id": event_id,
            "event_type": event_type,
            "source": extra.get("source", "DEMO"),
            "bank": "DEMO_BANK",
            "applicant_key": "DEMO_APPLICANT",
            "application_id": "DEMO_APPLICATION",
            "schema_version": "1.0",
            "sequence": 1,
            "demo": True,
            **extra,
        }

        result = {
            "status": "SAFE_HOLD",
            "reason": reason,
            "data_updated_at": now_iso,
        }

        task_created_at = stale_iso if event_id == "DEMO-HELP-QUEUE-STALE-001" else now_iso
        task = help_queue_service.create_task(
            event,
            result,
            created_at=task_created_at,
        )
        public_tasks.append(task)

    return {
        "message": "Demo Help Queue records are ready.",
        "count": len(public_tasks),
        "tasks": public_tasks,
    }


@app.post("/api/camunda/dead-letter", status_code=201)
def create_camunda_dead_letter(request: CamundaDeadLetterRequest):
    """Persist an exhausted Camunda worker job as an operator-owned queue task."""
    event = {
        "event_id": f"camunda-job-{request.job_key}",
        "event_type": "CAMUNDA_WORKER_FAILURE",
        "source": "CAMUNDA",
        "process_instance_key": request.process_instance_key,
        "job_key": request.job_key,
        "task_type": request.task_type,
        "retries_remaining": request.retries_remaining,
    }
    result = {
        "status": "SAFE_HOLD",
        "reason": (
            f"Worker task {request.task_type} exhausted its retry policy "
            f"(job {request.job_key}, process {request.process_instance_key}). "
            "Review the worker logs before starting a new process."
        ),
    }
    task = help_queue_service.create_task(event, result)
    return {
        "id": task["id"],
        "opaqueRef": task["opaqueRef"],
        "status": task["status"],
    }


@app.post("/api/tasks/{task_id}/resolve")
def resolve_help_queue_task(
    task_id: str,
    request: ResolveTaskRequest,
):
    """
    Resolve a staff task.

    RETRY reprocesses the original event.
    CANCEL marks the task as cancelled.
    """

    def retry_handler(original_event):
        if original_event.get("demo") is True:
            raise ValueError(
                "Demo Help Queue tasks cannot be retried; use them only to verify the UI."
            )

        if original_event.get("event_type") == "CAMUNDA_WORKER_FAILURE":
            raise ValueError(
                "Camunda worker failures must be retried by starting a new process "
                "after staff review"
            )
        retry_result = event_processor.process_event(
            event=original_event
        )

        return _record_event_and_replays(
            original_event,
            retry_result,
        )

    try:
        result = help_queue_service.resolve_task(
            task_id=task_id,
            action=request.action,
            note=request.note,
            retry_handler=(
                retry_handler
                if request.action == "RETRY"
                else None
            ),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Help queue task not found",
        )

    return result


@app.post("/experiments/assign")
def assign_experiment(
    request: ExperimentAssignRequest,
    service: ExperimentService = Depends(get_experiment_service),
):
    """
    Assign an eligible applicant to the experiment.

    The API response exposes only an opaque assignment reference.
    Internal applicant identity and experiment arm are never returned.
    """
    result = service.assign_if_eligible(
        bank=request.bank,
        applicant_key=request.applicant_key,
        application_id=request.application_id,
    )

    response = {
        "status": result.get("status", "SAFE_HOLD"),
        "assigned": bool(result.get("assigned", False)),
        "reason": result.get("reason", "Assignment result unavailable"),
    }

    if result.get("application_status") is not None:
        response["application_status"] = result["application_status"]

    if response["assigned"]:
        assignment = result.get("assignment") or {}
        assignment_ref = assignment.get("assignment_ref")

        if not isinstance(assignment_ref, str) or not assignment_ref.strip():
            return {
                "status": "SAFE_HOLD",
                "assigned": False,
                "reason": "Assignment reference unavailable",
            }

        response["assignment_ref"] = assignment_ref

    return response


@app.post("/experiments/dispatch-check")
def experiment_dispatch_check(
    request: ExperimentDispatchCheckRequest,
    service: ExperimentService = Depends(get_experiment_service),
):
    """
    Re-check experiment and suppression gates before each SMS dispatch.

    Camunda sends only assignment_ref, bank and application_id.
    """
    result = service.check_before_dispatch_by_ref(
        assignment_ref=request.assignment_ref,
        bank=request.bank,
        application_id=request.application_id,
    )

    response = {
        "allowed_for_next_gates": bool(
            result.get("allowed_for_next_gates", False)
        ),
        "reason": result.get("reason", "BLOCK_EXPERIMENT_GATE_ERROR"),
    }

    if result.get("application_status") is not None:
        response["application_status"] = result["application_status"]

    return response
