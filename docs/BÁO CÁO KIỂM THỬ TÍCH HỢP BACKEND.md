BÁO CÁO KIỂM THỬ TÍCH HỢP BACKEND – CAMUNDA – MOCK SMS GATEWAY

Mục tiêu: Xác minh luồng gửi SMS và xử lý ngoại lệ giữa Backend, Camunda và Mock SMS Gateway; tập trung vào gửi thành công, lỗi tạm thời, timeout, đối soát, receipt trùng/lệch thứ tự, dừng quy trình và cơ chế không gửi lại mù.

1\. Quy tắc xử lý được kiểm tra

- Trạng thái gửi gồm SENT, FAILED, SAFE\_HOLD, SUPPRESSED, DEAD\_LETTER.
- Receipt gồm DELIVERED, FAILED, OPT\_OUT.
- Worker phải kiểm tra suppression trước khi dispatch.
- Quota phải được reserve và xác nhận trước khi gửi.
- Timeout hoặc kết quả Gateway không rõ ràng phải chuyển sang reconciliation, không tự ý gửi lại.
- Callback Backend lỗi không được khiến Worker gửi SMS lần nữa.
- Receipt trùng phải được xử lý idempotent; receipt cũ không được ghi đè trạng thái của lần gửi mới hơn.

2\. Bằng chứng kiểm thử

2\.1 Kiểm thử tự động Backend: docs/backend-test-results.txt:

- Bộ kiểm thử Backend: 254 passed, 1 cảnh báo deprecation.
- Nhóm kiểm thử Episode Evidence và Event Processor: 10 passed.
- Các nội dung được kiểm tra gồm idempotency, xử lý event trùng/xung đột, thứ tự sequence, lưu evidence, rollback giao dịch và chuyển SAFE\_HOLD khi lưu evidence thất bại.

2\.2 Kiểm thử tích hợp Camunda – Gateway trực tiếp: camunda-workflow/tests/sprint7-live-e2e.log:

- HTTP 429 kèm Retry-After: quy trình retry phục hồi, một lần gửi thành công, Operate COMPLETED, không có incident.
- Receipt trùng và sai thứ tự: receipt trùng được nhận diện; receipt cũ không hạ trạng thái của lần gửi mới hơn; callback token không hợp lệ bị từ chối HTTP 401.
- Dừng khi đang chờ retry HTTP 504: sau thời gian chờ, không phát sinh lần gửi thành công; Backend ghi nhận processStatus=STOPPED.
- Lỗi Gateway HTTP 502, 503, 504: từng kịch bản phục hồi với một lần gửi thành công; Operate COMPLETED, không có incident.
- Kết nối bị từ chối rồi Gateway được khôi phục: một lần gửi thành công; Operate COMPLETED, không có incident.
- Kiểm tra tách biệt trạng thái quy trình và trạng thái gửi: processStatus=STOPPED, deliveryStatus=SENT.

2\.3 Kiểm thử API: docs/api-endpoints-verification.txt và docs/backend-e2e-verification.md:

- Health check qua cổng 8080 và 8000 hoạt động.
- OpenAPI truy cập được qua cổng 8080, phiên bản 1.2.0.
- Request /events thiếu chữ ký HMAC bị từ chối HTTP 401.
- Event hợp lệ được xử lý đến PROCESSED; Episode Events và Domain Evidence được lưu.

3\.  KẾT QUẢ KIỂM THỬ

|KIỂM THỬ|Kết quả kiểm thử|Đánh giá|
| :-: | :-: | :-: |
|Gateway thành công|Backend ghi nhận `SENT`|PASS|
|HTTP 429 / Retry-After|Retry phục hồi, một lần gửi thành công|PASS|
|HTTP 502|Phục hồi, một lần gửi thành công|PASS|
|HTTP 503|Phục hồi, một lần gửi thành công|PASS|
|HTTP 504|Phục hồi; trường hợp đang chờ retry có thể dừng mà không gửi thêm|PASS|
|Kết nối bị từ chối|Sau khi Gateway phục hồi, một lần gửi thành công|PASS|
|Receipt trùng|Được nhận diện idempotent|PASS|
|Receipt đến sai thứ tự|Receipt cũ không ghi đè trạng thái lần gửi mới|PASS|
|Callback token không hợp lệ|Bị từ chối HTTP 401|PASS|
|Dừng khi retry đang chờ|Không phát sinh lần gửi sau khi dừng|PASS|
|Backend API thiếu HMAC|Bị từ chối HTTP 401|PASS|

4\. KẾT LUẬN

Kết quả: PASS trong phạm vi các kịch bản đã thực thi và có bằng chứng kiểm thử.

Các kịch bản kiểm thử đã xác nhận khả năng xử lý lỗi Gateway, retry có kiểm soát, đối soát receipt, chống xử lý trùng và dừng quy trình khi cần thiết.

Kết quả được ghi nhận trong môi trường mô phỏng, không đại diện cho xác nhận vận hành trên môi trường production.
