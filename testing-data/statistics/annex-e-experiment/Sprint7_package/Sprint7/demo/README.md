# testing-data/demo

Bộ data demo cho buổi trình bày và nghiệm thu (Annex E, Sprint 7). Dữ liệu synthetic, không có PII thật.

- Hướng dẫn nạp: `HUONG_DAN_NAP_DATA_DEMO.md`
- Kiểm tra bộ demo (cần các file nguồn ghi trong lệnh):
  `python3 tools/check_demo.py demo_events_60.csv demo_expected_results.csv <02_Test_Data_1000.csv> <QA_20261228_001_all_1000_row_results.csv> <pipeline_decisions.csv> <system_suppression_list.csv>`
- Quét dữ liệu cá nhân: `python3 tools/scan_pii.py demo_events_60.csv demo_expected_results.csv demo_assignment_reference.csv demo_suppression_reference.csv`
- Dựng lại: `python3 tools/build_demo.py <02_Test_Data_1000.csv> <QA_..._all_1000_row_results.csv> <pipeline_decisions.csv> <system_suppression_list.csv> <thư_mục_ra>`
- Kiểm tra file không bị sửa: `sha256sum -c MANIFEST.sha256` (Linux/macOS) hoặc `certutil -hashfile <file> SHA256` (Windows)

Nguồn kết quả mong đợi: kết quả import của Backend (batch `QA_20261228_001`, 945 ACCEPTED / 55 SAFE_HOLD) và quyết định gửi mô phỏng Sprint 4. Dữ liệu synthetic QA, không phải dữ liệu E2E thật.
