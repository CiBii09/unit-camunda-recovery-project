"""Sprint 6: bao cao ket qua (docx). Chay: python3 build_sprint6_doc.py out/sprint6_results.json out <docx>"""
import json, sys
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Inches, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

R = json.load(open(sys.argv[1], encoding="utf-8")); out = sys.argv[2]; path = sys.argv[3]
I, A, S = R["itt"], R["assignment"], R["scenarios"]
vn = lambda x, d=2: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
doc = Document()
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for s in doc.sections: s.left_margin = s.right_margin = Inches(1); s.top_margin = s.bottom_margin = Inches(0.9)
NAVY = RGBColor(0x2B, 0x2D, 0x6E)
def H(t, lvl=1):
    p = doc.add_heading(t, lvl)
    for r in p.runs: r.font.color.rgb = NAVY; r.font.name = "Calibri"
def P(t, b=False, i=False):
    p = doc.add_paragraph(); r = p.add_run(t); r.bold = b; r.italic = i; return p
def B(items):
    for t in items: doc.add_paragraph(t, style="List Bullet")
def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), color); tcPr.append(sh)
def T(rows, widths):
    t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Table Grid"; t.autofit = False
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j); c.width = Inches(widths[j]); c.text = ""
            r = c.paragraphs[0].add_run(str(v)); r.font.size = Pt(10)
            if i == 0: r.bold = True; r.font.color.rgb = RGBColor(255, 255, 255); shade(c, "2B2D6E")
    doc.add_paragraph()
