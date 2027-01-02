BÁO CÁO BENCHMARK MOCK SMS GATEWAY

1\. Kết quả đo hiệu năng

|**Chỉ số**|**Kết quả**|**Đánh giá**|
| :- | :- | :- |
|Tổng request|100|Đã thực thi|
|HTTP 200|15|PASS – Gateway chấp nhận 15 request|
|HTTP 429|85|PASS – Gateway áp dụng giới hạn tần suất|
|HTTP 5xx / lỗi kết nối trong bài đo tải|0|PASS|
|Tỷ lệ lỗi Gateway 5xx/kết nối|0,00%|PASS|
|Độ trễ trung bình|0,47 ms|Theo log lần chạy|
|Độ trễ lớn nhất|2,27 ms|Theo log lần chạy|

2\. Kiểm tra DLR và Safety Controls

|**Hạng mục**|**Kết quả**|**Đánh giá**|
| :- | :- | :- |
|DLR được xử lý|15 receipt DELIVERED|PASS|
|DLR trùng lặp|15/15 bản lặp được khử trùng an toàn|PASS|
|DLR đến trễ/sai thứ tự|15/15 trường hợp không làm lùi trạng thái cuối|PASS|
|Trạng thái lưu cuối|15/15 bản ghi ở trạng thái DELIVERED|PASS|
|Kill-Switch|Trả HTTP 503 với mã KILL\_SWITCH\_ACTIVE khi bật|PASS|
|Khôi phục sau kiểm thử|Đã đưa trạng thái Gateway về bình thường|PASS|

3\. Đánh giá kết quả

- 100/100 request đã nhận được phản hồi HTTP và được ghi nhận trong lần benchmark.
- Có 15 request được Gateway chấp nhận (HTTP 200).
- Có 85 request bị giới hạn tần suất (HTTP 429), phù hợp với cơ chế Rate Limit.
- Không ghi nhận lỗi Gateway 5xx ngoài dự kiến hoặc lỗi kết nối trong bài đo tải.
- Độ trễ trung bình ghi nhận là 0,47 ms; độ trễ lớn nhất là 2,27 ms.
- Các kiểm tra DLR trùng lặp, DLR đến trễ/sai thứ tự và Kill-Switch đều cho kết quả phù hợp với kỳ vọng.

