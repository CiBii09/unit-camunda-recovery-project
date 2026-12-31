"""Replay toan bo su kien lich su qua EventProcessor THAT cua Backend de doi soat chuan su kien.
Can thu muc backend/ (src + schemas) cua nhom. Chay: python replay_check.py <backend_dir> <data_dir> <out_dir>"""
import csv, json, os, sys, collections
from datetime import datetime, timedelta, timezone
backend, data, out = sys.argv[1:4]
sys.path.insert(0, backend)
from src.event_processor import EventProcessor
from src.application_status import ApplicationStatusProvider

apps = {a["application_id"]: a for a in csv.DictReader(open(os.path.join(data, "historical_applications.csv"), encoding="utf-8"))}
events = list(csv.DictReader(open(os.path.join(data, "historical_events.csv"), encoding="utf-8")))
tz = lambda s: datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
events.sort(key=lambda e: (tz(e["ingestion_time"]), e["application_id"], int(e["sequence"])))
prov = ApplicationStatusProvider(); proc = EventProcessor(prov)
ver = collections.Counter(); res = collections.Counter(); reasons = collections.Counter(); by_cohort = collections.defaultdict(collections.Counter)
status_of = {"AWAITING_APPLICANT": "AWAITING_APPLICANT", "AWAITING_BANK": "AWAITING_BANK", "APPLICATION_COMPLETED": "COMPLETED",
             "APPLICATION_REJECTED": "REJECTED", "APPLICATION_WITHDRAWN": "WITHDRAWN", "APPLICATION_EXPIRED": "EXPIRED",
             "APPLICATION_BLOCKED": "BLOCKED"}
cur = {}
for e in events:
    a = apps[e["application_id"]]
    ev = {k: e[k] for k in ("bank", "applicant_key", "application_id", "event_id", "event_type", "source", "schema_version",
                            "event_time", "ingestion_time")}
    ev["sequence"] = int(e["sequence"])
    for k in ("account_type", "channel"):
        if e[k]: ev[k] = e[k]
    for k in ("source_confirmed", "opt_out"):
        if e[k]: ev[k] = e[k] == "True"
    now = tz(e["ingestion_time"])
    cur[e["application_id"]] = status_of.get(e["event_type"], cur.get(e["application_id"], "PROGRESSING"))
    if a["source_status_available"] == "1":   # nguon trang thai co san; sai khac: Outage -> khong co ban ghi (fail closed)
        age = int(a["status_age_seconds"])
        prov.update_status({"bank": ev["bank"], "applicant_key": ev["applicant_key"], "application_id": ev["application_id"],
                            "status": cur[e["application_id"]], "version": ev["sequence"],
                            "updated_at": (now - timedelta(seconds=age)).isoformat().replace("+00:00", "Z")})
    r = proc.process_event(ev, now=now)
    res[r["status"]] += 1; reasons[r["reason"]] += 1; by_cohort[a["cohort_label"]][r["status"]] += 1
summary = {"events": len(events), "status": dict(res), "reasons": dict(reasons),
           "by_cohort": {k: dict(v) for k, v in by_cohort.items()},
           "note": "Chay cuc bo bang code Backend tren du lieu tong hop; Outage = khong co ban ghi trang thai; Status_Age 180s = trang thai cu."}
json.dump(summary, open(os.path.join(out, "replay_check.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(summary, indent=1, ensure_ascii=False))
