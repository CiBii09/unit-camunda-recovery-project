"""Lap ITT_Metrics.xlsx: cong thuc SONG (Excel tinh lai khi doi du lieu) + bang doi soat voi script Python."""
import csv, json, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

data_dir, res_path, out_path = sys.argv[1:4]
res = json.load(open(res_path, encoding="utf-8"))
apps = list(csv.DictReader(open(f"{data_dir}/historical_applications.csv", encoding="utf-8")))

NAVY = "2B2D6E"
HDR = PatternFill("solid", fgColor=NAVY)
HF = Font(bold=True, color="FFFFFF", name="Calibri", size=11)
INPUT = Font(color="0000FF", name="Calibri", size=11)          # o nhap lieu: chu xanh
CALC = Font(color="000000", name="Calibri", size=11)
BOLD = Font(bold=True, name="Calibri", size=11)
NOTE = Font(italic=True, color="555555", name="Calibri", size=10)
YELLOW = PatternFill("solid", fgColor="FFF2CC")
thin = Side(style="thin", color="BBBBBB")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="center")

wb = Workbook()

# ---------------------------------------------------------------- Du_lieu_ho_so
d = wb.active
d.title = "Du_lieu_ho_so"
cols = ["application_id", "applicant_key", "opaque_ref", "cohort_label", "arm", "index_time", "window_end",
        "sms_delivered", "verified_completion_in_window", "opt_out_in_window"]
d.append(cols)
for a in apps:
    d.append([a[c] if c in ("application_id", "applicant_key", "opaque_ref", "cohort_label", "arm", "index_time", "window_end")
              else int(a[c]) for c in cols])
for c in range(1, len(cols) + 1):
    d.cell(1, c).fill, d.cell(1, c).font, d.cell(1, c).alignment = HDR, HF, WRAP
    d.column_dimensions[get_column_letter(c)].width = 22
d.freeze_panes = "A2"
LAST = len(apps) + 1
rng = lambda col: f"Du_lieu_ho_so!${col}$2:${col}${LAST}"
ARM, COH, DELIV, DONE, OPT = rng("E"), rng("D"), rng("H"), rng("I"), rng("J")

# ---------------------------------------------------------------- ITT
w = wb.create_sheet("ITT", 0)
w.column_dimensions["A"].width = 46
w.column_dimensions["B"].width = 16
w.column_dimensions["C"].width = 16
w.column_dimensions["D"].width = 62
w.append(["Chỉ số ITT (cửa sổ 14 ngày)", "Giá trị", "", "Công thức / ghi chú"])
for c in range(1, 5):
    w.cell(1, c).fill, w.cell(1, c).font = HDR, HF


def put(row, label, val, note="", fmt=None, inp=False):
    w.cell(row, 1, label).alignment = WRAP
    c = w.cell(row, 2, val)
    c.font = INPUT if inp else CALC
    if fmt:
        c.number_format = fmt
    w.cell(row, 4, note).alignment = WRAP
    w.cell(row, 4).font = NOTE
    for k in (1, 2):
        w.cell(row, k).border = BOX


