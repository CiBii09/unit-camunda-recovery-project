"""Doi soat cuoi ky Sprint 7 (cong thuc song). Chay:
python3 build_reconciliation.py <02_Test_Data_1000.csv> <import_results.csv> <s4_logs_dir> <export_dir> <out.xlsx>
Nguon: A = CSV QA (dau vao), B = ket qua import cua Backend (Hanh, batch QA_20261228_001), C = log mo phong Sprint 4 (assignment, suppression, dispatch),
D = export noi bo 4/3/3/3 cua Backend. Moi chi tieu so sanh hai gia tri doc lap; 'Khop' khi chenh lech < 1e-6."""
import csv, hashlib, math, os, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from collections import Counter

qa_p, res_p, logs, exp_d, outp = sys.argv[1:6]
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
qa = rd(qa_p); res = {r["record_id"]: r for r in rd(res_p)}
pd = rd(os.path.join(logs, "pipeline_decisions.csv"))
p1 = {r["record_id"]: r for r in pd if r["pass"] == "1_first_delivery"}
p2 = {r["record_id"]: r for r in pd if r["pass"] == "2_redelivery"}
asg = rd(os.path.join(logs, "system_experiment_assignment.csv"))
sup = rd(os.path.join(logs, "system_suppression_list.csv"))
dsp = rd(os.path.join(logs, "system_dispatch_decision_log.csv"))
supk = {r["applicant_key"] for r in sup}
exp = {n: rd(os.path.join(exp_d, n + ".csv")) for n in ("event_inbox", "episodes", "episode_events", "domain_evidence", "experiment_assignment", "suppression_list", "dispatch_decision_log")}
meta_sha = __import__("json").load(open(os.path.join(logs, "run_meta.json")))["input_sha256"]
sha = hashlib.sha256(open(qa_p, "rb").read()).hexdigest()

NAVY = "2B2D6E"; HDR = PatternFill("solid", fgColor=NAVY); HF = Font(bold=True, color="FFFFFF", name="Calibri", size=11)
NOTE = Font(italic=True, color="555555", name="Calibri", size=10); BOLD = Font(bold=True, name="Calibri", size=11)
INP = Font(color="0000FF", name="Calibri", size=11)
thin = Side(style="thin", color="BBBBBB"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="center"); TOP = Alignment(wrap_text=True, vertical="top")
def hdr(ws, row, vals, widths=None):
    for k, v in enumerate(vals, 1):
        c = ws.cell(row, k, v); c.fill, c.font, c.alignment = HDR, HF, WRAP
    if widths:
        for k, w in enumerate(widths): ws.column_dimensions[chr(65 + k)].width = w

wb = Workbook()
# ------------------------------------------------------------ Du_lieu_1000
d = wb.active; d.title = "Du_lieu_1000"
cols = ["record_id", "event_id", "application_id", "event_type", "state", "reason", "safe_hold",             # A-G: ket qua import (Backend)
        "qa_event_type", "qa_event_id", "qa_application_id", "qa_label", "qa_reason", "qa_status", "qa_suppressed", "qa_status_age", "qa_outage",  # H-P
        "pipeline_outcome_lan1", "pipeline_arm", "pipeline_outcome_giao_lai", "co_trong_suppression", "state_du_doan_theo_luat", "lech"]            # Q-V
hdr(d, 1, cols, [10, 11, 13, 28, 11, 34, 9, 28, 11, 13, 15, 26, 20, 11, 11, 9, 26, 11, 24, 11, 14, 7])
for i, q in enumerate(qa, 2):
    k = q["Record_ID"]; r = res[k]
    row = [k, r["event_id"], r["application_id"], r["event_type"], r["state"], r["reason"], r["safe_hold"],
           q["Event_Type"], q["Event_ID"], q["Application_ID"], q["Expected_Label"], q["Reason"], q["Application_Status"], q["Suppressed"],
           int(q["Status_Age_Seconds"]), q["Outage"], p1[k]["outcome"], p1[k]["arm"], p2[k]["outcome"], "YES" if q["Applicant_ID"] in supk else "NO"]
    for j, v in enumerate(row, 1): d.cell(i, j, v)
    d.cell(i, 21, f'=IF(O{i}=180,"SAFE_HOLD",IF(AND(H{i}="APPLICATION_REJECTED",M{i}="WITHDRAWN"),"SAFE_HOLD","PROCESSED"))')
    d.cell(i, 22, f'=IF(U{i}=E{i},0,1)')
