import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


class EventInboxConflict(Exception):
    """Raised when an event ID or application sequence conflicts with stored data."""


class EventInboxService:
    STATES = {
        "RECEIVED",
        "PENDING_GAP",
        "PROCESSING",
        "PROCESSED",
        "SAFE_HOLD",
    }

    def __init__(self, db_path=None):
        if db_path is None:
            db_path = Path(__file__).resolve().parent.parent / "data" / "event_inbox.db"

        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(
            self.db_path,
            timeout=30,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _application_key(event):
        return (
            event["bank"],
            event["applicant_key"],
            event["application_id"],
        )

    @staticmethod
    def _validate_event(event):
        if not isinstance(event, dict):
            raise ValueError("event must be a dictionary")

        required = (
            "event_id",
            "bank",
            "applicant_key",
            "application_id",
            "sequence",
        )

        for field in required:
            if field not in event:
                raise ValueError(f"Missing required field: {field}")

        for field in required[:-1]:
            if not isinstance(event[field], str) or not event[field].strip():
                raise ValueError(f"{field} must be a non-empty string")

        sequence = event["sequence"]
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise ValueError("sequence must be a positive integer")

    def _initialize_database(self):
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS event_inbox (
                    event_id TEXT PRIMARY KEY,
                    bank TEXT NOT NULL,
                    applicant_key TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    state TEXT NOT NULL,
                    last_error TEXT,
                    received_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    processing_started_at TEXT,
                    UNIQUE (bank, applicant_key, application_id, sequence),
                    CHECK (state IN (
                        'RECEIVED',
                        'PENDING_GAP',
                        'PROCESSING',
                        'PROCESSED',
                        'SAFE_HOLD'
                    ))
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_event_inbox_application_state
                ON event_inbox (
                    bank, applicant_key, application_id, state, sequence
                )
            """)

    @staticmethod
    def _row_to_dict(row):
        if row is None:
            return None

        result = dict(row)
        result["event"] = json.loads(result.pop("payload_json"))
        return result

    def _contiguous_sequence(self, connection, application_key):
        rows = connection.execute(
            """
            SELECT sequence
            FROM event_inbox
            WHERE bank = ?
              AND applicant_key = ?
              AND application_id = ?
              AND state = 'PROCESSED'
            ORDER BY sequence
            """,
            application_key,
        ).fetchall()

        contiguous = 0
        for row in rows:
            if row["sequence"] == contiguous + 1:
                contiguous += 1
            elif row["sequence"] > contiguous + 1:
                break

        return contiguous

    def store_event(self, event):
        self._validate_event(event)

        payload = json.dumps(
            event,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        application_key = self._application_key(event)
        now = self._now()

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")

            existing = connection.execute(
                "SELECT * FROM event_inbox WHERE event_id = ?",
                (event["event_id"],),
            ).fetchone()

            if existing is not None:
                if existing["payload_json"] != payload:
                    raise EventInboxConflict(
                        "event_id already exists with a different payload"
                    )

                connection.commit()
                return {
                    "created": False,
                    "duplicate": True,
                    "record": self._row_to_dict(existing),
                }

            sequence_owner = connection.execute(
                """
                SELECT event_id
                FROM event_inbox
                WHERE bank = ?
                  AND applicant_key = ?
                  AND application_id = ?
                  AND sequence = ?
                """,
                (*application_key, event["sequence"]),
            ).fetchone()

            if sequence_owner is not None:
                raise EventInboxConflict(
                    "Application sequence already belongs to another event"
                )

            contiguous = self._contiguous_sequence(
                connection,
                application_key,
            )

            state = (
                "PENDING_GAP"
                if event["sequence"] > contiguous + 1
                else "RECEIVED"
            )

            connection.execute(
                """
                INSERT INTO event_inbox (
                    event_id, bank, applicant_key, application_id,
                    sequence, payload_json, state, received_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["event_id"],
                    *application_key,
                    event["sequence"],
                    payload,
                    state,
                    now,
                    now,
                ),
            )

            row = connection.execute(
                "SELECT * FROM event_inbox WHERE event_id = ?",
                (event["event_id"],),
            ).fetchone()

            connection.commit()
            return {
                "created": True,
                "duplicate": False,
                "record": self._row_to_dict(row),
            }

        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def claim_next_ready(self, bank, applicant_key, application_id):
        application_key = (bank, applicant_key, application_id)
        now = self._now()

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")

            contiguous = self._contiguous_sequence(
                connection,
                application_key,
            )
            next_sequence = contiguous + 1

            row = connection.execute(
                """
                SELECT *
                FROM event_inbox
                WHERE bank = ?
                  AND applicant_key = ?
                  AND application_id = ?
                  AND sequence = ?
                  AND state IN ('RECEIVED', 'PENDING_GAP')
                """,
                (*application_key, next_sequence),
            ).fetchone()

            if row is None:
                connection.commit()
                return None

            connection.execute(
                """
                UPDATE event_inbox
                SET state = 'PROCESSING',
                    processing_started_at = ?,
                    updated_at = ?,
                    last_error = NULL
                WHERE event_id = ?
                """,
                (now, now, row["event_id"]),
            )

            claimed = connection.execute(
                "SELECT * FROM event_inbox WHERE event_id = ?",
                (row["event_id"],),
            ).fetchone()

            connection.commit()
            return self._row_to_dict(claimed)

        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def mark_processed(self, event_id):
        return self._transition(
            event_id,
            expected_state="PROCESSING",
            new_state="PROCESSED",
            clear_processing=True,
        )

    def mark_safe_hold(self, event_id, reason=None):
        return self._transition(
            event_id,
            expected_state="PROCESSING",
            new_state="SAFE_HOLD",
            reason=reason,
            clear_processing=True,
        )

    def retry_safe_hold(self, event_id):
        return self._transition(
            event_id,
            expected_state="SAFE_HOLD",
            new_state="RECEIVED",
            clear_processing=True,
        )

    def _transition(
        self,
        event_id,
        expected_state,
        new_state,
        reason=None,
        clear_processing=False,
    ):
        now = self._now()
        connection = self._connect()

        try:
            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute(
                "SELECT state FROM event_inbox WHERE event_id = ?",
                (event_id,),
            ).fetchone()

            if row is None:
                raise KeyError(f"Unknown event_id: {event_id}")

            if row["state"] != expected_state:
                raise ValueError(
                    f"Cannot transition {event_id} from "
                    f"{row['state']} to {new_state}"
                )

            connection.execute(
                """
                UPDATE event_inbox
                SET state = ?,
                    last_error = ?,
                    updated_at = ?,
                    processing_started_at = CASE
                        WHEN ? THEN NULL
                        ELSE processing_started_at
                    END
                WHERE event_id = ?
                """,
                (
                    new_state,
                    reason,
                    now,
                    int(clear_processing),
                    event_id,
                ),
            )

            connection.commit()
            return self.get_event(event_id)

        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def recover_stale_processing(self, lease_seconds=60):
        if (
            isinstance(lease_seconds, bool)
            or not isinstance(lease_seconds, (int, float))
            or lease_seconds <= 0
        ):
            raise ValueError("lease_seconds must be positive")

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")

            rows = connection.execute(
                """
                SELECT event_id
                FROM event_inbox
                WHERE state = 'PROCESSING'
                  AND julianday(processing_started_at) <=
                      julianday('now', ?)
                """,
                (f"-{lease_seconds} seconds",),
            ).fetchall()

            now = self._now()
            for row in rows:
                connection.execute(
                    """
                    UPDATE event_inbox
                    SET state = 'RECEIVED',
                        processing_started_at = NULL,
                        updated_at = ?,
                        last_error = 'Recovered expired processing lease'
                    WHERE event_id = ?
                    """,
                    (now, row["event_id"]),
                )

            connection.commit()
            return [row["event_id"] for row in rows]

        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_event(self, event_id):
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT * FROM event_inbox WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            return self._row_to_dict(row)

    def count_by_state(self, state):
        if state not in self.STATES:
            raise ValueError(f"Unsupported state: {state}")

        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM event_inbox
                WHERE state = ?
                """,
                (state,),
            ).fetchone()

            return row["total"]

    def get_application_progress(
        self,
        bank,
        applicant_key,
        application_id,
    ):
        """
        Return durable sequence progress for one application.
        Only PROCESSED events advance the contiguous sequence.
        """
        application_key = (
            bank,
            applicant_key,
            application_id,
        )

        with closing(self._connect()) as connection, connection:
            rows = connection.execute(
                """
                SELECT sequence, event_id, state
                FROM event_inbox
                WHERE bank = ?
                  AND applicant_key = ?
                  AND application_id = ?
                ORDER BY sequence
                """,
                application_key,
            ).fetchall()

        processed_sequences = {
            row["sequence"]
            for row in rows
            if row["state"] == "PROCESSED"
        }

        highest_received = max(
            (row["sequence"] for row in rows),
            default=0,
        )

        contiguous = 0
        while contiguous + 1 in processed_sequences:
            contiguous += 1

        missing_sequences = [
            sequence
            for sequence in range(1, highest_received + 1)
            if sequence not in processed_sequences
            and not any(
                row["sequence"] == sequence
                for row in rows
            )
        ]

        return {
            "contiguous_sequence": contiguous,
            "highest_received_sequence": highest_received,
            "missing_sequences": missing_sequences,
            "events": [
                {
                    "sequence": row["sequence"],
                    "event_id": row["event_id"],
                    "state": row["state"],
                }
                for row in rows
            ],
        }