put(2, "Treatment: số người được gán (n)", f'=COUNTIFS({COH},"ELIGIBLE",{ARM},"TREATMENT")', "Đếm từ sheet Du_lieu_ho_so (ITT: theo nhóm ĐƯỢC GÁN)")
put(3, "Treatment: hoàn tất mở TK trong 14 ngày (x)", f'=SUMIFS({DONE},{ARM},"TREATMENT")', "Hoàn tất = APPLICATION_COMPLETED, VND_PAYMENT, có xác nhận nguồn, trong 14 ngày")
put(4, "Control: số người được gán (n)", f'=COUNTIFS({COH},"ELIGIBLE",{ARM},"CONTROL")', "Nhóm đối chứng, đếm theo nhóm ĐƯỢC GÁN")
put(5, "Control: hoàn tất mở TK trong 14 ngày (x)", f'=SUMIFS({DONE},{ARM},"CONTROL")', "Cùng định nghĩa hoàn tất như Treatment")
put(6, "Tỷ lệ chia nhóm Treatment kỳ vọng", 0.5, "5000 bp = 50/50; đổi thành 0,9 nếu chạy 90/10", "0.0%", inp=True)
put(7, "Mức tin cậy (hai phía)", 0.95, "Mặc định 95%", "0%", inp=True)
put(8, "z (từ mức tin cậy)", "=NORMSINV(1-(1-B7)/2)", "z = NORMSINV(0,975) khi mức tin cậy 95%", "0.000000")
put(9, "Tỷ lệ hoàn tất Treatment (pT)", "=B3/B2", "x/n", "0.00%")
put(10, "Tỷ lệ hoàn tất Control (pC)", "=B5/B4", "x/n", "0.00%")
put(11, "Chênh lệch tuyệt đối pT − pC (điểm %)", "=(B9-B10)*100", "Ước lượng ITT", "0.00")
# Wilson
put(12, "Wilson cận dưới Treatment", "=(B9+B8^2/(2*B2)-B8*SQRT(B9*(1-B9)/B2+B8^2/(4*B2^2)))/(1+B8^2/B2)", "Wilson score", "0.00%")
put(13, "Wilson cận trên Treatment", "=(B9+B8^2/(2*B2)+B8*SQRT(B9*(1-B9)/B2+B8^2/(4*B2^2)))/(1+B8^2/B2)", "Wilson score, cận trên", "0.00%")
put(14, "Wilson cận dưới Control", "=(B10+B8^2/(2*B4)-B8*SQRT(B10*(1-B10)/B4+B8^2/(4*B4^2)))/(1+B8^2/B4)", "Wilson score, Control", "0.00%")
put(15, "Wilson cận trên Control", "=(B10+B8^2/(2*B4)+B8*SQRT(B10*(1-B10)/B4+B8^2/(4*B4^2)))/(1+B8^2/B4)", "Wilson score, Control, cận trên", "0.00%")
put(16, "CI 95% chênh lệch: cận dưới (điểm %)", "=((B9-B10)-SQRT((B9-B12)^2+(B15-B10)^2))*100", "Newcombe 1998 (hybrid score)", "0.00")
put(17, "CI 95% chênh lệch: cận trên (điểm %)", "=((B9-B10)+SQRT((B13-B9)^2+(B10-B14)^2))*100", "Newcombe, cận trên; CI bao 0 nghĩa là chưa kết luận được", "0.00")
put(18, "Tỷ số tỷ lệ RR = pT / pC", '=IF(OR(B3=0,B5=0),"N/A",B9/B10)', "Mức tăng tương đối = RR − 1", "0.000")
put(19, "CI 95% RR: cận dưới", '=IF(OR(B3=0,B5=0),"N/A",B18*EXP(-B8*SQRT((1-B9)/B3+(1-B10)/B5)))', "Katz (log RR)", "0.000")
put(20, "CI 95% RR: cận trên", '=IF(OR(B3=0,B5=0),"N/A",B18*EXP(B8*SQRT((1-B9)/B3+(1-B10)/B5)))', "Katz, cận trên", "0.000")
put(21, "Mức tăng tương đối (%)", '=IF(ISNUMBER(B18),(B18-1)*100,"N/A")', "(RR − 1) × 100", "0.0")
put(22, "Thống kê z (phương sai gộp)", "=(B9-B10)/SQRT(((B3+B5)/(B2+B4))*(1-(B3+B5)/(B2+B4))*(1/B2+1/B4))", "Kiểm định hai tỷ lệ, phương sai gộp", "0.000")
put(23, "p-value hai phía", "=2*(1-NORMSDIST(ABS(B22)))", "p < 0,05 mới coi là có ý nghĩa; không thay thế đọc CI", "0.0000")
put(24, "SRM: chi bình phương", "=(B2-(B2+B4)*B6)^2/((B2+B4)*B6)+(B4-(B2+B4)*(1-B6))^2/((B2+B4)*(1-B6))", "Kiểm tra lệch tỷ lệ chia nhóm (df = 1)", "0.000")
put(25, "SRM: p-value", "=CHIDIST(B24,1)", "Cảnh báo nếu p < 0,001", "0.0000")
put(26, "Giả định nền (8.2): p0", 0.20, "Tỷ lệ hoàn tất nền giả định ở tài liệu 8.2", "0%", inp=True)
put(27, "Giả định mức tăng (8.2), điểm %", 5, "Mức tăng cần phát hiện ở tài liệu 8.2", "0.0", inp=True)
put(28, "Power tại cỡ mẫu hiện có", "=NORMSDIST(ABS(B27/100)/SQRT(B26*(1-B26)/B2+(B26+B27/100)*(1-B26-B27/100)/B4)-NORMSINV(1-(1-B7)/2))", "Cùng công thức với 8.2 / Sprint 4 (17,6% ở 165/135)", "0.0%")
put(29, "Cỡ mẫu mỗi nhóm cho power 80% (công thức đóng)", "=ROUNDUP((NORMSINV(1-(1-B7)/2)+NORMSINV(0.8))^2*(B26*(1-B26)+(B26+B27/100)*(1-B26-B27/100))/(B27/100)^2,0)", "G*Power ở 8.2 ghi 1.094; công thức đóng cho ~1.091 (khác phương pháp)", "#,##0")
for r in (2, 3, 4, 5):
    w.cell(r, 2).number_format = "#,##0"
