BÁO CÁO KIỂM THỬ NEWMAN – MOCK SMS GATEWAY

1\. **Kết quả tổng hợp**

|Chỉ số	|Đã thực thi	|Thất bại|<p>Kết quả</p><p></p>|
| :- | :- | :- | :- |
|Request|13|0|PASS|
|Test script|13|0|PASS|
|Pre-request script|1|1|PASS|
|Assertion|26|0|PASS|

- Thời gian chạy: 586 ms
- Dữ liệu nhận: khoảng 2,77 kB
- Thời gian phản hồi trung bình: 8 ms
- Nhỏ nhất: 2 ms
- Lớn nhất: 41 ms

2\. **PHẠM VI KIỂM THỬ**

|**Thành phần**|**Nội dung kiểm tra**|
| :- | :- |
|Backend|Tiếp nhận yêu cầu gửi SMS, lưu trạng thái và đối soát kết quả|
|Camunda Worker|Điều phối quy trình, xử lý retry và timeout|
|SMS Adapter|Gửi request đến Gateway, kiểm soát request trùng|
|Mock SMS Gateway|Phản hồi thành công, lỗi tạm thời, lỗi kết nối và DLR|
|Newman|Gửi request API, kiểm tra HTTP response và assertions|

3\. **Kiểm thử**

|**STT**|**Kiểm thử**|**Kết quả** |**Đánh giá**|
| :- | :- | :- | :- |
|1|Gửi SMS thành công|Backend ghi nhận SENT, có thông tin Gateway|PASS|
|2|HTTP 429 / Retry-After|Retry phục hồi, một lần gửi thành công|PASS|
|3|HTTP 502|Gateway phục hồi, một lần gửi thành công|PASS|
|4|HTTP 503|Gateway phục hồi, một lần gửi thành công|PASS|
|5|HTTP 504|Có kịch bản phục hồi; trường hợp dừng khi chờ retry không phát sinh lần gửi tiếp theo|PASS|
|6|Kết nối bị từ chối|Sau khi Gateway được khôi phục, một lần gửi thành công|PASS|
|7|Dừng khi đang chờ retry|Backend ghi nhận processStatus=STOPPED|PASS|
|8|DLR gửi trùng|Receipt trùng được nhận diện idempotent|PASS|
|9|DLR sai thứ tự|Receipt cũ không làm lùi trạng thái mới hơn|PASS|
|10|Đối soát trạng thái|Có kiểm tra trạng thái quy trình và trạng thái gửi độc lập|PASS|