d.freeze_panes = "B2"; N = len(qa); L = N + 1
R = lambda col: f"Du_lieu_1000!${col}$2:${col}${L}"
# ------------------------------------------------------------ Gan_nhom (mo phong Sprint 4)
g = wb.create_sheet("Gan_nhom_mo_phong")
hdr(g, 1, ["assignment_id", "experiment_id", "applicant_key", "arm", "index_application_id", "hash_bucket", "treatment_share_bp", "assigned_at", "algorithm_version"], [13, 24, 14, 12, 18, 12, 18, 20, 18])
for i, a in enumerate(asg, 2):
    for j, k in enumerate(["assignment_id", "experiment_id", "applicant_key", "arm", "index_application_id", "hash_bucket", "treatment_share_bp", "assigned_at", "algorithm_version"], 1):
        g.cell(i, j, int(a[k]) if k in ("assignment_id", "hash_bucket", "treatment_share_bp") else a[k])
GL = len(asg) + 1; G = lambda col: f"Gan_nhom_mo_phong!${col}$2:${col}${GL}"
# ------------------------------------------------------------ Export_noi_bo
e = wb.create_sheet("Export_noi_bo")
hdr(e, 1, ["Bảng export", "Số dòng", "Ghi chú"], [34, 12, 90])
exn = [("event_inbox", "4 dòng: 3 PROCESSED, 1 SAFE_HOLD (EVENT_API_001, test API 13/12/2026, không có episode)"), ("episodes", "3 dòng; cột current_status để trống"),
       ("episode_events", "3 dòng; source = E2E_LOCAL_TEST, SPRINT6_SYNTHETIC_E2E, SPRINT6_E2E_TEST (test cục bộ)"), ("domain_evidence", "3 dòng"),
       ("experiment_assignment", "Rỗng (chỉ có tiêu đề): bảng không có bản ghi trong lần export; dùng log mô phỏng"), ("suppression_list", "Rỗng: dùng log mô phỏng"), ("dispatch_decision_log", "Rỗng: dùng log mô phỏng")]
for i, (n, note) in enumerate(exn, 2):
    e.cell(i, 1, n); e.cell(i, 2, len(exp[n])); e.cell(i, 3, note).alignment = WRAP
e.cell(10, 1, "event_inbox (chi tiết)").font = BOLD
hdr(e, 11, ["event_id", "state", "có episode_events?", "có domain_evidence?", "có trong bộ QA 1.000 dòng?"], None)
for c_, w in zip("ABCDE", (42, 14, 20, 22, 26)): e.column_dimensions[c_].width = w
ep_ids = {r["event_id"] for r in exp["episode_events"]}; de_ids = {r["event_id"] for r in exp["domain_evidence"]}
for i, r in enumerate(exp["event_inbox"], 12):
    e.cell(i, 1, r["event_id"]); e.cell(i, 2, r["state"])
    e.cell(i, 3, f'=IF(COUNTIF($A$22:$A$24,A{i})>0,"YES","NO")'); e.cell(i, 4, f'=IF(COUNTIF($A$27:$A$29,A{i})>0,"YES","NO")')
    e.cell(i, 5, f'=IF(COUNTIF({R("I")},A{i})>0,"YES","NO")')