put(30, "Độ lệch chuẩn Treatment (SD)", "=SQRT(B9*(1-B9))", "Biến nhị phân: SD = √[p(1−p)]", "0.0000")
put(31, "Độ lệch chuẩn Control (SD)", "=SQRT(B10*(1-B10))", "Biến nhị phân: SD = √[p(1−p)]", "0.0000")
w.cell(33, 1, "Ô chữ xanh = nhập tay; chữ đen = công thức. Dữ liệu là TỔNG HỢP (xem sheet Huong_dan), không phải bằng chứng hiệu quả thật.").font = NOTE

# ---------------------------------------------------------------- Chi_phi_tac_hai
c = wb.create_sheet("Chi_phi_tac_hai")
for col, wd in (("A", 50), ("B", 18), ("C", 18), ("D", 60)):
    c.column_dimensions[col].width = wd
c.append(["Chỉ số chi phí / tác hại", "Treatment", "Control", "Ghi chú"])
for k in range(1, 5):
    c.cell(1, k).fill, c.cell(1, k).font = HDR, HF
rows = [
    ("Số người được gán", "=ITT!B2", "=ITT!B4", "Lấy từ sheet ITT", "#,##0"),
    ("Số SMS nhắc đã gửi tới nơi", f'=SUMIFS({DELIV},{ARM},"TREATMENT")', f'=SUMIFS({DELIV},{ARM},"CONTROL")', "Control không được nhắc; trong hệ thống thật lấy từ dispatch_decision_log / log gateway", "#,##0"),
    ("Tỷ lệ gửi tới nơi", "=B3/B2", "=C3/C2", "ITT vẫn tính cả người không nhận được tin", "0.0%"),
    ("Số người từ chối nhận tin (opt-out) trong cửa sổ", f'=SUMIFS({OPT},{ARM},"TREATMENT")', f'=SUMIFS({OPT},{ARM},"CONTROL")', "Chỉ số tác hại chính", "#,##0"),
    ("Tỷ lệ opt-out", "=B5/B2", "=C5/C2", "Số opt-out ÷ số người được gán", "0.00%"),
    ("Chênh lệch opt-out (điểm %)", "=(B6-C6)*100", "", "Tác hại tăng thêm do nhắc", "0.00"),
    ("Opt-out tăng thêm trên 1.000 người được nhắc", "=(B6-C6)*1000", "", "Chênh lệch opt-out × 1.000", "0.0"),
    ("Chi phí nhắn tin mỗi người đủ điều kiện được nhắc (VND)", 800, "", "Giả định minh họa của RFP Annex E (trang 25 file PDF) và tài liệu 8.1: chi phí nhắn tin TRUNG BÌNH mỗi hồ sơ đủ điều kiện, đã gồm tách đoạn tin và gửi lại; không phải đơn giá mỗi tin. Thay bằng chi phí thật khi có; xóa trống thì hiển thị N/A", "#,##0"),
    ("Tổng chi phí nhắn tin nhóm Treatment (VND)", '=IF(B9="","N/A",B2*B9)', "", "Chi phí mỗi người × số người Treatment được gán", "#,##0"),
    ("Số tài khoản mở được xác nhận tăng thêm do nhắc", "=(ITT!B9-ITT!B10)*B2", "", "(pT − pC) × n Treatment; chỉ có nghĩa khi mức tăng dương", "0.0"),
    ("Chi phí trên mỗi tài khoản tăng thêm (VND)", '=IF(OR(B9="",B11<=0),"N/A",B10/B11)', "", "N/A nếu chưa có đơn giá hoặc mức tăng ≤ 0", "#,##0"),
]
for i, (lab, b, cc, note, fmt) in enumerate(rows, 2):
    c.cell(i, 1, lab).alignment = WRAP
    c.cell(i, 2, b)
    c.cell(i, 3, cc if cc != "" else "–")
    c.cell(i, 3).alignment = Alignment(horizontal="center" if cc == "" else None)
    c.cell(i, 4, note).alignment = WRAP
    c.cell(i, 4).font = NOTE
    for k in (2, 3):
        c.cell(i, k).number_format = fmt
    for k in (1, 2, 3):
        c.cell(i, k).border = BOX
