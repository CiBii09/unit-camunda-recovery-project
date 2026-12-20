# Sprint 2 — API Testing (Postman/Newman)

**Jira (SCRUM v3):** SCRUM-20 — Tạo bộ test suite API và báo cáo Newman cho API cốt lõi.

## Minh chứng dùng chung

- [Postman collection](shared_gateway_evidence/postman_collection.json) — bản sao từ [mock-gateway/postman_collection.json](../../../mock-gateway/postman_collection.json).
- [Newman report](shared_gateway_evidence/newman-report.html) — bản sao từ [mock-gateway/newman-report.html](../../../mock-gateway/newman-report.html); ngày 28/11/2026, 13 request, 26 assertions, 0 failed. Có 3 request Cart demo; không phải toàn bộ API Backend.
- [Gate G2 checklist](../../../GATE_G2_CHECKLIST.md) — tài liệu nhóm, không thay thế log thực thi của QA.

## Chạy lại trên mock local

Khởi động mock Gateway theo hướng dẫn nhóm, cổng 4500; chỉ dùng dữ liệu thử nghiệm. Từ root repository (cần Node.js/Newman):

```bash
npx newman run testing-data/person7_qa/Sprint2/shared_gateway_evidence/postman_collection.json   --env-var baseUrl=http://localhost:4500
```

**Giới hạn:** Collection/report là minh chứng chia sẻ của gateway có sẵn trong repo, không xác nhận người chạy hay mốc Sprint 2. Chưa thấy suite riêng của QA bao phủ Backend cổng 8080 hoặc bằng chứng 100% core API theo SCRUM-20. Không sửa collection hoặc báo cáo gốc; cần QA xác minh API_CONTRACT và bổ sung run thực tế.
