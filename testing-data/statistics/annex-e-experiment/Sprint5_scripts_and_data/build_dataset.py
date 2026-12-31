"""
Sprint 5 - Dung bo du lieu lich su doi soat (historical replay) TONG HOP.

Dau vao : 02_Test_Data_1000.csv (QA, nhan SYNTHETIC_NOT_BANK_LABELED) + holdout_suppression.py (Sprint 2)
Dau ra  : data/historical_events.csv        - 1 dong / su kien, dung chuan common_event.schema.json
          data/historical_applications.csv  - 1 dong / ho so: nhan nhom, nhom thi nghiem, ket qua (de DOI SOAT)
          data/experiment_assignment.csv    - bang gan nhom da dong bang (xuat tu SQLite)
          data/experiment.db                - SQLite cua module Holdout (nguon su that cua viec chia nhom)

KET QUA (mo tai khoan) la TONG HOP theo mo hinh sinh du lieu (DGP) duoc khai bao ben duoi.
Muc dich: kiem thu duong ong replay + script ITT. KHONG phai bang chung hieu qua that.

Chay: python build_dataset.py <02_Test_Data_1000.csv> <thu_muc_dau_ra>
"""
import csv, hashlib, hmac, importlib.util, json, os, random, sys
from collections import Counter
from datetime import datetime, timedelta

# ----------------------------------------------------------------- THAM SO DGP (khai bao, khong an)
SEED = "S5-REPLAY-v1"
WINDOW_DAYS = 14                 # cua so quan sat, khoa co dinh
P_COMPLETE_BASE = 0.20           # ty le hoan tat nen trong 14 ngay (gia dinh 8.2)
TRUE_EFFECT_IF_DELIVERED = 0.05  # +5 diem % neu tin NHAN DUOC (gia dinh 8.2)
P_DELIVERED_TREATMENT = 0.7778    # xac suat tin toi noi voi nhom Treatment du dieu kien
P_IDENTITY_VERIFIED = 0.97       # ti le hoan tat duoc NGUON CO THAM QUYEN xac nhan (RFP: completed = TK duoc ngan hang duyet, xac nhan boi su kien nguon va ma ho so); con lai khong tinh
EDGE_UNVERIFIED = 3              # so ca bien: hoan tat CHUA duoc nguon co tham quyen xac nhan (khong duoc tinh)
EDGE_AT_END = 2                  # so ca bien: hoan tat dung thoi diem T0 + 14 ngay (nam NGOAI cua so)
P_LATE_COMPLETION = 0.03         # hoan tat SAU cua so 14 ngay (phai bi loai khoi ITT)
P_WITHDRAW_POST = 0.04
P_EXPIRE_POST = 0.25
P_OPTOUT_TREATED = 0.02          # tac hai: tu choi nhan tin sau khi nhan nhac (Treatment, tin toi noi)
P_OPTOUT_OTHER = 0.002           # nen: tu choi tu nhien o cac truong hop con lai
OPAQUE_REF_SECRET = b"ref-secret-change-me"   # that su: secret manager, KHONG commit

EXCEL_EPOCH = datetime(1899, 12, 30)
LABEL_MAP = {"Eligible": "ELIGIBLE", "Excluded": "EXCLUDED",
             "NotYetEligible": "NOT_YET_ELIGIBLE", "Unknown": "SOURCE_UNKNOWN"}


def ser(x):
    return EXCEL_EPOCH + timedelta(days=float(x))


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def flag(v):
    return str(v).strip().lower() in {"true", "1", "1.0"}


def opaque_ref(application_id):
    d = hmac.new(OPAQUE_REF_SECRET, application_id.encode(), hashlib.sha256).hexdigest()
    return "REF-" + d[:12].upper()


