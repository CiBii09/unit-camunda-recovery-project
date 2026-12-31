# Camunda workflow models

This directory contains the versioned Camunda 8/Zeebe models and worker implementation for SMS recovery. Do not commit generated deployment artifacts.

## Structure

`bpmn/` stores BPMN process models and related documentation. `sms-recovery-dispatch.bpmn` routes worker `status` through `dispatchOutcomeDecision`. A sent SMS is followed by waits of `PT24H`, `PT48H` and `P7D`; after the last reminder the process ends. A suppressed dispatch ends immediately. Safety holds and worker failures open User Tasks assigned to the `staff-help-queue` candidate group, with forms in `forms/`. A correlated `RecoveryStopRequested` message interrupts active work and ends the process.

`dmn/` stores decision tables used by the process.

`forms/` stores the Tasklist forms referenced by BPMN User Tasks. Deploy the BPMN, DMN, and both forms together. Configure the `staff-help-queue` candidate group in the target Tasklist identity setup.

`tests/` stores model validation and end-to-end verification data.

## Worker retry, idempotency, and incident behavior

The dispatch worker lock is 300,000 ms (5 minutes). Each HTTP call has a 2-second connect timeout and a 15-second read timeout. The dispatch path makes at most ten sequential HTTP calls (170 seconds at the per-call timeout ceiling), leaving time for local processing before the Zeebe lock expires.

The idempotency key is `processInstanceKey:taskType:attemptNumber`. A completed duplicate replays its saved process variables and completes without running the gateway call. A duplicate whose claim is still processing is failed with backoff and cannot call the gateway; after the owner completes, the redelivery replays that result. Safe transient failures release their claim and retry with 5, 15, and 30-second backoffs. A definitive HTTP 429 is safe to retry and uses a valid `Retry-After` response value when present; otherwise it uses the configured worker backoff. A 502/503/504 is retryable only when the gateway explicitly returns `X-Request-Processed: false`; other server errors remain ambiguous and require reconciliation. The mock gateway can queue deterministic pre-processing faults with `POST /api/v1/test/gateway-faults` using `{ "statusCode": 503, "count": 1, "retryAfterSeconds": 5 }`. Safety and suppression outcomes complete with `status=SAFE_HOLD` or `status=SUPPRESSED`, matching the DMN input. An ambiguous gateway outcome retains its claim during automatic retries to prevent a duplicate send. At the resulting Incident, the claim is released so an operator can retry only after reconciling the gateway outcome.

When transient retries are exhausted, or a permanent worker failure occurs, the worker sends `failCommand` with zero retries and a reason-safe message. Zeebe creates an Incident in Operate; operators inspect the cause, reconcile any uncertain gateway outcome, then use Operate Retry after it is safe to resume. The worker does not complete the job into the Staff Help Queue on retry exhaustion.

Existing Help Queue records remain resolved by staff review and cancellation. The UI does not retry a completed Camunda job; after correcting its cause, staff must start a new process. Existing `SAFE_HOLD` tasks retain their operator-controlled review/resume flow.

## Local configuration and startup

Copy `.env.example` to `.env` and replace the local-only database passwords before starting the Camunda infrastructure:

```powershell
Copy-Item camunda-workflow\.env.example camunda-workflow\.env
docker compose --env-file camunda-workflow\.env -f camunda-workflow\docker-compose.yaml up -d
```

The Compose file starts Zeebe, Operate, Tasklist, MySQL, and Elasticsearch; it does not start the backend API or worker. Start the backend on port 8080, then run the worker from its Gradle project directory; the worker's internal HTTP API listens on port 8083 so it cannot collide with the backend. Backend-facing worker clients default to `http://localhost:8080`; override them with `WORKER_BACKEND_BASE_URL` or their specific `WORKER_*_BASE_URL` variables when needed. Configure `WORKER_API_TOKEN` and the `CUSTOMER_CONTACT_API_*` variables for the backend, then set the same `WORKER_API_TOKEN` plus the `WORKER_*` and `SPRING_DATASOURCE_*` variables in the worker's shell. The backend uses `CAMUNDA_WORKER_INTERNAL_URL` (default `http://localhost:8083`) to relay accepted stop events to the worker. The customer contact provider must expose `GET /api/v1/sms-payload?customerRefId=...&applicationId=...` and return `phoneNumber` and `messageContent`; both its base URL and bearer token are required. The default worker gateway is `localhost:26500`.