e.cell(21, 1, "episode_events.event_id").font = BOLD
for i, r in enumerate(exp["episode_events"], 22): e.cell(i, 1, r["event_id"]); e.cell(i, 2, r["source"])
e.cell(26, 1, "domain_evidence.event_id").font = BOLD
for i, r in enumerate(exp["domain_evidence"], 27): e.cell(i, 1, r["event_id"])
# ------------------------------------------------------------ Tong_hop
t = wb.create_sheet("Tong_hop", 0)
hdr(t, 1, ["Mã", "Chỉ tiêu", "Giá trị A", "Giá trị B", "Chênh lệch", "Kết quả", "Nguồn A → nguồn B / ghi chú"], [7, 66, 14, 14, 12, 10, 80])
rows = []   # (ma, chi tieu, formulaA, formulaB, note)
def sec(title): rows.append(("SEC", title))
def add(ma, name, a, b, note): rows.append((ma, name, a, b, note))
sec("TẦNG 1 - Xử lý sự kiện (Backend nhận 1.000 sự kiện của bộ QA; kết quả import của Backend, batch QA_20261228_001)")
add("D01", "Tổng dòng: kết quả import so với CSV QA", f'=COUNTA({R("B")})', f'=COUNTA({R("I")})', "Kết quả import → CSV QA (không thiếu dòng)")
add("D02", "Event_ID duy nhất (không trùng)", f'=SUMPRODUCT(1/COUNTIF({R("B")},{R("B")}))', f'=COUNTA({R("B")})', "Số Event_ID khác nhau → tổng dòng")
add("D03", "Application_ID duy nhất (không trùng)", f'=SUMPRODUCT(1/COUNTIF({R("C")},{R("C")}))', f'=COUNTA({R("C")})', "Số Application_ID khác nhau → tổng dòng")
add("D04", "Event_ID của kết quả import khớp Event_ID CSV QA từng dòng", f'=SUMPRODUCT(--({R("B")}={R("I")}))', f'=COUNTA({R("I")})', "Số dòng khớp → tổng dòng")
add("D05", "Event_type kết quả import khớp event_type CSV QA từng dòng", f'=SUMPRODUCT(--({R("D")}={R("H")}))', f'=COUNTA({R("H")})', "Số dòng khớp → tổng dòng")
add("D06", "PROCESSED + SAFE_HOLD = tổng dòng (không có trạng thái khác)", f'=COUNTIF({R("E")},"PROCESSED")+COUNTIF({R("E")},"SAFE_HOLD")', f'=COUNTA({R("E")})', "Tổng hai trạng thái → tổng dòng")
add("D07", "Số dòng ACCEPTED/PROCESSED (Backend báo 945)", f'=COUNTIF({R("E")},"PROCESSED")', 945, "File kết quả → báo cáo của Backend 29/12/2026")
add("D08", "Số dòng SAFE_HOLD (Backend báo 55)", f'=COUNTIF({R("E")},"SAFE_HOLD")', 55, "File kết quả → báo cáo của Backend 29/12/2026")
add("D09", "SAFE_HOLD do trạng thái cũ (stale) so với số dòng QA có Status_Age = 180 s", f'=COUNTIF({R("F")},"Application status is stale")', f'=COUNTIF({R("O")},180)', "File kết quả → CSV QA")
add("D10", "SAFE_HOLD do chuyển trạng thái không hợp lệ so với số dòng QA có REJECTED trên WITHDRAWN", f'=COUNTIF({R("F")},"STATUS_TRANSITION_NOT_ALLOWED")', f'=COUNTIFS({R("H")},"APPLICATION_REJECTED",{R("M")},"WITHDRAWN")', "File kết quả → CSV QA (5 dòng: REC0332, 0392, 0452, 0512, 0572)")
add("D11", "Tổng SAFE_HOLD = stale + chuyển trạng thái (không còn dòng chưa giải thích)", f'=COUNTIF({R("E")},"SAFE_HOLD")', f'=COUNTIF({R("F")},"Application status is stale")+COUNTIF({R("F")},"STATUS_TRANSITION_NOT_ALLOWED")', "55 = 50 + 5")
add("D12", "Số dòng mà trạng thái dự đoán theo luật khác trạng thái thực tế", f'=SUM({R("V")})', 0, "Luật: Status_Age = 180 hoặc REJECTED trên WITHDRAWN → SAFE_HOLD; còn lại PROCESSED. Phải bằng 0")
sec("TẦNG 2 - Phân loại và quyết định gửi (log MÔ PHỎNG của Sprint 4; Backend dùng dữ liệu mô phỏng)")
add("Q01", "Đủ điều kiện (Eligible): nhãn QA so với quyết định ALLOW + BLOCK_CONTROL_HOLDOUT", f'=COUNTIF({R("K")},"Eligible")', f'=COUNTIF({R("Q")},"ALLOW")+COUNTIF({R("Q")},"BLOCK_CONTROL_HOLDOUT")', "CSV QA → pipeline_decisions lần giao đầu")
add("Q02", "Bị loại (Excluded)", f'=COUNTIF({R("K")},"Excluded")', f'=COUNTIF({R("Q")},"NOT_ELIGIBLE:Excluded")', "CSV QA → pipeline_decisions")
add("Q03", "Chưa đủ điều kiện (NotYetEligible)", f'=COUNTIF({R("K")},"NotYetEligible")', f'=COUNTIF({R("Q")},"NOT_ELIGIBLE:NotYetEligible")', "CSV QA → pipeline_decisions")
add("Q04", "Không xác định (Unknown)", f'=COUNTIF({R("K")},"Unknown")', f'=COUNTIF({R("Q")},"NOT_ELIGIBLE:Unknown")', "CSV QA → pipeline_decisions")
add("Q05", "Bảng gán nhóm: số dòng so với số hồ sơ đủ điều kiện", f'=COUNTA({G("C")})', f'=COUNTIF({R("K")},"Eligible")', "Gán nhóm mô phỏng → CSV QA")
add("Q06", "Bảng gán nhóm: applicant_key duy nhất", f'=SUMPRODUCT(1/COUNTIF({G("C")},{G("C")}))', f'=COUNTA({G("C")})', "Mỗi người một nhóm, không đổi")
add("Q07", "Nhóm Treatment so với quyết định ALLOW", f'=COUNTIF({G("D")},"TREATMENT")', f'=COUNTIF({R("Q")},"ALLOW")', "Gán nhóm → pipeline_decisions")
add("Q08", "Nhóm Control so với quyết định BLOCK_CONTROL_HOLDOUT", f'=COUNTIF({G("D")},"CONTROL")', f'=COUNTIF({R("Q")},"BLOCK_CONTROL_HOLDOUT")', "Gán nhóm → pipeline_decisions")
add("Q09", "SRM: p-value (kỳ vọng 50:50) so với giá trị tính lại bằng Python", f'=CHIDIST((COUNTIF({G("D")},"TREATMENT")-COUNTA({G("D")})/2)^2/(COUNTA({G("D")})/2)+(COUNTIF({G("D")},"CONTROL")-COUNTA({G("D")})/2)^2/(COUNTA({G("D")})/2),1)', None, "Công thức bảng tính → Python (chi bình phương, df = 1); cảnh báo nếu p < 0,001")
add("Q10", "Suppression OPT_OUT so với dòng QA Suppressed = True", f'=COUNTIF({R("T")},"YES")', f'=COUNTIF({R("N")},"True")', "Suppression list mô phỏng → CSV QA")
add("Q11", "Dòng Suppressed = True đều thuộc nhóm Bị loại", f'=COUNTIFS({R("N")},"True",{R("K")},"Excluded")', f'=COUNTIF({R("N")},"True")', "Không gửi cho người đã từ chối")
add("Q12", "Gửi nhầm: ALLOW cho hồ sơ không phải Eligible (phải = 0)", f'=COUNTIFS({R("Q")},"ALLOW",{R("K")},"<>Eligible")', 0, "AT 02")
add("Q13", "Gửi cho nhóm Không xác định (phải = 0)", f'=COUNTIFS({R("Q")},"ALLOW",{R("K")},"Unknown")', 0, "Giữ an toàn")
add("Q14", "Giao lại cùng sự kiện: bị chặn trùng so với số ALLOW lần đầu", f'=COUNTIF({R("S")},"BLOCK_DUP_EVENT")', f'=COUNTIF({R("Q")},"ALLOW")', "Không gửi hai lần cho một sự kiện")
add("Q15", "dispatch_decision_log: 2 lần giao × số hồ sơ đủ điều kiện", len(dsp), f'=2*COUNTIF({R("K")},"Eligible")', "Log mô phỏng → CSV QA")
add("Q16", "SHA-256 file đầu vào (1 = trùng với bản đã chạy ở Sprint 4)", 1 if sha == meta_sha else 0, 1, f"Băm lại CSV QA: {sha[:16]}… so với run_meta.json")
sec("TẦNG 3 - Export nội bộ Backend (4/3/3/3; bản ghi test cục bộ, không phải E2E thật)")
add("E01", "event_inbox: tổng dòng = PROCESSED + SAFE_HOLD", "=Export_noi_bo!B2", '=COUNTIF(Export_noi_bo!B12:B15,"PROCESSED")+COUNTIF(Export_noi_bo!B12:B15,"SAFE_HOLD")', "4 = 3 + 1")
add("E02", "Số PROCESSED trong inbox so với số episodes", '=COUNTIF(Export_noi_bo!B12:B15,"PROCESSED")', "=Export_noi_bo!B3", "Mỗi sự kiện đã xử lý có một episode")
add("E03", "Số episodes so với episode_events", "=Export_noi_bo!B3", "=Export_noi_bo!B4", "")
add("E04", "Số episode_events so với domain_evidence", "=Export_noi_bo!B4", "=Export_noi_bo!B5", "")
add("E05", "Mỗi event PROCESSED có trong episode_events và domain_evidence", '=COUNTIFS(Export_noi_bo!B12:B15,"PROCESSED",Export_noi_bo!C12:C15,"YES",Export_noi_bo!D12:D15,"YES")', '=COUNTIF(Export_noi_bo!B12:B15,"PROCESSED")', "Không mất bằng chứng")
add("E06", "SAFE_HOLD trong inbox không tạo episode (đúng thiết kế giữ an toàn)", '=COUNTIFS(Export_noi_bo!B12:B15,"SAFE_HOLD",Export_noi_bo!C12:C15,"NO")', '=COUNTIF(Export_noi_bo!B12:B15,"SAFE_HOLD")', "EVENT_API_001")
add("E07", "Bảng assignment, suppression, dispatch của export rỗng (0 dòng) → dùng log mô phỏng", "=Export_noi_bo!B6+Export_noi_bo!B7+Export_noi_bo!B8", 0, "Backend xác nhận 29/12/2026: dự án dùng dữ liệu mô phỏng")
add("E08", "Số event của export nằm trong bộ QA 1.000 dòng (chỉ để ghi nhận: không đối soát chéo được)", '=COUNTIF(Export_noi_bo!E12:E15,"YES")', 0, "Export là test cục bộ khác bộ QA; không dùng làm bằng chứng E2E")
r0 = 2; pos = {}
for it in rows:
    if it[0] == "SEC":
        c = t.cell(r0, 1, it[1]); c.font = BOLD; c.fill = PatternFill("solid", fgColor="DDE3F5")
        for k in range(2, 8): t.cell(r0, k).fill = PatternFill("solid", fgColor="DDE3F5")
    else:
        ma, name, a, b, note = it; pos[ma] = r0
        t.cell(r0, 1, ma); t.cell(r0, 2, name).alignment = WRAP; t.cell(r0, 3, a)
        if ma == "Q09":
            gt = [x["arm"] for x in asg]; n_t = gt.count("TREATMENT"); n = len(gt)
            chi = (n_t - n / 2) ** 2 / (n / 2) + ((n - n_t) - n / 2) ** 2 / (n / 2); b = math.erfc(math.sqrt(chi / 2))
            t.cell(r0, 3).number_format = t.cell(r0, 4).number_format = "0.0000"
        t.cell(r0, 4, b); t.cell(r0, 5, f"=ABS(C{r0}-D{r0})").number_format = "0.0E+00"
        t.cell(r0, 6, f'=IF(E{r0}<0.000001,"Khớp","Lệch")'); t.cell(r0, 7, note).alignment = WRAP; t.cell(r0, 7).font = NOTE
        for k in range(1, 8): t.cell(r0, k).border = BOX
    r0 += 1
