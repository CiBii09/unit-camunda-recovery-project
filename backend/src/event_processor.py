
import tempfile
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from src.event_inbox_service import EventInboxService, EventInboxConflict
from src.event_validator import validate_event
from src.stale_check import check_staleness


class EventProcessor:
    """
    Event Intake processor backed by a durable Event Inbox.

    Processing flow:
    1. Validate event.
    2. Store event durably in SQLite Inbox.
    3. Claim the next contiguous application sequence.
    4. Verify authoritative application status.
    5. Check status freshness.
    6. Mark event PROCESSED or SAFE_HOLD.
    7. Automatically replay subsequent pending events.

    ACCEPTED means Event Intake accepted the event.
    It does NOT authorize SMS dispatch.
    """

    def __init__(
        self,
        status_provider=None,
        inbox_service=None,
        episode_evidence_service=None,
    ):
        self.status_provider = status_provider
        self.episode_evidence_service = episode_evidence_service

        # Production should inject a persistent Inbox.
        # Unit tests get an isolated temporary SQLite database.
        self._temporary_inbox_dir = None

        if inbox_service is not None:
            self.inbox = inbox_service
        else:
            self._temporary_inbox_dir = tempfile.TemporaryDirectory(
                prefix="event-inbox-"
            )
            db_path = Path(self._temporary_inbox_dir.name) / "event_inbox.db"
            self.inbox = EventInboxService(db_path=db_path)

        # Recover abandoned PROCESSING records after a previous crash.
        self.inbox.recover_stale_processing(lease_seconds=60)

        self._event_locks = {}
        self._event_locks_guard = Lock()

        self._application_locks = {}
        self._application_locks_guard = Lock()

    @contextmanager
    def _event_lock(self, event_id):
        """Serialize processing for the same event ID."""
        with self._event_locks_guard:
            entry = self._event_locks.get(event_id)

            if entry is None:
                lock = Lock()
                users = 0
            else:
                lock, users = entry

            self._event_locks[event_id] = (lock, users + 1)

        lock.acquire()

        try:
            yield
        finally:
            lock.release()

            with self._event_locks_guard:
                current_lock, users = self._event_locks[event_id]

                if users == 1:
                    del self._event_locks[event_id]
                else:
                    self._event_locks[event_id] = (
                        current_lock,
                        users - 1,
                    )

    @contextmanager
    def _application_lock(self, event):
        """
        Serialize events belonging to the same application.
        Different applications can process concurrently.
        """
        application_key = (
            event["bank"],
            event["applicant_key"],
            event["application_id"],
        )

        with self._application_locks_guard:
            entry = self._application_locks.get(application_key)

            if entry is None:
                lock = Lock()
                users = 0
            else:
                lock, users = entry

            self._application_locks[application_key] = (
                lock,
                users + 1,
            )

        lock.acquire()

        try:
            yield
        finally:
            lock.release()

            with self._application_locks_guard:
                current_lock, users = self._application_locks[
                    application_key
                ]

                if users == 1:
                    del self._application_locks[application_key]
                else:
                    self._application_locks[application_key] = (
                        current_lock,
                        users - 1,
                    )

    def _sequence_result(self, event):
        progress = self.inbox.get_application_progress(
            bank=event["bank"],
            applicant_key=event["applicant_key"],
            application_id=event["application_id"],
        )

        event_state = next(
            (
                item["state"]
                for item in progress["events"]
                if item["event_id"] == event["event_id"]
            ),
            None,
        )

        pending_gap = event_state == "PENDING_GAP"

        return {
            "status": "GAP_DETECTED" if pending_gap else "IN_SEQUENCE",
            "safe_hold": pending_gap,
            "contiguous_sequence": progress["contiguous_sequence"],
            "highest_received_sequence": progress[
                "highest_received_sequence"
            ],
            "missing_sequences": progress["missing_sequences"],
            "event_state": event_state,
        }

    def _pending_gap_result(self, event, validation):
        sequence_result = self._sequence_result(event)

        return {
            "status": "SAFE_HOLD",
            "safe_hold": True,
            "pending_gap": True,
            "reason": "Event is waiting for missing application sequence",
            "validation": validation,
            "sequence": sequence_result,
            "staleness": None,
            "application_status": None,
            "replayed_events": [],
        }

    def process_event(
        self,
        event,
        status_time=None,
        now=None,
        max_age_seconds=60,
    ):
        validation = validate_event(event)

        if not validation["valid"]:
            return {
                "status": "REJECTED",
                "safe_hold": True,
                "reason": "Event validation failed",
                "validation": validation,
                "sequence": None,
                "staleness": None,
                "application_status": None,
                "replayed_events": [],
            }

        with self._event_lock(event["event_id"]):
            with self._application_lock(event):
                return self._process_with_inbox(
                    event=event,
                    validation=validation,
                    status_time=status_time,
                    now=now,
                    max_age_seconds=max_age_seconds,
                )

    def _process_with_inbox(
        self,
        event,
        validation,
        status_time=None,
        now=None,
        max_age_seconds=60,
    ):
        try:
            stored = self.inbox.store_event(event)
        except EventInboxConflict as exc:
            return {
                "status": "REJECTED",
                "safe_hold": True,
                "reason": str(exc),
                "validation": validation,
                "sequence": None,
                "staleness": None,
                "application_status": None,
                "replayed_events": [],
            }

        record = stored["record"]
        state = record["state"]

        if state in ("PROCESSED", "PROCESSING"):
            return {
                "status": "DUPLICATE",
                "safe_hold": False,
                "reason": "Event has already been processed or claimed",
                "validation": validation,
                "sequence": self._sequence_result(event),
                "staleness": None,
                "application_status": None,
                "replayed_events": [],
            }

        # SAFE_HOLD events are retried when explicitly submitted again,
        # such as through the Help Queue RETRY action.
        if state == "SAFE_HOLD":
            self.inbox.retry_safe_hold(event["event_id"])

        requested_result = None
        replayed_events = []

        while True:
            claimed = self.inbox.claim_next_ready(
                bank=event["bank"],
                applicant_key=event["applicant_key"],
                application_id=event["application_id"],
            )

            if claimed is None:
                break

            claimed_event = claimed["event"]
            claimed_validation = validate_event(claimed_event)

            result = self._process_validated_event(
                event=claimed_event,
                validation=claimed_validation,
                status_time=status_time,
                now=now,
                max_age_seconds=max_age_seconds,
            )

            if result["status"] == "ACCEPTED":
                if self.episode_evidence_service is not None:
                    try:
                        self.episode_evidence_service.record_event(
                            claimed_event,
                            result,
                        )
                    except Exception as exc:
                        result = {
                            **result,
                            "status": "SAFE_HOLD",
                            "safe_hold": True,
                            "reason": "DOMAIN_EVIDENCE_PERSISTENCE_FAILED",
                            "persistence_error": str(exc),
                        }

                if result["status"] == "ACCEPTED":
                    self.inbox.mark_processed(claimed_event["event_id"])
                else:
                    self.inbox.mark_safe_hold(
                        claimed_event["event_id"],
                        reason=result.get("reason"),
                    )
            else:
                self.inbox.mark_safe_hold(
                    claimed_event["event_id"],
                    reason=result.get("reason"),
                )

            result["sequence"] = self._sequence_result(claimed_event)

            if result["status"] == "SAFE_HOLD":
                result["pending_gap"] = False

            if claimed_event["event_id"] == event["event_id"]:
                requested_result = result
            else:
                replayed_events.append({
                    "event": claimed_event,
                    "result": result,
                })

            # A SAFE_HOLD blocks later events for this application.
            if result["status"] != "ACCEPTED":
                break

        if requested_result is None:
            current_record = self.inbox.get_event(event["event_id"])

            if current_record and current_record["state"] == "PENDING_GAP":
                return self._pending_gap_result(event, validation)

            if current_record and current_record["state"] == "PROCESSED":
                requested_result = {
                    "status": "DUPLICATE",
                    "safe_hold": False,
                    "reason": "Event has already been processed",
                    "validation": validation,
                    "sequence": self._sequence_result(event),
                    "staleness": None,
                    "application_status": None,
                }
            elif current_record and current_record["state"] == "SAFE_HOLD":
                requested_result = {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "pending_gap": False,
                    "reason": current_record.get("last_error"),
                    "validation": validation,
                    "sequence": self._sequence_result(event),
                    "staleness": None,
                    "application_status": None,
                }
            else:
                return self._pending_gap_result(event, validation)

        requested_result["replayed_events"] = replayed_events
        return requested_result

    def _process_validated_event(
        self,
        event,
        validation,
        status_time=None,
        now=None,
        max_age_seconds=60,
    ):
        application_status = None
        is_rejection = event.get("event_type") == "APPLICATION_REJECTED"

        if is_rejection:
            if self.status_provider is None:
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": "Application status provider unavailable",
                    "validation": validation,
                    "sequence": None,
                    "staleness": None,
                    "application_status": None,
                }

            # Recover safely if status was committed but Inbox was not.
            try:
                if self.status_provider.is_event_applied(event):
                    return {
                        "status": "ACCEPTED",
                        "safe_hold": False,
                        "reason": "Rejection event was already applied",
                        "validation": validation,
                        "sequence": None,
                        "staleness": None,
                        "application_status": None,
                    }
            except Exception:
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": "Unable to verify rejection event ledger",
                    "validation": validation,
                    "sequence": None,
                    "staleness": None,
                    "application_status": None,
                }

        # Retrieve authoritative application status.
        if self.status_provider is not None:
            try:
                application_status = self.status_provider.check_status(
                    bank=event["bank"],
                    applicant_key=event["applicant_key"],
                    application_id=event["application_id"],
                    now=now,
                    max_age_seconds=max_age_seconds,
                )
            except Exception:
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": "Application status provider unavailable",
                    "validation": validation,
                    "sequence": None,
                    "staleness": None,
                    "application_status": None,
                }

            if (
                not isinstance(application_status, dict)
                or application_status.get("safe_hold") is True
                or application_status.get("available") is not True
            ):
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": (
                        application_status.get(
                            "reason",
                            "Application status unavailable",
                        )
                        if isinstance(application_status, dict)
                        else "Invalid application status response"
                    ),
                    "validation": validation,
                    "sequence": None,
                    "staleness": None,
                    "application_status": application_status,
                }

            record = application_status.get("record")

            if not isinstance(record, dict):
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": "Application status record is missing",
                    "validation": validation,
                    "sequence": None,
                    "staleness": None,
                    "application_status": application_status,
                }

            status_time = record.get("updated_at")

        staleness_result = check_staleness(
            status_time,
            now=now,
            max_age_seconds=max_age_seconds,
        )

        if staleness_result["safe_hold"]:
            return {
                "status": "SAFE_HOLD",
                "safe_hold": True,
                "reason": staleness_result["reason"],
                "validation": validation,
                "sequence": None,
                "staleness": staleness_result,
                "application_status": application_status,
            }

        if is_rejection:
            try:
                ledger_result = self.status_provider.apply_rejected_event(event)
            except Exception:
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": "Failed to apply rejection event",
                    "validation": validation,
                    "sequence": None,
                    "staleness": staleness_result,
                    "application_status": application_status,
                }

            outcome = (
                ledger_result.get("outcome")
                if isinstance(ledger_result, dict)
                else None
            )

            if outcome not in ("APPLIED", "DUPLICATE"):
                return {
                    "status": "SAFE_HOLD",
                    "safe_hold": True,
                    "reason": (
                        ledger_result.get("reason", "Rejection transition not allowed")
                        if isinstance(ledger_result, dict)
                        else "Invalid rejection ledger response"
                    ),
                    "validation": validation,
                    "sequence": None,
                    "staleness": staleness_result,
                    "application_status": application_status,
                }

            return {
                "status": "ACCEPTED",
                "safe_hold": False,
                "reason": "Application rejection event applied",
                "validation": validation,
                "sequence": None,
                "staleness": staleness_result,
                "application_status": application_status,
                "ledger": ledger_result,
            }

        return {
            "status": "ACCEPTED",
            "safe_hold": False,
            "reason": "Event passed all processing checks",
            "validation": validation,
            "sequence": None,
            "staleness": staleness_result,
            "application_status": application_status,
        }

    def total_processed(self):
        return self.inbox.count_by_state("PROCESSED")
