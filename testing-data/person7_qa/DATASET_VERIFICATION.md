# Dataset verification — Person 7 QA

Ngày kiểm tra: 20/12/2026

- File người dùng cung cấp: `02_Test_Data_1000_Audit_Simulation_No_Lunch (1).csv`
- File trong Sprint 4 và Sprint 6: `02_Test_Data_1000_Audit_Simulation_No_Lunch.csv`
- SHA-256: `c3eff7d35aebe46c45d2c71727b1ef72e68d9d7ea5481b71085556feba8ae2b4`
- Kích thước: 425,378 bytes. Hai file cũ và file gửi mới giống nhau từng byte.
- 1.000 record synthetic; 1.000 Record_ID duy nhất; không phải dữ liệu lịch sử ngân hàng gắn nhãn độc lập.

| Nhãn | Số lượng |
|---|---:|
| Eligible | 300 |
| Excluded | 300 |
| NotYetEligible | 200 |
| Unknown | 200 |

Có 300 bản ghi có SMS giả lập và 700 bản ghi không phát sinh nội dung SMS.
Khung giờ mô phỏng: 09:00–12:00, 13:00–18:00 (đầu khoảng được tính, cuối khoảng không được tính); nghỉ trưa là giả định riêng của dataset, chưa xác nhận được phê duyệt theo RFP.

## Lần kiểm tra mới

| Bộ test | Kết quả | Log |
|---|---:|---|
| Sprint 4 | 1.004/1.004 PASS | [Dataset_Recheck_2026-12-20.txt](Sprint4/Dataset_Recheck_2026-12-20.txt) |
| Sprint 6 | 1.004/1.004 PASS | [Dataset_Recheck_2026-12-20.txt](Sprint6/Dataset_Recheck_2026-12-20.txt) |

Hai lượt chạy dùng cùng script và cùng dataset, không phải 2.008 test độc lập. Các log lịch sử và báo cáo QA trước đó được giữ nguyên. Chỉ chạy lại fixture, không chạy lại Backend, mock gateway hoặc toàn bộ RFP. QA-S6-001 và trạng thái sign-off PENDING không thay đổi.
