# Biên bản Rà soát Tính nhất quán Tuần 5 (Sprint 5) – HKDN-Group5

- **Dự án:** Hệ thống Khôi phục & Điều phối Gửi SMS Dựa trên Camunda (`unit-camunda-recovery-project`)
- **Người thực hiện (PM):** Chí Bảo (`CB`)
- **Ticket:** `SCRUM-52`
- **Phương thức rà soát:** Rà soát tĩnh đối chiếu 4 lớp (Hợp đồng sự kiện `EVT 01-08` / `API_CONTRACT.md`, Đặc tả nghiệp vụ & Backend, Camunda Workflow, Frontend) trên VS Code (môi trường Python cục bộ trên máy tạm thời lỗi runtime nên chưa chạy kiểm thử tự động tại thời điểm rà soát).

## 1. Các điểm khớp ban đầu giữa tài liệu BA và `API_CONTRACT.md`
- **Định danh khởi tạo ở trạng thái `started`:** Tài liệu BA (`docs/dac-ta-trang-thai-episode-va-stop-events.md`) có đề cập khởi tạo episode và gắn các định danh như `requestId` / `customerId` / `phoneNumber`, tương đồng với các trường `requestId`, `customerId`, `phoneNumber` xuất hiện trong payload/help queue của `docs/API_CONTRACT.md`.
- **Cơ chế dừng / chặn gửi & lý do chặn:** `docs/API_CONTRACT.md` có các trạng thái/trường `killSwitchActive`, `queuePaused`, `decision: "SUPPRESSED"` và các `blockReason` như `OUTSIDE_LEGAL_HOURS`, `HOLDOUT_GROUP`, `OPT_OUT_LIST`, bước đầu tương ứng với các tình huống dừng/chặn gửi trong đặc tả của BA.

## 2. Các điểm chưa khớp / cần rà soát & chỉnh sửa trong Sprint 5
1. **Chưa đối chiếu rõ ánh xạ 9 trạng thái hồ sơ & 7 stop events trong `API_CONTRACT.md`:**
   - File BA quy định 9 trạng thái hồ sơ (`started`, `progressing`, `awaiting_applicant`, `awaiting_bank`, `completed`, `rejected`, `withdrawn`, `expired`, `blocked`) và 7 sự kiện dừng (`EVENT_APP_COMPLETED`, `EVENT_APP_WITHDRAWN`, `EVENT_USER_OPT_OUT`, `EVENT_PHONE_CHANGED`, `EVENT_COMPLIANCE_HOLD`, `EVENT_WINDOW_EXPIRED_7D`, `EVENT_CAMPAIGN_PAUSED`). Cần đối chiếu trực tiếp với code xử lý trạng thái/sự kiện ở Backend, Camunda và cập nhật/đối soát lại với hợp đồng API.
2. **Lỗi chính tả / lệch tên mã enum & action trong `API_CONTRACT.md`:**
   - Tại `blockReason` có các mã bị viết lệch ký tự: `STALE_DATA_OVER_60S`, `OUTSTDE_IFGAL_HOURS`, `HOLDOUT_GROUP`, `OPT_OUT_ITST`.
   - Tại `auditLog` có `"actionType": "KTLL_SWTTCH_ENABLED"` (lệch ký tự so với `killSwitchActive`).
   - Tại phần xử lý task hỗ trợ có `"action": "RESEND SMS | CANCEL RECOVERY | CALL CUSTOMER DONE"` — cần rà soát cùng BA/BE/FE để xác nhận tính hợp lệ và điều kiện áp dụng.
3. **Kiểm soát dữ liệu nhạy cảm (`phoneNumber` & nội dung tin nhắn):**
   - Trong `API_CONTRACT.md` có ví dụ xuất hiện trực tiếp `phoneNumber` và toàn văn `content` tin nhắn có thông tin giao dịch/số tiền. Cần rà soát code Backend, Camunda và Frontend để bảo đảm `phoneNumber` và nội dung SMS không bị đưa vào biến quy trình Camunda, log chung hoặc màn hình không có quyền/chưa che dữ liệu.
4. **Quy ước đặt tên trường giữa các lớp (`camelCase` vs. `snake_case`):**
   - `API_CONTRACT.md` đang sử dụng `camelCase` (`requestId`, `customerId`, `phoneNumber`, `killSwitchActive`, `queuePaused`). Cần kiểm tra đối chiếu với schema sự kiện (`EVT 01-08`), code Backend, Camunda và Frontend để bảo đảm đồng nhất.

## 3. Bảng tổng hợp theo dõi đối soát 4 lớp
| Hạng mục đối soát | Hợp đồng (`EVT 01-08` / `API_CONTRACT.md`) | Đặc tả BA (`dac-ta-trang-thai-episode-va-stop-events.md`) | Backend (`backend/src` & schemas) | Camunda (`camunda-workflow`) | Frontend (`frontend/src`) | Ghi chú / Phụ trách |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 9 trạng thái hồ sơ & 7 stop events | Cần đối chiếu/bổ sung | Đã có danh sách chi tiết | `[Cần mở file kiểm tra]` | `[Cần mở file kiểm tra]` | `[Cần mở file kiểm tra]` | PM / BA / BE / Camunda |
| Dừng khẩn cấp (`Pause` / `Kill-Switch`) | Có `killSwitchActive`, `queuePaused` | Có `EVENT_CAMPAIGN_PAUSED` & luồng dừng | `[Cần mở file kiểm tra]` | `[Cần mở file kiểm tra]` | `[Cần mở file kiểm tra]` | PM / BE / FE |
| Dữ liệu nhạy cảm (`phoneNumber` / SMS) | Có ví dụ `phoneNumber` & `content` | Có nhắc `phoneNumber` lúc khởi tạo | `[Cần kiểm tra mask/log]` | `[Cần kiểm tra biến process]` | `[Cần kiểm tra hiển thị]` | PM / BE / Camunda / FE |

## 4. Hành động tiếp theo
- Hoàn tất mở kiểm tra đối chiếu các file còn lại trong `backend/src`, `camunda-workflow` và `frontend/src`, cập nhật kết quả vào bảng trên.
- Commit & push file `docs/SPRINT5_ALIGNMENT_REVIEW.md` lên nhánh `main` và gắn link vào comment của ticket `SCRUM-52` trên Jira.
```[cite: 14, 15, 16, 17]

Sau khi dán vào file mới tạo xong, bạn chỉ cần chạy lệnh `git add` / `git commit` / `git push` để đẩy lên GitHub rồi gắn link vào comment của **`SCRUM-52`** trên Jira nhé.