c["B9"].font, c["B9"].fill = INPUT, YELLOW
c["B9"].number_format = "#,##0"

# ---------------------------------------------------------------- Doi_soat
v = wb.create_sheet("Doi_soat")
for col, wd in (("A", 8), ("B", 46), ("C", 20), ("D", 20), ("E", 14), ("F", 12)):
    v.column_dimensions[col].width = wd
v.append(["Mã", "Chỉ số", "Script Python (itt_analysis.py)", "Bảng tính (công thức)", "Chênh lệch", "Kết quả"])
for k in range(1, 7):
    v.cell(1, k).fill, v.cell(1, k).font, v.cell(1, k).alignment = HDR, HF, WRAP
items = [
    ("Số người Treatment", res["n"]["treatment"], "=ITT!B2"),
    ("Số người Control", res["n"]["control"], "=ITT!B4"),
    ("Hoàn tất Treatment", res["completed"]["treatment"], "=ITT!B3"),
    ("Hoàn tất Control", res["completed"]["control"], "=ITT!B5"),
    ("Tỷ lệ Treatment", res["rate"]["treatment"], "=ITT!B9"),
    ("Tỷ lệ Control", res["rate"]["control"], "=ITT!B10"),
    ("Chênh lệch (điểm %)", res["diff_pp"]["estimate"], "=ITT!B11"),
    ("CI Newcombe cận dưới (điểm %)", res["diff_pp"]["ci95"][0], "=ITT!B16"),
    ("CI Newcombe cận trên (điểm %)", res["diff_pp"]["ci95"][1], "=ITT!B17"),
    ("RR", res["rel_uplift"]["rr"], "=ITT!B18"),
    ("RR cận dưới", res["rel_uplift"]["ci95"][0], "=ITT!B19"),
    ("RR cận trên", res["rel_uplift"]["ci95"][1], "=ITT!B20"),
    ("p-value", res["p_value_two_sided"], "=ITT!B23"),
    ("SRM p-value", res["srm"]["p"], "=ITT!B25"),
    ("Power tại cỡ mẫu hiện có", res["power_at_observed_n_for_5pp"], "=ITT!B28"),
]
for i, (lab, sv, fx) in enumerate(items, 2):
    v.cell(i, 1, f"S{i-1:02d}")
    v.cell(i, 2, lab)
    v.cell(i, 3, sv).number_format = "0.000000"
    v.cell(i, 4, fx).number_format = "0.000000"
    v.cell(i, 5, f"=ABS(C{i}-D{i})").number_format = "0.0E+00"
    v.cell(i, 6, f'=IF(E{i}<0.000001,"Khớp","Lệch")')
    for k in range(1, 7):
        v.cell(i, k).border = BOX
