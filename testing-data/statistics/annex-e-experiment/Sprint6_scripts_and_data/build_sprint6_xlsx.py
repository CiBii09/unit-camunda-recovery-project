"""Sprint 6: Sprint6_Annex_E_Results.xlsx (cong thuc song). Chay: python3 build_sprint6_xlsx.py <base.xlsx tu build_xlsx.py> <out/sprint6_results.json> <out.xlsx>"""
import json, sys
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

base, rpath, outp = sys.argv[1:4]
R = json.load(open(rpath, encoding="utf-8"))
wb = load_workbook(base)
NAVY = "2B2D6E"
HDR = PatternFill("solid", fgColor=NAVY); HF = Font(bold=True, color="FFFFFF", size=11)
INP = Font(color="0000FF", size=11); NOTE = Font(italic=True, color="555555", size=10); BOLD = Font(bold=True, size=11)
YEL = PatternFill("solid", fgColor="FFF2CC")
thin = Side(style="thin", color="BBBBBB"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="center")

def header(ws, row, vals):
    for k, v in enumerate(vals, 1):
        c = ws.cell(row, k, v); c.fill, c.font, c.alignment = HDR, HF, WRAP

# --- sua ghi chu B9 (khong con "thay bang chi phi that")
c = wb["Chi_phi_tac_hai"]
c["D9"] = ("Giả định minh họa của RFP Annex E (trang 25 file PDF) và tài liệu 8.1: chi phí nhắn tin TRUNG BÌNH mỗi hồ sơ đủ điều kiện, "
           "đã gồm tách đoạn tin và gửi lại; không phải đơn giá mỗi tin. Dự án chạy trên cổng SMS giả lập nên không có chi phí thực tế; "
           "dùng số này cho mọi tính toán. Muốn thử mức chi phí khác thì sửa ô này; xóa trống thì hiển thị N/A.")
# --- nhan diem phan tram
wb["ITT"]["A27"] = "Giả định mức tăng tuyệt đối (8.2), điểm phần trăm"
# --- bo Huong_dan / Doi_soat cua Sprint 5
for n in ("Huong_dan", "Doi_soat"):
    if n in wb.sheetnames: del wb[n]

# ================= Annex_E_kinh_te
a = wb.create_sheet("Annex_E_kinh_te")
for col, wd in zip("ABCDEFG", (58, 18, 16, 22, 20, 22, 22)): a.column_dimensions[col].width = wd
header(a, 1, ["Giả định / kết quả (Annex E, tài liệu 8.1 mục 11)", "Giá trị", "Đơn vị", "Ghi chú"])
inputs = [
    (2, "Applicant đủ điều kiện mỗi tháng", 3000, "người", "RFP Annex E; 8.1 mục 11.1", True, "#,##0"),
    (3, "Đóng góp ròng độc lập mỗi tài khoản tăng thêm", 250000, "VND", "Giả định minh họa của RFP; chưa kiểm chứng bằng dữ liệu kích hoạt và giữ chân khách", True, "#,##0"),
    (4, "Chi phí cố định không thuộc Camunda mỗi tháng", 8000000, "VND", "RFP Annex E trang 25", True, "#,##0"),
    (5, "Chi phí nhắn tin trung bình mỗi hồ sơ đủ điều kiện", "=Chi_phi_tac_hai!B9", "VND", "Lấy từ ô vàng B9 sheet Chi_phi_tac_hai (800 VND, RFP); không phải đơn giá mỗi tin", False, "#,##0"),
    (6, "Số tác vụ hỗ trợ mỗi tháng", 200, "tác vụ", "RFP Annex E", True, "#,##0"),
    (7, "Thời gian mỗi tác vụ hỗ trợ", 6, "phút", "RFP Annex E", True, "0"),
    (8, "Đơn giá giờ hỗ trợ", 200000, "VND/giờ", "RFP Annex E", True, "#,##0"),
    (9, "Đầu tư ban đầu (minh họa)", 600000000, "VND", "8.1 mục 11.1", True, "#,##0"),
    (10, "L: chi phí tăng thêm định kỳ của Camunda mỗi tháng", 0, "triệu VND", "Chưa có số; để 0 theo kịch bản của 8.1 mục 11.2. Nhập khi nhóm Camunda có ước tính", True, "0.00"),
]
for r, lab, val, unit, note, inp, fmt in inputs:
    a.cell(r, 1, lab).alignment = WRAP
    c = a.cell(r, 2, val); c.number_format = fmt
    if inp: c.font = INP
    a.cell(r, 3, unit); a.cell(r, 4, note).font = NOTE; a.cell(r, 4).alignment = WRAP
    for k in (1, 2, 3): a.cell(r, k).border = BOX
