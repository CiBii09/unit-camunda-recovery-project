# Hướng dẫn nạp bộ data demo (dành cho QA và Ops)

Bộ data demo gồm 60 sự kiện synthetic (nhãn `SYNTHETIC_NOT_BANK_LABELED`), không chứa dữ liệu cá nhân thật. Mỗi dòng là bản sao nguyên văn của một dòng trong bộ QA 1.000 dòng mà Backend đã import (batch `QA_20261228_001`: 945 ACCEPTED, 55 SAFE_HOLD), nên kết quả mong đợi lấy từ kết quả thực tế của Backend cho đúng dòng đó.

## 1. Nội dung thư mục
| File | Dùng để |
|---|---|
| `demo_events_60.csv` | File nạp vào hệ thống (30 cột, cùng cấu trúc `02_Test_Data_1000.csv`) |
| `demo_expected_results.csv` | Kết quả mong đợi từng dòng (trạng thái xử lý, lý do, quyết định gửi, nhóm) |
| `demo_assignment_reference.csv` | Tham chiếu: nhóm Treatment/Control của 18 hồ sơ đủ điều kiện (mô phỏng Sprint 4) |
| `demo_suppression_reference.csv` | Tham chiếu: 8 hồ sơ opt-out (lý do OPT_OUT) |
| `MANIFEST.sha256` | Mã băm các file, để kiểm tra file không bị sửa |
| `tools/` | `check_demo.py` (kiểm tra bộ demo), `scan_pii.py` (quét dữ liệu cá nhân), `build_demo.py` (dựng lại) |

## 2. Các ca trong bộ demo
| Nhóm ca | Số dòng | Kết quả xử lý sự kiện | Quyết định gửi mong đợi |
|---|---|---|---|
| S01 Thành công: đủ điều kiện, nhóm Treatment | 10 | ACCEPTED | ALLOW (gửi nhắc) |
| S02 Đối chứng: đủ điều kiện, nhóm Control | 8 | ACCEPTED | BLOCK_CONTROL_HOLDOUT |
| S03 Hồ sơ đã hoàn tất | 4 | ACCEPTED | Không nhắc (Excluded) |
| S04 Opt-out (Suppressed, lý do OPT_OUT) | 8 | ACCEPTED | Không gửi (Excluded, suppression OPT_OUT) |
| S05 Ngoại lệ: trạng thái nguồn cũ (stale) | 5 | **SAFE_HOLD** | Không gửi (Unknown) |
| S06 Ngoại lệ: REJECTED trên hồ sơ WITHDRAWN | 3 | **SAFE_HOLD** (`STATUS_TRANSITION_NOT_ALLOWED`) | Không gửi (Excluded) |
| S07 Không xác định: nguồn gián đoạn / không đọc được tùy chọn / chưa rõ quyền | 9 | ACCEPTED | Không gửi (Unknown) |
| S08 Bị loại khác (8 lý do, mỗi lý do 1 dòng) | 8 | ACCEPTED | Không gửi (Excluded) |
| S09 Chưa đủ điều kiện | 5 | ACCEPTED | Không gửi (NotYetEligible) |

Tổng: **52 ACCEPTED và 8 SAFE_HOLD**. 8 dòng SAFE_HOLD là REC0332, REC0392, REC0452 (S06) và REC0802, REC0806, REC0810, REC0814, REC0818 (S05).

Lưu ý: script `import_qa_events.py` chỉ nạp sự kiện. Cột "quyết định gửi" (ALLOW, Holdout, OPT_OUT) là kết quả của bước quyết định gửi, được mô phỏng ở Sprint 4; chỉ quan sát được khi hệ thống demo có các bước gán nhóm, suppression và dispatch hoạt động. Nếu chưa có, dùng hai file tham chiếu để nạp hoặc đối chiếu.

## 3. Nạp data (lệnh do Backend cung cấp, Windows)
Chạy trong thư mục gốc của Backend.

