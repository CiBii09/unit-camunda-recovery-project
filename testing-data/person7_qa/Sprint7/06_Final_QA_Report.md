# Biên bản kiểm thử cuối kỳ — Final QA Report

| Thông tin | Chi tiết |
|---|---|
| Dự án | UNIT Camunda Recovery Project, HKDN Group 5 |
| Vai trò | Person 7 — QA & Testing (Lê Vi) |
| Ngày thực thi | 26/12/2026, ICT |
| Release candidate kiểm thử | main@466611f06a377ea4414fa5d90f4772ca8d4fc4d8 |
| Quyết định QA | **PENDING / NO-GO cho full acceptance** |
| Jira | SCRUM board 34, mã ticket Sprint 7 và trạng thái bug chưa xác minh |

## 1. Kết quả thực thi

| Suite | Pass | Fail | Error | Kết luận |
|---|---:|---:|---:|---|
| Backend clean (đã cài JSON Schema format) | 233 | 4 | 6 | FAIL |
| Sprint 1: 30 scenarios | 30 | 0 | 0 | PASS reference |
| Sprint 1: master fixture | 307 | 0 | 0 | PASS fixture |
| Sprint 2: Newman | 26 | 0 | 0 | PASS assertions (13 requests, gồm 3 cart demo) |
| Sprint 3: regression | 1.418 | 0 | 0 | PASS reference |
| Sprint 4: synthetic audit replay | 1.004 | 0 | 0 | PASS fixture |
| Sprint 5: dispatch/reconciliation | 470 | 0 | 0 | PASS reference |
| Sprint 6: reference | 470 | 0 | 0 | PASS — trùng Sprint 5 |
| Sprint 6: synthetic audit replay | 1.004 | 0 | 0 | PASS — trùng Sprint 4 |
| Sprint 6: mock gateway HTTP | 6 | 1 | 0 | FAIL (MOCK07) |
| Sprint 7: safety bug retest | 2 | 1 | 0 | FAIL (cùng QA-S6-001) |
| Sprint 7: smoke UI localhost | 3 | 0 | 0 | PASS (empty-state navigation / API) |

Frontend production build exit 0; ba script Annex E exit 0. Java Gradle test **BLOCKED**, không có test Java pass/fail vì không tải được distribution 8.8. Không có Docker trong môi trường. Các suite khác loại và có case trùng lặp, do đó **không cộng thành tổng E2E hoặc một tỷ lệ pass chung**.

**Chẩn đoán backend:** lần đầu 232 PASS / 5 FAIL / 6 ERROR. Test invalid timestamp fail vì runtime chưa có checker date-time; sau khi cài `jsonschema[format-nongpl]`, test đó pass. 10 kết quả còn lại thuộc hai file test tham chiếu đường dẫn fixture đã bị di chuyển. Dựa trên FILE_INDEX.csv, fixture ban đầu có blob SHA `405938605e8e3917f545d0e334d962271bcb432b`, khớp file mới. Chạy lại với symlink tạm trên bản sao (không commit, đã xóa sau test) thu được **243/243 PASS**; đây không phải kết quả clean của release candidate.

## 2. Bug & retest

- **QA-S6-001 (High theo đề xuất Sprint 6)**: còn tái hiện. Khi kill switch đã bật, mock gateway chấp nhận resume và trả `queuePaused=false`. Retest riêng chứng minh cả `/api/v1/sms/send` và `/api/v1/sms/adapter/send` vẫn trả 503; **không có bằng chứng SMS trái phép phát sinh**. Dev cần từ chối resume khi kill active, giữ trạng thái queue paused và chạy lại toàn bộ regression.
- **QA-S7-001 (High cho release assurance, đề xuất)**: backend QA suite dùng đường dẫn cũ gây 4 FAIL + 6 setup ERROR clean; đề xuất cập nhật biến CSV_PATH ở `backend/tests/test_qa_dataset.py` và `test_qa_logic.py` sang `Sprint1/master_test_plan/02_Test_Data_1000.csv`, giữ nguyên mọi assertion. Cần chạy lại clean.
- **QA-S7-ENV-001**: dependency date-time đã bổ sung local; Dev cần khai báo dependency để có thể chạy lại môi trường chuẩn.

Các ID QA là mã theo dõi nội bộ của hồ sơ, chưa được khẳng định là issue Jira. Không đánh dấu Closed hoặc Done. [Chi tiết bug](04_Bug_Retest_Report.csv) · [Jira verification](evidence/JIRA_Verification.md).

## 3. RFP và E2E

Đã kiểm tra 13 nhóm AT/CAT được truy vết trong Sprint 6. Các kết quả local và mô phỏng chỉ hỗ trợ PARTIAL/BLOCKED, không đủ nghiệm thu RFP. Frontend smoke có ảnh minh chứng hai màn hình và kết nối Backend local (database sandbox rỗng), không chứng minh thực thi worker Camunda, task resolution đầy đủ, callback thật, SMS thật hay dữ liệu ngân hàng thật. Không có bằng chứng benchmark tích hợp, restore/migration hoặc mature ITT.

Xem [RFP traceability](05_RFP_Traceability.csv) và [ảnh Staff Help Queue](evidence/screenshots/01_staff_help_queue.png), [ảnh Recovery Dashboard](evidence/screenshots/02_recovery_dashboard.png).

## 4. Đối chiếu DoD người dùng

| Điều kiện | Trạng thái | Lý do |
|---|---|---|
| E2E và regression pass đạt chuẩn, có log/ảnh | **CHƯA ĐẠT** | Đã có log và 2 screenshot; backend clean & mock fail, full E2E/Java blocked. |
| Không còn Critical/High bug mở | **CHƯA ĐẠT** | QA-S6-001 tái hiện; QA-S7-001 cần xử lý; Jira site chưa cấp quyền, số bug Critical/High chưa xác minh. |
| Biên bản cuối kỳ cập nhật repo | **CHƯA CẬP NHẬT REPO** | File Markdown, CSV, log, JUnit, screenshot và script đã lập; GitHub ghi file trả 403 (integration không được cấp quyền), cần upload/commit. |

## 5. Bước tiếp theo trước bảo vệ

1. Dev mock gateway sửa QA-S6-001, QA/backend cập nhật fixture path và dependency.
2. Retest trên commit mới; backend clean 243/243 (hoặc toàn bộ bộ test phiên bản mới), mock 7/7 và retest 3/3.
3. Chạy worker Gradle, triển khai stack Camunda local/sandbox và full E2E các luồng chính; bổ sung log process instance, audit, screenshot.
4. Kết nối Jira site SCRUM, xác minh bug severity/priority, link fix và retest evidence; không tự đóng bug.
5. PM/QA/Dev ký xác nhận và chốt demo readiness. PM có thể duyệt demo giới hạn những luồng local đã pass, không tuyên bố production-ready.

**Sign-off:** QA evidence prepared; quyết định nghiệm thu chính thức chưa ký bởi Person 7/PM/UNIT. Biên bản không giả lập PASS, không xác nhận bug đã đóng khi chưa có dữ liệu.
