# Cập nhật Sprint 7 lên GitHub
GitHub connector hiện chỉ đọc được repo, tạo file/blob trả HTTP 403. Không có commit mới đã được xác nhận. Bản ZIP chứa đúng cấu trúc `testing-data/person7_qa/Sprint7/`.

## Terminal trên Mac (trong máy người dùng)
Tải ZIP vào Downloads. Trong Terminal:
```bash
cd ~/Desktop/unit-camunda-recovery-project
git status -sb
git pull --ff-only
# Dừng nếu Sprint7 hiện có (tránh ghi đè file mới của nhóm).
test ! -d testing-data/person7_qa/Sprint7 && unzip -n ~/Downloads/QA_Sprint7_Final_Regression.zip -d .
git status --short testing-data/person7_qa/Sprint7
git add testing-data/person7_qa/Sprint7
git commit -m "Add Person 7 Sprint 7 final regression and QA evidence"
git push origin main
```
Nếu thư mục tồn tại, kiểm tra nội dung và hợp nhất thủ công trước khi commit; không xóa hoặc ghi đè công việc người khác. Nếu branch hiện tại không phải main, chọn đúng branch hoặc mở PR theo quy trình nhóm. Không dùng `git add .` để tránh commit thay đổi ngoài QA. Có thể bổ sung dòng Sprint 7 trong README của `person7_qa` sau review.

**Jira:** chưa xác minh issue do site cần cấp quyền; giữ trạng thái In Progress / Blocked, không Done khi còn bug High và full E2E chưa pass.