first, last = 3, r0 - 1
t.cell(r0 + 1, 2, "Tổng số chỉ tiêu").font = BOLD; t.cell(r0 + 1, 3, f'=COUNTIF(F{first}:F{last},"Khớp")+COUNTIF(F{first}:F{last},"Lệch")')
t.cell(r0 + 2, 2, "Số chỉ tiêu khớp").font = BOLD; t.cell(r0 + 2, 3, f'=COUNTIF(F{first}:F{last},"Khớp")')
t.cell(r0 + 3, 2, "Tỷ lệ khớp").font = BOLD; t.cell(r0 + 3, 3, f"=C{r0+2}/C{r0+1}").number_format = "0%"
t.cell(r0 + 5, 2, "Dung sai 1e-6. Nguồn A và nguồn B của mỗi chỉ tiêu độc lập nhau; cột D của Doi_soat_script là giá trị Python tính lại từ file thô.").font = NOTE
t.freeze_panes = "A2"
TOT_ROW = r0 + 1
# ------------------------------------------------------------ Tang1_Phan_tich
a1 = wb.create_sheet("Tang1_Phan_tich", 1)
hdr(a1, 1, ["Lý do / trạng thái (kết quả import)", "Số dòng", "Tỷ lệ"], [52, 12, 10])
reasons = ["Event passed all processing checks", "Application rejection event applied", "Application status is stale", "STATUS_TRANSITION_NOT_ALLOWED"]
for i, rs in enumerate(reasons, 2):
    a1.cell(i, 1, rs); a1.cell(i, 2, f'=COUNTIF({R("F")},A{i})'); a1.cell(i, 3, f"=B{i}/B6").number_format = "0.0%"
