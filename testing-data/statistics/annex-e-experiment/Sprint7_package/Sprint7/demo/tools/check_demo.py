"""Kiem tra bo demo: (1) moi dong demo giong het dong goc QA; (2) ket qua mong doi khop ket qua Backend thuc te va quyet dinh gui Sprint 4;
(3) duy nhat khoa; (4) phu du loai ca (thanh cong, ngoai le, opt-out, holdout, ...).
Chay: python3 check_demo.py <demo_events_60.csv> <demo_expected_results.csv> <02_Test_Data_1000.csv> <import_results.csv> <pipeline_decisions.csv> <suppression_list.csv>
"""
import csv, sys
from collections import Counter
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
demo, exp, qa, res, pd, sup = (rd(p) for p in sys.argv[1:7])
qa = {r["Record_ID"]: r for r in qa}; res = {r["record_id"]: r for r in res}
p1 = {r["record_id"]: r for r in pd if r["pass"] == "1_first_delivery"}; sup = {r["applicant_key"] for r in sup}
fails = []
def chk(name, cond, detail=""):
    print(("OK   " if cond else "LOI  ") + name + (f" ({detail})" if detail else ""))
    if not cond: fails.append(name)
chk("60 dong demo, 60 dong ket qua mong doi", len(demo) == len(exp) == 60)
chk("Record_ID / Event_ID / Application_ID / Applicant_ID duy nhat", all(len({r[k] for r in demo}) == 60 for k in ("Record_ID", "Event_ID", "Application_ID", "Applicant_ID")))
chk("Moi dong demo giong het dong goc cua bo QA", all(r == qa[r["Record_ID"]] for r in demo))
chk("Thu tu dong demo = thu tu ket qua mong doi", [r["Record_ID"] for r in demo] == [r["record_id"] for r in exp])
bad = 0
for e in exp:
    k = e["record_id"]; r = res[k]; p = p1[k]; q = qa[k]
    ok = (e["expected_event_state"] == r["state"] and e["expected_event_reason"] == r["reason"] and e["expected_safe_hold"] == r["safe_hold"]
          and e["expected_dispatch_outcome"].split(" (")[0] == p["outcome"] and e["expected_label"] == q["Expected_Label"]
          and (e["in_suppression_list"] == "YES") == (q["Applicant_ID"] in sup) and e["event_id"] == q["Event_ID"])
    bad += not ok
chk("Ket qua mong doi khop ket qua Backend (945/55) va quyet dinh gui Sprint 4 cho tung dong", bad == 0, f"{bad} dong lech")
c = Counter(e["scenario_code"][:3] for e in exp)
need = {"S01": "thanh cong", "S02": "doi chung/holdout", "S04": "opt-out", "S05": "ngoai le stale", "S06": "ngoai le chuyen trang thai"}
for code, name in need.items(): chk(f"Co ca {name}", c[code] > 0, f"{c[code]} dong")
chk("Opt-out: tat ca dong Suppressed=True va nam trong suppression_list", all(qa[e['record_id']]["Suppressed"] == "True" and e["in_suppression_list"] == "YES" for e in exp if e["scenario_code"] == "S04"))
chk("Khong co ca nao co ALLOW ngoai nhom Eligible", all(e["expected_label"] == "Eligible" for e in exp if e["expected_dispatch_outcome"] == "ALLOW"))
chk("Ket qua SAFE_HOLD chi o ca ngoai le S05/S06", {e["scenario_code"] for e in exp if e["expected_safe_hold"] == "True"} == {"S05", "S06"})
print("TONG HOP:", "TAT CA DAT" if not fails else f"{len(fails)} loi")
sys.exit(1 if fails else 0)
