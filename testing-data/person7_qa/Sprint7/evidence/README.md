# Evidence — Sprint 7

- `logs/`: console output, JUnit XML, local HTTP logs và dependency/build/runtime logs. Các đường dẫn tạm được thay bằng nhãn tương đối; host máy thực thi được loại bỏ khỏi XML. Thời gian thực thi giữ nguyên. Log fixture/reference có case trùng lặp giữa Sprint 4/6 và Sprint 5/6.
- `backend_clean.log/xml`: kết quả clean sau bổ sung format dependency. `backend.log/xml`: lần đầu thiếu checker. `backend_diagnostic.log/xml`: symlink fixture **chỉ trong bản sao chẩn đoán**, không sửa repo.
- `sprint6_mock.log/xml` và `safety_retest.log`: bằng chứng QA-S6-001 còn tồn tại và gửi trực tiếp/adapter bị chặn.
- `newman.log/xml`: 13 request, 26 assertion, 0 fail.
- `screenshots/`: ảnh thật chạy local sandbox, màn hình rỗng không dữ liệu khách hàng: [Staff Help Queue](screenshots/01_staff_help_queue.png), [Recovery Dashboard](screenshots/02_recovery_dashboard.png). UI smoke chỉ có frontend + backend, không có worker Camunda.
- `worker_gradle.log`: Gradle 8.8 không tải được (network unreachable), không có kết quả Java test.
- Các log setup UI hoặc browser phản ánh lần thử môi trường, không phải failure của ứng dụng; smoke UI cuối cùng pass.
- [Xác minh Jira](JIRA_Verification.md) — chưa có quyền site, không tuyên bố 0 bug.
- `Source_Blob_Manifest.csv`: file nguồn được đối chiếu SHA Git với commit baseline.
- `SHA256SUMS.txt`: checksum file hồ sơ / evidence (không tự hash chính manifest).