a1.cell(6, 1, "Tổng").font = BOLD; a1.cell(6, 2, "=SUM(B2:B5)")
a1.cell(8, 1, "Theo loại sự kiện").font = BOLD
hdr(a1, 9, ["event_type", "PROCESSED", "SAFE_HOLD", "Tổng (kết quả)", "Tổng (CSV QA)", "Chênh"], None)
for c_, w in zip("DEF", (16, 16, 8)): a1.column_dimensions[c_].width = w
a1.column_dimensions["C"].width = 12
ets = sorted({q["Event_Type"] for q in qa})
for i, et in enumerate(ets, 10):
    a1.cell(i, 1, et); a1.cell(i, 2, f'=COUNTIFS({R("D")},A{i},{R("E")},"PROCESSED")'); a1.cell(i, 3, f'=COUNTIFS({R("D")},A{i},{R("E")},"SAFE_HOLD")')
    a1.cell(i, 4, f"=B{i}+C{i}"); a1.cell(i, 5, f'=COUNTIF({R("H")},A{i})'); a1.cell(i, 6, f"=D{i}-E{i}")
n_et = 10 + len(ets)
a1.cell(n_et, 1, "Tổng").font = BOLD
for k, col in enumerate("BCDEF", 2): a1.cell(n_et, k, f"=SUM({col}10:{col}{n_et-1})")
a1.cell(n_et + 2, 1, "Lưu ý").font = BOLD
notes1 = ["50 dòng 'Source outage' và 50 dòng 'Preference unavailable' được ACCEPTED ở bước xử lý sự kiện; hệ thống chặn chúng ở bước quyết định gửi (Tầng 2: gửi cho nhóm Không xác định = 0).",
          "Vì vậy 55 SAFE_HOLD không bằng 200 dòng nhãn 'Không xác định': hai tầng đo hai việc khác nhau."]
