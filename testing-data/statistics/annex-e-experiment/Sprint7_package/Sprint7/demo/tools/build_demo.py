"""Dung bo data demo (60 dong) tu bo QA 1.000 dong da duoc Backend import (QA_20261228_001).
Moi dong demo la BAN SAO NGUYEN VAN cua mot dong QA (khong sua gia tri), nen ket qua mong doi lay tu
ket qua THUC TE Backend da ghi cho dung dong do (import_results) + quyet dinh gui Sprint 4 (pipeline_decisions).
Chay: python3 build_demo.py <02_Test_Data_1000.csv> <QA_..._all_1000_row_results.csv> <pipeline_decisions.csv> <system_suppression_list.csv> <out_dir>
"""
import csv, hashlib, os, sys
from collections import OrderedDict, Counter

qa_path, res_path, pd_path, sup_path, out = sys.argv[1:6]
os.makedirs(out, exist_ok=True)
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
qa_rows = rd(qa_path)
HEADER = list(qa_rows[0].keys())
qa = OrderedDict((r["Record_ID"], r) for r in qa_rows)
res = {r["record_id"]: r for r in rd(res_path)}
p1 = {r["record_id"]: r for r in rd(pd_path) if r["pass"] == "1_first_delivery"}
sup_keys = {r["applicant_key"] for r in rd(sup_path)}
assert len(qa) == len(res) == len(p1) == 1000

def pick(n, pred, note):
    rows = [k for k, q in qa.items() if pred(q, res[k], p1[k])]
    # chon rai deu theo Event_Type de demo co nhieu loai su kien; on dinh (khong ngau nhien)
    by_et = OrderedDict()
    for k in rows:
        by_et.setdefault(qa[k]["Event_Type"], []).append(k)
    out_ = []
    i = 0
    while len(out_) < n and any(by_et.values()):
        for et in list(by_et):
            if by_et[et] and len(out_) < n:
                out_.append(by_et[et].pop(0))
    assert len(out_) == n, (note, len(out_))
    return out_

ok = lambda r: r["state"] == "PROCESSED"
NATURAL = {"APPLICATION_STARTED", "STEP_SUBMITTED", "EVIDENCE_ACCEPTED", "APPLICATION_PROGRESS", "AWAITING_APPLICANT", "AWAITING_BANK", "CONTACT_PREFERENCE_UPDATED"}   # S01/S02: loai su kien tu nhien cua ho so dang do dang
SC = [
 ("S01", "Thành công: hồ sơ đủ điều kiện, nhóm Treatment, được phép gửi nhắc", 10,
  lambda q, r, p: q["Expected_Label"] == "Eligible" and p["outcome"] == "ALLOW" and ok(r) and q["Event_Type"] in NATURAL),
 ("S02", "Đối chứng: hồ sơ đủ điều kiện, nhóm Control, giữ lại (Holdout), không gửi", 8,
  lambda q, r, p: q["Expected_Label"] == "Eligible" and p["outcome"] == "BLOCK_CONTROL_HOLDOUT" and ok(r) and q["Event_Type"] in NATURAL),
 ("S03", "Hồ sơ đã hoàn tất (trạng thái COMPLETED): không nhắc", 4,
  lambda q, r, p: q["Reason"] == "Completed" and ok(r)),
 ("S04", "Opt-out: khách đã từ chối nhận tin (Suppressed = True, có trong suppression_list)", 8,
  lambda q, r, p: q["Suppressed"] == "True" and ok(r) and q["Applicant_ID"] in sup_keys),
 ("S05", "Ngoại lệ: trạng thái nguồn cũ (stale) → SAFE_HOLD ở bước xử lý sự kiện", 5,
  lambda q, r, p: r["reason"] == "Application status is stale"),
 ("S06", "Ngoại lệ: APPLICATION_REJECTED trên hồ sơ WITHDRAWN → SAFE_HOLD (chuyển trạng thái không hợp lệ)", 3,
  lambda q, r, p: r["reason"] == "STATUS_TRANSITION_NOT_ALLOWED"),
 ("S07a", "Không xác định: nguồn gián đoạn (Source outage), không gửi", 3,
  lambda q, r, p: q["Reason"] == "Source outage"),
 ("S07b", "Không xác định: không đọc được tùy chọn liên hệ (Preference unavailable), không gửi", 3,
  lambda q, r, p: q["Reason"] == "Preference unavailable"),
 ("S07c", "Không xác định: chưa rõ quyền liên hệ (Unclear contact authority), không gửi", 3,
  lambda q, r, p: q["Reason"] == "Unclear contact authority"),
]
EXCL = ["Withdrawn", "Rejected", "Unverified contact", "No contact authority", "Shared route", "Identity hold", "Awaiting bank", "Prior episode in 30 days"]
for i, rs in enumerate(EXCL, 1):
    SC.append((f"S08{chr(96+i)}", f"Bị loại: {rs}", 1,
               (lambda rs: lambda q, r, p: q["Reason"] == rs and ok(r))(rs)))
