# Báo cáo tổng kết Tuần 5 – Dự án HKDN-Group5

* **Chủ đề tuần / Sprint:** Sprint 5 – *Dispatch Gate & Camunda* (Kiểm soát gửi tin & Đối soát)
* **Ngày cập nhật:** 17/12/2026
* **Người lập báo cáo:** Chí Bảo (PM)
* **Trạng thái tổng quan:** **10/10 ticket (`100% Done`)** trên Jira `HKDN-Group5`

---

## 1. Tóm tắt điều hành
Trong Tuần 5, nhóm đã hoàn tất toàn bộ 10/10 hạng mục của Sprint 5 (`SCRUM-52` đến `SCRUM-61`), bao gồm: chuẩn hóa ma trận trạng thái nghiệp vụ, hoàn thiện cơ chế kiểm soát gửi tin (`dispatch gate`), triển khai luồng BPMN/DMN trên Camunda 8, ổn định SMS Gateway adapter, hoàn thiện giao diện `SafetyControls`, chạy bộ kiểm thử, chuẩn bị dữ liệu lịch sử, rà soát tuân thủ pháp lý và hoàn thiện tài liệu vận hành (`Production Runbooks – DEL 03`).

---

## 2. Kết quả 10 đầu việc Sprint 5 (Jira `HKDN-Group5`)

| Ticket Jira | Vai trò / Phụ trách | Hạng mục triển khai | Trạng thái |
| :--- | :--- | :--- | :--- |
| `SCRUM-52` | PM (Chí Bảo) | Điều phối Sprint 5, đồng bộ hợp đồng, kiểm soát merge PR & báo cáo | `Done` |
| `SCRUM-53` | BA (Tiến Vươn) | Chuẩn hóa ma trận trạng thái & luồng nghiệp vụ | `Done` |
| `SCRUM-54` | Camunda (Vĩnh Kiêm) | Hoàn thiện BPMN/DMN, biến `opaque IDs` & tính bất biến worker | `Done` |
| `SCRUM-55` | BE (Trịnh Hạnh) | Hoàn thiện `dispatch gate` & luồng xử lý Backend | `Done` |
| `SCRUM-56` | INT (Thảo Vy) | Ổn định SMS Gateway adapter & cơ chế đối soát/gửi tin | `Done` |
| `SCRUM-57` | FE (Khánh Linh) | Hoàn thiện `SafetyControls` & thành phần giao diện | `Done` |
| `SCRUM-58` | QA (Lê Vi) | Xây dựng & chạy bộ kiểm thử kiểm soát/đối soát | `Done` |
| `SCRUM-59` | Data (Bích Thủy) | Chuẩn bị bộ dữ liệu lịch sử / dữ liệu phục vụ kiểm thử | `Done` |
| `SCRUM-60` | Legal (Tiến Vươn) | Rà soát phân loại nội dung & quy tắc tuân thủ | `Done` |
| `SCRUM-61` | Ops (Đức Chí) | Vận hành môi trường, `kill-switch`/`safe hold`, khôi phục, phân quyền & Runbook (`DEL 03`) | `Done` |

---

## 3. Kiểm soát hoàn thành (DoD)
- [x] 10/10 ticket Sprint 5 được khởi tạo, gán đúng Assignee và cập nhật trạng thái `Done` trên Jira.
- [x] Các PR trong Sprint 5 được review, xử lý sạch conflict và merge an toàn vào nhánh `main`.
- [x] Báo cáo tiến độ & tổng kết Sprint 5 được lưu trữ đầy đủ trong `docs/Weekly_Report_Sprint5.md` *(thay thế tạm thời cho Confluence đang bị khóa gói Free)*.

---

## 4. Kế hoạch tiếp nối sang Tuần 6 (Sprint 6)
* Khởi động **Sprint 6 – Tích hợp E2E, Xử lý ngoại lệ & Diễn tập** cho đủ 10 thành viên.
* Ghép nối toàn luồng đầu-cuối (`Frontend <-> Backend cổng 8080 <-> Camunda 8 <-> Mock SMS Gateway`), kiểm thử kịch bản ngoại lệ/timeout/đối soát, rà soát chặn `opt-out` và bảo mật log/UI, đồng thời diễn tập vận hành thực tế trên hệ thống.
