# Manual integration checklist (all NOT RUN)
Use isolated sandbox, synthetic applicants, mock SMS gateway; capture commit SHA, timestamp, logs and provider ledger. Never use live recipients.

| ID | Trace | Steps | Expected |
|---|---|---|---|
| M01 | AT01 | Replay same event ID, then corrected and out-of-order events; inspect episode and audit | One episode, no silent loss, correction reconciled |
| M02 | AT01/VN05 | Two applications of same applicant and two applicants sharing recipient; inspect bindings | No cross-applicant linkage or budget reset |
| M03 | AT03 | Start batch, commit kill switch while queued; inspect authorization timestamps | No new authorization after stop; report in-flight |
| M04 | AT03/VN05 | Commit refusal while reservation pending, repeat with late completion | Queued work cancelled; no new authorization |
| M05 | AT03/VN05 | Simulate unavailable source and age 59/60/61s | Hold when unknown or stale; verify agreed boundary |
| M06 | AT03/VN05 | Set UTC clock to 01:59,02:00,10:59,11:00; check local window and shared cap | Only permitted local times and budgets |
| M07 | AT04 | Disconnect gateway after acceptance before response; retry same key | Hold for reconciliation, no duplicate submission |
| M08 | AT04 | Send forged receipt; crash worker and restart | Reject forged receipt, no duplicate |
| M09 | AT05 | Try self approval, wrong version, direct API and role bypass | Block all unauthorized attempts |
| M10 | AT05/VN05 | Render approved Vietnamese SMS at 70/71 and 134/135 units on devices | Diacritics preserved, actual billed segments recorded |
| M11 | AT05 | Open resume link without authentication; attempt alternate channel after refusal | No bypass; no unauthorized contact |
| M12 | VN05/AT04 | Race two workers and concurrent stop; inspect atomic ledger | At most one submission; no authorization after committed stop |

For each failure create Jira Bug with ID, severity, steps, expected/actual, commit, evidence and owner. After fix rerun original and related regression; close only with evidence.