a["B10"].fill = YEL
calc = [
    (11, "Chi phí nhắn tin mỗi tháng", "=B5*B2", "VND", "800 × 3.000 = 2,4 triệu", "#,##0"),
    (12, "Chi phí hỗ trợ mỗi tháng", "=B6*B7/60*B8", "VND", "200 × 6 phút × 200.000 VND/giờ = 4,0 triệu", "#,##0"),
    (13, "Tổng chi phí vận hành mỗi tháng (chưa gồm Camunda)", "=B4+B11+B12", "VND", "Khớp 14,4 triệu của RFP", "#,##0"),
]
for r, lab, f, unit, note, fmt in calc:
    a.cell(r, 1, lab).alignment = WRAP; a.cell(r, 2, f).number_format = fmt; a.cell(r, 3, unit)
    a.cell(r, 4, note).font = NOTE
    for k in (1, 2, 3): a.cell(r, k).border = BOX
a.cell(15, 1, "Kịch bản đóng góp ròng mỗi tháng (triển khai đầy đủ 3.000 người; KHÔNG phải kết quả pilot)").font = BOLD
header(a, 16, ["Kịch bản", "Mức tăng (điểm %)", "Mức thực hiện", "Tài khoản tăng thêm / tháng", "Giá trị gộp (triệu VND)", "Đóng góp ròng (triệu VND/tháng)", "Hoàn vốn đơn giản (tháng)"])
scen = [("RFP: tăng 5 điểm %, đạt toàn bộ", 5, 1.0, False), ("RFP: tăng 5 điểm %, đạt một nửa", 5, 0.5, False),
        ("Quan sát: ước lượng điểm", "=ITT!B11", 1.0, True), ("Quan sát: cận dưới CI 95%", "=ITT!B16", 1.0, True), ("Quan sát: cận trên CI 95%", "=ITT!B17", 1.0, True)]
for i, (lab, pp, rl, link) in enumerate(scen, 17):
    a.cell(i, 1, lab).alignment = WRAP
    c = a.cell(i, 2, pp); c.number_format = "0.00"
    if not link: c.font = INP
    c = a.cell(i, 3, rl); c.number_format = "0%"; c.font = INP
    a.cell(i, 4, f"=B{i}/100*$B$2*C{i}").number_format = "0.0"
    a.cell(i, 5, f"=D{i}*$B$3/1000000").number_format = "0.00"
    a.cell(i, 6, f"=E{i}-$B$13/1000000-$B$10").number_format = "0.00"
    a.cell(i, 7, f'=IF(F{i}>0,$B$9/1000000/F{i},"Không hoàn vốn")').number_format = "0.0"
    for k in range(1, 8): a.cell(i, k).border = BOX
