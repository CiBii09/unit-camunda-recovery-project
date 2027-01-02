PRINT 5 – LEGAL & COMPLIANCE REVIEW

BÁO CÁO RÀ SOÁT TUÂN THỦ PHÁP LÝ

Dự án: Unit Camunda Recovery Project

Sprint: Sprint 5

Phạm vi: Rà soát pháp lý và kiểm soát tuân thủ đối với quy trình gửi SMS

1\. PHẠM VI VÀ CĂN CỨ PHÁP LÝ

1.1. Phạm vi rà soát

Phạm vi kiểm tra bao gồm:

- Phân loại từng mẫu SMS nhắc nhở/hỗ trợ theo tính chất tin dịch vụ hoặc tin quảng cáo; rà soát nội dung, khung giờ, tần suất, consent và cơ chế từ chối.
- Đối chiếu quy trình xử lý dữ liệu cá nhân với Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP theo phạm vi đề bài.
- Cập nhật Legal & Control Register đối với quy định ngân hàng, phòng chống rửa tiền (AML) và tài khoản thanh toán, bao gồm Luật 23/2026/QH16 theo yêu cầu đề bài.
- Ghi nhận kết quả, bằng chứng hiện có, giới hạn kiểm chứng và các hành động cần hoàn tất trước khi xác nhận tuân thủ thực tế.

1.2. Căn cứ pháp lý cần đối chiếu

| **Văn bản / nhóm quy định** | **Nội dung đối chiếu trong Sprint 5** | **Ghi chú xác minh** |
| --- | --- | --- |
| Nghị định 91/2020/NĐ-CP | Quản lý tin nhắn rác; điều kiện gửi tin quảng cáo; khung giờ, tần suất và quyền từ chối nhận quảng cáo. | Đối chiếu điều khoản áp dụng và văn bản sửa đổi/hướng dẫn còn hiệu lực trước khi triển khai. |
| Thông tư 22/2021/TT-BTTTT | Các yêu cầu hướng dẫn liên quan đến chống tin nhắn rác và bảo vệ người sử dụng dịch vụ. | Cần rà soát phạm vi, điều khoản và tình trạng hiệu lực chính thức. |
| Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 | Mục đích, căn cứ xử lý, quyền chủ thể dữ liệu, bảo vệ và trách nhiệm của các bên. | Dùng làm căn cứ theo Description; cần legal mapping đến điều khoản cụ thể. |
| Nghị định 356/2025/NĐ-CP | Quy định chi tiết/hướng dẫn về xử lý và bảo vệ dữ liệu cá nhân. | Cần kiểm tra văn bản chính thức và các quy định chuyển tiếp nếu có. |
| Luật Phòng, chống rửa tiền 14/2022/QH15 và Nghị định 19/2023/NĐ-CP | Nhận biết khách hàng, quản lý thông tin, lưu trữ hồ sơ và nghĩa vụ AML thuộc phạm vi áp dụng. | Cần rà soát các sửa đổi/bổ sung có hiệu lực tại thời điểm đánh giá. |
| Luật 23/2026/QH16 (theo đề bài) | Cập nhật các thay đổi pháp luật ngân hàng/AML có hiệu lực từ 01/12/2026 vào danh mục kiểm soát. | PENDING – cần đối chiếu bản công báo/văn bản chính thức, điều khoản và phạm vi áp dụng. |
| Nghị định 52/2024/NĐ-CP | Khung pháp lý về thanh toán không dùng tiền mặt và tài khoản thanh toán. | Đối chiếu văn bản sửa đổi, bổ sung và hướng dẫn còn hiệu lực. |
| Thông tư 17/2024/TT-NHNN và văn bản sửa đổi liên quan | Mở và sử dụng tài khoản thanh toán; xác minh, quản lý thông tin khách hàng. | Cần xác nhận phiên bản hiện hành và điều khoản áp dụng. |

2\. PHÂN LOẠI PHÁP LÝ 4 MẪU TIN NHẮN SMS

2.1. Nguyên tắc phân loại

Tin nhắn thông báo dịch vụ: Là tin nhắn phục vụ việc thông báo hoặc hỗ trợ khách hàng trong quá trình sử dụng dịch vụ, chẳng hạn như thông báo trạng thái hồ sơ hoặc hướng dẫn tiếp tục quy trình đăng ký.

Tin nhắn quảng cáo: Là tin nhắn có mục đích giới thiệu, quảng bá sản phẩm, dịch vụ, chương trình ưu đãi hoặc khuyến khích khách hàng sử dụng dịch vụ.

