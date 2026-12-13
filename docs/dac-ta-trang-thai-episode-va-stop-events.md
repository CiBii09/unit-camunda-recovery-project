# Đặc tả Vòng đời Episode, 9 Trạng thái Hồ sơ & 7 Stop Events (Đồng bộ API_CONTRACT.md v1.0)

> Nguồn đối chiếu gốc: `API_CONTRACT.md` (`http://localhost:8080/api/v1`, gateway `http://localhost:4500`, log `safety-controls-e2e.log`).

## 1. Bảng ánh xạ 9 trạng thái hồ sơ sang trạng thái `episode`

| Trạng thái hồ sơ (`Source`) | Trạng thái `episode` | Nhóm trạng thái | Quy tắc chuyển đổi & đối chiếu `API_CONTRACT.md` |
|---|---|---|---|
| `started` | `ACTIVE` | Đang mở | Khởi tạo `episode`, kiểm tra `freshness`, khung giờ (`OUTSIDE_LEGAL_HOURS`), `HOLDOUT_GROUP`, `OPT_OUT_LIST` trước khi vào luồng nhắc. |
| `progressing` | `ACTIVE` | Đang xử lý | Đặt lại `timer` nhắc khi khách đang thao tác để tránh gửi SMS chồng chéo. |
| `awaiting applicant` | `ACTIVE_WAITING_USER` | Chờ khách hàng | Nhắc bổ sung thông tin theo mốc; qua `GET /api/v1/safety/status` trước `suppression` và trước `dispatch`. |
| `awaiting bank` | `PAUSED_EXTERNAL` | Chờ ngân hàng | Tạm dừng gửi tin thúc giục khi hồ sơ chờ phía ngân hàng. |
| `completed` | `COMPLETED` | `Terminal` | Hủy `timer`/`job` đang chờ, đóng `episode`, không gửi thêm SMS. |
| `rejected` | `TERMINATED_STOPPED` | `Terminal` | Dừng ngay luồng khôi phục và đóng `episode`. |
| `withdrawn` | `TERMINATED_STOPPED` | `Terminal` | Ngắt chuỗi gửi tin ngay lập tức, không gọi `dispatch`, đóng `episode`. |
| `expired` | `EXPIRED` | `Terminal` | Chạm mốc 7 ngày hoặc hết hạn; đóng `episode`, khóa `retry`. |
| `blocked` | `STOPPED_COMPLIANCE` | `Terminal/Hold` | Chặn theo `OPT_OUT_LIST` / `HOLDOUT_GROUP` hoặc cảnh báo tuân thủ; ghi rõ `blockReason`. |

## 2. Quy định 7 sự kiện dừng (`stop events`)

1. **Hoàn tất hồ sơ (`EVENT_APP_COMPLETED`)**: Hủy `timer`/`job`, đóng `episode` ở `COMPLETED`.
2. **Rút hồ sơ (`EVENT_APP_WITHDRAWN`)**: Ngắt luồng ngay, không gọi `dispatch`, chuyển `TERMINATED_STOPPED`.
3. **Từ chối nhận tin (`EVENT_USER_OPT_OUT`)**: Khớp `OPT_OUT_LIST`, hủy `job` chờ trong `queue`.
4. **Đổi số liên hệ (`EVENT_PHONE_CHANGED`)**: Hủy `job`/`retry` trỏ SĐT cũ, đồng bộ SĐT mới trước khi xử lý tiếp.
5. **Tạm giữ tuân thủ (`EVENT_COMPLIANCE_HOLD`)**: Chặn gửi ngay, khóa `retry`, chuyển `STOPPED_COMPLIANCE`.
6. **Hết hạn 7 ngày (`EVENT_WINDOW_EXPIRED_7D`)**: Chuyển `EXPIRED`, dọn `timer`/`job`, khóa `retry`.
7. **Tạm dừng chiến dịch (`EVENT_CAMPAIGN_PAUSED`)**: Chặn đẩy ra `http://localhost:4500`, ghi `auditLogId` (`AUD-...`), giữ trạng thái gốc.

## 3. Đồng bộ Safety Control, Help Queue & Bảo mật PII

- **Kiểm tra hai lần & Safe Hold**: Worker gọi `GET /api/v1/safety/status` trước `suppression` và ngay trước `dispatch`. Nếu `killSwitchActive`/`queuePaused` bật hoặc API lỗi/sai định dạng -> vào **Safe Hold**, tạo user task, nhả `idempotency claim` và đồng bộ `dispatchDecision`, `blockReason`, trạng thái safety vào process variables.
- **Kill-Switch & Queue Pause**: Bật Kill-Switch ép `queuePaused` bật; tắt Kill-Switch không tự mở lại queue; resume queue khi Kill-Switch vẫn bật thì queue vẫn pause. Sau khi reset Kill-Switch, resume queue và review task mới quay lại dispatch. Tin đã được SMS provider chấp nhận không thể thu hồi.
- **Help Queue actions**: Khớp `API_CONTRACT.md`: `RESEND_SMS | CANCEL_RECOVERY | CALL_CUSTOMER_DONE` (mã lỗi tối đa `SMS_GATEWAY_MAX_RETRY_EXCEEDED`, mã chặn `KILL_SWITCH_ACTIVE`).
- **PII**: Không đưa trực tiếp `phoneNumber` / nội dung SMS vào log chung hay biến tiến trình Camunda.