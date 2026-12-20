# Sprint 6 — RFP Traceability, Integration & Final Regression

**Ticket Jira:** tài liệu SCRUM v3 kết thúc ở Sprint 5 / SCRUM-61; chưa gán mã Sprint 6.

| Suite (log ngày 15/12/2026) | PASS | FAIL |
|---|---:|---:|
| Backend | 237 | 0 |
| Mock Gateway HTTP | 6 | 1 |
| Sprint 5 reference | 470 | 0 |
| Synthetic fixture regression | 1.004 | 0 |
| Tổng | 1.717 | 1 |

- [RFP_Traceability.csv](RFP_Traceability.csv) — 13 nhóm AT/CAT, PARTIAL/BLOCKED.
- [Bug_Report.csv](Bug_Report.csv) và [Retest_Report.csv](Retest_Report.csv) — QA-S6-001, chưa xác minh fix.
- [evidence/](evidence/) — log, backend JUnit XML, reference cases, Annex E.
- [run_all.sh](run_all.sh) — chạy từ repo; cần Python, pytest, backend dependencies và Node.js.

```bash
bash testing-data/person7_qa/Sprint6/run_all.sh
```

**Lưu ý:** chạy lại sẽ ghi đè log; commit snapshot cũ trước hoặc sao lưu. 3 script Annex E exit 0, không cộng vào số test. Đây không phải 1.718 E2E độc lập. Lỗi MOCK07 queue resume khi kill switch active còn tồn tại trong log; việc gửi trái phép không được xác nhận. Full RFP acceptance / live release PENDING. [README gốc](README_Original.md) và [provenance](Source_Provenance.txt) giữ nguyên.

## Kiểm tra dữ liệu người dùng gửi ngày 20/12/2026

File CSV khớp byte với dữ liệu gốc. Đã chạy lại test fixture: 1.004/1.004 PASS. Xem [log mới](Dataset_Recheck_2026-12-20.txt) và [nguồn dữ liệu](../DATASET_VERIFICATION.md). Hai Sprint sử dụng cùng bộ script và dữ liệu; không cộng hai lượt như các case độc lập.