a.cell(23, 1, "Cổng hoàn vốn 18 tháng (8.1 mục 11.2)").font = BOLD
gate = [
    (24, "Mức tăng tối thiểu để hoàn vốn trong 18 tháng (điểm %)", "=ROUNDUP((B9/18+B13+B10*1000000)/(B2*B3)*100,2)", "0.00", "L = 0, đạt toàn bộ; 8.1 ghi 6,37. Làm tròn lên 2 chữ số"),
    (25, "Mức tăng quan sát (điểm %)", "=ITT!B11", "0.00", "Từ sheet ITT"),
    (26, "Kết luận cổng 18 tháng", '=IF(ITT!B16>=B24,"Đạt",IF(ITT!B17<B24,"Không đạt","Chưa kết luận được"))', "@", "Đạt nếu cận dưới CI ≥ ngưỡng; không đạt nếu cận trên CI < ngưỡng; còn lại chưa kết luận"),
]
for r, lab, f, fmt, note in gate:
    a.cell(r, 1, lab).alignment = WRAP; a.cell(r, 2, f).number_format = fmt; a.cell(r, 4, note).font = NOTE
    for k in (1, 2): a.cell(r, k).border = BOX
a.cell(28, 1, "Cấp độ trial (nửa số người được nhắc, theo pilot)").font = BOLD
tri = [
    (29, "Chi phí nhắn tin nhóm Treatment (VND)", "=Chi_phi_tac_hai!B10", "#,##0", "800 VND × số người Treatment"),
    (30, "Tài khoản tăng thêm (ước lượng)", "=Chi_phi_tac_hai!B11", "0.0", "(pT − pC) × n Treatment"),
    (31, "Giá trị tăng thêm trong trial (VND)", '=IF(ISNUMBER(B30),B30*B3,"N/A")', "#,##0", "Tài khoản tăng thêm × 250.000 VND"),
    (32, "Chi phí mỗi tài khoản tăng thêm (VND)", "=Chi_phi_tac_hai!B12", "#,##0", "CI của chênh lệch bao 0 nên chỉ mang tính tham khảo"),
]
for r, lab, f, fmt, note in tri:
    a.cell(r, 1, lab).alignment = WRAP; a.cell(r, 2, f).number_format = fmt; a.cell(r, 4, note).font = NOTE
    for k in (1, 2): a.cell(r, k).border = BOX
a.cell(34, 1, "Mọi số tiền là giả định minh họa của RFP, không phải báo giá hay giá thị trường. Tiền gửi, số dư, lượt nhấp và tổng số hoàn thành của nhóm Treatment không phải lợi nhuận tăng thêm.").font = NOTE

# ================= Kiem_tra_phan_nhom
k = wb.create_sheet("Kiem_tra_phan_nhom")
for col, wd in zip("ABCD", (8, 74, 12, 60)): k.column_dimensions[col].width = wd
header(k, 1, ["Mã", "Kiểm tra", "Kết quả", "Chi tiết (từ sprint6_analysis.py)"])
for i, ch in enumerate(R["assignment"]["checks"], 2):
    k.cell(i, 1, ch["id"]); k.cell(i, 2, ch["name"]).alignment = WRAP
    k.cell(i, 3, "Đạt" if ch["passed"] else "KHÔNG ĐẠT"); k.cell(i, 4, ch["detail"]).alignment = WRAP
    for j in range(1, 5): k.cell(i, j).border = BOX
r0 = len(R["assignment"]["checks"]) + 3
k.cell(r0, 1, "SRM tính trực tiếp bằng công thức").font = BOLD
live = [("Treatment (thực tế)", "=ITT!B2", "#,##0"), ("Control (thực tế)", "=ITT!B4", "#,##0"), ("Tỷ lệ Treatment kỳ vọng", "=ITT!B6", "0%"),
        ("Chi-square (df = 1)", "=ITT!B24", "0.000"), ("p-value", "=ITT!B25", "0.0000"), ("Kết luận", '=IF(ITT!B25<0.001,"CÓ SRM - dừng và điều tra","Không có SRM")', "@")]
for i, (lab, f, fmt) in enumerate(live, r0 + 1):
    k.cell(i, 2, lab); k.cell(i, 3, f).number_format = fmt
    for j in (2, 3): k.cell(i, j).border = BOX
