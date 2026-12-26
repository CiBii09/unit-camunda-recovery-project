# Sprint 6 - Backend E2E Verification Report

## 1. Scope
Ticket: [Sprint 6][Backend] Ghép API E2E cổng 8080 & kiểm tra lưu trữ domain evidence.

Mục tiêu: kiểm tra khả năng truy cập API qua cổng 8080, xác thực webhook HMAC, xử lý Event Inbox và lưu trữ Episode/Domain Evidence.

## 2. Environment
- Backend service: UNIT Camunda Recovery Event Intake API
- Proxy/API port: 8080
- Direct backend port: 8000
- OpenAPI version: 1.2.0
- Evidence storage: SQLite

## 3. Health Check
- GET http://localhost:8080/health: HTTP success, status healthy.
- GET http://localhost:8000/health: HTTP success, status healthy.

Result: PASS.

## 4. OpenAPI
OpenAPI was successfully retrieved through port 8080.
Version: 1.2.0

Relevant endpoints:
- POST /events
- GET /health
- GET /api/metrics
- GET /api/help-queue
- POST /api/seed-demo
- POST /experiments/assign
- POST /experiments/dispatch-check
- GET /api/v1/safety/status
- POST /api/v1/safety/kill-switch
- POST /api/v1/safety/queue-pause

Result: PASS for API discovery through port 8080.

## 5. HMAC Negative Test
A POST request to /events without HMAC signature was rejected.
Observed HTTP status: 401.
The request was not accepted for processing.

Result: PASS.

## 6. Event Inbox and Domain Evidence E2E
Test event:
EVENT_S6_E2E_EVIDENCE_20261226151647638

Observed records:
- Event Inbox state: PROCESSED
- last_error: NULL
- processing_started_at: NULL
- Episode last_sequence: 1
- Episode last_event_id: matches test event
- Episode Events: event persisted
- Domain Evidence: event persisted

The same event ID was found in Event Inbox, Episode Events, and Domain Evidence.

Result: PASS for this tested E2E event.

## 7. Automated Tests
- Backend full test suite: 254 passed, 1 warning.
- Episode Evidence and Event Processor evidence tests: 10 passed.

Result: PASS.

## 8. Acceptance Criteria Status
The exact EVT01-EVT08 acceptance criteria have not yet been supplied for individual mapping.

Verified evidence:
- Health checks through ports 8080 and 8000.
- OpenAPI available through port 8080.
- HMAC missing-signature request rejected.
- Rejected request did not create test records in the inspected databases.
- Accepted E2E event persisted and reached PROCESSED.
- Episode Events and Domain Evidence persisted.

Not yet individually verified:
- EVT01-EVT08 mapping against the official Jira acceptance criteria.
- Any additional scenarios required by the ticket but not covered by the evidence above.

## 9. Documentation Note
The currently inspected docs/API_CONTRACT.md identifies itself as version v1.0 / Sprint 3. It does not document the Sprint 6 /events HMAC and Domain Evidence flow in sufficient detail. Contract alignment should be reviewed against the official Sprint 6 acceptance criteria.

## 10. Conclusion
The tested backend E2E path through port 8080, HMAC rejection path, Event Inbox processing, and Domain Evidence persistence have supporting test and runtime evidence.

This report does not claim all EVT01-EVT08 are complete until they are individually compared with the official acceptance criteria.
