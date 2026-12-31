# Annex E - Sprint 7: Đối soát dữ liệu cuối kỳ và bộ data demo

Người thực hiện: Người 8 (Statistician / Data Analyst). Ngày: 30/12/2026.

**Lưu ý:** toàn bộ dữ liệu là synthetic (nhãn `SYNTHETIC_NOT_BANK_LABELED`). Chỉ Tầng 1 là kết quả xử lý thật của Backend, trên dữ liệu synthetic. Dự án chạy trên dữ liệu mô phỏng theo thiết kế (Backend xác nhận 29/12/2026); Tầng 2 dùng log mô phỏng của Sprint 4.

## 1. Kết quả đối soát
**36/36 chỉ tiêu khớp (100%)**; 34/34 chỉ tiêu khớp khi Python tính lại độc lập từ file thô. Không thiếu và không trùng bản ghi: 1.000 `Event_ID` và 1.000 `Application_ID` đều duy nhất; kết quả import khớp CSV QA từng dòng.

| Tầng | Nguồn | Kết quả chính |
|---|---|---|
| 1. Xử lý sự kiện | CSV QA 1.000 dòng ↔ kết quả import của Backend (batch `QA_20261228_001`) | 945 ACCEPTED + 55 SAFE_HOLD = 1.000 |
| 2. Phân loại và quyết định gửi (mô phỏng Sprint 4) | CSV QA ↔ gán nhóm, suppression, dispatch log | 300/300/200/200; Treatment 165, Control 135 (SRM p = 0,0833); suppression 30; gửi nhầm = 0; giao lại bị chặn trùng 165 |
| 3. Export nội bộ Backend | event_inbox, episodes, episode_events, domain_evidence | 4 = 3 PROCESSED + 1 SAFE_HOLD; 3/3/3 nhất quán; 3 bảng còn lại rỗng |

## 2. Giải thích 55 SAFE_HOLD
- **50 dòng** trạng thái nguồn cũ (Status_Age = 180 giây, nhãn QA "Stale status").
- **5 dòng** `STATUS_TRANSITION_NOT_ALLOWED`: sự kiện APPLICATION_REJECTED trên hồ sơ WITHDRAWN (REC0332, REC0392, REC0452, REC0512, REC0572). Quy tắc hệ thống chỉ cho phép REJECTED từ STARTED, PROGRESSING, AWAITING_APPLICANT, AWAITING_BANK. Đây là bất nhất của dữ liệu QA; hệ thống giữ an toàn đúng quy tắc.
- Quy tắc trên dự đoán đúng 1.000/1.000 dòng.

Hai tầng đo hai việc khác nhau: 150 trong 200 dòng nhãn "Không xác định" (nguồn gián đoạn, không đọc được tùy chọn liên hệ, chưa rõ quyền liên hệ) được ACCEPTED ở bước xử lý sự kiện và bị chặn ở bước quyết định gửi (gửi cho nhóm Không xác định = 0).

## 3. Bộ data demo
- 60 dòng, 30 cột, cùng cấu trúc `02_Test_Data_1000.csv`; mỗi dòng là bản sao nguyên văn của một dòng QA đã được Backend xử lý.
- Phủ các ca: thành công (10), đối chứng/Holdout (8), đã hoàn tất (4), opt-out (8), ngoại lệ SAFE_HOLD (8), không xác định (9), bị loại khác (8), chưa đủ điều kiện (5). Kết quả mong đợi: 52 ACCEPTED, 8 SAFE_HOLD.
- Quét dữ liệu cá nhân (định dạng cho phép + mẫu số điện thoại, email, CCCD/CMND, số thẻ, URL, IP): 0 vi phạm trên 60 dòng demo và trên cả 1.000 dòng QA. Công cụ đã được thử trên dữ liệu có PII giả để xác nhận phát hiện được.
- Hướng dẫn nạp cho QA và Ops: `testing-data/demo/HUONG_DAN_NAP_DATA_DEMO.md` (ba lệnh của Backend: `--validate`, `--import`, `--reset`).

## 4. Giới hạn
1. Tầng 2 là mô phỏng: ba bảng experiment_assignment, suppression_list và dispatch_decision_log trong export của Backend không có bản ghi, nên dùng log mô phỏng của Sprint 4.
2. Export nội bộ chỉ là bản ghi test cục bộ (nguồn E2E_LOCAL_TEST, SPRINT6_SYNTHETIC_E2E, SPRINT6_E2E_TEST), không phải bằng chứng E2E production và không đối chiếu chéo được với 1.000 dòng QA.
3. Cột `current_status` của episodes trong export để trống; chưa rõ nguyên nhân.
4. Số 945/55 thay cho số 900/100 của lần chạy cục bộ ở Sprint 4: lần import của Backend chấp nhận 50 dòng nguồn gián đoạn ở bước xử lý sự kiện và có 5 dòng chuyển trạng thái không hợp lệ.
5. Script `import_qa_events.py` chưa được kiểm chứng với bộ demo trên môi trường của Backend; QA nên chạy `--validate` và `--import` một lần để xác nhận 52/8.
