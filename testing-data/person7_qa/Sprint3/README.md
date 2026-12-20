# Sprint 3 — Regression Testing

**Jira (SCRUM v3):** SCRUM-33 — chạy test hồi quy, ghi nhận lỗi nghiêm trọng và xác minh fix.

- [Test_Result_Sprint3.xlsx](Test_Result_Sprint3.xlsx): case, kết quả mock, replay, summary và bảng bug.
- [test_sprint3_regression.py](test_sprint3_regression.py): bộ pytest.
- [scenario_matrix.json](scenario_matrix.json): 410 scenario AT01/03/04/05 + 7 edge case.
- [replay_1000.json](replay_1000.json): 1.000 record synthetic.
- [pytest_sprint3_output.txt](pytest_sprint3_output.txt): log ghi 1.418 PASS, có lỗi warmup spreadsheet sau đó.

```bash
python3 -m pip install pytest
python3 -m pytest testing-data/person7_qa/Sprint3/test_sprint3_regression.py -v
```

**Giới hạn:** harness reference mô phỏng, nhãn sinh từ oracle; không chứng minh Camunda E2E hoặc AT01–AT05 acceptance. Chưa xác nhận bug Jira Critical/High đã đóng. [README gốc](README_Original.md) nêu chi tiết phạm vi và quy trình Jira.
