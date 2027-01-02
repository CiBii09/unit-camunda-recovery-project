import importlib.util
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from src.application_status import ApplicationStatusProvider


REPO_ROOT = Path(__file__).resolve().parents[1]
HOLDOUT_PATH = (
    REPO_ROOT
    / "testing-data"
    / "statistics"
    / "annex-e-experiment"
    / "src"
    / "holdout_suppression.py"
)

spec = importlib.util.spec_from_file_location("holdout", HOLDOUT_PATH)
holdout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(holdout)

secret = os.getenv(
    "HOLDOUT_SECRET",
    "test-secret-for-postman-at-least-32-bytes",
).encode("utf-8")
if len(secret) < 32:
    raise SystemExit("HOLDOUT_SECRET must contain at least 32 bytes")

applicant_key = None
for index in range(10000):
    candidate = f"POSTMAN_TREATMENT_{index}"
    bucket = holdout.hash_bucket(candidate, secret=secret)
    if holdout.arm_from_bucket(bucket) == "TREATMENT":
        applicant_key = candidate
        break

if applicant_key is None:
    raise SystemExit("Could not find a treatment applicant key")

provider = ApplicationStatusProvider(
    db_path=REPO_ROOT / "backend" / "data" / "application_status.db"
)
now = datetime.now(timezone.utc).isoformat()
opt_out_application_id = f"POSTMAN_APP_OPTOUT_{int(time.time())}"
opt_out_event_id = f"POSTMAN_OPTOUT_{int(time.time())}"

experiment_db = REPO_ROOT / "backend" / "data" / "experiment.db"
with holdout.connect(str(experiment_db)) as conn:
    conn.execute(
        "DELETE FROM suppression_list WHERE applicant_key = ?",
        (applicant_key,),
    )
    conn.commit()

for application_id, consent in (
    ("POSTMAN_APP_VALID", True),
    ("POSTMAN_APP_NO_CONSENT", False),
    (opt_out_application_id, True),
):
    existing = provider.get_status("BANK_A", applicant_key, application_id)
    version = 1 if existing is None else int(existing["version"]) + 1
    provider.update_status({
        "bank": "BANK_A",
        "applicant_key": applicant_key,
        "application_id": application_id,
        "status": "STARTED",
        "updated_at": now,
        "version": version,
        "consent": consent,
    })

collection_path = REPO_ROOT / "postman" / "consent-opt-out.postman_collection.json"
collection = json.loads(collection_path.read_text(encoding="utf-8"))
opt_out_item = next(
    item for item in collection["item"] if item["name"] == "5. Send opt-out event"
)
assignment_item = next(
    item
    for item in collection["item"]
    if item["name"] == "2. Assign valid treatment applicant"
)
assignment_body = json.loads(assignment_item["request"]["body"]["raw"])
assignment_body["applicant_key"] = applicant_key
assignment_item["request"]["body"]["raw"] = json.dumps(
    assignment_body, indent=2
)

opt_out_body = json.loads(opt_out_item["request"]["body"]["raw"])
opt_out_body.update({
    "applicant_key": applicant_key,
    "application_id": opt_out_application_id,
    "event_id": opt_out_event_id,
    "event_time": now,
    "ingestion_time": now,
})
opt_out_item["request"]["body"]["raw"] = json.dumps(
    opt_out_body, indent=2
)

collection_text = json.dumps(collection, ensure_ascii=False)
collection_path.write_text(collection_text, encoding="utf-8")

print(applicant_key)
