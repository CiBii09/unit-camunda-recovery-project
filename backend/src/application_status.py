import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock


AUTHORITATIVE_STATUSES = {
    "STARTED",
    "PROGRESSING",
    "AWAITING_APPLICANT",
    "AWAITING_BANK",
    "COMPLETED",
    "REJECTED",
    "WITHDRAWN",
    "EXPIRED",
    "BLOCKED",
}


class ApplicationStatusProvider:
    """
    Provider for retrieving current application status.

    Default mode uses in-memory records for backward-compatible tests.
    Supplying db_path enables persistent SQLite storage.

    This is NOT a real bank integration.
    """

    def __init__(self, records=None, db_path=None):
        self._lock = RLock()
        self.db_path = str(db_path) if db_path is not None else None

        # Preserve the existing in-memory interface for legacy tests.
        self.records = records if records is not None else {}
        self._applied_status_events = {}

        if self.db_path is not None:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._initialize_database()

    @staticmethod
    def _make_key(bank, applicant_key, application_id):
        return bank, applicant_key, application_id

    def _connect(self):
        connection = sqlite3.connect(
            self.db_path,
            timeout=30,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize_database(self):
        with closing(self._connect()) as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS application_status (
                    bank TEXT NOT NULL,
                    applicant_key TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK(version >= 1),
                    consent INTEGER,
                    PRIMARY KEY (bank, applicant_key, application_id)
                )
            """)
            columns = {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info(application_status)"
                ).fetchall()
            }
            if "consent" not in columns:
                connection.execute(
                    "ALTER TABLE application_status ADD COLUMN consent INTEGER"
                )

            connection.execute("""
                CREATE TABLE IF NOT EXISTS applied_status_events (
                    event_id TEXT PRIMARY KEY,
                    bank TEXT NOT NULL,
                    applicant_key TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    applied_at TEXT NOT NULL,
                    resulting_version INTEGER NOT NULL
                )
            """)

    def get_status(self, bank, applicant_key, application_id):
        """
        Retrieve the latest status for one application.
        Returns None when no matching record exists.
        """
        key = self._make_key(bank, applicant_key, application_id)

        if self.db_path is None:
            with self._lock:
                record = self.records.get(key)
                return dict(record) if record is not None else None

        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT bank, applicant_key, application_id,
                       status, updated_at, version, consent
                FROM application_status
                WHERE bank = ? AND applicant_key = ? AND application_id = ?
                """,
                key,
            ).fetchone()

        if row is None:
            return None
        record = dict(row)
        if record["consent"] is not None:
            record["consent"] = bool(record["consent"])
        else:
            record.pop("consent")
        return record

    def update_status(self, record):
        """
        Add or update an application status record.
        """
        if not isinstance(record, dict):
            raise ValueError("record must be a dictionary")

        required_fields = (
            "bank",
            "applicant_key",
            "application_id",
            "status",
            "updated_at",
            "version",
        )

        for field in required_fields:
            if field not in record:
                raise ValueError(f"Missing required field: {field}")

        for field in ("bank", "applicant_key", "application_id"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError(f"Invalid field: {field}")

        if record["status"] not in AUTHORITATIVE_STATUSES:
            raise ValueError("Unsupported application status")

        if (
            not isinstance(record["version"], int)
            or isinstance(record["version"], bool)
            or record["version"] < 1
        ):
            raise ValueError("version must be a positive integer")

        if not isinstance(record["updated_at"], str):
            raise ValueError("updated_at must be an ISO 8601 string")

        try:
            parsed_time = datetime.fromisoformat(
                record["updated_at"].replace("Z", "+00:00")
            )
            if parsed_time.tzinfo is None:
                raise ValueError("updated_at must include timezone")
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid updated_at timestamp") from exc

        key = self._make_key(
            record["bank"],
            record["applicant_key"],
            record["application_id"],
        )
        normalized_record = dict(record)
        consent_value = record.get("consent")
        if consent_value is None:
            consent_value = record.get("sms_consent")
        if consent_value is None:
            consent_value = record.get("allow_sms")
        if consent_value is not None and not isinstance(consent_value, bool):
            raise ValueError("consent must be a boolean")

        if self.db_path is None:
            with self._lock:
                existing = self.records.get(key)

                if existing is not None and record["version"] <= existing["version"]:
                    raise ValueError(
                        "version must be greater than the existing version"
                    )

                self.records[key] = normalized_record
                return dict(normalized_record)

        with closing(self._connect()) as connection:
            try:
                connection.execute("BEGIN IMMEDIATE")

                existing = connection.execute(
                    """
                    SELECT version
                    FROM application_status
                    WHERE bank = ? AND applicant_key = ? AND application_id = ?
                    """,
                    key,
                ).fetchone()

                if existing is not None and record["version"] <= existing["version"]:
                    raise ValueError(
                        "version must be greater than the existing version"
                    )

                connection.execute(
                    """
                    INSERT INTO application_status (
                        bank, applicant_key, application_id,
                        status, updated_at, version, consent
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(bank, applicant_key, application_id)
                    DO UPDATE SET
                        status = excluded.status,
                        updated_at = excluded.updated_at,
                        version = excluded.version,
                        consent = excluded.consent
                    """,
                    (
                        record["bank"],
                        record["applicant_key"],
                        record["application_id"],
                        record["status"],
                        record["updated_at"],
                        record["version"],
                        None if consent_value is None else int(consent_value),
                    ),
                )

                connection.commit()

            except Exception:
                connection.rollback()
                raise

        return dict(normalized_record)

    def is_event_applied(self, event):
        """Kiem tra event da duoc ap dung; bao loi neu event_id bi tai su dung sai."""
        if not isinstance(event, dict):
            raise ValueError("event must be a dictionary")

        required = ("event_id", "event_type", "bank", "applicant_key", "application_id")
        if any(not isinstance(event.get(key), str) or not event[key].strip() for key in required):
            raise ValueError("Missing or invalid event identity")

        identity = tuple(event[key] for key in required)

        with self._lock:
            if self.db_path is None:
                saved = self._applied_status_events.get(event["event_id"])
                if saved is None:
                    return False
                if saved != identity:
                    raise ValueError("event_id already used for a different event")
                return True

            with closing(self._connect()) as connection:
                row = connection.execute(
                    """
                    SELECT event_id, event_type, bank, applicant_key, application_id
                    FROM applied_status_events
                    WHERE event_id = ?
                    """,
                    (event["event_id"],),
                ).fetchone()

            if row is None:
                return False

            saved = (
                row["event_id"],
                row["event_type"],
                row["bank"],
                row["applicant_key"],
                row["application_id"],
            )
            if saved != identity:
                raise ValueError("event_id already used for a different event")
            return True

    def apply_rejected_event(self, event):
        """Ap dung APPLICATION_REJECTED mot cach idempotent."""
        if not isinstance(event, dict):
            raise ValueError("event must be a dictionary")

        required = ("event_id", "event_type", "bank", "applicant_key", "application_id")
        if any(not isinstance(event.get(key), str) or not event[key].strip() for key in required):
            raise ValueError("Missing or invalid event identity")

        if event["event_type"] != "APPLICATION_REJECTED":
            raise ValueError("Unsupported event type")

        event_id = event["event_id"]
        bank = event["bank"]
        applicant_key = event["applicant_key"]
        application_id = event["application_id"]
        allowed_statuses = {
            "STARTED",
            "PROGRESSING",
            "AWAITING_APPLICANT",
            "AWAITING_BANK",
        }
        now = datetime.now(timezone.utc).isoformat()

        with self._lock:
            if self.db_path is None:
                identity = (event_id, event["event_type"], bank, applicant_key, application_id)
                saved = self._applied_status_events.get(event_id)

                if saved is not None:
                    if saved != identity:
                        raise ValueError("event_id already used for a different event")
                    return {"outcome": "DUPLICATE"}

                key = self._make_key(bank, applicant_key, application_id)
                record = self.records.get(key)

                if not isinstance(record, dict):
                    return {"outcome": "SAFE_HOLD", "reason": "APPLICATION_NOT_FOUND"}

                current_status = str(record.get("status", "")).upper()
                if current_status != "REJECTED" and current_status not in allowed_statuses:
                    return {"outcome": "SAFE_HOLD", "reason": "STATUS_TRANSITION_NOT_ALLOWED"}

                version = int(record.get("version", 1))
                if current_status != "REJECTED":
                    version += 1
                    record["status"] = "REJECTED"
                    record["updated_at"] = now
                    record["version"] = version

                self._applied_status_events[event_id] = identity
                return {"outcome": "APPLIED", "version": version}

            with closing(self._connect()) as connection:
                try:
                    connection.execute("BEGIN IMMEDIATE")

                    existing = connection.execute(
                        """
                        SELECT event_type, bank, applicant_key, application_id
                        FROM applied_status_events
                        WHERE event_id = ?
                        """,
                        (event_id,),
                    ).fetchone()

                    if existing is not None:
                        saved = (
                            event_id,
                            existing["event_type"],
                            existing["bank"],
                            existing["applicant_key"],
                            existing["application_id"],
                        )
                        identity = (event_id, event["event_type"], bank, applicant_key, application_id)
                        if saved != identity:
                            raise ValueError("event_id already used for a different event")
                        connection.commit()
                        return {"outcome": "DUPLICATE"}

                    row = connection.execute(
                        """
                        SELECT status, version
                        FROM application_status
                        WHERE bank = ? AND applicant_key = ? AND application_id = ?
                        """,
                        (bank, applicant_key, application_id),
                    ).fetchone()

                    if row is None:
                        connection.rollback()
                        return {"outcome": "SAFE_HOLD", "reason": "APPLICATION_NOT_FOUND"}

                    current_status = str(row["status"]).upper()
                    if current_status != "REJECTED" and current_status not in allowed_statuses:
                        connection.rollback()
                        return {"outcome": "SAFE_HOLD", "reason": "STATUS_TRANSITION_NOT_ALLOWED"}

                    version = int(row["version"])
                    if current_status != "REJECTED":
                        version += 1
                        connection.execute(
                            """
                            UPDATE application_status
                            SET status = ?, updated_at = ?, version = ?
                            WHERE bank = ? AND applicant_key = ? AND application_id = ?
                            """,
                            ("REJECTED", now, version, bank, applicant_key, application_id),
                        )

                    connection.execute(
                        """
                        INSERT INTO applied_status_events (
                            event_id, bank, applicant_key, application_id,
                            event_type, applied_at, resulting_version
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (event_id, bank, applicant_key, application_id,
                         event["event_type"], now, version),
                    )
                    connection.commit()
                    return {"outcome": "APPLIED", "version": version}

                except Exception:
                    if connection.in_transaction:
                        connection.rollback()
                    raise
    def check_status(
        self,
        bank,
        applicant_key,
        application_id,
        now=None,
        max_age_seconds=60,
    ):
        """
        Retrieve and validate the current application status.

        Missing, invalid, stale or future-dated status fails closed.
        """
        record = self.get_status(bank, applicant_key, application_id)

        if record is None:
            return {
                "available": False,
                "safe_hold": True,
                "status": None,
                "record": None,
                "reason": "Application status not found",
            }

        if (
            record.get("bank") != bank
            or record.get("applicant_key") != applicant_key
            or record.get("application_id") != application_id
        ):
            return {
                "available": False,
                "safe_hold": True,
                "status": None,
                "record": None,
                "reason": "Application identity mismatch",
            }

        if record.get("status") not in AUTHORITATIVE_STATUSES:
            return {
                "available": False,
                "safe_hold": True,
                "status": None,
                "record": None,
                "reason": "Unknown application status",
            }

        if (
            not isinstance(record.get("version"), int)
            or isinstance(record.get("version"), bool)
            or record["version"] < 1
        ):
            return {
                "available": False,
                "safe_hold": True,
                "status": None,
                "record": None,
                "reason": "Invalid status version",
            }

        if (
            not isinstance(max_age_seconds, (int, float))
            or isinstance(max_age_seconds, bool)
            or max_age_seconds <= 0
        ):
            raise ValueError("max_age_seconds must be a positive number")

        try:
            updated_at = datetime.fromisoformat(
                record["updated_at"].replace("Z", "+00:00")
            )

            if updated_at.tzinfo is None:
                raise ValueError("Timezone is required")

            current_time = now or datetime.now(timezone.utc)

            if current_time.tzinfo is None:
                raise ValueError("Current time must include timezone")

            age_seconds = (current_time - updated_at).total_seconds()

            if age_seconds < 0:
                raise ValueError("Status timestamp is in the future")

        except (KeyError, TypeError, ValueError):
            return {
                "available": False,
                "safe_hold": True,
                "status": None,
                "record": None,
                "reason": "Invalid or future status timestamp",
            }

        if age_seconds > max_age_seconds:
            return {
                "available": False,
                "safe_hold": True,
                "status": record["status"],
                "record": record,
                "age_seconds": age_seconds,
                "reason": "Application status is stale",
            }

        return {
            "available": True,
            "safe_hold": False,
            "status": record["status"],
            "record": record,
            "age_seconds": age_seconds,
            "reason": "Application status is fresh",
        }