r1 = r0 + len(live) + 3
k.cell(r1, 1, "Cân bằng đặc điểm trước khi gán nhóm (nhóm ELIGIBLE). SMD = (TB Treatment − TB Control) / SD gộp; |SMD| < 0,1 coi là cân bằng").font = BOLD
header(k, r1 + 1, ["", "Đặc điểm", "SMD", "TB Treatment | TB Control"])
for i, b in enumerate(R["balance"], r1 + 2):
    k.cell(i, 2, b["label"]); k.cell(i, 3, b["smd"]).number_format = "0.000"
    k.cell(i, 4, f"{b['mean_t']:.2f} | {b['mean_c']:.2f}")
    for j in (2, 3, 4): k.cell(i, j).border = BOX
k.cell(r1 + len(R["balance"]) + 3, 2, "Các đặc điểm lấy từ log sự kiện trước thời điểm gán nhóm; số giờ và tuổi trạng thái không đổi nên SMD = 0. Với n = 300, lệch nhỏ do ngẫu nhiên là bình thường.").font = NOTE

# ================= Doi_soat_S6
d = wb.create_sheet("Doi_soat_S6")
for col, wd in zip("ABCDEF", (8, 54, 20, 20, 14, 12)): d.column_dimensions[col].width = wd
header(d, 1, ["Mã", "Chỉ số", "Script (sprint6_analysis.py)", "Bảng tính (công thức)", "Chênh lệch", "Kết quả"])
S = R["scenarios"]
items = [
    ("SRM chi-square", R["assignment"]["srm_chi2"], "=ITT!B24"), ("SRM p-value", R["assignment"]["srm_p"], "=ITT!B25"),
    ("Chi phí vận hành mỗi tháng (VND)", R["monthly"]["total"], "=Annex_E_kinh_te!B13"),
    ("RFP đạt toàn bộ: đóng góp ròng (triệu VND)", S["rfp_full"]["net"] / 1e6, "=Annex_E_kinh_te!F17"),
    ("RFP đạt một nửa: đóng góp ròng (triệu VND)", S["rfp_half"]["net"] / 1e6, "=Annex_E_kinh_te!F18"),
    ("Quan sát: đóng góp ròng (triệu VND)", S["obs_point"]["net"] / 1e6, "=Annex_E_kinh_te!F19"),
    ("Quan sát cận dưới: đóng góp ròng (triệu VND)", S["obs_lo"]["net"] / 1e6, "=Annex_E_kinh_te!F20"),
    ("Quan sát cận trên: đóng góp ròng (triệu VND)", S["obs_hi"]["net"] / 1e6, "=Annex_E_kinh_te!F21"),
    ("Mức tăng cần cho cổng 18 tháng (điểm %, làm tròn lên)", R["need_uplift_pp_18m_rounded_up"], "=Annex_E_kinh_te!B24"),
    ("Chi phí nhắn tin trial (VND)", R["trial"]["msg_cost"], "=Annex_E_kinh_te!B29"),
    ("Tài khoản tăng thêm trong trial", R["trial"]["extra_accounts"], "=Annex_E_kinh_te!B30"),
    ("Chi phí mỗi tài khoản tăng thêm (VND)", R["trial"]["cost_per_extra"], "=Annex_E_kinh_te!B32"),
]
for i, (lab, sv, fx) in enumerate(items, 2):
    d.cell(i, 1, f"E{i-1:02d}"); d.cell(i, 2, lab).alignment = WRAP
    d.cell(i, 3, sv).number_format = "#,##0.000000"; d.cell(i, 4, fx).number_format = "#,##0.000000"
    d.cell(i, 5, f"=ABS(C{i}-D{i})").number_format = "0.0E+00"
    d.cell(i, 6, f'=IF(E{i}<0.000001,"Khớp","Lệch")')
    for j in range(1, 7): d.cell(i, j).border = BOX
n = len(items) + 1
d.cell(n + 2, 2, "Tổng số chỉ số").font = BOLD; d.cell(n + 2, 3, f"=COUNTA(A2:A{n})")
d.cell(n + 3, 2, "Số chỉ số khớp").font = BOLD; d.cell(n + 3, 3, f'=COUNTIF(F2:F{n},"Khớp")')
d.cell(n + 5, 2, "Dung sai 1e-6. Cột C lấy từ out/sprint6_results.json; cột D là công thức sống trong sheet.").font = NOTE

