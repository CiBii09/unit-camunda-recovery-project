# Sprint 7 — Final Regression & Quality Sign-off | Person 7 QA

**Dự án:** UNIT Camunda Recovery Project · HKDN Group 5  
**Ngày:** 26/12/2026 (ICT)  
**Baseline kiểm thử:** [466611f](https://github.com/CiBii09/unit-camunda-recovery-project/commit/466611f06a377ea4414fa5d90f4772ca8d4fc4d8)  
**Trạng thái:** **PENDING — chưa đạt full acceptance / quality sign-off**

## Kết quả chính

| Kiểm thử | Kết quả thực tế |
|---|---|
| Backend clean baseline (đủ dependency định dạng) | 233 PASS / 4 FAIL / 6 ERROR (243) |
| Backend chẩn đoán (alias fixture tạm, KHÔNG có trong repo) | 243/243 PASS |
| Sprint 2 Postman/Newman | 13 request / 26 assertion; 0 fail |
| Sprint 6 Mock Gateway HTTP | 6 PASS / 1 FAIL (MOCK07) |
| Retest độc lập QA-S6-001 | 2 PASS / 1 FAIL |
| Frontend | Build PASS; UI smoke 3/3 PASS; 2 ảnh |
| Java Camunda worker | BLOCKED: mạng không tải Gradle 8.8 |
| Sprint 1/3/4/5/6 reference/fixture | Tất cả suite chạy lại pass; không cộng trùng |
| Annex E | 3 script exit 0 (không tính là E2E) |
| Jira Critical/High | UNKNOWN; site SCRUM chưa được cấp quyền |

## Hồ sơ bàn giao

1. [Regression Test Plan](01_Regression_Test_Plan.md)
2. [Regression Test Results](02_Regression_Test_Results.csv) — từng suite, loại kiểm thử, pass/fail/error, evidence
3. [Test Case Results](03_Test_Case_Results.csv) — chi tiết test đã thực thi, phân loại kết quả
4. [Bug Retest Report](04_Bug_Retest_Report.csv) — lỗi đang mở và bước retest
5. [RFP Traceability](05_RFP_Traceability.csv) — AT01–AT07 / CAT01–CAT06
6. [Final QA Report](06_Final_QA_Report.md) — biên bản chất lượng và DoD
7. [Demo Readiness Checklist](07_Demo_Readiness_Checklist.md)
8. [Evidence](evidence/README.md) — log, JUnit XML, screenshots, hash manifest, xác minh Jira
9. [Scripts](scripts/) — chạy lại regression và smoke UI (sandbox)

Không thay đổi mã nguồn ứng dụng, không sửa kết quả lịch sử Sprint 1–6, không đóng bug khi chưa có fix. Không có kết luận E2E đầy đủ hay production-ready.

**Bàn giao GitHub:** API đọc được baseline nhưng từ chối ghi file (403 Resource not accessible by integration). Hồ sơ được đóng gói theo cấu trúc repo để upload/commit; chưa được xác nhận xuất hiện trên nhánh main.