for i, s in enumerate(notes1, n_et + 3): a1.cell(i, 1, s).alignment = TOP; a1.merge_cells(start_row=i, start_column=1, end_row=i, end_column=6); a1.row_dimensions[i].height = 32
# ------------------------------------------------------------ SAFE_HOLD_55
s = wb.create_sheet("SAFE_HOLD_55", 2)
hdr(s, 1, ["record_id", "event_id", "application_id", "event_type", "Trạng thái hồ sơ QA", "Lý do (Backend)", "Giải thích"], [11, 11, 14, 28, 20, 34, 70])
sh = [q for q in qa if res[q["Record_ID"]]["state"] == "SAFE_HOLD"]
for i, q in enumerate(sh, 2):
    r = res[q["Record_ID"]]
    s.cell(i, 1, q["Record_ID"]); s.cell(i, 2, q["Event_ID"]); s.cell(i, 3, q["Application_ID"]); s.cell(i, 4, q["Event_Type"]); s.cell(i, 5, q["Application_Status"]); s.cell(i, 6, r["reason"])
    s.cell(i, 7, "Trạng thái nguồn cũ (Status_Age = 180 s) → giữ an toàn" if "stale" in r["reason"] else "APPLICATION_REJECTED trên hồ sơ WITHDRAWN: chuyển trạng thái không hợp lệ → giữ an toàn (dữ liệu QA bất nhất, hệ thống xử lý đúng)")
