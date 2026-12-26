# Xác minh tracker — 26/12/2026

- Repo GitHub: `CiBii09/unit-camunda-recovery-project`, truy vấn `repo:CiBii09/unit-camunda-recovery-project is:issue` trả về danh sách rỗng. Không đồng nghĩa với Jira không có lỗi.
- Jira site do người dùng cung cấp: [SCRUM board 34](https://ut-team-stf3n7uz.atlassian.net/jira/software/projects/SCRUM/boards/34/backlog?issueViewVariant=modern&selectedIssue=SCRUM-17).
- Truy vấn project SCRUM qua connector bị từ chối vì site chưa được cấp quyền. Mở đường link trên trình duyệt chuyển đến trang đăng nhập Atlassian. Không đọc được issue/sprint hoặc xác minh trạng thái hiện tại.
- Không tự suy đoán rằng SCRUM-17 là ticket Sprint 7, không chuyển trạng thái Jira và không tự tạo/đóng Jira bug.
- Sau khi có quyền, chạy JQL:
  - `project = SCRUM AND issuetype = Bug AND priority in (Highest, High, Critical) AND statusCategory != Done ORDER BY priority DESC` (kiểm tra priority thực tế trước khi áp dụng).
  - `project = SCRUM AND summary ~ "regression" ORDER BY updated DESC` (xác định ticket QA Sprint 7).
  - `project = SCRUM AND issuetype = Bug ORDER BY priority DESC` để rà cả bug closed/reopened và custom severity.
- Kèm danh sách ID/severity/status, fix commit, retest log và unresolved count; tới khi có bằng chứng, số Critical/High Jira là **UNKNOWN**, không phải 0.
