# Sprint 4 — UAT & QA Sign-off (Gate G4)

**Ticket:** SCRUM-46 theo bảng SCRUM v3; `GATE_G4_CHECKLIST.md` lại gắn QA với SCRUM-48. Cần đối chiếu Jira trước khi gắn minh chứng chính thức.

Bộ `final_qa` được xếp ở Sprint 4 vì là báo cáo final regression và sign-off liên quan Sprint 3/4. Đây là phân loại theo nội dung, không khẳng định đã thực thi đúng ngày Sprint 4.

| File | Nội dung |
|---|---|
| [Final_QA_Summary_Report.docx](Final_QA_Summary_Report.docx) | Tổng kết QA |
| [Final_Test_Result.xlsx](Final_Test_Result.xlsx) | Kết quả fixture |
| [Final_Test_Execution.txt](Final_Test_Execution.txt) | Log ghi 1.004 PASS |
| [Bug_Retest_Report.xlsx](Bug_Retest_Report.xlsx) | Bug/retest |
| [QA_Sign_Off.md](QA_Sign_Off.md) | Quyết định PENDING |
| [test_final_regression.py](test_final_regression.py) | Script regression |
| [Dataset](02_Test_Data_1000_Audit_Simulation_No_Lunch.csv) | Dữ liệu synthetic |

```bash
python3 testing-data/person7_qa/Sprint4/test_final_regression.py
```

**Giới hạn:** mô phỏng 1.000 record + 4 kiểm tra tổng hợp. Không có UAT trên hệ thống tích hợp; AT04 chưa chạy. Khoảng nghỉ trưa 12–13h là giả định thêm của fixture, chưa được xác nhận. QA sign-off PENDING; chưa xác minh đóng bug nghiêm trọng dù checklist Gate G4 của nhóm đánh dấu hoàn thành.

## Kiểm tra dữ liệu người dùng gửi ngày 20/12/2026

File CSV khớp byte với dữ liệu gốc. Đã chạy lại test fixture: 1.004/1.004 PASS. Xem [log mới](Dataset_Recheck_2026-12-20.txt) và [nguồn dữ liệu](../DATASET_VERIFICATION.md). Hai Sprint sử dụng cùng bộ script và dữ liệu; không cộng hai lượt như các case độc lập.