s.cell(len(sh) + 3, 1, f"Tổng: {len(sh)} dòng (50 stale + 5 chuyển trạng thái không hợp lệ).").font = NOTE
# ------------------------------------------------------------ Doi_soat_script (Python doc lap)
ds = wb.create_sheet("Doi_soat_script")
hdr(ds, 1, ["Mã", "Chỉ tiêu", "Python (tính lại từ file thô)", "Bảng tính (Tong_hop cột C)", "Chênh lệch", "Kết quả"], [8, 70, 22, 22, 12, 10])
c = Counter
py = {"D01": len(res), "D02": len({r["event_id"] for r in res.values()}), "D03": len({r["application_id"] for r in res.values()}),
      "D04": sum(1 for q in qa if res[q["Record_ID"]]["event_id"] == q["Event_ID"]), "D05": sum(1 for q in qa if res[q["Record_ID"]]["event_type"] == q["Event_Type"]),
      "D06": sum(1 for r in res.values() if r["state"] in ("PROCESSED", "SAFE_HOLD")), "D07": sum(1 for r in res.values() if r["state"] == "PROCESSED"),
      "D08": sum(1 for r in res.values() if r["state"] == "SAFE_HOLD"), "D09": sum(1 for r in res.values() if r["reason"] == "Application status is stale"),
      "D10": sum(1 for r in res.values() if r["reason"] == "STATUS_TRANSITION_NOT_ALLOWED"), "D11": sum(1 for r in res.values() if r["state"] == "SAFE_HOLD"),
      "D12": sum(1 for q in qa if (("SAFE_HOLD" if (int(q["Status_Age_Seconds"]) == 180 or (q["Event_Type"] == "APPLICATION_REJECTED" and q["Application_Status"] == "WITHDRAWN")) else "PROCESSED") != res[q["Record_ID"]]["state"])),
      "Q01": sum(1 for q in qa if q["Expected_Label"] == "Eligible"), "Q02": sum(1 for q in qa if q["Expected_Label"] == "Excluded"),
      "Q03": sum(1 for q in qa if q["Expected_Label"] == "NotYetEligible"), "Q04": sum(1 for q in qa if q["Expected_Label"] == "Unknown"),
      "Q05": len(asg), "Q06": len({a["applicant_key"] for a in asg}), "Q07": sum(1 for a in asg if a["arm"] == "TREATMENT"), "Q08": sum(1 for a in asg if a["arm"] == "CONTROL"),
      "Q10": len(supk), "Q11": sum(1 for q in qa if q["Suppressed"] == "True" and q["Expected_Label"] == "Excluded"),
      "Q12": sum(1 for k, p in p1.items() if p["outcome"] == "ALLOW" and next(q for q in [qa[int(k[3:]) - 1]])["Expected_Label"] != "Eligible"),
      "Q13": sum(1 for k, p in p1.items() if p["outcome"] == "ALLOW" and qa[int(k[3:]) - 1]["Expected_Label"] == "Unknown"),
      "Q14": sum(1 for p in p2.values() if p["outcome"] == "BLOCK_DUP_EVENT"), "Q15": len(dsp),
      "E01": len(exp["event_inbox"]), "E02": sum(1 for r in exp["event_inbox"] if r["state"] == "PROCESSED"), "E03": len(exp["episodes"]), "E04": len(exp["episode_events"]),
      "E05": sum(1 for r in exp["event_inbox"] if r["state"] == "PROCESSED" and r["event_id"] in ep_ids and r["event_id"] in de_ids),
      "E06": sum(1 for r in exp["event_inbox"] if r["state"] == "SAFE_HOLD" and r["event_id"] not in ep_ids),
      "E07": len(exp["experiment_assignment"]) + len(exp["suppression_list"]) + len(exp["dispatch_decision_log"]),
      "E08": sum(1 for r in exp["event_inbox"] if r["event_id"] in {q["Event_ID"] for q in qa})}
assert all(qa[int(k[3:]) - 1]["Record_ID"] == k for k in p1)
for i, (ma, v) in enumerate(py.items(), 2):
    ds.cell(i, 1, ma); ds.cell(i, 2, f'=INDEX(Tong_hop!B:B,{pos[ma]})'); ds.cell(i, 3, v); ds.cell(i, 4, f"=Tong_hop!C{pos[ma]}")
    ds.cell(i, 5, f"=ABS(C{i}-D{i})").number_format = "0.0E+00"; ds.cell(i, 6, f'=IF(E{i}<0.000001,"Khớp","Lệch")')
    for k in range(1, 7): ds.cell(i, k).border = BOX