The tracked 1,000-job test is a mock-worker simulation, not a live Zeebe throughput test. Run it with the unit tests before deployment. The unit tests validate timer expressions without waiting for real durations. For a live deployment, verify a sent process follows the reminder schedule, a suppressed process ends, and a job with exhausted retries appears as an Incident in Operate.

## Safety gate and process variables

Start `sms-recovery-dispatch` with only the opaque `applicationId`, `customerRefId`, `attemptNumber` (initially `0`), and optional `channel` process variables. Do not send phone numbers, email addresses, names, national IDs, or message text to Zeebe. The worker reads `GET /api/v1/safety/status` before suppression and again before dispatch. It fails closed into `SAFE_HOLD` if either control is active or the status API is unavailable. Worker completions write only `status` (and the increment task writes only `attemptNumber`); the DMN writes `decisionResult`.

Immediately before sending, the worker calls authenticated `POST /api/v1/camunda/sms-payload` with `customerRefId` and `applicationId`. The backend resolves contact/message data through the configured customer contact provider and returns it only to the worker. The provider returns `503` until both `CUSTOMER_CONTACT_API_BASE_URL` and `CUSTOMER_CONTACT_API_TOKEN` are configured. The worker never writes the returned PII into Zeebe or logs.

Configure `WORKER_SAFETY_CONTROLS_BASE_URL` to the backend origin (default `http://localhost:8080`) and `WORKER_SMS_GATEWAY_BASE_URL` to the mock/approved gateway (default `http://localhost:4500`). An active Kill-Switch also forces Queue Pause. Resetting the Kill-Switch does not automatically unpause the queue or release a held process; an operator must resume the queue and complete the Tasklist review after verifying the system is safe.

The worker stores only process-safe completion variables and opaque identifiers; phone numbers and SMS content remain outside Zeebe and worker logs. Before an external SMS call, the claim is made non-expiring during automatic retries. If the gateway times out ambiguously, the worker will not resend automatically; the claim is released only after Zeebe has recorded an Incident, so an operator can retry after reconciling the outcome.

Every dispatch outcome is posted idempotently to `POST /api/v1/camunda/status` with the process instance key, opaque application ID, standardized idempotency key, campaign attempt, and final status. The backend persists the latest status in `CAMUNDA_DELIVERY_STATUS_DB_PATH` (default `backend/data/camunda_delivery_status.db`) and exposes it through `GET /api/v1/camunda/status`; the Dashboard and Staff Help Queue use this read-only status mirror. The callback shares `WORKER_API_TOKEN`. A callback outage causes the Zeebe job to retry without resending an already completed SMS.

The gateway sends delayed delivery receipts to the separate authenticated endpoint `POST /api/v1/camunda/receipt`. Each receipt carries the dispatch idempotency key and attempt number; the backend only updates an existing matching dispatch record, ignores duplicate receipts, and prevents lower-priority late receipts from downgrading a newer delivery state. Configure `GATEWAY_WEBHOOK_TOKEN` in the Backend and Mock Gateway, and set `GATEWAY_RECEIPT_BASE_URL` for the Mock Gateway. Do not reuse the worker API token. In local development, start the Mock Gateway with both gateway variables set in its environment.

An accepted stop message starts an interrupting BPMN event subprocess. Its `report-stop-status-task` calls `POST /api/v1/camunda/process-status` before the subprocess ends. The backend stores `processStatus=STOPPED` independently of SMS delivery status and exposes it through `GET /api/v1/camunda/process-status`; the Dashboard displays the opaque application reference and final process status.

Accepted terminal/customer-response events and explicit contact opt-outs are recorded in the backend stop outbox and relayed through the worker's authenticated `/internal/camunda/stop` endpoint. The `RecoveryStopRequested` message correlates on `applicationId`, which is required at process start; its interrupting event subprocess cancels active timers and ends the recovery process. Replayed accepted stop events are also relayed, and duplicate message IDs are based on the backend event ID. If relay delivery fails, event intake returns `503` and a subsequent bank-event redelivery retries pending messages.

## Local verification

