# Person 7 — QA & Testing | Lê Vi

UNIT Camunda Recovery Project — HKDN Group 5

## Danh mục bàn giao theo Sprint

| Sprint | Ticket theo SCRUM v3 | Phạm vi | Minh chứng hiện có |
|---|---|---|---|
| [Sprint 1](Sprint1/README.md) | SCRUM-7, SCRUM-13 | Test strategy, smoke Gate G1 | Master plan, 1.000 fixture, 30 test mô hình; chưa có smoke BE–gateway |
| [Sprint 2](Sprint2/README.md) | SCRUM-20 | API / Postman / Newman | Báo cáo gateway dùng chung; chưa xác minh chạy các API Backend cốt lõi |
| [Sprint 3](Sprint3/README.md) | SCRUM-33 | Regression | 1.418 PASS trong harness mô phỏng; chưa chứng minh tích hợp |
| [Sprint 4](Sprint4/README.md) | SCRUM-46 (v3); SCRUM-48 (G4 checklist) | UAT, QA sign-off | 1.004 PASS kiểm tra fixture; sign-off PENDING |
| [Sprint 5](Sprint5/README.md) | SCRUM-58 | Dispatch gate, reconciliation, edge cases | 470 PASS mô hình; manual NOT RUN |
| [Sprint 6](Sprint6/README.md) | Chưa có mã Jira trong v3 | RFP traceability, regression & local integration | 1.717 PASS / 1 FAIL; acceptance PENDING |

## Cách đọc và sử dụng

- Mỗi Sprint có README, file test, dữ liệu và báo cáo/evidence hiện có. File README cũ được giữ dưới tên `README_Original.md`.
- [FILE_INDEX.csv](FILE_INDEX.csv) đối chiếu đường dẫn nguồn, đích và Git blob SHA-1; file gốc giữ nguyên byte. File Sprint 5 và Postman/Newman dùng chung được sao chép; không xóa file gốc ở thư mục nhóm.
- Kết quả là snapshot đã có trong GitHub trước khi sắp xếp; không phải lần chạy mới và không tự xác nhận Jira Done, không tự ký nghiệm thu.
- Chỉ chạy trên sandbox/dữ liệu giả lập, không gửi SMS thật. Không cộng kết quả mô phỏng nhiều Sprint thành số test E2E độc lập.
- Căn cứ: HKDN_Group5_SCRUM_1_to_61-v3 (20/12/2026), UNIT Vietnam RFP, Phân chia nhiệm vụ 10 thành viên, repository main tree `75379f1ae96f6c2e69976bfa0c53fdc16e4abd79`. Sprint 4 có xung đột mã ticket; Jira live chưa truy cập được.

## Dataset người dùng xác nhận

Xem [DATASET_VERIFICATION.md](DATASET_VERIFICATION.md) để đối chiếu dữ liệu Sprint 4/6 và log rerun ngày 20/12/2026.