| **Mã** | **Nội dung / mục đích** | **Phân loại** | **Kết quả rà soát** |
| --- | --- | --- | --- |
| SM01 | Nhắc khách hàng đã bắt đầu đăng ký tài khoản nhưng chưa hoàn tất hồ sơ; hướng dẫn đăng nhập ứng dụng để tiếp tục. | Tin nhắn dịch vụ | PASS – DESIGN REVIEW. Chỉ gửi khi có trạng thái đăng ký dang dở và có căn cứ liên hệ phù hợp. |
| SM02 | Thông báo hồ sơ còn thiếu thông tin; hướng dẫn khách hàng kiểm tra và bổ sung. | Tin nhắn dịch vụ | PASS – DESIGN REVIEW. Chỉ gửi khi hệ thống xác nhận hồ sơ thực sự thiếu thông tin; không gửi nếu hồ sơ đã hoàn tất/hủy. |
| SM03 | Hướng dẫn khách hàng liên hệ tổng đài chính thức hoặc ứng dụng để được hỗ trợ đăng ký. | Tin nhắn dịch vụ có điều kiện | PASS – DESIGN REVIEW. Cần gắn với yêu cầu hỗ trợ/quá trình đăng ký; hotline phải là kênh chính thức. |
| SM04 | Giới thiệu ưu đãi đặc biệt dành cho khách hàng mới, có nhãn \[QC\] và thông tin từ chối nhận quảng cáo. | Tin nhắn quảng cáo | PASS – SIMULATION. Mẫu có placeholder cú pháp/kênh từ chối; giả định đã cấu hình trong mô phỏng. Cần thay bằng cú pháp/kênh đã phê duyệt và kiểm thử thực tế trước triển khai. |

Kết luận: Cả 4 mẫu tin nhắn đều đạt yêu cầu rà soát nội dung trong phạm vi mô phỏng. SM01–SM03 được phân loại là tin dịch vụ; SM04 được phân loại là tin quảng cáo.

3\. KIỂM TRA NỘI DUNG, KHUNG GIỜ, CONSENT VÀ OPT-OUT

31\. Kiểm tra nội dung mẫu tin

| **Tiêu chí** | **Kết quả** | **Nhận xét** |
| --- | --- | --- |
| Không hứa hẹn hồ sơ chắc chắn được phê duyệt | PASS – SIMULATION | Không thấy nội dung cam kết chắc chắn mở/phê duyệt tài khoản trong 4 mẫu được cung cấp. |
| Không yêu cầu OTP/PIN/mật khẩu | PASS – SIMULATION | Không có yêu cầu cung cấp OTP, PIN hoặc mật khẩu qua SMS. |
| Nhận diện tin quảng cáo | PASS – SIMULATION | SM04 được nhận diện bằng nhãn \[QC\]. |
| Thông tin từ chối nhận quảng cáo | PASS – SIMULATION | SM04 có placeholder cho cú pháp/kênh từ chối; chưa phải bằng chứng cú pháp thực tế đã hoạt động. |

3.2. Kết quả kiểm tra khung giờ từ bộ dữ liệu 1.000 bản ghi

| **Chỉ tiêu** | **Kết quả** |
| --- | --- |
| Tổng số bản ghi trong dataset | 1.000 |
| Bản ghi có SMS / timestamp mô phỏng | 300 |
| Bản ghi không có SMS | 700 |
| Timestamp sớm nhất | 16/11/2026 – 09:00 |
| Timestamp muộn nhất | 20/11/2026 – 17:53 |
| Số SMS ngoài khung 09:00–18:00 | 0/300 |
| Số SMS trong khung 09:00–18:00 | 300/300 (100%) |
| Kiểm tra khoảng nghỉ trưa theo dữ liệu mô phỏng | 300/300 nằm trong 09:00–12:00 hoặc 13:00–18:00 |

Kết luận: PASS – SIMULATION. Tất cả 300/300 bản ghi SMS trong dataset có timestamp mô phỏng đều nằm trong khung 09:00–18:00; không ghi nhận trường hợp ngoài khung.

3.3 Consent, Opt-out và Suppression