Run the backend API from `backend/` with `uvicorn src.api:app --host 0.0.0.0 --port 8080`, and start the mock gateway with `node mock-gateway/server.js` from the repository root. Run backend tests with `pytest backend/tests/test_safety_control_api.py` and worker tests with `gradlew.bat test` from `camunda-workflow/camunda-recovery-worker/camunda-recovery-worker`.

The BPMN model uses manual Tasklist reviews as the safe-hold and worker-failure boundaries. Resumption is deliberately operator-controlled; a gateway request already accepted by the SMS provider cannot be recalled. To stop a running instance, correlate the `RecoveryStopRequested` message to it; this interrupts timers and open user tasks and ends the process token.

For Windows PowerShell startup commands, Kill-Switch/API screenshots, and the 1,000-job worker simulation, see [DEMO_SAFETY_CONTROLS.md](./DEMO_SAFETY_CONTROLS.md).

## Sprint 5 – Dispatch gate, quota and event security

### Backend configuration

The FastAPI backend must run at `http://localhost:8080`.
The worker uses this same origin for Safety Controls, suppression checks,
and global quota reservations.

Required environment variables:

| Variable | Description |
|---|---|
| `GLOBAL_SMS_QUOTA_LIMIT` | Positive integer: maximum SMS quota |
| `GLOBAL_SMS_QUOTA_WINDOW_SECONDS` | Positive integer: rolling quota window in seconds |
| `WORKER_INTERNAL_API_KEY` | Shared Backend/Worker API key, minimum 32 bytes |
| `BANK_WEBHOOK_SECRET` | HMAC webhook secret, minimum 32 bytes |

Do not commit real secrets or production quota values to Git.

The global quota database defaults to `backend/data/global_sms_quota.db`.
Keep this database persistent. Do not delete it to reset quota or reservation
history during normal operation.

### Worker quota API

The internal API is mounted at:

`/api/v1/worker/quota`

Available operations include reservation, marking a reservation in flight,
marking it consumed, requiring reconciliation, confirming not sent, and
releasing an unstarted reservation.

The reservation expires after 5 seconds if it has not entered `IN_FLIGHT`.
Dispatch is allowed only from 09:00 inclusive to 18:00 exclusive,
Asia/Ho_Chi_Minh time.

The worker sends `X-Worker-API-Key`. Configure the same
`WORKER_INTERNAL_API_KEY` value in both the Backend and Worker processes.

### Bank webhook authentication

The `/events` endpoint verifies `X-Bank-Timestamp` and
`X-Bank-Signature` before processing the event.

The signature uses HMAC-SHA256 over:

`timestamp + "." + raw_request_body`

The signature header format is `sha256=<hex_digest>`.
The timestamp must be within 300 seconds of server time.
Use the same `BANK_WEBHOOK_SECRET` value in the bank-side signer
and the Backend environment. Never expose this secret in source code,
logs, screenshots, or committed configuration.

### Local startup on Windows PowerShell

Open separate PowerShell terminals for the Backend, mock gateway, and Worker.
Environment variables set in one terminal are not automatically shared
with other terminals.

1. Backend terminal: change to the `backend` directory, configure the four
   required environment variables, then start the API:

   `py -3.14 -m uvicorn src.api:app --host 127.0.0.1 --port 8080`

2. Mock gateway terminal: from the repository root, start the local mock:

   `node mock-gateway/server.js`

3. Worker terminal: configure the same `WORKER_INTERNAL_API_KEY`, verify
   the database and Zeebe services are available, then run from
   `camunda-workflow/camunda-recovery-worker/camunda-recovery-worker`:

   `.\gradlew.bat bootRun`

The worker defaults are:
- Backend Safety Controls, suppression and quota: `http://localhost:8080`
- SMS gateway: `http://localhost:4500`
- MySQL: `localhost:3307`
- Zeebe gateway: `127.0.0.1:26500`

Override these values with the corresponding `WORKER_*_BASE_URL`
or datasource environment variables when your local setup differs.

### Safe dispatch and reconciliation

A gateway timeout or ambiguous gateway response must not be treated as proof
that an SMS was not sent. The worker requires reconciliation and enters
`SAFE_HOLD` rather than automatically retrying an uncertain send.

An operator must review the outcome before resuming a held process.
