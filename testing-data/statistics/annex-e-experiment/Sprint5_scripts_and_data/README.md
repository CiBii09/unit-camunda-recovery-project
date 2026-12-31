# annex-e-experiment — Thí nghiệm Annex E (Dữ liệu và Thống kê)

Thư mục của Người 8 (Statistician / Data Analyst). Toàn bộ dữ liệu là TỔNG HỢP (SYNTHETIC_NOT_BANK_LABELED), không phải log hay kết quả thật.

## Nội dung theo sprint
| Sprint | Sản phẩm |
|---|---|
| 1 | 8.1 Experiment Protocol, 8.2 Power Calculation (n = 1.094 mỗi nhóm), 8.3 Stable Assignment |
| 2 | `holdout_suppression.py` (Holdout, Suppression List, fail-closed), tài liệu 8.4 |
| 3 | Báo cáo phân tích pilot 1.000 bản ghi (`Pilot_Analysis.ipynb`) |
| 4 | Báo cáo KPI cuối, bảng đối soát Annex E, slide Gate G4 |
| 5 | Dữ liệu lịch sử đối soát, script ITT, bảng tính ITT, tài liệu phương pháp |

## Chạy lại Sprint 5
```
python build_dataset.py 02_Test_Data_1000.csv data
python itt_analysis.py data out
python itt_analysis.py --selftest
python replay_check.py <thư_mục_backend> data out
python build_xlsx.py data out/itt_results.json out/ITT_Metrics.xlsx
```
- `build_dataset.py`, `itt_analysis.py`: thư viện chuẩn (kiểm chứng và biểu đồ cần numpy, matplotlib).
- `replay_check.py`: cần thư mục `backend/` (src và schemas) của nhóm.
- `build_xlsx.py`: cần openpyxl.

## Lưu ý
- `holdout_suppression.py`: `assign()` nhận tham số `secret` để Backend (`ExperimentService`) gọi được. Khóa thật lấy từ `HOLDOUT_SECRET` (không commit lên Git).
- Kết quả mở tài khoản trong dữ liệu lịch sử là giả lập theo mô hình khai báo trong `build_dataset.py`.