NYE = [("Only 6h inactive", 2), ("Application >7 days", 1), ("Two prior reminders", 1), ("Less than 48h since reminder", 1)]
for i, (rs, n) in enumerate(NYE, 1):
    SC.append((f"S09{chr(96+i)}", f"Chưa đủ điều kiện: {rs}", n,
               (lambda rs: lambda q, r, p: q["Reason"] == rs and ok(r))(rs)))

chosen, scen_of = [], {}
for code, desc, n, pred in SC:
    for k in pick(n, lambda q, r, p, pred=pred: pred(q, r, p) and q["Record_ID"] not in scen_of, desc):
        scen_of[k] = (code, desc); chosen.append(k)
# S07 khong trung S05/S06 (khac ly do), nhung kiem tra duy nhat
assert len(chosen) == len(set(chosen)) == 60, len(chosen)
chosen.sort()

with open(os.path.join(out, "demo_events_60.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n"); w.writeheader()
    for k in chosen: w.writerow(qa[k])

def tier2(q, p):
    o = p["outcome"]
    if q["Suppressed"] == "True": return o + " (suppression OPT_OUT)"
    return o
EH = ["record_id", "event_id", "application_id", "event_type", "scenario_code", "scenario",
      "expected_label", "expected_event_state", "expected_event_reason", "expected_safe_hold",
      "expected_dispatch_outcome", "in_suppression_list", "expected_arm"]
with open(os.path.join(out, "demo_expected_results.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(EH)
    for k in chosen:
        q, r, p = qa[k], res[k], p1[k]
        w.writerow([k, q["Event_ID"], q["Application_ID"], q["Event_Type"], scen_of[k][0], scen_of[k][1], q["Expected_Label"],
                    r["state"], r["reason"], r["safe_hold"], tier2(q, p), "YES" if q["Applicant_ID"] in sup_keys else "NO", p["arm"] or ""])
cnt = Counter(scen_of[k][0][:3] for k in chosen)
print(len(chosen), dict(cnt))

# ---- Tham chieu tang 2 (mo phong Sprint 4): gan nhom + suppression cho cac ca demo. Chi de tham chieu / nap neu he thong co bo nap rieng.
sys_dir = os.path.dirname(os.path.abspath(sup_path))
asg_rows = {r["applicant_key"]: r for r in rd(os.path.join(sys_dir, "system_experiment_assignment.csv"))}
sup_rows = {r["applicant_key"]: r for r in rd(sup_path)}
with open(os.path.join(out, "demo_assignment_reference.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["applicant_key", "arm", "hash_bucket", "treatment_share_bp", "algorithm_version", "record_id"])
    for k in chosen:
        a = asg_rows.get(qa[k]["Applicant_ID"])
        if a: w.writerow([a["applicant_key"], a["arm"], a["hash_bucket"], a["treatment_share_bp"], a["algorithm_version"], k])
with open(os.path.join(out, "demo_suppression_reference.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["applicant_key", "reason", "source", "effective_at", "record_id"])
    for k in chosen:
        s_ = sup_rows.get(qa[k]["Applicant_ID"])
        if s_: w.writerow([s_["applicant_key"], s_["reason"], s_["source"], s_["effective_at"], k])
