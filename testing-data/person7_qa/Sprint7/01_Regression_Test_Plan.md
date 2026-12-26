# Sprint 7 — Final regression test plan (Person 7 QA)

**Dự án:** UNIT Camunda Recovery Project — HKDN Group 5  
**Ngày chạy:** 26/12/2026 (ICT)  
**Baseline:** `main@466611f06a377ea4414fa5d90f4772ca8d4fc4d8` (trước bàn giao QA Sprint 7)

## Mục tiêu và phạm vi

- Chạy lại các suite có sẵn Sprint 1–6, API backend, Postman/Newman, mock SMS gateway, điều kiện gửi/stop, replay/dedup, stale data, experiment assignment/holdout, QA fixture và frontend.
- Retest QA-S6-001: bật kill switch, yêu cầu resume queue, kiểm tra trạng thái và cả hai endpoint SMS ở mock gateway.
- Đối chiếu AT01–07/CAT01–06 theo ma trận Sprint 6; tách rõ reference/fixture, test thành phần, tích hợp HTTP local và E2E triển khai thật.
- Mọi dữ liệu kiểm thử là synthetic; không nối ngân hàng thật, không gửi SMS thật, không thay đổi dữ liệu production.
- Đối chiếu danh sách bug trên Jira SCRUM; không đóng issue nếu chưa có bằng chứng fix/retest. 

## Tiêu chí ra quyết định

1. Toàn bộ regression/E2E bắt buộc pass, không còn FAIL/ERROR/BLOCKED chưa xử lý.
2. Critical/High bằng 0 **được xác minh** bằng tracker và evidence trên cùng release candidate.
3. Log, screenshot (đối với UI/deployment), commit, traceability và biên bản có thể tra cứu.
4. QA sign-off chỉ là PASS khi ba tiêu chí trên được chứng minh; không thay thế phê duyệt của PM/UNIT.

## Phương pháp và thứ tự

1. Snapshot file theo commit cố định; so sánh từng Git blob SHA với tree.
2. Chạy backend (cài deps test và date-time JSON Schema), fixture Sprint 1/3/4/5/6, Sprint 2 Newman, Sprint 6 local HTTP.
3. Retest an toàn độc lập; test Java/Gradle, frontend build và smoke UI nếu khả dụng.
4. Ghi log nguyên kết quả (đã thay đường dẫn máy riêng nếu có); phân loại lỗi code, lỗi test/fixture, lỗi môi trường.
5. Tái chạy trên clean checkout sau khi Dev/QA sửa lỗi; lưu evidence mới riêng theo commit, không ghi đè evidence lịch sử.

Chi tiết: [kết quả suite](02_Regression_Test_Results.csv), [kết quả từng case](03_Test_Case_Results.csv), [bug retest](04_Bug_Retest_Report.csv), [RFP traceability](05_RFP_Traceability.csv).