**Bước 0. Xác nhận script đọc file nào.** Hướng dẫn của Backend chưa nói script nhận đường dẫn CSV bằng tham số nào. Chạy `py -3 .\scripts\import_qa_events.py --help` để xem. Nếu có tham số đường dẫn CSV, dùng nó trỏ tới `demo_events_60.csv`. Nếu script chỉ đọc một đường dẫn cố định, sao lưu file CSV gốc ở đường dẫn đó, rồi đặt `demo_events_60.csv` vào đúng đường dẫn và tên file ấy. Nhờ Backend (Hạnh) xác nhận cách đúng trước buổi demo.

**Bước 1. Kiểm tra file:**
```
py -3 .\scripts\import_qa_events.py --validate
```
Yêu cầu: không báo lỗi, đọc đủ 60 dòng và 30 cột.

**Bước 2. Nạp:**
```
py -3 .\scripts\import_qa_events.py --import --batch-id DEMO_20261230_001
```
Đặt batch-id theo mẫu của ví dụ Backend đưa ra (`QA_20261228_001`). Kết quả mong đợi: **52 ACCEPTED, 8 SAFE_HOLD**. Nếu khác, dừng lại, không demo, và báo Backend kèm kết quả in ra.

**Bước 3. Xóa batch để nạp lại:**
```
py -3 .\scripts\import_qa_events.py --reset --batch-id DEMO_20261230_001 --confirm-reset
```
Chỉ xóa đúng batch demo, không xóa batch khác.

## 4. Quy tắc quan trọng
1. **Không nạp trùng với batch 1.000 dòng.** Các sự kiện demo dùng lại `Event_ID` của bộ QA nên sẽ bị coi là trùng nếu batch `QA_20261228_001` còn trong cùng cơ sở dữ liệu. Nạp demo vào cơ sở dữ liệu sạch, hoặc reset batch 1.000 dòng trước (hỏi Backend).
2. Không sửa giá trị trong `demo_events_60.csv`. Sửa tay sẽ làm lệch kết quả mong đợi. Cần ca mới thì chạy lại `tools/build_demo.py`.
3. Không thêm dữ liệu cá nhân thật (số điện thoại, email, CCCD, họ tên) vào bất kỳ file nào. Chạy `python3 tools/scan_pii.py demo_events_60.csv` trước khi đẩy lên GitHub.
4. Không đưa `HOLDOUT_SECRET`, khóa hay mật khẩu vào repo.
5. Dữ liệu này là synthetic QA, không được gọi là bằng chứng E2E production.

## 5. Danh sách kiểm tra cho QA
- [ ] `python3 tools/check_demo.py ...` báo TẤT CẢ ĐẠT (xem README).
- [ ] `--validate` không lỗi, đủ 60 dòng.
- [ ] Sau `--import`: 52 ACCEPTED, 8 SAFE_HOLD.
- [ ] 8 dòng SAFE_HOLD đúng danh sách ở mục 2.
- [ ] Mỗi dòng khớp `demo_expected_results.csv` (trạng thái xử lý và lý do).
- [ ] Không có dòng nào ngoài nhóm đủ điều kiện được ALLOW; 8 dòng opt-out không được gửi.

## 6. Danh sách kiểm tra cho Ops (trước buổi trình bày)
- [ ] Sao lưu cơ sở dữ liệu hiện tại.
- [ ] Đưa hệ thống về trạng thái sạch (reset batch cũ hoặc dùng cơ sở dữ liệu mới).
- [ ] Mock Gateway đang chạy nếu demo bước gửi.
- [ ] Nạp batch demo, kiểm tra 52/8.
- [ ] Sau buổi demo: reset batch demo, ghi lại thời điểm và người thực hiện.

## 7. Xử lý sự cố
| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `--validate` báo thiếu cột hoặc dòng | File không đúng cấu trúc 30 cột | Dùng lại file gốc từ repo, kiểm tra `MANIFEST.sha256` |
| Kết quả lệch 52/8 | Batch cũ còn trong cơ sở dữ liệu (trùng Event_ID) | Reset batch cũ rồi nạp lại |
| Dòng ngoài danh sách bị SAFE_HOLD | Môi trường khác phiên bản Backend | Gửi `demo_expected_results.csv` và kết quả thực tế cho Backend |
