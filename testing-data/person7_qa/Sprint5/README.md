# Sprint 5 — Dispatch Gate & Reconciliation QA

**Jira (SCRUM v3):** SCRUM-58 — test dispatch gate, reconciliation, unit/integration/edge cases và retest.

- [Sprint5_Report.md](Sprint5_Report.md) — phạm vi, kết quả và giới hạn.
- [Test_Result_Sprint5.xlsx](Test_Result_Sprint5.xlsx) — workbook kết quả.
- [Test_Execution_Sprint5.txt](Test_Execution_Sprint5.txt) — log 470 PASS.
- [test_sprint5.py](test_sprint5.py) — reference model.
- [execution_results.csv](execution_results.csv) — chi tiết 470 kết quả.
- [Manual_Test_Plan.md](Manual_Test_Plan.md) — 12 checklist tích hợp, tất cả NOT RUN.

```bash
python3 testing-data/person7_qa/Sprint5/test_sprint5.py
```

**Giới hạn:** AT01 (100), AT03 (150), AT04 (100), AT05 (60), VN05 (60) là assertion mô hình, không phải 470 E2E độc lập. AT02 không thuộc phạm vi bộ Sprint 5 này. Không gửi SMS thật; chưa xác minh main runtime và Jira, quyết định PENDING. Bản sao 6 file gốc từ testing-data/; bản gốc ngoài Person 7 được giữ nguyên.
