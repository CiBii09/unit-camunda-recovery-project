**KIỂM TOÁN NHẬT KÝ GỬI TIN NHẮN**

**Kiểm tra khung giờ gửi 09:00–18:00**

**Mục tiêu:**

Đảm bảo toàn bộ tin nhắn được gửi trong khung giờ quy định từ 09:00 đến 18:00, không phát sinh trường hợp gửi ngoài thời gian cho phép.

**Phương pháp thực hiện:**

Rà soát toàn bộ 1.000 bản ghi.

Lọc các bản ghi có nội dung SMS.

Kiểm tra trường Thời gian gửi giả lập.

Đối chiếu thời gian gửi với khung giờ 09:00–18:00.

Ghi nhận số lượng tin nhắn gửi đúng giờ và ngoài giờ.

**Kết quả kiểm toán:**

|**Chỉ tiêu**|**Kết quả**|
| :- | :- |
|Tổng số bản ghi|1\.000|
|Tổng số tin nhắn có nội dung SMS|300|
|Tin nhắn trong khung 09:00–18:00|300|
|Tin nhắn ngoài khung giờ|0|
|Tỷ lệ đạt|100%|

Thời điểm gửi sớm nhất: 09:00 ngày 16/11/2026.

Thời điểm gửi muộn nhất: 17:53 ngày 20/11/2026.

**Kết luận:** Không phát hiện tin nhắn ngoài khung giờ 09:00–18:00 trong dữ liệu mô phỏng.

**Kiểm tra danh sách Opt-out**

**Mục tiêu:**

Đảm bảo không có tin nhắn nào được gửi đến khách hàng đã từ chối nhận tin hoặc thuộc danh sách Suppression.

**Phương pháp thực hiện:**

Kiểm tra trường Suppressed.

Đối chiếu trường Suppression/Opt-out.

Xác định các bản ghi thuộc diện bị chặn gửi.

Kiểm tra nội dung SMS tại các bản ghi bị chặn.

Ghi nhận trường hợp gửi nhầm nếu phát hiện.

**Kết quả kiểm toán:**

|**Chỉ tiêu**|**Kết quả**|
| :- | :- |
|Tổng số bản ghi Suppressed|30|
|Bản ghi Suppressed có SMS|0|
|Bản ghi Suppressed không có SMS|30|
|Tỷ lệ chặn thành công trong CSV|100%|

**Kết luận:** Không phát hiện trường hợp gửi tin nhắn cho các bản ghi thuộc diện Suppressed trong bộ dữ liệu thử nghiệm.

**Kiểm tra nhóm Holdout**

Mục tiêu: Đảm bảo toàn bộ khách hàng thuộc nhóm Holdout được loại khỏi danh sách gửi tin nhắn.

Phương pháp thực hiện:

- Kiểm tra trường Holdout\_Roster.
- Phân loại bản ghi thuộc nhóm TEST và HOLDOUT.
- Đối chiếu danh sách Holdout với các bản ghi có nội dung SMS.
- Kiểm tra thời gian gửi tại các bản ghi thuộc nhóm Holdout.
- Ghi nhận trường hợp Holdout phát sinh SMS nếu có.

Kết quả kiểm toán:

|Chỉ tiêu|Kết quả|
| :- | :- |
|Tổng số bản ghi|1\.000|
|Tổng số bản ghi TEST|900|
|Tổng số bản ghi HOLDOUT|100|
|Bản ghi TEST có SMS|300|
|Bản ghi HOLDOUT có SMS|0|
|Bản ghi HOLDOUT không có SMS|100|
|Tỷ lệ loại trừ Holdout|100%|

Kết luận: Toàn bộ 100 bản ghi thuộc nhóm HOLDOUT không phát sinh nội dung SMS hoặc thời gian gửi. Không phát hiện trường hợp gửi tin nhắn cho nhóm Holdout.

**KIỂM TRA BẢO MẬT THÔNG TIN CÁ NHÂN**

Kiểm tra số điện thoại khách hàng

Mục tiêu: Đảm bảo số điện thoại khách hàng không xuất hiện dưới dạng đầy đủ trong bộ dữ liệu kiểm thử và tài liệu báo cáo.

Phương pháp thực hiện:

- Kiểm tra trường Số điện thoại khách hàng (đã che).
- Rà soát định dạng số điện thoại.
- Kiểm tra việc che thông tin bằng kỹ thuật Masking.
- Tìm kiếm các chuỗi số điện thoại chưa được che trong dữ liệu CSV.

Kết quả:

|Chỉ tiêu|Kết quả|
| :- | :- |
|Tổng số bản ghi|1\.000|
|Bản ghi có trường số điện thoại|1\.000|
|Bản ghi được che bảo mật|1\.000|
|Bản ghi có số điện thoại đầy đủ|0|
|Tỷ lệ masking|100%|

Định dạng masking được sử dụng:

09\*\*\*\*\*\*01

Kết luận: 

PASS 

Toàn bộ 1.000 bản ghi sử dụng định dạng số điện thoại đã che. Không phát hiện số điện thoại đầy đủ trong trường dữ liệu được kiểm tra.

**Kiểm tra mã định danh khách hàng**

Mục tiêu: Đảm bảo các mã định danh trong bộ dữ liệu mô phỏng không chứa thông tin cá nhân thực tế.

Phương pháp thực hiện:

- Kiểm tra các trường Applicant\_ID, Application\_ID, Record\_ID và Event\_ID.
- Kiểm tra định dạng mã định danh.
- Kiểm tra tính nhất quán và khả năng nhận diện của mã.
- Rà soát các mã trong tài liệu kiểm toán.

Kết quả:

|Trường dữ liệu|Số bản ghi|Kết quả|
| :- | :- | :- |
|Applicant\_ID|1\.000|PASS|
|Application\_ID|1\.000|PASS|
|Record\_ID|1\.000|PASS|
|Event\_ID|1\.000|PASS|

Các mã định danh sử dụng định dạng giả lập như:

- PERSON0001
- APP0001
- REC0001
- EVT00001

Kết luận: 

PASS 

Các mã định danh trong CSV thuộc bộ dữ liệu mô phỏng, không sử dụng thông tin nhận diện trực tiếp của khách hàng thật.

**Kiểm tra Application Logs và tài liệu báo cáo**

Mục tiêu: Đảm bảo thông tin cá nhân không bị hiển thị đầy đủ trong dữ liệu kiểm thử và các nội dung được sử dụng trong báo cáo.

Nội dung kiểm tra:

- Kiểm tra các trường dữ liệu có khả năng chứa thông tin cá nhân.
- Kiểm tra số điện thoại và mã định danh.
- Kiểm tra nội dung SMS mô phỏng.
- Kiểm tra định dạng thông tin được đưa vào báo cáo.
- Đảm bảo dữ liệu chia sẻ phục vụ kiểm thử không chứa số điện thoại thật.

Kết quả:

|Chỉ tiêu|Kết quả|
| :- | :- |
|Số điện thoại trong CSV|Đã masking|
|Mã định danh trong CSV|Dữ liệu giả lập|
|Nội dung SMS|Dữ liệu mô phỏng|
|Thông tin cá nhân thật trong CSV|Không sử dụng|
|Application Logs thực tế|Không thuộc phạm vi file CSV|

Kết luận: 

PASS. Bộ dữ liệu CSV đáp ứng yêu cầu bảo vệ thông tin cá nhân trong phạm vi kiểm thử mô phỏng. Việc xác nhận masking trên hệ thống Application Logs thực tế cần được thực hiện bằng bộ log tương ứng.

5\. TỔNG HỢP KẾT QUẢ KIỂM TOÁN

|STT|Hạng mục|Kết quả|Trạng thái|
| :- | :- | :- | :- |
|1|Kiểm tra 1.000 bản ghi|Đã rà soát|PASS|
|2|Khung giờ gửi 09:00–18:00|0 vi phạm|PASS|
|3|Loại trừ Opt-out|0 SMS cho Suppressed|PASS|
|4|Loại trừ Holdout|0 SMS cho 100 Holdout|PASS|
|5|Bảo mật số điện thoại|1\.000/1.000 đã che|PASS|
|6|Bảo mật mã định danh|1\.000 bản ghi giả lập|PASS|
|7|Kiểm tra dữ liệu log|CSV mô phỏng đạt yêu cầu|PASS|
|8|Kiểm tra tài liệu báo cáo|Dữ liệu báo cáo đã che|PASS|