| **Kiểm soát** | **Bằng chứng hiện có** | **Trạng thái** |
| --- | --- | --- |
| Loại trừ Suppression | 30 bản ghi Suppressed=TRUE; không có SMS ở cả 30 bản ghi. | PASS – SIMULATION |
| Opt-out / quyền liên hệ | Dataset có các trường liên quan đến Contact\_Authorized, Contact\_Verified, Preference\_Read\_OK; cần đối chiếu rule và kết quả từng bản ghi khi ký chính thức. | PASS – SIMULATION đối với kiểm tra mô phỏng đã ghi nhận; cấu hình thực tế NOT VERIFIED |
| Cơ chế từ chối quảng cáo SM04 | Mẫu có placeholder cho cú pháp/kênh từ chối; chưa có bằng chứng gateway hoặc nhật ký xử lý yêu cầu từ chối. | PASS – SIMULATION; vận hành thực tế NOT VERIFIED |
| Holdout group | Không có trường Holdout độc lập hoặc snapshot danh sách Holdout trong bộ dữ liệu đã rà soát. | NOT VERIFIED |

4\. RÀ SOÁT QUY TRÌNH XỬ LÝ DỮ LIỆU CÁ NHÂN

4.1. Phạm vi dữ liệu

Các nhóm dữ liệu cần được kiểm soát trong quy trình bao gồm:

- Thông tin định danh khách hàng.
- Số điện thoại liên hệ.
- Mã hồ sơ đăng ký.
- Trạng thái xử lý hồ sơ.
- Trạng thái đồng ý hoặc từ chối nhận tin.
- Lịch sử gửi và kết quả xử lý SMS.

4.2. Các nguyên tắc kiểm soát

Mục đích xử lý: Dữ liệu chỉ được sử dụng cho mục đích đăng ký tài khoản, hỗ trợ khách hàng và gửi thông báo phù hợp.

Giới hạn truy cập: Chỉ người dùng hoặc bộ phận có thẩm quyền mới được truy cập dữ liệu cần thiết.

Bảo vệ thông tin: Không hiển thị đầy đủ số điện thoại, mã định danh hoặc thông tin nhạy cảm trong log và báo cáo không cần thiết.

Lưu trữ: Dữ liệu phải được lưu trữ theo chính sách và thời hạn áp dụng.

Quyền của khách hàng: Có cơ chế tiếp nhận và xử lý yêu cầu liên quan đến dữ liệu cá nhân theo quy định.

4.3. Kiểm tra masking dữ liệu

Ví dụ định dạng che thông tin:

| **Loại dữ liệu** | **Ví dụ trước khi che** | **Ví dụ sau khi che** |
| --- | --- | --- |
| Số điện thoại | [SYNTHETIC_PHONE]| 09\*\*\*\*\*\*\*\* |
| Mã định danh | 123456789012 | \*\*\*\*\*\*\*\*9012 |
| Mã hồ sơ | APP123456789 | APP\*\*\*\*\*\*789 |

Kết quả đánh giá: PASS – SIMULATION đối với yêu cầu thiết kế che dữ liệu trong ví dụ kiểm thử.

5\. RÀ SOÁT QUY ĐỊNH NGÂN HÀNG VÀ PHÒNG CHỐNG RỬA TIỀN

Các nội dung kiểm soát được đưa vào phạm vi Sprint 5:

- Đảm bảo thông tin khách hàng được quản lý theo đúng mục đích nghiệp vụ.
- Kiểm soát quyền truy cập dữ liệu định danh.
- Đảm bảo thông tin phục vụ xác minh khách hàng được bảo vệ.
- Kiểm soát việc sử dụng dữ liệu trong quy trình đăng ký tài khoản.
- Lưu vết các hoạt động xử lý và gửi thông báo.
- Đảm bảo các bước xử lý liên quan đến tài khoản thanh toán được thực hiện theo quy định áp dụng.

Kết quả: Đã xác định các nhóm kiểm soát cần theo dõi trong Legal & Control Register. Việc xác nhận tuân thủ thực tế cần đối chiếu quy trình nghiệp vụ, cấu hình hệ thống và bằng chứng vận hành.

6\. LEGAL & CONTROL REGISTER

