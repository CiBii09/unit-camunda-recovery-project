# Bộ Kịch bản Nghiệp vụ Biên (`Edge Cases`) - Đồng bộ API_CONTRACT.md v1.0

| Mã KB | Phân nhóm | Tình huống đầu vào / Trigger | Hành vi mong đợi (`Expected Behavior`) |
|---|---|---|---|
| **EC-01** | Trùng lặp (`Duplicate`) | Trùng `event` / `webhook` / `requestId` (`DUPLICATE_REQUEST_ID`) | `Idempotent`, chỉ tạo 1 `episode`, bỏ qua bản tin trùng, không gửi SMS lặp. |
| **EC-02** | Sai thứ tự (`Out-of-order`) | Sự kiện cũ/trễ sau `completed`, `withdrawn` hoặc `expired` | Kiểm tra `timestamp` & `Terminal State`; không ghi đè lùi và không mở lại `episode`. |
| **EC-03** | Ngoại lệ (`Race condition`) | `Timer` đến hạn đúng lúc `withdrawn` / `OPT_OUT_LIST` / đổi SĐT | `Pre-send check` trạng thái & `GET /api/v1/safety/status` ngay trước `dispatch`; chặn gửi ngay. |
| **EC-04** | Ngoại lệ (`Đổi SĐT giữa chừng`) | Đang chờ gửi/`retry` cho SĐT cũ thì đổi SĐT mới | Hủy `job`/`retry` SĐT cũ, không gửi hồ sơ sang SĐT cũ, đồng bộ SĐT mới. |
| **EC-05** | Ngoại lệ (`Hết hạn 7 ngày & Pause`) | Chạm mốc 7 ngày khi `PAUSED_EXTERNAL` hoặc vừa bật lại chiến dịch | Quá 7 ngày chuyển `EXPIRED` & đóng luồng; chỉ xử lý tiếp hồ sơ còn hiệu lực. |
| **EC-06** | Ngoại lệ (`Safety Control / API lỗi`) | Bật Kill-Switch (`KILL_SWITCH_ACTIVE`), Queue Pause hoặc safety API lỗi | Chặn đẩy ngay, ghi `auditLogId`, vào `Safe Hold`, nhả `idempotency claim`, giữ biến khi `redeliver`. |
| **EC-07** | Ngoại lệ (`Điều kiện gửi & Retry`) | `STALE_DATA_OVER_60S`, `OUTSIDE_LEGAL_HOURS`, `HOLDOUT_GROUP`, `OPT_OUT_LIST` hoặc `SMS_GATEWAY_MAX_RETRY_EXCEEDED` | Chặn/`SUPPRESSED` đúng `blockReason` hoặc đưa vào `TASK-5501` (`OPEN`). |
| **EC-08** | Nhân viên hỗ trợ (`Help Queue`) | Khách yêu cầu hỗ trợ hoặc review `Safe Hold` | Tạm dừng nhắc tự động, chuyển ngữ cảnh (`requestId`, `customerId`, trạng thái, lý do) với action `RESEND_SMS | CANCEL_RECOVERY | CALL_CUSTOMER_DONE`; không đưa PII vào log chung. |