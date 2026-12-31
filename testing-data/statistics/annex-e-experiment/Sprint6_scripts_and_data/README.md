# Sprint 6 - Kiểm thử phân nhóm & chỉ số hiệu quả (Annex E)

Hệ thống chưa có dữ liệu trial thực tế (Backend xác nhận 18/12/2026). Dữ liệu mặc định: bộ replay mô phỏng của Sprint 5 (thư mục data/). Khi Backend xuất log trial thật, đặt 3 file CSV cùng tên cột vào một thư mục dữ liệu mới và chạy lại.

## Chạy lại (từ thư mục này)
python3 itt_analysis.py data out                                   # ITT, CI, p, power -> out/itt_results.json (Sprint 5)
python3 sprint6_analysis.py data out out6 holdout_suppression.py   # kiểm tra phân nhóm, SRM, cân bằng, Annex E, 3 biểu đồ
python3 build_xlsx.py data out/itt_results.json base.xlsx          # sheet ITT, Chi_phi, Du_lieu (Sprint 5)
python3 build_sprint6_xlsx.py base.xlsx out6/sprint6_results.json Sprint6_Annex_E_Results.xlsx
python3 build_sprint6_doc.py out6/sprint6_results.json out6 Annex_E_Sprint6_Results.docx
(Mở xlsx bằng Excel hoặc LibreOffice để tính lại công thức; sheet Doi_soat_S6 phải 12/12 Khớp.)

## Thư viện
sprint6_analysis.py: chỉ cần thư viện chuẩn + matplotlib. build_*: openpyxl, python-docx.
Giả định Annex E nằm ở đầu sprint6_analysis.py (dict P) và sheet Annex_E_kinh_te.
