import os
import secrets
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from src.application_status import ApplicationStatusProvider
from src.dashboard_metrics_service import DashboardMetricsService
from src.event_processor import EventProcessor
from src.experiment_service import ExperimentService
from src.help_queue_service import HelpQueueService
from src.safety_control_service import SafetyControlService
from src.sms_payload_service import SmsPayloadService, SmsPayloadUnavailable


app = FastAPI(
    title="UNIT Camunda Recovery - Event Intake API",
    description="API for receiving events and checking experiment eligibility.",
    version="1.2.0",
)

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
    allow_headers=["Content-Type", "Authorization"],
)

# Mock provider for local development and testing.
# This is NOT a real bank integration.
application_status_provider = ApplicationStatusProvider()

event_processor = EventProcessor(
    status_provider=application_status_provider
)

# Persistent Sprint 3 services.
help_queue_service = HelpQueueService()
dashboard_metrics_service = DashboardMetricsService()
safety_control_service = SafetyControlService(
    os.getenv("SAFETY_CONTROLS_DB_PATH")
)
sms_payload_service = SmsPayloadService()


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


@app.post("/api/v1/camunda/sms-payload")
def get_camunda_sms_payload(
    request: CamundaSmsPayloadRequest,
    response: Response,
    authorization: str | None = Header(default=None),
):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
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
        raise HTTPException(status_code=503, detail=str(exc)) from exc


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


@app.post("/events")
def receive_event(event: dict):
    """
    Receive and process an application event.

    Current application status must be available and fresh.
    Missing or unavailable status results in SAFE_HOLD.
    """
    result = event_processor.process_event(event=event)

    # Record event processing metrics.
    dashboard_metrics_service.record_event_result(result)

    # SAFE_HOLD events are added to the staff intervention queue.
    if result.get("status") == "SAFE_HOLD":
        help_queue_service.create_task(event, result)

    return result


@app.get("/api/metrics")
def get_dashboard_metrics():
    """Return aggregated metrics for the frontend Dashboard."""
    return dashboard_metrics_service.get_metrics()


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
        if original_event.get("event_type") == "CAMUNDA_WORKER_FAILURE":
            raise ValueError(
                "Camunda worker failures must be retried by starting a new process "
                "after staff review"
            )
        retry_result = event_processor.process_event(
            event=original_event
        )

        dashboard_metrics_service.record_event_result(
            retry_result
        )

        return retry_result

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
