# Camunda workflow models

This directory contains the versioned Camunda 8/Zeebe models and worker implementation for SMS recovery. Do not commit generated deployment artifacts.

## Structure

`bpmn/` stores BPMN process models and related documentation. `sms-recovery-dispatch.bpmn` routes a worker result with `dispatchDecision=SAFE_HOLD` to a persistent Tasklist review task. Completing that task returns to the dispatch worker, which re-reads both safety controls before any new gateway request.

`dmn/` stores decision tables used by the process.

`tests/` stores model validation and end-to-end verification data.

## Safety gate and process variables

The `dispatch-sms-task` worker reads `GET /api/v1/safety/status` before suppression and again immediately before dispatch. It fails closed into `SAFE_HOLD` if either control is active or the status API is unavailable. The job completion writes the decision and reason into Zeebe process variables; the original process variables remain on the instance.

Configure `WORKER_SAFETY_CONTROLS_BASE_URL` to the backend origin (default `http://localhost:8080`) and `WORKER_SMS_GATEWAY_BASE_URL` to the mock/approved gateway (default `http://localhost:4500`). An active Kill-Switch also forces Queue Pause. Resetting the Kill-Switch does not automatically unpause the queue or release a held process; an operator must resume the queue and complete the Tasklist review after verifying the system is safe.

The worker persists completion variables alongside its idempotency record. A redelivered completed job replays those variables to Zeebe, preventing a successful dispatch from losing its process decision after a transient completion-command failure.

## Local verification

Run the backend API from `backend/` with `uvicorn src.api:app --host 0.0.0.0 --port 8080`, and start the mock gateway with `node mock-gateway/server.js` from the repository root. Run backend tests with `pytest backend/tests/test_safety_control_api.py` and worker tests with `gradlew.bat test` from `camunda-workflow/camunda-recovery-worker/camunda-recovery-worker`.

The BPMN model uses a manual Tasklist review as the safe-hold boundary. Resumption is deliberately operator-controlled; a gateway request already accepted by the SMS provider cannot be recalled.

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