| **Mã** | **Kiểm soát** | **Bằng chứng chính** | **Trạng thái** |
| --- | --- | --- | --- |
| LC-01 | Phân loại đúng tin dịch vụ và tin quảng cáo. | 4 mẫu SMS, mục đích và điều kiện gửi. | PASS – DESIGN REVIEW |
| LC-02 | Không hứa hẹn hồ sơ chắc chắn được phê duyệt. | Nội dung 4 mẫu SMS. | PASS – SIMULATION |
| LC-03 | Không yêu cầu OTP/PIN/mật khẩu qua SMS. | Nội dung 4 mẫu SMS. | PASS – SIMULATION |
| LC-04 | Nhận diện và gắn nhãn SMS quảng cáo. | SM04 có nhãn \[QC\]. | PASS – SIMULATION |
| LC-05 | Khung giờ gửi 09:00–18:00. | CSV 1.000 bản ghi: 300/300 SMS trong khung giờ; 0 ngoài khung. | PASS – SIMULATION |
| LC-06 | Consent, Opt-out và Suppression. | 30/30 bản ghi Suppressed không có SMS; cần thêm bằng chứng opt-out thực tế. | PASS – SIMULATION; thực tế NOT VERIFIED |
| LC-07 | Loại trừ Holdout group. | Không có Holdout field/roster độc lập. | NOT VERIFIED |
| LC-08 | Tối thiểu hóa, masking, phân quyền và bảo mật dữ liệu. | Data inventory, mẫu log đã che, cấu hình và access log. | PASS – DESIGN/SIMULATION; vận hành NOT VERIFIED |

7\. CÁC PHÁT HIỆN VÀ HƯỚNG XỬ LÝ

7.1. Kết quả đạt được

- Đã phân loại 4 mẫu SMS theo mục đích sử dụng.
- SM01, SM02 và SM03 được xác định là tin nhắn thông báo dịch vụ.
- SM04 được xác định là tin nhắn quảng cáo.
- Cả 4 mẫu không có nội dung yêu cầu OTP, PIN hoặc mật khẩu.
- Cả 4 mẫu không hứa hẹn hồ sơ chắc chắn được phê duyệt.
- Đã xác định các yêu cầu kiểm soát consent, opt-out và bảo vệ dữ liệu cá nhân.
- Đã xây dựng danh mục Legal & Control Register cho Sprint 5.

7.2. Các nội dung cần tiếp tục xác minh

- Đối chiếu hiệu lực và điều khoản áp dụng của các văn bản pháp luật.
- Xác minh cú pháp/kênh từ chối quảng cáo chính thức của SM04.
- Kiểm tra bằng chứng cấu hình consent và Opt-out.
- Xác minh masking trên log ứng dụng thực tế.
- Kiểm tra quyền truy cập và lịch sử xử lý dữ liệu.
- Hoàn thiện hồ sơ bàn giao trên Confluence.

8\. ĐÁNH GIÁ DEFINITION OF DONE (DoD)

| **Tiêu chí DoD** | **Kết quả đánh giá** | **Trạng thái** |
| --- | --- | --- |
| Legal & Control Register được cập nhật với văn bản pháp lý liên quan. | Đã lập register LC-01 đến LC-14; phần legal validation cho Luật 23/2026/QH16 và văn bản liên quan còn phải hoàn tất. | PARTIALLY MET |
| 4 mẫu SMS không hứa hẹn phê duyệt hồ sơ. | Không phát hiện nội dung hứa hẹn chắc chắn phê duyệt trong 4 mẫu được rà soát. | PASS – SIMULATION |
| 4 mẫu SMS không yêu cầu OTP/PIN. | Không phát hiện yêu cầu OTP/PIN/mật khẩu trong 4 mẫu. | PASS – SIMULATION |
| Mẫu quảng cáo có cơ chế từ chối hợp lệ. | SM04 có placeholder và giả định cơ chế đã cấu hình trong mô phỏng; cần xác minh cú pháp/kênh thật. | PASS – SIMULATION |
| Rà soát dữ liệu cá nhân: vai trò, mục đích, lưu trữ, tối thiểu hóa. | Đã xác định yêu cầu và khoảng trống; thiếu hồ sơ chứng minh vận hành. | PARTIALLY MET |
| Kết quả khung giờ gửi tin. | 300/300 timestamp SMS mô phỏng trong 09:00–18:00; 0 ngoài khung. | PASS – SIMULATION |

9\. KẾT LUẬN SPRINT 5

Sprint 5 đã hoàn thành phần rà soát và phân loại pháp lý đối với 4 mẫu tin nhắn SMS thuộc quy trình đăng ký tài khoản ngân hàng.

Kết quả mô phỏng cho thấy:

- SM01, SM02 và SM03 phù hợp với nhóm tin nhắn thông báo dịch vụ.
- SM04 thuộc nhóm tin nhắn quảng cáo và được đánh giá PASS – SIMULATION.
- Cả 4 mẫu không chứa nội dung hứa hẹn phê duyệt hồ sơ.
- Cả 4 mẫu không yêu cầu khách hàng cung cấp OTP, PIN hoặc mật khẩu.
- Các yêu cầu về consent, opt-out, bảo vệ dữ liệu cá nhân và masking đã được đưa vào danh mục kiểm soát.