nds = len(py) + 1
ds.cell(nds + 2, 2, "Tổng số chỉ tiêu").font = BOLD; ds.cell(nds + 2, 3, f"=COUNTA(A2:A{nds})")
ds.cell(nds + 3, 2, "Số chỉ tiêu khớp").font = BOLD; ds.cell(nds + 3, 3, f'=COUNTIF(F2:F{nds},"Khớp")')
ds.cell(nds + 5, 2, "Q09 (SRM) và Q16 (SHA-256) so sánh trực tiếp hai giá trị độc lập ngay trong Tong_hop nên không lặp lại ở đây.").font = NOTE
# ------------------------------------------------------------ Ghi_chu
n = wb.create_sheet("Ghi_chu", 3)
n.column_dimensions["A"].width = 130
G_ = ["Giới hạn và cách dùng kết quả (đọc trước khi trích số liệu)", "",
      "1. Dữ liệu đầu vào là bộ QA 1.000 dòng, nhãn SYNTHETIC_NOT_BANK_LABELED. Backend xác nhận (29/12/2026) đây không phải dữ liệu E2E thật.",
      "2. Tầng 1 (xử lý sự kiện) dùng kết quả import thật của Backend do Backend chạy (batch QA_20261228_001): 945 PROCESSED/ACCEPTED, 55 SAFE_HOLD = 50 trạng thái cũ + 5 chuyển trạng thái không hợp lệ.",
      "3. Tầng 2 (quyết định gửi, gán nhóm, suppression, dispatch) dùng log MÔ PHỎNG của Sprint 4, vì export của Backend không có bản ghi ở experiment_assignment, suppression_list và dispatch_decision_log (Backend xác nhận 29/12/2026: dự án dùng dữ liệu mô phỏng).",
      "4. Export nội bộ 4/3/3/3 gồm bản ghi test cục bộ (nguồn E2E_LOCAL_TEST, SPRINT6_SYNTHETIC_E2E, SPRINT6_E2E_TEST); chỉ kiểm tra được tính nhất quán nội bộ, không phải bằng chứng E2E production và không đối chiếu được với 1.000 dòng QA (export loại bỏ applicant_key và payload_json).",
      "5. Khác biệt với Sprint 4: lần chạy cục bộ của Sprint 4 (EventProcessor, sequence = 1) cho 900 ACCEPTED / 100 SAFE_HOLD (50 'status not found' + 50 stale). Lần import của Backend cho 945 / 55 vì 50 dòng nguồn gián đoạn được chấp nhận ở bước xử lý sự kiện và có thêm 5 dòng chuyển trạng thái không hợp lệ. Số của Backend thay cho số cũ khi trích ở Tầng 1.",
      "6. 5 dòng REJECTED trên WITHDRAWN (REC0332, 0392, 0452, 0512, 0572) là bất nhất của dữ liệu QA (nhóm Excluded); hệ thống giữ an toàn đúng quy tắc chuyển trạng thái. Không phải lỗi hệ thống.",
      "7. Cột current_status của episodes để trống trong export; chưa rõ nguyên nhân, đề nghị Backend giải thích nếu cần dùng cột này.",
      "8. Cột Event_Sequence của QA là số thứ tự toàn cục (1 đến 1.000); cách script import xử lý cột này chưa được ghi trong tài liệu nhận được. Kết quả import không có dòng nào bị giữ vì sequence, nên không ảnh hưởng đối soát.",
      "", "Cách chạy lại: thay nội dung hai sheet Du_lieu_1000 và Gan_nhom_mo_phong bằng dữ liệu mới cùng cột, rồi mở lại file để công thức tính lại."]
for i, s_ in enumerate(G_, 1):
    c_ = n.cell(i, 1, s_); c_.alignment = TOP; c_.font = BOLD if i == 1 else Font(size=11)
# ------------------------------------------------------------ Huong_dan
h = wb.create_sheet("Huong_dan", 0); h.column_dimensions["A"].width = 120
H = [("Đối soát cuối kỳ Annex E - Sprint 7", True),
     ("Mục tiêu: đối chiếu số liệu giữa dữ liệu đầu vào (CSV QA), kết quả xử lý của Backend và các log, để chứng minh không thiếu và không trùng bản ghi.", False),
     ("Dữ liệu là mô phỏng/synthetic; chỉ Tầng 1 là kết quả xử lý thật của Backend trên dữ liệu synthetic. Xem sheet Ghi_chu.", False), ("", False),
     ("Các sheet", True),
     ("Tong_hop: danh sách chỉ tiêu theo 3 tầng; cột C và D là hai giá trị độc lập; cột F phải là Khớp.", False),
     ("Tang1_Phan_tich: phân rã 945/55 theo lý do và theo loại sự kiện.", False), ("SAFE_HOLD_55: danh sách 55 dòng giữ an toàn và lý do từng dòng.", False),
     ("Export_noi_bo: kiểm tra nhất quán export 4/3/3/3 của Backend.", False), ("Doi_soat_script: so sánh công thức với Python tính lại từ file thô.", False),
     ("Du_lieu_1000, Gan_nhom_mo_phong: dữ liệu nền cho các công thức.", False)]
for i, (txt, b) in enumerate(H, 1):
    c_ = h.cell(i, 1, txt); c_.alignment = TOP; c_.font = Font(bold=b, size=13 if i == 1 else 11, color=NAVY if b else "000000")
wb._sheets = [wb[x] for x in ["Huong_dan", "Tong_hop", "Tang1_Phan_tich", "SAFE_HOLD_55", "Export_noi_bo", "Doi_soat_script", "Ghi_chu", "Du_lieu_1000", "Gan_nhom_mo_phong"]]
wb.save(outp); print("saved", outp, "rows", TOT_ROW)
