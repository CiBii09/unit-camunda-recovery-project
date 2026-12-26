# Demo readiness checklist — Sprint 7
## Hồ sơ QA
- [x] Snapshot commit và SHA của dữ liệu nguồn.
- [x] Chạy lại backend, Sprint 1–6 reference/fixture, mock HTTP, Newman, Annex E và frontend build.
- [x] Retest QA-S6-001; tách kết quả chẩn đoán khỏi kết quả clean baseline.
- [x] Báo cáo kết quả, log, traceability, danh sách lỗi cần xử lý.
- [ ] Upload/commit thư mục Sprint7 lên GitHub (connector ghi file trả HTTP 403).
## Gate chất lượng (chưa đạt)
- [ ] Sửa QA-S6-001 và xác nhận 7/7 mock + 3/3 retest pass.
- [ ] Sửa đường dẫn fixture QA-S7-001; 243/243 pass trên clean checkout, không symlink workaround.
- [ ] Chốt dependencies chạy lại từ đầu (JSON Schema date-time).
- [ ] Java worker tests và BPMN/DMN triển khai Camunda chạy thành công.
- [x] Smoke UI + Backend local: 3/3 và 2 screenshot.
- [ ] UI E2E, worker, backend, mock chạy phối hợp; capture logs theo test case.
- [ ] Xác minh Jira SCRUM: tất cả Critical/High đã đóng sau retest, lock release candidate.
- [ ] Bổ sung chứng cứ AT02 lịch sử độc lập, AT06 an ninh/benchmark, AT07 mature outcomes và CAT01–06 đúng phạm vi RFP.
- [ ] PM / QA / Dev xác nhận vận hành demo, thống nhất các giới hạn; sign-off chính thức.
**Quyết định hiện tại: PENDING / NO-GO cho nghiệm thu đầy đủ.** Có thể demo có điều kiện các chức năng đã xác nhận (mock/local) nếu PM đồng ý và trình bày rõ giới hạn; không dùng làm chứng nhận production.
