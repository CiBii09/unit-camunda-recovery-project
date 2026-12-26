import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


LIFECYCLE_STATUS = {
    "APPLICATION_STARTED": "STARTED",
    "APPLICATION_PROGRESS": "PROGRESSING",
    "AWAITING_APPLICANT": "AWAITING_APPLICANT",
    "AWAITING_BANK": "AWAITING_BANK",
    "APPLICATION_COMPLETED": "COMPLETED",
    "APPLICATION_REJECTED": "REJECTED",
    "APPLICATION_WITHDRAWN": "WITHDRAWN",
    "APPLICATION_EXPIRED": "EXPIRED",
    "APPLICATION_BLOCKED": "BLOCKED",
}


class EpisodeEvidenceConflict(ValueError):
    """Raised when an event identity is reused with conflicting data."""


class EpisodeEvidenceService:
    """
    Persistent episode history and domain evidence store.

    This service stores only events whose EventProcessor result is ACCEPTED.
    It does not replace EventInboxService or ApplicationStatusProvider.
    """

    def __init__(self, db_path):
        self.db_path = str(db_path)

        if not self.db_path:
            raise ValueError("db_path is required")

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
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_database(self):
        with closing(self._connect()) as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS episodes (
                    bank TEXT NOT NULL,
                    applicant_key TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    current_status TEXT,
                    last_sequence INTEGER NOT NULL DEFAULT 0,
                    last_event_id TEXT,
                    last_event_time TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (
                        bank,
                        applicant_key,
                        application_id
                    )
                );

                CREATE TABLE IF NOT EXISTS episode_events (
                    event_id TEXT PRIMARY KEY,
                    bank TEXT NOT NULL,
                    applicant_key TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    event_time TEXT NOT NULL,
                    ingestion_time TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,

                    UNIQUE (
                        bank,
                        applicant_key,
                        application_id,
                        sequence
                    ),

                    FOREIGN KEY (
                        bank,
                        applicant_key,
                        application_id
                    )
                    REFERENCES episodes (
                        bank,
                        applicant_key,
                        application_id
                    )
                );

                CREATE INDEX IF NOT EXISTS idx_episode_events_application
                ON episode_events (
                    bank,
                    applicant_key,
                    application_id,
                    sequence
                );

                CREATE TABLE IF NOT EXISTS domain_evidence (
                    event_id TEXT PRIMARY KEY,
                    bank TEXT NOT NULL,
                    applicant_key TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    event_time TEXT NOT NULL,
                    ingestion_time TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,

                    FOREIGN KEY (event_id)
                    REFERENCES episode_events (event_id)
                );

                CREATE INDEX IF NOT EXISTS idx_domain_evidence_application
                ON domain_evidence (
                    bank,
                    applicant_key,
                    application_id,
                    sequence
                );
            """)

    @staticmethod
    def _validate_event(event):
        if not isinstance(event, dict):
            raise ValueError("event must be a dictionary")

        required = (
            "bank",
            "applicant_key",
            "application_id",
            "event_id",
            "event_type",
            "source",
            "schema_version",
            "event_time",
            "ingestion_time",
            "sequence",
        )

        for field in required:
            value = event.get(field)

            if field == "sequence":
                if (
                    not isinstance(value, int)
                    or isinstance(value, bool)
                    or value < 1
                ):
                    raise ValueError("sequence must be a positive integer")
            elif not isinstance(value, str) or not value.strip():
                raise ValueError(f"Missing or invalid field: {field}")

        for field in ("event_time", "ingestion_time"):
            try:
                parsed = datetime.fromisoformat(
                    event[field].replace("Z", "+00:00")
                )
                if parsed.tzinfo is None:
                    raise ValueError("Timezone is required")
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{field} must be an ISO 8601 timestamp with timezone"
                ) from exc

    def record_event(self, event, result):
        """
        Persist an accepted event and update its episode.

        SAFE_HOLD, PENDING_GAP and DUPLICATE results are not inserted here.
        Reconciliation of previously accepted Inbox events is handled
        separately from this initial service implementation.
        """
        if not isinstance(result, dict):
            raise ValueError("result must be a dictionary")

        if result.get("status") != "ACCEPTED":
            return {
                "stored": False,
                "reason": "EVENT_NOT_ACCEPTED",
                "event_id": event.get("event_id") if isinstance(event, dict) else None,
            }

        self._validate_event(event)

        payload_json = json.dumps(
            event,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        bank = event["bank"]
        applicant_key = event["applicant_key"]
        application_id = event["application_id"]
        event_id = event["event_id"]
        event_type = event["event_type"]
        sequence = event["sequence"]
        now = datetime.now(timezone.utc).isoformat()

        lifecycle_status = LIFECYCLE_STATUS.get(event_type)

        with closing(self._connect()) as connection:
            try:
                connection.execute("BEGIN IMMEDIATE")

                existing = connection.execute(
                    """
                    SELECT payload_json
                    FROM episode_events
                    WHERE event_id = ?
                    """,
                    (event_id,),
                ).fetchone()

                if existing is not None:
                    if existing["payload_json"] != payload_json:
                        raise EpisodeEvidenceConflict(
                            "event_id already exists with a different payload"
                        )

                    connection.commit()
                    return {
                        "stored": False,
                        "duplicate": True,
                        "event_id": event_id,
                    }

                episode = connection.execute(
                    """
                    SELECT last_sequence
                    FROM episodes
                    WHERE bank = ?
                      AND applicant_key = ?
                      AND application_id = ?
                    """,
                    (bank, applicant_key, application_id),
                ).fetchone()

                if episode is None:
                    connection.execute(
                        """
                        INSERT INTO episodes (
                            bank,
                            applicant_key,
                            application_id,
                            current_status,
                            last_sequence,
                            last_event_id,
                            last_event_time,
                            created_at,
                            updated_at
                        )
                        VALUES (?, ?, ?, NULL, 0, NULL, NULL, ?, ?)
                        """,
                        (
                            bank,
                            applicant_key,
                            application_id,
                            now,
                            now,
                        ),
                    )
                    last_sequence = 0
                else:
                    last_sequence = episode["last_sequence"]

                connection.execute(
                    """
                    INSERT INTO episode_events (
                        event_id,
                        bank,
                        applicant_key,
                        application_id,
                        event_type,
                        sequence,
                        source,
                        schema_version,
                        event_time,
                        ingestion_time,
                        payload_json,
                        recorded_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event_id,
                        bank,
                        applicant_key,
                        application_id,
                        event_type,
                        sequence,
                        event["source"],
                        event["schema_version"],
                        event["event_time"],
                        event["ingestion_time"],
                        payload_json,
                        now,
                    ),
                )

                if event_type == "EVIDENCE_ACCEPTED":
                    connection.execute(
                        """
                        INSERT INTO domain_evidence (
                            event_id,
                            bank,
                            applicant_key,
                            application_id,
                            sequence,
                            event_time,
                            ingestion_time,
                            payload_json,
                            recorded_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            event_id,
                            bank,
                            applicant_key,
                            application_id,
                            sequence,
                            event["event_time"],
                            event["ingestion_time"],
                            payload_json,
                            now,
                        ),
                    )

                # Update the episode summary only for a newer sequence.
                if sequence > last_sequence:
                    if lifecycle_status is not None:
                        connection.execute(
                            """
                            UPDATE episodes
                            SET current_status = ?,
                                last_sequence = ?,
                                last_event_id = ?,
                                last_event_time = ?,
                                updated_at = ?
                            WHERE bank = ?
                              AND applicant_key = ?
                              AND application_id = ?
                            """,
                            (
                                lifecycle_status,
                                sequence,
                                event_id,
                                event["event_time"],
                                now,
                                bank,
                                applicant_key,
                                application_id,
                            ),
                        )
                    else:
                        connection.execute(
                            """
                            UPDATE episodes
                            SET last_sequence = ?,
                                last_event_id = ?,
                                last_event_time = ?,
                                updated_at = ?
                            WHERE bank = ?
                              AND applicant_key = ?
                              AND application_id = ?
                            """,
                            (
                                sequence,
                                event_id,
                                event["event_time"],
                                now,
                                bank,
                                applicant_key,
                                application_id,
                            ),
                        )

                connection.commit()

                return {
                    "stored": True,
                    "duplicate": False,
                    "event_id": event_id,
                    "episode_key": {
                        "bank": bank,
                        "applicant_key": applicant_key,
                        "application_id": application_id,
                    },
                    "sequence": sequence,
                    "evidence_recorded": event_type == "EVIDENCE_ACCEPTED",
                    "lifecycle_status": lifecycle_status,
                }

            except Exception:
                if connection.in_transaction:
                    connection.rollback()
                raise

    def get_episode(self, bank, applicant_key, application_id):
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT *
                FROM episodes
                WHERE bank = ?
                  AND applicant_key = ?
                  AND application_id = ?
                """,
                (bank, applicant_key, application_id),
            ).fetchone()

        return dict(row) if row is not None else None

    def list_episode_events(
        self,
        bank,
        applicant_key,
        application_id,
    ):
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM episode_events
                WHERE bank = ?
                  AND applicant_key = ?
                  AND application_id = ?
                ORDER BY sequence ASC
                """,
                (bank, applicant_key, application_id),
            ).fetchall()

        return [dict(row) for row in rows]

    def list_evidence(
        self,
        bank,
        applicant_key,
        application_id,
    ):
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM domain_evidence
                WHERE bank = ?
                  AND applicant_key = ?
                  AND application_id = ?
                ORDER BY sequence ASC
                """,
                (bank, applicant_key, application_id),
            ).fetchall()

        return [dict(row) for row in rows]
