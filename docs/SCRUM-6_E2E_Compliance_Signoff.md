# SCRUM-6 E2E Compliance Sign-off Record

**Status: BLOCKED — NOT SIGNED**

| Field | Value |
|---|---|
| Review date | 2027-01-02 |
| Scope | Opt-out/suppression dispatch blocking and PII exposure in logs, API responses, UI, and reports |
| Base revision | `c9bc139` plus uncommitted changes in the working tree |
| Test data | Synthetic fixtures and browser canaries only; no real SMS sent |
| Final approver | Pending |

This record documents work performed and remaining evidence gaps. It is not a compliance approval or a production-readiness claim.

## Changes completed

- Corrected the API test fixture to explicitly provide consent; it previously tested consent-denial behavior while expecting a treatment pass.
- Added API coverage that accepts a signed opt-out event, verifies suppression is persisted before stop publication, and confirms a subsequent dispatch check denies the applicant.
- Fixed the mock gateway so an active kill switch prevents queue resume; added assertions for the blocked response and retained paused state.
- Updated the two stale backend QA fixture paths to the maintained Sprint 1 master fixture.
- Declared the JSON Schema non-GPL format-checking extra in `backend/requirements.txt`.
- Redacted operator identifiers in safety status/audit output to stable pseudonymous references, and restricted audit reasons to approved codes in the mock gateway.
- Replaced phone values in the generated mock-gateway Newman HTML report with a non-phone test placeholder.
- Changed SMS payload lookup failures to return a fixed error message rather than forwarding provider exception text to the API caller.
- Strengthened UI masking for formatted phone numbers and partially masked input. Added a synthetic opt-out/PII canary to the browser smoke script.
- Updated the Postman opt-out assertion to accept either successful acceptance or the specific Camunda synchronization 503 after persistence. The following dispatch check still must prove suppression. The setup script now refreshes event timestamps and does not replace the assertion.
- Replaced phone-like example values in the API contract and legal review document with placeholders.

## Verification performed

| Check | Result | Limits |
|---|---|---|
| Full backend suite | **271 passed**, 1 deprecation warning | Local working tree; not a clean-checkout run |
| Mock safety retest | **4 passed** | Mock gateway only; not live Camunda |
| Sprint 6 mock gateway regression | **7 passed** | Does not represent the live SMS provider |
| Java worker Gradle test suite | **BUILD SUCCESSFUL** | Camunda was not running; the test process logged a refused connection to the local Zeebe endpoint |
| Frontend production build | **PASS** | Build validates compilation/bundling, not runtime privacy by itself |
| Browser canary check | **PASS** for formatted phone masking, opt-out blocked state, and navigation | API responses were stubbed; not an integration test against the backend |
| Text-artefact PII scan | **0 email candidates and 0 raw values adjacent to phone fields** across 70 scanned text files; broader phone-like candidates were classified as IDs, dates, and test artefacts | Does not cover binary files, image OCR, arbitrary PII formats, or future runtime logs |
| Post-change Newman opt-out collection | **PASS WITH RELAY LIMIT** | 8 requests, 8 assertions, 0 failures. Request 5 returned HTTP 503; the collection accepts this explicit synchronization failure after persistence. Request 6 denied dispatch with `BLOCK_SUPPRESSED` and `OPT_OUT`. Stop-message relay is not verified. |
| Camunda/Worker opt-out E2E | **PASS FOR ONE SYNTHETIC CASE ONLY** | Camunda 8.5 process version 2, instance `2251799813686336`, completed with `status=SUPPRESSED` and `blockReason=SUPPRESSION_BLOCKED`; mock gateway count remained 0 (baseline 0). Does not verify stop relay for an active process, a complete opt-out matrix, or the dispatch race. |

Relevant tests and scripts: [API tests](../backend/tests/test_api.py), [SMS payload API tests](../backend/tests/test_camunda_sms_payload_api.py), [worker dispatch tests](../camunda-workflow/camunda-recovery-worker/camunda-recovery-worker/src/test/java/com/unit/worker/DispatchSmsWorkerTests.java), and [UI smoke script](../testing-data/person7_qa/Sprint7/scripts/ui_smoke.py).

Latest sanitized evidence: [SCRUM-6 local E2E record](../testing-data/person7_qa/Sprint7/evidence/logs/scrum6_live_e2e_2027-01-02.txt). The collection used is [consent-opt-out.postman_collection.json](../postman/consent-opt-out.postman_collection.json).

## DoD assessment

| DoD | Assessment |
|---|---|
| 100% of opt-out cases blocked in E2E | **NOT VERIFIED.** One synthetic backend → worker → Camunda → mock gateway case completed as `SUPPRESSED` with zero gateway records. This does not cover every agreed scenario; the stop-message relay returned 503 and the dispatch race remains unresolved. |
| No raw PII in logs, reports, and UI | **PARTIAL.** Prior text-artefact scan and API/UI masking checks remain valid, and the latest safety-status assertion found no `phoneNumber` or `messageContent` fields. A complete review of the latest runtime logs/API/UI artefacts has not been run. Pseudonymous actor references remain personal-data controls, not anonymization. The authenticated worker-only SMS payload endpoint intentionally returns delivery phone/message data and sets `Cache-Control: no-store`; this controlled data path must be treated as an explicit exception, not represented as a PII-free payload. |
| Final compliance record in `docs/` | **RECORD CREATED, SIGN-OFF NOT COMPLETE.** This document records the blocked status and has no approver signature. |

## Blocking items before approval

1. **Complete the integrated E2E matrix** with backend, worker, Camunda, and an isolated mock gateway. One synthetic opt-out dispatch case passed. Still test opt-out while a process is active and during retry; verify stop-message relay and zero gateway sends. The latest opt-out event returned 503 while synchronization was unavailable.
2. **Resolve or formally define the dispatch/opt-out concurrency boundary.** The current worker rechecks suppression immediately before sending, but the suppression decision and the external gateway side effect are not one atomic operation. An opt-out arriving after the final check and before the gateway request can race. The present tests do not prove this interval is safe; obtain approval for the ordering behavior before implementing a coordination design.
3. Keep the current Postman collection run as evidence (8/8 assertions, 0 failures), then rerun after stop-message relay is available. A 503 is acceptable only for the explicit “accepted event could not be synchronized with Camunda” response; it does not prove relay delivery.
4. Review the actual final runtime logs, API responses, UI network/DOM/screenshot evidence, and reports. Retain only sanitized artefacts and record scan scope/counts.
5. Obtain QA/Dev/approver sign-off against a fixed commit. The existing Sprint 7 report also lists unrelated open release blockers; do not treat this SCRUM-6 record as closing those items.

**Decision:** keep SCRUM-6 compliance sign-off blocked until items 1–5 have evidence and the concurrency behavior is accepted or corrected.
