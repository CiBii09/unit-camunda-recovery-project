# Camunda workflow models

This directory contains the versioned Camunda 8/Zeebe models and worker implementation for SMS recovery. Do not commit generated deployment artifacts.

## Structure

`bpmn/` stores BPMN process models and related documentation. `sms-recovery-dispatch.bpmn` routes worker `status` through `dispatchOutcomeDecision`. A sent SMS is followed by waits of `PT24H`, `PT48H` and `P7D`; after the last reminder the process ends. A suppressed dispatch ends immediately. Safety holds and worker failures open User Tasks assigned to the `staff-help-queue` candidate group, with forms in `forms/`. A correlated `RecoveryStopRequested` message interrupts active work and ends the process.

`dmn/` stores decision tables used by the process.

`forms/` stores the Tasklist forms referenced by BPMN User Tasks. Deploy the BPMN, DMN, and both forms together. Configure the `staff-help-queue` candidate group in the target Tasklist identity setup.

`tests/` stores model validation and end-to-end verification data.

## Worker retry, lock, and dead-letter behavior

The dispatch worker lock is 300,000 ms (5 minutes). Its HTTP calls have 2-second connect and 15-second read timeouts, so the lock leaves room for the complete safety-check, suppression, contact lookup, and gateway sequence.

Failures known to occur before the SMS request (suppression/contact lookup errors or a gateway connection failure before connection) release the claim and can be retried, up to three retries with exponential backoff starting at 2 seconds and capped at 30 seconds. Missing or invalid business data is not retried. Once the gateway request may have been sent, its claim is made non-expiring; ambiguous timeouts are never re-sent automatically. When retries are exhausted or a permanent error occurs, the worker creates an idempotent `CAMUNDA_WORKER_FAILURE` record through `POST /api/camunda/dead-letter`, then completes the Zeebe job with `status=DEAD_LETTER`. The BPMN opens a Staff Help Queue User Task. The backend queue response contains no applicant variables; staff should inspect worker logs using the job and process keys. Queue submission failures are surfaced as Zeebe incidents for operator recovery rather than silently dropping the task.

Dead-letter queue tasks are resolved by staff review and cancellation. The UI intentionally does not retry a completed Camunda job; after correcting the cause, staff must start a new process. Existing `SAFE_HOLD` tasks retain their operator-controlled review/resume flow.

## Local configuration and startup

Copy `.env.example` to `.env` and replace the local-only database passwords before starting the Camunda infrastructure:

```powershell
Copy-Item camunda-workflow\.env.example camunda-workflow\.env
docker compose --env-file camunda-workflow\.env -f camunda-workflow\docker-compose.yaml up -d
```

The Compose file starts Zeebe, Operate, Tasklist, MySQL, and Elasticsearch; it does not start the backend API or worker. Start the backend on port 8080, then run the worker from its Gradle project directory. Configure `WORKER_API_TOKEN` and the `CUSTOMER_CONTACT_API_*` variables for the backend. Set the same `WORKER_API_TOKEN` plus the `WORKER_*` and `SPRING_DATASOURCE_*` variables in the worker's shell. The customer contact provider must expose `GET /api/v1/sms-payload?customerRefId=...&applicationId=...` and return `phoneNumber` and `messageContent`; both its base URL and bearer token are required. The default worker gateway is `localhost:26500`.

The tracked 1,000-job test is a mock-worker simulation, not a live Zeebe throughput test. Run it with the unit tests before deployment. The unit tests validate timer expressions without waiting for real durations. For a live deployment, verify a sent process follows the reminder schedule, a suppressed process ends, and an exhausted job appears in `/api/help-queue` and opens the Staff Help Queue User Task.

## Safety gate and process variables

Start `sms-recovery-dispatch` with only the opaque `applicationId`, `customerRefId`, `attemptNumber` (initially `0`), and optional `channel` process variables. Do not send phone numbers, email addresses, names, national IDs, or message text to Zeebe. The worker reads `GET /api/v1/safety/status` before suppression and again before dispatch. It fails closed into `SAFE_HOLD` if either control is active or the status API is unavailable. Worker completions write only `status` (and the increment task writes only `attemptNumber`); the DMN writes `decisionResult`.

Immediately before sending, the worker calls authenticated `POST /api/v1/camunda/sms-payload` with `customerRefId` and `applicationId`. The backend resolves contact/message data through the configured customer contact provider and returns it only to the worker. The provider returns `503` until both `CUSTOMER_CONTACT_API_BASE_URL` and `CUSTOMER_CONTACT_API_TOKEN` are configured. The worker never writes the returned PII into Zeebe or logs.

Configure `WORKER_SAFETY_CONTROLS_BASE_URL` to the backend origin (default `http://localhost:8080`) and `WORKER_SMS_GATEWAY_BASE_URL` to the mock/approved gateway (default `http://localhost:4500`). An active Kill-Switch also forces Queue Pause. Resetting the Kill-Switch does not automatically unpause the queue or release a held process; an operator must resume the queue and complete the Tasklist review after verifying the system is safe.

The worker idempotency key is `processInstanceKey:elementId:attemptNumber`, never the Zeebe job key. It stores only process-safe completion variables. A redelivered completed job replays the saved `status`. Before an external SMS call, the claim is made non-expiring; if the gateway times out ambiguously, redelivery is held for retry/dead-letter handling instead of sending again. A failure before the gateway call releases the claim and can be retried.

## Local verification

Run the backend API from `backend/` with `uvicorn src.api:app --host 0.0.0.0 --port 8080`, and start the mock gateway with `node mock-gateway/server.js` from the repository root. Run backend tests with `pytest backend/tests/test_safety_control_api.py` and worker tests with `gradlew.bat test` from `camunda-workflow/camunda-recovery-worker/camunda-recovery-worker`.

The BPMN model uses manual Tasklist reviews as the safe-hold and worker-failure boundaries. Resumption is deliberately operator-controlled; a gateway request already accepted by the SMS provider cannot be recalled. To stop a running instance, correlate the `RecoveryStopRequested` message to it; this interrupts timers and open user tasks and ends the process token.

For Windows PowerShell startup commands, Kill-Switch/API screenshots, and the 1,000-job worker simulation, see [DEMO_SAFETY_CONTROLS.md](./DEMO_SAFETY_CONTROLS.md).