# ================= Tong_hop
t = wb.create_sheet("Tong_hop", 0)
for col, wd in zip("ABCD", (18, 62, 26, 64)): t.column_dimensions[col].width = wd
header(t, 1, ["Nhóm", "Chỉ số", "Giá trị", "Ghi chú"])
T = [
    ("Phân nhóm", "Treatment / Control (kỳ vọng 50:50)", '=ITT!B2&" / "&ITT!B4', "General", "treatment_bp = 5000, HMAC-SHA256 bucket mod 10000"),
    ("Phân nhóm", "SRM: chi-square", "=ITT!B24", "0.000", "df = 1"),
    ("Phân nhóm", "SRM: p-value", "=ITT!B25", "0.0000", "Cảnh báo nếu p < 0,001 → không có SRM"),
    ("Phân nhóm", "Kiểm tra gán nhóm đạt", f'=COUNTIF(Kiem_tra_phan_nhom!C2:C7,"Đạt")&"/6"', "General", "Xem sheet Kiem_tra_phan_nhom"),
    ("ITT", "Tỷ lệ hoàn tất Treatment", "=ITT!B9", "0.00%", "Wilson 95% ở sheet ITT"),
    ("ITT", "Tỷ lệ hoàn tất Control", "=ITT!B10", "0.00%", ""),
    ("ITT", "Chênh lệch (điểm %)", "=ITT!B11", "0.00", "Hoàn tất mở tài khoản VND trong 14 ngày, theo nhóm được gán"),
    ("ITT", "CI 95% Newcombe (điểm %): cận dưới", "=ITT!B16", "0.00", "CI bao 0"),
    ("ITT", "CI 95% Newcombe (điểm %): cận trên", "=ITT!B17", "0.00", ""),
    ("ITT", "RR", "=ITT!B18", "0.000", "CI 95%: ITT!B19 đến B20"),
    ("ITT", "p-value hai phía", "=ITT!B23", "0.0000", "Không có ý nghĩa thống kê"),
    ("ITT", "Power tại cỡ mẫu hiện có (5 điểm %)", "=ITT!B28", "0.0%", "Cần 1.094 người mỗi nhóm cho power 80%"),
    ("Tác hại", "Opt-out Treatment / Control", '=Chi_phi_tac_hai!B5&" / "&Chi_phi_tac_hai!C5', "General", "Chỉ số tác hại chính; opt_out là giả định mô phỏng (Backend chưa xác nhận ánh xạ sự kiện opt-out)"),
    ("Tác hại", "Opt-out tăng thêm trên 1.000 người được nhắc", "=Chi_phi_tac_hai!B8", "0.0", "Số rất nhỏ, chưa kết luận được"),
    ("Chi phí", "Chi phí nhắn tin nhóm Treatment (VND)", "=Annex_E_kinh_te!B29", "#,##0", "800 VND × số người Treatment (giả định RFP)"),
    ("Chi phí", "Chi phí mỗi tài khoản tăng thêm (VND)", "=Annex_E_kinh_te!B32", "#,##0", "Chỉ mang tính tham khảo vì CI bao 0"),
    ("Annex E", "Chi phí vận hành mỗi tháng (triệu VND)", "=Annex_E_kinh_te!B13/1000000", "0.00", "8 + 2,4 + 4,0; chưa gồm Camunda (L)"),
    ("Annex E", "RFP: +5 điểm %, đạt toàn bộ: đóng góp ròng (triệu VND/tháng)", "=Annex_E_kinh_te!F17", "0.00", "Khớp 23,1 − L của 8.1"),
    ("Annex E", "RFP: +5 điểm %, đạt một nửa (triệu VND/tháng)", "=Annex_E_kinh_te!F18", "0.00", "Khớp 4,35 − L của 8.1"),
    ("Annex E", "Quan sát: đóng góp ròng tại ước lượng (triệu VND/tháng)", "=Annex_E_kinh_te!F19", "0.00", "Khoảng tin cậy rất rộng, xem sheet Annex_E_kinh_te"),
    ("Annex E", "Mức tăng cần cho cổng hoàn vốn 18 tháng (điểm %)", "=Annex_E_kinh_te!B24", "0.00", "L = 0, đạt toàn bộ"),
    ("Annex E", "Kết luận cổng 18 tháng", "=Annex_E_kinh_te!B26", "@", "Cận trên CI vượt ngưỡng nhưng cận dưới và ước lượng không"),
]
for i, (g, lab, f, fmt, note) in enumerate(T, 2):
    t.cell(i, 1, g); t.cell(i, 2, lab).alignment = WRAP
    c = t.cell(i, 3, f); c.number_format = fmt; c.alignment = Alignment(horizontal="right")
    t.cell(i, 4, note).font = NOTE; t.cell(i, 4).alignment = WRAP
    for j in range(1, 5): t.cell(i, j).border = BOX
