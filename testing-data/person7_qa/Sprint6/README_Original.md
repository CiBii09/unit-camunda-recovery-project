# Sprint 6 – Person 7 QA | UNIT HKDN

## Kết quả và phạm vi
Đã chạy lại trên snapshot mã nguồn được cung cấp ngày 15/12/2026. Không gửi SMS thật. Backend 237/237; Mock Gateway 6/7; mô hình tham chiếu Sprint 5 470/470; kiểm tra fixture 1000 hồ sơ 1004/1004. Tổng 1717 PASS / 1 FAIL trên 1718 test, không cộng script Annex E vì khác đơn vị đếm. Ba script Annex E exit 0. Không phải 1718 E2E độc lập. Các biến thể mô hình lặp lại, không chứng minh hệ thống tích hợp. Dữ liệu 1000 dòng là synthetic, không phải lịch sử được ngân hàng gán nhãn. Fixture áp dụng nghỉ trưa 12–13h, chặt hơn RFP 09–18h; chưa xác nhận chính sách này được phê duyệt. Mô hình Sprint 5 không áp dụng nghỉ trưa. Không gộp hai chính sách thành một kết quả nghiệm thu.

## Bàn giao
- RFP_Traceability.csv: 13 nhóm AT/CAT theo RFP trang 11, 23–25, 29. PARTIAL = có minh chứng giới hạn; BLOCKED = thiếu điều kiện nghiệm thu. Không nhóm nào được xác nhận PASS toàn bộ RFP.
- Bug_Report.csv, Retest_Report.csv: lỗi mock tái hiện, chưa có bản sửa. Major/High là đề xuất; không xác nhận gửi trái phép vì test kill switch vẫn chặn gửi. Cần Dev/BA xác nhận invariant.
- evidence/: log thực thi, JUnit XML backend, 470 kết quả mô hình chi tiết, log Annex E.
- test_e2e.py: HTTP integration với mock local, không phải full E2E; test_reference.py và test_final_regression.py tái sử dụng từ nhóm; dữ liệu mẫu kèm theo.

## Chạy lại
Giải nén từ root repository. Cần Python 3, pytest và dependency backend hiện có, Node.js. Chạy `bash testing-data/person7_qa/Sprint6/run_all.sh`. Exit 1 nếu có test fail; không bỏ qua lỗi. Các log được cập nhật; ma trận và báo cáo là snapshot, cần cập nhật thủ công sau lần chạy mới.

## DoD
- [x] Rà soát 13 nhóm theo RFP, chạy các suite khả dụng, lưu log và báo cáo.
- [x] Ghi nhận và đề xuất phân loại bug; tái hiện trên snapshot hiện tại.
- [ ] Nghiệm thu đầy đủ AT/CAT: thiếu runtime, ngân hàng, dữ liệu độc lập, coverage và quyền sử dụng.
- [ ] Re-test sau Dev fix: chưa có bản sửa.
- [ ] Xác nhận không còn Blocker/Critical: chưa đủ coverage để kết luận.
- [ ] Tạo Jira bug, push và sign-off: chưa thực hiện từ môi trường này.

Quyết định QA: hoàn thành thực thi trong phạm vi khả dụng; full acceptance pending. Không phê duyệt live release. RFP trang 5 cho phép thu hẹp sang evidence/simulation khi thiếu điều kiện, cần UNIT/giảng viên đồng ý; không tự thay đổi DoD gốc.