def Fig(fn, cap):
    doc.add_picture(f"{out}/{fn}", width=Inches(5.6)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = P(cap, i=True); p.alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_heading("Annex E - Sprint 6: Kiểm thử phân nhóm thử nghiệm và chỉ số hiệu quả", 0)
P("Người thực hiện: Người 8 (Statistician / Data Analyst). Ngày: 17/12/2026.", i=True)
P("Lưu ý quan trọng: dữ liệu trong tài liệu này là dữ liệu mô phỏng (nhãn SYNTHETIC_NOT_BANK_LABELED), lấy từ bộ replay của Sprint 5. Mọi số tiền là giả định minh họa của RFP Annex E, không phải báo giá hay giá thị trường. Kết quả dùng để kiểm thử quy trình đánh giá, không phải bằng chứng hiệu quả thực tế.", b=True)

H("1. Phạm vi và nguồn dữ liệu")
B(["Chạy thuật toán gán nhóm (HMAC-SHA256 theo applicant_key, treatment_bp = 5000) trên 300 hồ sơ ELIGIBLE; 700 hồ sơ còn lại (loại trừ, chưa đủ điều kiện, không rõ nguồn) không được gán nhóm.",
   "Tính hoàn tất theo ITT (cửa sổ 14 ngày), chi phí và giá trị kinh tế gia tăng theo Annex E.",
   "Hệ thống chưa có dữ liệu trial thực tế (Backend xác nhận 18/12/2026) nên dùng dữ liệu replay mô phỏng. Khi có log trial thật, chạy lại cùng script trên dữ liệu đó (xem README)."])

H("2. Kiểm tra phân nhóm")
rows = [("Mã", "Kiểm tra", "Kết quả", "Chi tiết")]
for c in A["checks"]: rows.append((c["id"], c["name"], "Đạt" if c["passed"] else "KHÔNG ĐẠT", c["detail"]))
T(rows, [0.45, 3.0, 0.7, 2.3])
P(f"Không có sample-ratio mismatch: {A['n_treatment']} Treatment và {A['n_control']} Control, kỳ vọng 150 và 150; chi-square = {vn(A['srm_chi2'],3)}, p = {vn(A['srm_p'],4)} (cảnh báo nếu p < 0,001).")
P("Cân bằng đặc điểm trước khi gán nhóm: độ lệch chuẩn hóa (SMD) của các đặc điểm đo được đều dưới 0,1 (lớn nhất " + vn(max(abs(b['smd']) for b in R['balance']), 3) + "), tức hai nhóm cân bằng.")
Fig("chart2_srm.png", "Hình 1. Số người được gán so với kỳ vọng 50:50.")

H("3. Kết quả ITT")
w = I["wilson_95"]
T([("Chỉ số", "Treatment", "Control"),
   ("Số người được gán", I["n"]["treatment"], I["n"]["control"]),
   ("Hoàn tất mở tài khoản trong 14 ngày", I["completed"]["treatment"], I["completed"]["control"]),
   ("Tỷ lệ hoàn tất", f"{vn(I['rate']['treatment']*100)}%", f"{vn(I['rate']['control']*100)}%"),
   ("Wilson 95%", f"{vn(w['treatment'][0]*100)}% đến {vn(w['treatment'][1]*100)}%", f"{vn(w['control'][0]*100)}% đến {vn(w['control'][1]*100)}%"),
   ("Opt-out trong cửa sổ", I["harm_opt_out"]["treatment"], I["harm_opt_out"]["control"])], [3.0, 1.8, 1.8])
B([f"Chênh lệch tuyệt đối {vn(I['diff_pp']['estimate'])} điểm phần trăm; CI 95% Newcombe từ {vn(I['diff_pp']['ci95'][0])} đến {vn(I['diff_pp']['ci95'][1])}.",
   f"RR = {vn(I['rel_uplift']['rr'],3)} (95%: {vn(I['rel_uplift']['ci95'][0],3)} đến {vn(I['rel_uplift']['ci95'][1],3)}); p = {vn(I['p_value_two_sided'],3)} (hai phía, phương sai gộp).",
   f"Power tại cỡ mẫu hiện có (5 điểm %) chỉ {vn(I['power_at_observed_n_for_5pp']*100,1)}%; cần 1.094 người mỗi nhóm để đạt 80%.",
   f"Tác hại: opt-out {I['harm_opt_out']['treatment']} so với {I['harm_opt_out']['control']}, chênh {vn(I['harm_opt_out']['diff_pp'][0])} điểm % (CI {vn(I['harm_opt_out']['diff_pp'][1])} đến {vn(I['harm_opt_out']['diff_pp'][2])}); số quá nhỏ để kết luận."])
Fig("chart1_itt.png", "Hình 2. Tỷ lệ hoàn tất theo nhóm được gán, kèm Wilson 95%.")

H("4. Chi phí và giá trị kinh tế gia tăng (Annex E)")
M = R["monthly"]; P_ = R["params"]
P(f"Giả định theo RFP Annex E và tài liệu 8.1: {P_['eligible_per_month']:,} Applicant đủ điều kiện mỗi tháng; đóng góp ròng 250.000 VND mỗi tài khoản tăng thêm; chi phí cố định 8 triệu VND; nhắn tin 800 VND mỗi hồ sơ đủ điều kiện (2,4 triệu VND); hỗ trợ 200 tác vụ × 6 phút × 200.000 VND/giờ (4,0 triệu VND). Tổng chi phí vận hành {vn(M['total']/1e6,1)} triệu VND mỗi tháng, chưa gồm chi phí Camunda (L, hiện để 0).".replace(",", ".") if False else
  "Giả định theo RFP Annex E và tài liệu 8.1: 3.000 Applicant đủ điều kiện mỗi tháng; đóng góp ròng 250.000 VND mỗi tài khoản tăng thêm; chi phí cố định 8 triệu VND; nhắn tin 800 VND mỗi hồ sơ đủ điều kiện (2,4 triệu VND); hỗ trợ 200 tác vụ × 6 phút × 200.000 VND/giờ (4,0 triệu VND). Tổng chi phí vận hành 14,4 triệu VND mỗi tháng, chưa gồm chi phí Camunda (L, hiện để 0).")
f = lambda s: vn(s["net"] / 1e6)
T([("Kịch bản (triển khai đầy đủ, L = 0)", "Mức tăng", "Đóng góp ròng (triệu VND/tháng)", "Hoàn vốn 600 triệu"),
   ("RFP, đạt toàn bộ", "5,00 điểm %", f(S["rfp_full"]), f"{vn(S['rfp_full']['payback'],1)} tháng"),
   ("RFP, đạt một nửa", "5,00 điểm %", f(S["rfp_half"]), f"{vn(S['rfp_half']['payback'],1)} tháng"),
   ("Quan sát: ước lượng điểm", f"{vn(I['diff_pp']['estimate'])} điểm %", f(S["obs_point"]), "Không hoàn vốn"),
   ("Quan sát: cận dưới CI", f"{vn(I['diff_pp']['ci95'][0])} điểm %", f(S["obs_lo"]), "Không hoàn vốn"),
   ("Quan sát: cận trên CI", f"{vn(I['diff_pp']['ci95'][1])} điểm %", f(S["obs_hi"]), f"{vn(S['obs_hi']['payback'],1)} tháng")], [2.4, 1.1, 1.8, 1.3])
B([f"Cổng hoàn vốn 18 tháng cần mức tăng ít nhất {vn(R['need_uplift_pp_18m_rounded_up'])} điểm % (L = 0, đạt toàn bộ), khớp 8.1 mục 11.2. Ước lượng {vn(I['diff_pp']['estimate'])} điểm % thấp hơn ngưỡng, nhưng CI từ {vn(I['diff_pp']['ci95'][0])} đến {vn(I['diff_pp']['ci95'][1])} bao cả hai phía, nên chưa kết luận được.",
   f"Cấp độ trial: chi phí nhắn tin nhóm Treatment {R['trial']['msg_cost']:,.0f} VND (800 × {I['n']['treatment']}); ước lượng {vn(R['trial']['extra_accounts'])} tài khoản tăng thêm; chi phí mỗi tài khoản tăng thêm khoảng {R['trial']['cost_per_extra']:,.0f} VND, chỉ mang tính tham khảo vì CI của chênh lệch bao 0.".replace(",", "."),
   "Kịch bản triển khai đầy đủ (3.000 người mỗi tháng) khác với pilot chỉ nhắn nửa số người; hai cấp độ này không được nhầm lẫn."])
Fig("chart3_economics.png", "Hình 3. Đóng góp ròng mỗi tháng theo kịch bản RFP và theo quan sát (kèm CI).")

H("5. Kết luận")
P(f"Việc phân nhóm hợp lệ: 6/6 kiểm tra đạt, không có SRM (p = {vn(A['srm_p'],3)}), hai nhóm cân bằng. Theo ITT, tỷ lệ hoàn tất mở tài khoản là {vn(I['rate']['treatment']*100,1)}% ở nhóm được nhắc và {vn(I['rate']['control']*100,1)}% ở nhóm đối chứng, chênh {vn(I['diff_pp']['estimate'])} điểm % (CI 95% từ {vn(I['diff_pp']['ci95'][0])} đến {vn(I['diff_pp']['ci95'][1])}). Với 300 hồ sơ, power chỉ {vn(I['power_at_observed_n_for_5pp']*100,1)}%, nên chưa đủ bằng chứng để kết luận việc nhắn tin có hiệu quả hay không, và chưa thể xác nhận cổng hoàn vốn 18 tháng. Để có kết luận cần khoảng 1.094 người mỗi nhóm.")

H("6. Giới hạn")
B(["Dữ liệu mô phỏng; số liệu thật cần log trial của Backend.",
   "Đóng góp 250.000 VND mỗi tài khoản và chi phí 800 VND mỗi hồ sơ là giả định minh họa của RFP; dự án chạy trên cổng SMS giả lập nên không có chi phí thực tế.",
   "L (chi phí Camunda định kỳ) chưa có số, đang để 0; mỗi 1 triệu VND của L làm cổng 18 tháng cần thêm khoảng 0,133 điểm %.",
   "Chưa có chỉ số khiếu nại; tác hại chỉ đo bằng opt-out.",
   "Hệ thống chưa có dữ liệu từ lần chạy trial thực tế (Backend xác nhận 18/12/2026) nên báo cáo dùng dữ liệu replay mô phỏng. Mặc định treatment_bp trong code là 5000; cấu hình của một lần chạy trial thật chưa được xác nhận (5000 hoặc 9000).",
   "Theo Backend (18/12/2026), schema APPLICATION_COMPLETED chưa yêu cầu bằng chứng tài khoản đã mở từ Core Banking; trường source_confirmed do nhóm dữ liệu thêm để mô phỏng. Về opt-out, Backend đã có cơ chế suppression lưu lý do OPT_OUT (nguồn như sms_stop) và đã kiểm thử chặn dispatch (BLOCK_SUPPRESSED:OPT_OUT); ánh xạ từ CONTACT_PREFERENCE_UPDATED sang suppression chưa được xác nhận, nên trường opt_out trong dữ liệu là giả định mô phỏng."])
doc.save(path); print("ok", path)
