# Sprint 1 — Test Strategy & Gate G1

**Jira (SCRUM v3):** SCRUM-7 (Test Strategy), SCRUM-13 (Smoke Test Gate G1).

| File/thư mục | Nội dung |
|---|---|
| [master_test_plan](master_test_plan/) | Master Test Plan, dataset synthetic 1.000 dòng, Python fixture tests, log chạy cũ |
| [30_scenarios](30_scenarios/) | Excel test case, JSON input, pytest script và log 30 PASS |
| [Master Test Plan](master_test_plan/01_Master_Test_Plan.docx) | Tài liệu chiến lược kiểm thử |
| [Test result 30](30_scenarios/03_Test_Result_30.txt) | Kết quả kiểm thử chính sách mô phỏng |

## Chạy lại từ root repo
```bash
python3 -m pip install pytest
python3 -m pytest testing-data/person7_qa/Sprint1/30_scenarios/test_30_scenarios.py -v
python3 -m pytest testing-data/person7_qa/Sprint1/master_test_plan/03_test_unit_qa.py -v
```

**Giới hạn:** Log 30 case ghi nhận 30 PASS (có lỗi warmup spreadsheet sau đó); log master fixture ghi thiếu module pytest, không phải PASS. Không có log smoke test Backend–Mock Gateway ở mốc G1 trong thư mục QA. Cần chạy trên sandbox đúng hợp đồng API và ghi commit/log để xác minh SCRUM-13. Bộ dữ liệu synthetic không thay thế lịch sử ngân hàng gắn nhãn độc lập theo AT02.