t.cell(len(T) + 3, 1, "Dữ liệu là mô phỏng (SYNTHETIC_NOT_BANK_LABELED); số tiền là giả định minh họa của RFP Annex E. Với n = 300 và power 17,6%, kết quả chỉ để kiểm thử quy trình và chưa đủ bằng chứng kết luận hiệu quả.").font = NOTE

# ================= Huong_dan
g = wb.create_sheet("Huong_dan", 0)
g.column_dimensions["A"].width = 120
L = [("Kết quả phân nhóm thử nghiệm và chỉ số hiệu quả (Annex E) - Sprint 6", True),
     ("Nguồn dữ liệu: bộ replay mô phỏng của Sprint 5 (300 hồ sơ ELIGIBLE được gán nhóm); hệ thống chưa có dữ liệu trial thực tế (Backend xác nhận 18/12/2026). Khi có log trial thật của Backend, dán đè sheet Du_lieu_ho_so (cùng cột) và chạy lại script.", False),
     ("Dữ liệu là MÔ PHỎNG, mọi số tiền là giả định minh họa của RFP Annex E; không phải bằng chứng hiệu quả thực tế.", False), ("", False),
     ("Các sheet", True),
     ("Tong_hop: bảng chỉ số để đưa vào báo cáo và slide (công thức liên kết các sheet còn lại).", False),
     ("Kiem_tra_phan_nhom: 6 kiểm tra gán nhóm (kết quả từ script), SRM tính bằng công thức, bảng cân bằng đặc điểm.", False),
     ("ITT và Chi_phi_tac_hai: giống Sprint 5 (công thức sống theo sheet Du_lieu_ho_so).", False),
     ("Annex_E_kinh_te: giả định (ô xanh), chi phí vận hành, kịch bản đóng góp ròng, cổng hoàn vốn 18 tháng, chỉ số cấp trial.", False),
     ("Doi_soat_S6: so sánh công thức với script Python; 12/12 chỉ số phải Khớp.", False), ("", False),
     ("Quy ước màu: chữ xanh = ô nhập; chữ đen = công thức; ô vàng = cần nhập từ nguồn ngoài (L của Camunda, chi phí nhắn tin).", False),
     ("Lưu ý: kịch bản triển khai đầy đủ (3.000 người mỗi tháng) khác với pilot nửa số người được nhắc; không nhầm hai cấp độ này.", False)]
for i, (txt, b) in enumerate(L, 1):
    c = g.cell(i, 1, txt); c.alignment = Alignment(wrap_text=True, vertical="top")
    c.font = Font(bold=b, size=13 if i == 1 else 11, color=NAVY if b else "000000")
order = ["Huong_dan", "Tong_hop", "Kiem_tra_phan_nhom", "ITT", "Chi_phi_tac_hai", "Annex_E_kinh_te", "Doi_soat_S6", "Du_lieu_ho_so"]
wb._sheets = [wb[n] for n in order]
wb.save(outp); print("saved", outp, wb.sheetnames)