def load_holdout(path):
    spec = importlib.util.spec_from_file_location("holdout_suppression", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build(csv_path, out_dir, holdout_path):
    os.makedirs(out_dir, exist_ok=True)
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig", newline="")))
    H = load_holdout(holdout_path)
    db = os.path.join(out_dir, "experiment.db")
    if os.path.exists(db):
        os.remove(db)
    conn = H.connect(db)

    events, apps = [], []
    edge = {"unverified_completion": 0, "completion_at_window_end": 0}   # ca bien co dinh de kiem thu quy tac
    for i, r in enumerate(rows, 1):
        rng = random.Random(f"{SEED}|{r['Application_ID']}")
        t0 = ser(r["Ingestion_Time_UTC"]).replace(microsecond=0)    # thoi diem ra quyet dinh nhac
        label = LABEL_MAP[r["Expected_Label"]]
        base = dict(bank=r["Bank_ID"], applicant_key=r["Applicant_ID"], application_id=r["Application_ID"],
                    source="HIST_REPLAY_SYNTH", schema_version="v1")
        ev = []   # (time, type, extra)

        def add(t, typ, **extra):
            ev.append((t, typ, extra))

        # ---- lich su TRUOC T0
        start = t0 - timedelta(hours=int(r["Application_Age_Hours"]))
        add(start, "APPLICATION_STARTED")
        add(start + timedelta(minutes=15), "STEP_SUBMITTED")
        if r["Application_Status"] == "COMPLETED" or rng.random() < 0.6:
            add(start + timedelta(hours=1), "EVIDENCE_ACCEPTED")
        prog = t0 - timedelta(hours=int(r["Hours_Since_Progress"]))
        add(prog, "APPLICATION_PROGRESS")
        st = r["Application_Status"]
        pre_type = {"AWAITING_APPLICANT": "AWAITING_APPLICANT", "AWAITING_BANK": "AWAITING_BANK",
                    "COMPLETED": "APPLICATION_COMPLETED", "REJECTED": "APPLICATION_REJECTED",
                    "WITHDRAWN": "APPLICATION_WITHDRAWN"}[st]
        extra = {"account_type": "VND_PAYMENT", "source_confirmed": True} if st == "COMPLETED" else {}
        add(prog + timedelta(minutes=5), pre_type, **extra)
        if flag(r["Identity_Hold"]):
            add(prog + timedelta(minutes=10), "APPLICATION_BLOCKED")
        if flag(r["Suppressed"]):
            add(prog + timedelta(minutes=20), "CONTACT_PREFERENCE_UPDATED", channel="SMS", opt_out=True)
        elif rng.random() < 0.2:
            add(prog + timedelta(minutes=20), "CONTACT_PREFERENCE_UPDATED", channel="SMS", opt_out=False)

        # ---- chia nhom (chi nguoi du dieu kien), dong bang bang module Holdout
        arm, bucket, window_end = "", "", ""
        delivered = completed = optout = 0
        completed_at = ""
        if label == "ELIGIBLE":
            a = H.assign(conn, r["Applicant_ID"], r["Application_ID"], True, now=t0)
            arm, bucket = a["arm"], a["hash_bucket"]
            window_end = iso(t0 + timedelta(days=WINDOW_DAYS))
            if arm == "TREATMENT":
                delivered = int(rng.random() < P_DELIVERED_TREATMENT)
            p = P_COMPLETE_BASE + (TRUE_EFFECT_IF_DELIVERED if delivered else 0.0)
            win = WINDOW_DAYS * 24 * 3600
            if rng.random() < p:
                t = t0 + timedelta(seconds=rng.randint(3600, win - 1))
                ver = rng.random() < P_IDENTITY_VERIFIED
                if edge["unverified_completion"] < EDGE_UNVERIFIED:      # ca bien: hoan tat chua xac thuc danh tinh
                    ver = False
                    edge["unverified_completion"] += 1
                add(t, "APPLICATION_COMPLETED", account_type="VND_PAYMENT", source_confirmed=ver)
                if ver:
                    completed, completed_at = 1, iso(t)
            elif edge["completion_at_window_end"] < EDGE_AT_END:           # ca bien: dung moc T0+14 ngay (cua so mo o cuoi)
                add(t0 + timedelta(days=WINDOW_DAYS), "APPLICATION_COMPLETED", account_type="VND_PAYMENT",
                    source_confirmed=True)
                edge["completion_at_window_end"] += 1
            else:
                u = rng.random()
                if u < P_LATE_COMPLETION:        # ngoai cua so -> khong tinh
                    t = t0 + timedelta(days=WINDOW_DAYS, seconds=rng.randint(3600, 5 * 86400))
                    add(t, "APPLICATION_COMPLETED", account_type="VND_PAYMENT", source_confirmed=True)
                elif u < P_LATE_COMPLETION + P_WITHDRAW_POST:
                    add(t0 + timedelta(seconds=rng.randint(3600, win - 1)), "APPLICATION_WITHDRAWN")
                elif rng.random() < P_EXPIRE_POST:
                    add(t0 + timedelta(seconds=rng.randint(7 * 86400, 7 * 86400 + 3600)), "APPLICATION_EXPIRED")   # RFP/dac ta: het han 7 ngay sau T0
            p_opt = P_OPTOUT_TREATED if (arm == "TREATMENT" and delivered) else P_OPTOUT_OTHER
            if rng.random() < p_opt:
                optout = 1
                add(t0 + timedelta(seconds=rng.randint(300, 2 * 86400)), "CONTACT_PREFERENCE_UPDATED",
                    channel="SMS", opt_out=True)

        # ---- danh so sequence lien tuc theo ho so, ghi su kien
        ev.sort(key=lambda x: x[0])
        for n, (t, typ, extra) in enumerate(ev, 1):
            e = dict(base, event_id=f"HEVT{i:05d}{n:02d}", event_type=typ, event_time=iso(t),
                     ingestion_time=iso(t + timedelta(seconds=rng.randint(5, 60))), sequence=n)
            e.update(extra)
            events.append(e)

        apps.append(dict(
            application_id=r["Application_ID"], applicant_key=r["Applicant_ID"],
            opaque_ref=opaque_ref(r["Application_ID"]), cohort_label=label, label_reason=r["Reason"],
            source_status_available=int(not flag(r["Outage"])), status_age_seconds=r["Status_Age_Seconds"],
            arm=arm, hash_bucket=bucket, index_time=iso(t0), window_end=window_end,
            sms_delivered=delivered, verified_completion_in_window=completed, completed_at=completed_at,
            opt_out_in_window=optout, n_events=len(ev), dataset_type="SYNTHETIC_NOT_BANK_LABELED",
            outcome_source="DGP_SYNTHETIC"))

    # ---- xuat
    ev_cols = ["bank", "applicant_key", "application_id", "event_id", "event_type", "source", "schema_version",
               "event_time", "ingestion_time", "sequence", "account_type", "source_confirmed", "channel", "opt_out"]
    with open(os.path.join(out_dir, "historical_events.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=ev_cols, extrasaction="raise")
        w.writeheader()
        w.writerows(events)
    with open(os.path.join(out_dir, "historical_applications.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(apps[0].keys()))
        w.writeheader()
        w.writerows(apps)
    cur = conn.execute("SELECT experiment_id, applicant_key, arm, index_application_id, hash_bucket, "
                       "treatment_share_bp, assigned_at, algorithm_version FROM experiment_assignment ORDER BY applicant_key")
    with open(os.path.join(out_dir, "experiment_assignment.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([d[0] for d in cur.description])
        w.writerows(cur.fetchall())
    summary = dict(events=len(events), applications=len(apps),
                   event_types=dict(Counter(e["event_type"] for e in events)),
                   cohorts=dict(Counter(a["cohort_label"] for a in apps)),
                   arms=dict(Counter(a["arm"] for a in apps if a["arm"])), edge_cases=edge)
    json.dump(summary, open(os.path.join(out_dir, "build_summary.json"), "w"), indent=1, ensure_ascii=False)
    return summary


if __name__ == "__main__":
    csv_path, out_dir = sys.argv[1], sys.argv[2]
    holdout = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "holdout_suppression.py")
    print(json.dumps(build(csv_path, out_dir, holdout), indent=1, ensure_ascii=False))
