import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class QuotaConfigurationError(ValueError):
    """Raised when mandatory global quota configuration is missing or invalid."""


class QuotaReservationError(RuntimeError):
    """Raised when a quota reservation cannot make the requested transition."""


class GlobalQuotaService:
    RESERVED = "RESERVED"
    IN_FLIGHT = "IN_FLIGHT"
    CONSUMED = "CONSUMED"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
    RELEASED = "RELEASED"
    EXPIRED = "EXPIRED"

    ACTIVE_STATES = (RESERVED, IN_FLIGHT)
    COUNTED_STATES = (
        RESERVED,
        IN_FLIGHT,
        CONSUMED,
        RECONCILIATION_REQUIRED,
    )

    def __init__(
        self,
        quota_limit: int,
        window_seconds: int,
        db_path: str | Path | None = None,
        reservation_ttl_seconds: int = 5,
        clock=None,
    ):
        if isinstance(quota_limit, bool) or not isinstance(quota_limit, int):
            raise QuotaConfigurationError("Quota limit must be an integer.")
        if quota_limit <= 0:
            raise QuotaConfigurationError("Quota limit must be greater than zero.")

        if isinstance(window_seconds, bool) or not isinstance(window_seconds, int):
            raise QuotaConfigurationError("Quota window must be an integer.")
        if window_seconds <= 0:
            raise QuotaConfigurationError("Quota window must be greater than zero.")

        if (
            isinstance(reservation_ttl_seconds, bool)
            or not isinstance(reservation_ttl_seconds, int)
            or reservation_ttl_seconds <= 0
        ):
            raise QuotaConfigurationError(
                "Reservation TTL must be a positive integer."
            )

        self.quota_limit = quota_limit
        self.window_seconds = window_seconds
        self.reservation_ttl_seconds = reservation_ttl_seconds
        self.clock = clock or time.time

        default_db = Path(__file__).resolve().parents[1] / "data" / "global_sms_quota.db"
        self.db_path = Path(db_path) if db_path else default_db
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._initialize_database()

    @classmethod
    def from_env(cls, db_path: str | Path | None = None, clock=None):
        raw_limit = os.getenv("GLOBAL_SMS_QUOTA_LIMIT")
        raw_window = os.getenv("GLOBAL_SMS_QUOTA_WINDOW_SECONDS")

        if raw_limit is None or not raw_limit.strip():
            raise QuotaConfigurationError(
                "GLOBAL_SMS_QUOTA_LIMIT is required; dispatch must remain blocked."
            )
        if raw_window is None or not raw_window.strip():
            raise QuotaConfigurationError(
                "GLOBAL_SMS_QUOTA_WINDOW_SECONDS is required; dispatch must remain blocked."
            )

        try:
            limit = int(raw_limit)
            window = int(raw_window)
        except (TypeError, ValueError) as exc:
            raise QuotaConfigurationError(
                "Global quota configuration must contain valid integers."
            ) from exc

        return cls(
            quota_limit=limit,
            window_seconds=window,
            db_path=db_path,
            clock=clock,
        )

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10,
            isolation_level=None,
        )
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA busy_timeout = 10000")
            yield conn
        finally:
            conn.close()

    def _initialize_database(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS global_quota_reservations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    expires_at REAL,
                    consumed_at REAL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_global_quota_status_created
                ON global_quota_reservations(status, created_at)
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_global_quota_consumed_at
                ON global_quota_reservations(consumed_at)
                """
            )

    @staticmethod
    def _row_to_dict(row):
        if row is None:
            return None

        result = dict(row)
        result["metadata"] = json.loads(result.pop("metadata_json"))
        return result

    def _expire_unstarted_reservations(self, conn, now):
        conn.execute(
            """
            UPDATE global_quota_reservations
            SET status = ?, updated_at = ?
            WHERE status = ?
              AND expires_at IS NOT NULL
              AND expires_at <= ?
            """,
            (self.EXPIRED, now, self.RESERVED, now),
        )

    def _count_quota_usage(self, conn, now):
        window_start = now - self.window_seconds

        row = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM global_quota_reservations
            WHERE
                status IN (?, ?)
                OR status = ?
                OR (
                    status = ?
                    AND consumed_at >= ?
                )
            """,
            (
                self.RESERVED,
                self.IN_FLIGHT,
                self.RECONCILIATION_REQUIRED,
                self.CONSUMED,
                window_start,
            ),
        ).fetchone()

        return int(row["total"])

    def reserve(self, idempotency_key: str, metadata: dict[str, Any] | None = None):
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must be a non-empty string.")

        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata must be a dictionary.")

        now = float(self.clock())
        expires_at = now + self.reservation_ttl_seconds
        metadata_json = json.dumps(metadata or {}, ensure_ascii=False)

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._expire_unstarted_reservations(conn, now)

                existing = conn.execute(
                    """
                    SELECT *
                    FROM global_quota_reservations
                    WHERE idempotency_key = ?
                    """,
                    (idempotency_key,),
                ).fetchone()

                if existing is not None:
                    result = self._row_to_dict(existing)

                    if result["metadata"] != (metadata or {}):
                        raise QuotaReservationError(
                            "Idempotency key is already associated "
                            "with different metadata."
                        )

                    if result["status"] in (self.RELEASED, self.EXPIRED):
                        used = self._count_quota_usage(conn, now)
                        if used >= self.quota_limit:
                            conn.commit()
                            return {
                                "allowed": False,
                                "created": False,
                                "metadata": metadata or {},
                                "status": "QUOTA_EXCEEDED",
                                "used": used,
                                "limit": self.quota_limit,
                            }

                        conn.execute(
                            """
                            UPDATE global_quota_reservations
                            SET status = ?, created_at = ?, updated_at = ?,
                                expires_at = ?, consumed_at = NULL
                            WHERE idempotency_key = ?
                            """,
                            (
                                self.RESERVED,
                                now,
                                now,
                                expires_at,
                                idempotency_key,
                            ),
                        )
                        existing = conn.execute(
                            """
                            SELECT *
                            FROM global_quota_reservations
                            WHERE idempotency_key = ?
                            """,
                            (idempotency_key,),
                        ).fetchone()
                        result = self._row_to_dict(existing)
                        conn.commit()
                        result["created"] = False
                        result["allowed"] = True
                        return result

                    conn.commit()
                    result["created"] = False
                    result["allowed"] = result["status"] == self.RESERVED
                    return result

                request_id = (metadata or {}).get("request_id")

                if request_id:
                    previous_rows = conn.execute(
                        """
                        SELECT idempotency_key, status, metadata_json
                        FROM global_quota_reservations
                        """
                    ).fetchall()

                    previous_attempts = []

                    for previous_row in previous_rows:
                        previous_metadata = json.loads(
                            previous_row["metadata_json"]
                        )

                        if previous_metadata.get("request_id") != request_id:
                            continue

                        if (
                            previous_metadata.get("bank") != metadata.get("bank")
                            or previous_metadata.get("application_id")
                            != metadata.get("application_id")
                        ):
                            raise QuotaReservationError(
                                "Request ID is already associated with "
                                "a different bank or application."
                            )

                        previous_attempts.append({
                            "status": previous_row["status"],
                            "attempt": previous_metadata.get("attempt"),
                        })

                    if previous_attempts:
                        blocking_states = (
                            self.RESERVED,
                            self.IN_FLIGHT,
                            self.RECONCILIATION_REQUIRED,
                            self.CONSUMED,
                        )

                        if any(
                            item["status"] in blocking_states
                            for item in previous_attempts
                        ):
                            conn.commit()
                            return {
                                "allowed": False,
                                "created": False,
                                "metadata": metadata or {},
                                "status": "REQUEST_ALREADY_ACTIVE_OR_SENT",
                                "reason": (
                                    "An earlier attempt is active, "
                                    "unresolved, or already consumed."
                                ),
                            }

                        old_attempts = [
                            item["attempt"]
                            for item in previous_attempts
                            if isinstance(item["attempt"], int)
                            and not isinstance(item["attempt"], bool)
                        ]

                        new_attempt = (metadata or {}).get("attempt")

                        if (
                            not isinstance(new_attempt, int)
                            or isinstance(new_attempt, bool)
                            or (
                                old_attempts
                                and new_attempt <= max(old_attempts)
                            )
                        ):
                            conn.commit()
                            return {
                                "allowed": False,
                                "created": False,
                                "metadata": metadata or {},
                                "status": "INVALID_RETRY_ATTEMPT",
                                "reason": (
                                    "A retry must use a strictly higher "
                                    "attempt number."
                                ),
                            }

                used = self._count_quota_usage(conn, now)
                if used >= self.quota_limit:
                    conn.commit()
                    return {
                        "allowed": False,
                        "created": False,
                        "status": "QUOTA_EXCEEDED",
                        "used": used,
                        "limit": self.quota_limit,
                    }

                cursor = conn.execute(
                    """
                    INSERT INTO global_quota_reservations (
                        idempotency_key,
                        status,
                        metadata_json,
                        created_at,
                        updated_at,
                        expires_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        idempotency_key,
                        self.RESERVED,
                        metadata_json,
                        now,
                        now,
                        expires_at,
                    ),
                )

                row = conn.execute(
                    "SELECT * FROM global_quota_reservations WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()

                result = self._row_to_dict(row)
                conn.commit()
                result["created"] = True
                result["allowed"] = True
                return result
            except Exception:
                conn.rollback()
                raise

    def _transition(self, idempotency_key, allowed_from, new_status, consumed=False):
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must be a non-empty string.")

        now = float(self.clock())

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._expire_unstarted_reservations(conn, now)

                row = conn.execute(
                    """
                    SELECT *
                    FROM global_quota_reservations
                    WHERE idempotency_key = ?
                    """,
                    (idempotency_key,),
                ).fetchone()

                if row is None:
                    raise QuotaReservationError("Reservation does not exist.")

                current_status = row["status"]
                if current_status not in allowed_from:
                    raise QuotaReservationError(
                        f"Cannot transition from {current_status} to {new_status}."
                    )

                consumed_at = now if consumed else row["consumed_at"]

                conn.execute(
                    """
                    UPDATE global_quota_reservations
                    SET status = ?, updated_at = ?, expires_at = NULL,
                        consumed_at = ?
                    WHERE idempotency_key = ?
                    """,
                    (new_status, now, consumed_at, idempotency_key),
                )

                updated = conn.execute(
                    """
                    SELECT *
                    FROM global_quota_reservations
                    WHERE idempotency_key = ?
                    """,
                    (idempotency_key,),
                ).fetchone()

                result = self._row_to_dict(updated)
                conn.commit()
                return result
            except Exception:
                conn.rollback()
                raise

    def mark_in_flight(self, idempotency_key: str):
        return self._transition(
            idempotency_key,
            (self.RESERVED,),
            self.IN_FLIGHT,
        )

    def mark_consumed(self, idempotency_key: str):
        return self._transition(
            idempotency_key,
            (self.IN_FLIGHT, self.RECONCILIATION_REQUIRED),
            self.CONSUMED,
            consumed=True,
        )

    def require_reconciliation(self, idempotency_key: str):
        return self._transition(
            idempotency_key,
            (self.IN_FLIGHT,),
            self.RECONCILIATION_REQUIRED,
        )

    def release(self, idempotency_key: str):
        """Release only a reservation that has not entered the send process."""
        return self._transition(
            idempotency_key,
            (self.RESERVED,),
            self.RELEASED,
        )

    def confirm_not_sent(self, idempotency_key: str):
        """Release only after the gateway outcome is confirmed as not sent."""
        return self._transition(
            idempotency_key,
            (self.IN_FLIGHT, self.RECONCILIATION_REQUIRED),
            self.RELEASED,
        )

    def get_reservation(self, idempotency_key: str):
        now = float(self.clock())

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._expire_unstarted_reservations(conn, now)
                row = conn.execute(
                    """
                    SELECT *
                    FROM global_quota_reservations
                    WHERE idempotency_key = ?
                    """,
                    (idempotency_key,),
                ).fetchone()
                result = self._row_to_dict(row)
                conn.commit()
                return result
            except Exception:
                conn.rollback()
                raise

    def get_usage(self):
        now = float(self.clock())

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._expire_unstarted_reservations(conn, now)
                used = self._count_quota_usage(conn, now)
                conn.commit()
                return {
                    "used": used,
                    "limit": self.quota_limit,
                    "remaining": max(0, self.quota_limit - used),
                    "window_seconds": self.window_seconds,
                }
            except Exception:
                conn.rollback()
                raise
