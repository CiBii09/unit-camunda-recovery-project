UNIT Camunda Recovery - E2E Reconciliation Export
Generated at (UTC): 20261228T111130Z

IMPORTANT:
- This export contains existing local SQLite records only.
- It does not prove that all records came from a fully integrated E2E run.
- applicant_key and payload_json are intentionally excluded.
- Empty CSV files contain headers only; they are not fabricated data.
- Mock Gateway was not running during the export verification.

Files:
- event_inbox.csv: 4 rows (EXPORTED)
- episodes.csv: 3 rows (EXPORTED)
- episode_events.csv: 3 rows (EXPORTED)
- domain_evidence.csv: 3 rows (EXPORTED)
- experiment_assignment.csv: 0 rows (EXPORTED)
- suppression_list.csv: 0 rows (EXPORTED)
- dispatch_decision_log.csv: 0 rows (EXPORTED)

Known source classifications in episode_events include:
- E2E_LOCAL_TEST
- SPRINT6_SYNTHETIC_E2E
- SPRINT6_E2E_TEST

Do not label synthetic/local test records as production E2E evidence.
