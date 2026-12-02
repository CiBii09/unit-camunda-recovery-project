# GATE G4 HANDOVER & ACCEPTANCE CHECKLIST – HKDN-Group5

- **Dự án:** Hệ thống Khôi phục & Điều phối Gửi SMS Dựa trên Camunda (`unit-camunda-recovery-project`)
- **Nhóm thực hiện:** HKDN-Group5 (UTH – Học kỳ Doanh nghiệp)
- **Phiên bản phát hành (Release Tag):** `v1.0.0`
- **Ngày nghiệm thu:** 02/12/2026
- **Project Manager (PM):** Chí Bảo (`CB`)

---

## 1. Bảng Kiểm Nghiệm Thu Theo Vai Trò (10/10 Thành Viên)

| STT | Mảng công việc | Phụ trách | Ticket Jira | Hạng mục bàn giao & Tiêu chí nghiệm thu | Trạng thái |
| :--: | :--- | :--- | :--- | :--- | :---: |
| 1 | **Quản lý dự án (PM)** | Chí Bảo (`CB`) | `SCRUM-42` | Khởi tạo Sprint 4, gom PR vào `main`, gắn tag `v1.0.0`, hoàn thiện `GATE_G4_CHECKLIST.md` & xuất bản báo cáo Gate G4 lên Confluence. | [x] |
| 2 | **Business Analyst (BA)** | Tiến Vươn (`TV`) | `SCRUM-43` | Hoàn thiện tài liệu đặc tả luồng nghiệp vụ đầu cuối & biên bản xác nhận UAT Sign-off. | [x] |
| 3 | **Camunda Workflow** | Vĩnh Kiêm (`KV`) | `SCRUM-44` | Hoàn thiện BPMN `sms-recovery-dispatch`, Camunda safety controls worker (`SafetyControlClient`), xử lý Dead-Letter & kiểm thử tải 1,000 job. | [x] |
| 4 | **Backend (BE)** | Trịnh Hạnh (`HT`) | `SCRUM-45` | Đóng băng API (`docs/API_CONTRACT.md`), hoàn thiện Persistent Safety APIs, Help Queue & Dashboard Metrics service. | [x] |
| 5 | **Integration (INT)** | Tý Lê (`NV`) | `SCRUM-46` | Hoàn thiện tích hợp SMS Gateway/Fallback, xử lý retry/timeout & đo lường hiệu năng chịu tải. | [x] |
| 6 | **Frontend (FE)** | Khánh Linh (`KL`) | `SCRUM-47` | Hoàn thiện UI Dashboard, Staff Help Queue, `SafetyControls` (Global Kill-Switch & Queue Pause), Audit Trail View & bản build Demo sạch lỗi. | [x] |
| 7 | **Quality Assurance (QA)** | Lê Vi (`VL`) | `SCRUM-48` | Hoàn tất kiểm thử hồi quy (`AT 01 – AT 05`), kiểm tra luồng an toàn/fallback & ký xác nhận chất lượng (QA Sign-off). | [x] |
| 8 | **Data & Analytics** | Bích Thủy (`TB`) | `SCRUM-49` | Chốt báo cáo chỉ số KPI Pilot/Production, đối soát dữ liệu theo Annex E & dashboard phân tích tỷ lệ khôi phục SMS. | [x] |
| 9 | **Legal & Compliance** | Thảo Vy (`VT`) | `SCRUM-50` | Rà soát & ký duyệt tuân thủ khung giờ gửi tin (`09:00–18:00`), cơ chế Opt-out, lưu trữ log & quy định bảo vệ dữ liệu cá nhân (PDPL). | [x] |
| 10 | **DevOps / Operations** | Đức Chí (`ĐC`) | `SCRUM-51` | Hoàn thiện `Production Runbook v1.0` (đầy đủ mốc xử lý sự cố `T0–T4`), cấu hình vận hành & biên bản diễn tập xử lý sự cố. | [x] |

---

## 2. Điều Kiện Đạt Chuẩn Nghiệm Thu Gate G4 (Definition of Done)

- [x] **100% Ticket Jira (Sprint 1 – Sprint 4):** Toàn bộ các work item của dự án trên Jira (`HKDN-Group5`) đã được cập nhật và chuyển sang trạng thái `Done`.
- [x] **Repository & Release Tag `v1.0.0`:** Nhánh `main` sạch, không còn PR xung đột, đã đóng gói bản phát hành `v1.0.0` kèm đầy đủ mã nguồn và tài liệu kỹ thuật/vận hành.
- [x] **Tài liệu & Minh chứng Confluence:** Trang *Báo cáo Tổng kết Dự án & Bàn giao Gate G4* đã được xuất bản công khai trong space `HKDN-Group5` kèm đầy đủ liên kết minh chứng.
- [x] **Sẵn sàng Demo cuối kỳ:** Bản dựng hệ thống hoạt động ổn định, sẵn sàng trình diễn luồng nghiệp vụ chính, xử lý ngoại lệ và thao tác `SafetyControls` trực tiếp.
