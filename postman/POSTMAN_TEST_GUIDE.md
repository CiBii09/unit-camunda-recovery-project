# Postman test guide - Consent / Opt-out / PII

## 1. Start services

Terminal 1 - mock SMS gateway:

```powershell
Set-Location E:\unit-camunda-recovery-project-main\mock-gateway
node server.js
```

Terminal 2 - backend:

```powershell
Set-Location E:\unit-camunda-recovery-project-main\backend
$env:PYTHONPATH="."
$env:BANK_WEBHOOK_SECRET="test-bank-webhook-secret-at-least-32-bytes"
$env:HOLDOUT_SECRET="test-secret-for-postman-at-least-32-bytes"
$env:WORKER_API_TOKEN="postman-worker-token"
$env:CUSTOMER_CONTACT_API_BASE_URL="http://localhost:4500"
$env:CUSTOMER_CONTACT_API_TOKEN="postman-worker-token"
python -m uvicorn src.api:app --host 0.0.0.0 --port 8080
```

Install dependencies if needed:

```powershell
python -m pip install fastapi uvicorn jsonschema tzdata httpx
```

## 2. Prepare consent test records

The SQLite status provider does not expose a public status mutation endpoint.
Use this deterministic setup script before importing the Postman collection.

```powershell
Set-Location E:\unit-camunda-recovery-project-main\backend
$env:PYTHONPATH="E:\unit-camunda-recovery-project-main\backend"
$env:HOLDOUT_SECRET="test-secret-for-postman-at-least-32-bytes"
python ..\postman\setup_postman_test.py
```

The setup script finds a treatment arm applicant key, writes both valid and
missing-consent application records into SQLite, and replaces placeholder
values in the Postman collection.

## 3. Import collection

Import:

```text
postman\consent-opt-out.postman_collection.json
```

Collection variables:

- `backendUrl`: `http://localhost:8080`
- `gatewayUrl`: `http://localhost:4500`
- `workerToken`: `postman-worker-token`
- `bankWebhookSecret`: the exact value of `BANK_WEBHOOK_SECRET`

Run all requests in collection order.

## 4. Expected evidence

| Request | Expected result |
|---|---|
| Health | 200, `status=healthy` |
| Assign valid treatment applicant | 200, assigned with opaque reference |
| Dispatch valid applicant | `allowed_for_next_gates=true` |
| Missing consent | `allowed_for_next_gates=false`, `BLOCK_CONSENT_MISSING` |
| Opt-out event | 200 accepted, or 503 if Camunda stop publishing is unavailable after the suppression record was persisted |
| Dispatch after opt-out | `BLOCK_SUPPRESSED:OPT_OUT` |
| SMS payload without token | 401 |
| Safety status | 200 and no phone/SMS fields |

## 5. CLI verification with Newman

```powershell
npx --yes newman run postman\consent-opt-out.postman_collection.json
```

Screenshots or Newman HTML output must be retained as evidence.