n_i = len(items) + 1
v.cell(n_i + 2, 2, "Tổng số chỉ số").font = BOLD
v.cell(n_i + 2, 3, f"=COUNTA(A2:A{n_i})")
v.cell(n_i + 3, 2, "Số chỉ số khớp").font = BOLD
v.cell(n_i + 3, 3, f'=COUNTIF(F2:F{n_i},"Khớp")')
v.cell(n_i + 4, 2, "Tỷ lệ khớp").font = BOLD
v.cell(n_i + 4, 3, f"=C{n_i+3}/C{n_i+2}").number_format = "0%"
v.cell(n_i + 6, 2, "Dung sai 1e-6. Giá trị cột C lấy từ out/itt_results.json (script chạy trên cùng dữ liệu).").font = NOTE

# ---------------------------------------------------------------- Huong_dan
g = wb.create_sheet("Huong_dan", 0)
g.column_dimensions["A"].width = 120
lines = [
    ("Bảng tính chỉ số ITT và đối soát – Sprint 5", True),
    ("Dữ liệu: historical_applications.csv (1.000 hồ sơ) – TỔNG HỢP theo mô hình sinh dữ liệu khai báo trong build_dataset.py; nhãn SYNTHETIC_NOT_BANK_LABELED.", False),
    ("Kết quả mở tài khoản là dữ liệu MÔ PHỎNG, sinh từ một mức tăng đặt sẵn (+5 điểm phần trăm) để kiểm thử quy trình xử lý dữ liệu; KHÔNG phải bằng chứng về hiệu quả thực tế của việc nhắn tin nhắc hồ sơ.", False),
    ("", False),
    ("Cách dùng", True),
    ("1. Sheet Du_lieu_ho_so chứa dữ liệu cấp hồ sơ. Khi có dữ liệu thật, dán đè cùng cấu trúc cột (giữ tiêu đề).", False),
    ("2. Sheet ITT tự đếm theo nhóm ĐƯỢC GÁN (không theo nhóm thực nhận) và tính tỷ lệ, CI, RR, p-value, SRM, power.", False),
    ("3. Sheet Chi_phi_tac_hai: ô vàng B9 là chi phí nhắn tin trung bình mỗi hồ sơ đủ điều kiện (mặc định 800 VND theo giả định minh họa của RFP Annex E và 8.1, không phải đơn giá mỗi tin); thay bằng số thật khi có.", False),
    ("4. Sheet Doi_soat so sánh công thức trong bảng tính với script Python (itt_analysis.py); 15/15 chỉ số phải Khớp.", False),
    ("", False),
    ("Quy ước màu: chữ xanh = ô nhập; chữ đen = công thức; ô vàng = cần nhập từ nguồn bên ngoài.", False),
    ("Định nghĩa kết quả: sự kiện APPLICATION_COMPLETED, account_type = VND_PAYMENT, source_confirmed = true, trong [assigned_at, assigned_at + 14 ngày).", False),
]
for i, (t, b) in enumerate(lines, 1):
    cell = g.cell(i, 1, t)
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    cell.font = Font(bold=b, size=13 if i == 1 else 11, color=NAVY if b else "000000")

wb.move_sheet("Du_lieu_ho_so", offset=len(wb.sheetnames))   # dua du lieu xuong cuoi
wb.save(out_path)
print("saved", out_path, wb.sheetnames)
