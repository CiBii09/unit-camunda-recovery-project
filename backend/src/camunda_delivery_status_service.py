import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path


DELIVERY_STATUSES = {
    "SENT",
    "FAILED",
    "SAFE_HOLD",
    "SUPPRESSED",
    "DEAD_LETTER",
}
DELIVERY_RECEIPT_PRIORITIES = {
    "SENT": 1,
    "FAILED": 2,
    "DELIVERED": 3,
    "OPT_OUT": 3,
}


class ReceiptNotFoundError(ValueError):
    pass


class CamundaDeliveryStatusService:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = (
                Path(__file__).resolve().parents[1]
                / "data"
                / "camunda_delivery_status.db"
            )

        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize_database(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS camunda_delivery_status (
                    idempotency_key TEXT PRIMARY KEY,
                    process_instance_key INTEGER NOT NULL,
                    application_id TEXT NOT NULL,
                    attempt_number INTEGER NOT NULL CHECK (attempt_number >= 0),
                    status TEXT NOT NULL CHECK (
                        status IN ('SENT', 'FAILED', 'SAFE_HOLD', 'SUPPRESSED', 'DEAD_LETTER')
                    ),
                    block_reason TEXT,
                    gateway_status TEXT,
                    gateway_message_id TEXT,
                    delivery_status TEXT,
                    sent_at TEXT,
                    updated_at TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_camunda_delivery_updated
                ON camunda_delivery_status(updated_at DESC)
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS camunda_application_refs (
                    application_id TEXT PRIMARY KEY,
                    opaque_ref TEXT NOT NULL UNIQUE
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS camunda_process_status (
                    process_instance_key INTEGER PRIMARY KEY,
                    application_id TEXT NOT NULL,
                    process_status TEXT NOT NULL CHECK (process_status = 'STOPPED'),
                    stop_event_id TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            existing_applications = connection.execute("""
                SELECT DISTINCT status.application_id
                FROM camunda_delivery_status AS status
                LEFT JOIN camunda_application_refs AS refs
                    ON refs.application_id = status.application_id
                WHERE refs.application_id IS NULL
            """).fetchall()
            for row in existing_applications:
                connection.execute("""
                    INSERT OR IGNORE INTO camunda_application_refs (
                        application_id, opaque_ref
                    )
                    VALUES (?, ?)
                """, (row["application_id"], f"REF-{uuid.uuid4().hex.upper()}"))

    def record_status(self, report):
        if not isinstance(report, dict):
            raise ValueError("report must be a dictionary")

        idempotency_key = report.get("idempotency_key")
        application_id = report.get("application_id")
        status = report.get("status")
        process_instance_key = report.get("process_instance_key")
        attempt_number = report.get("attempt_number")

        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key is required")
        if not isinstance(application_id, str) or not application_id.strip():
            raise ValueError("application_id is required")
        if status not in DELIVERY_STATUSES:
            raise ValueError("status is not a supported Camunda delivery status")
        if not isinstance(process_instance_key, int) or process_instance_key <= 0:
            raise ValueError("process_instance_key must be positive")
        if not isinstance(attempt_number, int) or attempt_number < 0:
            raise ValueError("attempt_number must be non-negative")
        if idempotency_key != (
            f"{process_instance_key}:dispatch-sms-task:{attempt_number}"
        ):
            raise ValueError("idempotency_key does not match the dispatch identity")
        delivery_status = report.get("delivery_status")
        if delivery_status is not None and delivery_status not in DELIVERY_RECEIPT_PRIORITIES:
            raise ValueError("delivery_status is not a supported gateway receipt status")

        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                """
                SELECT delivery_status
                FROM camunda_delivery_status
                WHERE idempotency_key = ?
                """,
                (idempotency_key,),
            ).fetchone()
            if (
                existing is not None
                and existing["delivery_status"] in DELIVERY_RECEIPT_PRIORITIES
                and delivery_status in DELIVERY_RECEIPT_PRIORITIES
                and DELIVERY_RECEIPT_PRIORITIES[delivery_status]
                < DELIVERY_RECEIPT_PRIORITIES[existing["delivery_status"]]
            ):
                delivery_status = None

            connection.execute("""
                INSERT OR IGNORE INTO camunda_application_refs (
                    application_id, opaque_ref
                )
                VALUES (?, ?)
            """, (application_id, f"REF-{uuid.uuid4().hex.upper()}"))
            connection.execute(
                """
                INSERT INTO camunda_delivery_status (
                    idempotency_key, process_instance_key, application_id,
                    attempt_number, status, block_reason, gateway_status,
                    gateway_message_id, delivery_status, sent_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(idempotency_key) DO UPDATE SET
                    process_instance_key = excluded.process_instance_key,
                    application_id = excluded.application_id,
                    attempt_number = excluded.attempt_number,
                    status = CASE
                        WHEN camunda_delivery_status.status IN
                            ('SENT', 'SAFE_HOLD', 'SUPPRESSED', 'DEAD_LETTER')
                            AND excluded.status = 'FAILED'
                        THEN camunda_delivery_status.status
                        ELSE excluded.status
                    END,
                    block_reason = CASE
                        WHEN camunda_delivery_status.status IN
                            ('SENT', 'SAFE_HOLD', 'SUPPRESSED', 'DEAD_LETTER')
                            AND excluded.status = 'FAILED'
                        THEN camunda_delivery_status.block_reason
                        WHEN excluded.status IN ('SENT', 'SUPPRESSED')
                        THEN excluded.block_reason
                        ELSE COALESCE(excluded.block_reason,
                                      camunda_delivery_status.block_reason)
                    END,
                    gateway_status = COALESCE(excluded.gateway_status,
                                              camunda_delivery_status.gateway_status),
                    gateway_message_id = COALESCE(excluded.gateway_message_id,
                                                  camunda_delivery_status.gateway_message_id),
                    delivery_status = COALESCE(excluded.delivery_status,
                                               camunda_delivery_status.delivery_status),
                    sent_at = COALESCE(excluded.sent_at,
                                       camunda_delivery_status.sent_at),
                    updated_at = excluded.updated_at
                """,
                (
                    idempotency_key,
                    process_instance_key,
                    application_id,
                    attempt_number,
                    status,
                    report.get("block_reason"),
                    report.get("gateway_status"),
                    report.get("gateway_message_id"),
                    delivery_status,
                    report.get("sent_at"),
                    now,
                ),
            )
            row = connection.execute(
                """
                SELECT status.*, refs.opaque_ref
                FROM camunda_delivery_status AS status
                JOIN camunda_application_refs AS refs
                    ON refs.application_id = status.application_id
                WHERE status.idempotency_key = ?
                """,
                (idempotency_key,),
            ).fetchone()

        return self._public_status(row)

    def record_receipt(self, receipt):
        if not isinstance(receipt, dict):
            raise ValueError("receipt must be a dictionary")

        idempotency_key = receipt.get("idempotency_key")
        process_instance_key = receipt.get("process_instance_key")
        attempt_number = receipt.get("attempt_number")
        delivery_status = receipt.get("delivery_status")
        gateway_message_id = receipt.get("gateway_message_id")

        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key is required")
        if not isinstance(process_instance_key, int) or process_instance_key <= 0:
            raise ValueError("process_instance_key must be positive")
        if not isinstance(attempt_number, int) or attempt_number < 0:
            raise ValueError("attempt_number must be non-negative")
        if idempotency_key != (
            f"{process_instance_key}:dispatch-sms-task:{attempt_number}"
        ):
            raise ValueError("idempotency_key does not match the dispatch identity")
        if delivery_status not in DELIVERY_RECEIPT_PRIORITIES:
            raise ValueError("delivery_status is not a supported gateway receipt status")
        if gateway_message_id is not None and (
            not isinstance(gateway_message_id, str) or not gateway_message_id.strip()
        ):
            raise ValueError("gateway_message_id must be a non-empty string")

        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT status.*, refs.opaque_ref
                FROM camunda_delivery_status AS status
                JOIN camunda_application_refs AS refs
                    ON refs.application_id = status.application_id
                WHERE status.idempotency_key = ?
                """,
                (idempotency_key,),
            ).fetchone()
            if row is None:
                raise ReceiptNotFoundError(
                    "No dispatch status exists for this receipt identity"
                )
            if (
                row["process_instance_key"] != process_instance_key
                or row["attempt_number"] != attempt_number
            ):
                raise ValueError("receipt identity does not match the dispatch status")
            if (
                row["gateway_message_id"] is not None
                and gateway_message_id is not None
                and row["gateway_message_id"] != gateway_message_id
            ):
                raise ValueError("receipt gateway_message_id does not match the dispatch")

            current_status = row["delivery_status"]
            current_priority = DELIVERY_RECEIPT_PRIORITIES.get(current_status, 0)
            incoming_priority = DELIVERY_RECEIPT_PRIORITIES[delivery_status]
            update_status = incoming_priority > current_priority
            update_message_id = (
                row["gateway_message_id"] is None and gateway_message_id is not None
            )
            if update_status or update_message_id:
                connection.execute(
                    """
                    UPDATE camunda_delivery_status
                    SET delivery_status = CASE WHEN ? THEN ? ELSE delivery_status END,
                        gateway_message_id = COALESCE(gateway_message_id, ?),
                        updated_at = ?
                    WHERE idempotency_key = ?
                    """,
                    (
                        update_status,
                        delivery_status,
                        gateway_message_id,
                        now,
                        idempotency_key,
                    ),
                )
                row = connection.execute(
                    """
                    SELECT status.*, refs.opaque_ref
                    FROM camunda_delivery_status AS status
                    JOIN camunda_application_refs AS refs
                        ON refs.application_id = status.application_id
                    WHERE status.idempotency_key = ?
                    """,
                    (idempotency_key,),
                ).fetchone()

        return self._public_status(row)

    def record_process_status(self, report):
        if not isinstance(report, dict):
            raise ValueError("report must be a dictionary")

        process_instance_key = report.get("process_instance_key")
        application_id = report.get("application_id")
        process_status = report.get("process_status")
        stop_event_id = report.get("stop_event_id")
        if not isinstance(process_instance_key, int) or process_instance_key <= 0:
            raise ValueError("process_instance_key must be positive")
        if not isinstance(application_id, str) or not application_id.strip():
            raise ValueError("application_id is required")
        if process_status != "STOPPED":
            raise ValueError("process_status must be STOPPED")
        if not isinstance(stop_event_id, str) or not stop_event_id.strip():
            raise ValueError("stop_event_id is required")

        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                """
                SELECT application_id
                FROM camunda_process_status
                WHERE process_instance_key = ?
                """,
                (process_instance_key,),
            ).fetchone()
            if existing is not None and existing["application_id"] != application_id:
                raise ValueError("process status application does not match")
            connection.execute(
                """
                INSERT INTO camunda_application_refs (application_id, opaque_ref)
                VALUES (?, ?)
                ON CONFLICT(application_id) DO NOTHING
                """,
                (application_id, f"REF-{uuid.uuid4().hex.upper()}"),
            )
            connection.execute(
                """
                INSERT INTO camunda_process_status (
                    process_instance_key, application_id, process_status,
                    stop_event_id, updated_at
                )
                VALUES (?, ?, 'STOPPED', ?, ?)
                ON CONFLICT(process_instance_key) DO UPDATE SET
                    process_status = 'STOPPED',
                    stop_event_id = excluded.stop_event_id,
                    updated_at = excluded.updated_at
                """,
                (process_instance_key, application_id, stop_event_id, now),
            )
            row = connection.execute(
                """
                SELECT process.*, refs.opaque_ref
                FROM camunda_process_status AS process
                JOIN camunda_application_refs AS refs
                    ON refs.application_id = process.application_id
                WHERE process.process_instance_key = ?
                """,
                (process_instance_key,),
            ).fetchone()

        return self._public_process_status(row)

    def list_statuses(self, limit=100):
        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT status.*, refs.opaque_ref
                FROM camunda_delivery_status AS status
                JOIN camunda_application_refs AS refs
                    ON refs.application_id = status.application_id
                ORDER BY status.process_instance_key DESC,
                         status.attempt_number DESC,
                         status.updated_at DESC,
                         status.idempotency_key
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._public_status(row) for row in rows]

    def list_process_statuses(self, limit=100):
        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT process.*, refs.opaque_ref
                FROM camunda_process_status AS process
                JOIN camunda_application_refs AS refs
                    ON refs.application_id = process.application_id
                ORDER BY process.process_instance_key DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._public_process_status(row) for row in rows]

    def get_summary(self):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT status, COUNT(*) AS count
                FROM camunda_delivery_status
                GROUP BY status
            """).fetchall()

        counts = {row["status"]: row["count"] for row in rows}
        return {
            "dispatch_sent_count": counts.get("SENT", 0),
            "dispatch_failed_count": counts.get("FAILED", 0),
            "dispatch_safe_hold_count": counts.get("SAFE_HOLD", 0),
            "dispatch_suppressed_count": counts.get("SUPPRESSED", 0),
            "dispatch_dead_letter_count": counts.get("DEAD_LETTER", 0),
        }

    @staticmethod
    def _public_status(row):
        return {
            "applicationRef": row["opaque_ref"],
            "attemptNumber": row["attempt_number"],
            "status": row["status"],
            "blockReason": row["block_reason"],
            "gatewayStatus": row["gateway_status"],
            "deliveryStatus": row["delivery_status"],
            "sentAt": row["sent_at"],
            "updatedAt": row["updated_at"],
        }

    @staticmethod
    def _public_process_status(row):
        return {
            "applicationRef": row["opaque_ref"],
            "processStatus": row["process_status"],
            "updatedAt": row["updated_at"],
        }
