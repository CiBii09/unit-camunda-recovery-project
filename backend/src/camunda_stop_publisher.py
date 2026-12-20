import json
import os
import sqlite3
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


class CamundaStopPublishError(RuntimeError):
    pass


class CamundaStopPublisher:
    def __init__(
        self, base_url=None, api_token=None, timeout_seconds=5, db_path=None
    ):
        self.base_url = (
            base_url
            or os.getenv("CAMUNDA_WORKER_INTERNAL_URL", "http://localhost:8083")
        ).rstrip("/")
        self.api_token = api_token if api_token is not None else os.getenv(
            "WORKER_API_TOKEN", ""
        )
        self.timeout_seconds = timeout_seconds
        if db_path is None:
            db_path = os.getenv(
                "CAMUNDA_STOP_OUTBOX_DB_PATH",
                str(
                    Path(__file__).resolve().parents[1]
                    / "data"
                    / "camunda_stop_outbox.db"
                ),
            )
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize_outbox()

    def publish_stop(self, application_id, stop_event_id, stop_reason):
        if not isinstance(application_id, str) or not application_id.strip():
            raise CamundaStopPublishError("Stop event has no application identifier")
        if not isinstance(stop_event_id, str) or not stop_event_id.strip():
            raise CamundaStopPublishError("Stop event has no event identifier")

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO camunda_stop_outbox (
                    stop_event_id, application_id, stop_reason, status, created_at
                )
                VALUES (?, ?, ?, 'PENDING', CURRENT_TIMESTAMP)
                ON CONFLICT(stop_event_id) DO NOTHING
                """,
                (stop_event_id, application_id, stop_reason),
            )
        self._publish_pending()

    def _publish_pending(self):
        with self._connect() as connection:
            pending = connection.execute(
                """
                SELECT stop_event_id, application_id, stop_reason
                FROM camunda_stop_outbox
                WHERE status = 'PENDING'
                ORDER BY created_at, stop_event_id
                LIMIT 100
                """
            ).fetchall()

        publish_failed = False
        for row in pending:
            try:
                self._send_stop(
                    row["application_id"],
                    row["stop_event_id"],
                    row["stop_reason"],
                )
            except CamundaStopPublishError:
                publish_failed = True
                with self._connect() as connection:
                    connection.execute(
                        """
                        UPDATE camunda_stop_outbox
                        SET attempts = attempts + 1
                        WHERE stop_event_id = ?
                        """,
                        (row["stop_event_id"],),
                    )
            else:
                with self._connect() as connection:
                    connection.execute(
                        """
                        UPDATE camunda_stop_outbox
                        SET status = 'PUBLISHED', published_at = CURRENT_TIMESTAMP
                        WHERE stop_event_id = ?
                        """,
                        (row["stop_event_id"],),
                    )

        if publish_failed:
            raise CamundaStopPublishError(
                "One or more accepted stop events remain pending in the outbox"
            )

    def _send_stop(self, application_id, stop_event_id, stop_reason):
        if not self.api_token:
            raise CamundaStopPublishError(
                "Camunda stop relay authentication is not configured"
            )
        payload = json.dumps(
            {
                "applicationId": application_id,
                "stopEventId": stop_event_id,
                "stopReason": stop_reason,
            }
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/internal/camunda/stop",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                if response.status < 200 or response.status >= 300:
                    raise CamundaStopPublishError(
                        f"Camunda stop relay returned HTTP {response.status}"
                    )
        except (URLError, TimeoutError, OSError) as exc:
            raise CamundaStopPublishError(
                "Camunda stop relay could not publish the stop event"
            ) from exc

    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize_outbox(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS camunda_stop_outbox (
                    stop_event_id TEXT PRIMARY KEY,
                    application_id TEXT NOT NULL,
                    stop_reason TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('PENDING', 'PUBLISHED')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    published_at TEXT
                )
            """)
