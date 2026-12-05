# Bo Kich ban Nghiep vu Bien (Edge Cases) - Doi soat Dev & QA

| Ma KB | Phan nhom | Tinh huong dau vao / Trigger | Hanh vi mong doi (Expected Behavior) |
|---|---|---|---|
| EC-01 | Trung lap (Duplicate) | Gui trung event/webhook/requestId cung applicationId hoac eventId (DUPLICATE_REQUEST_ID) | He thong idempotent, chi tao 1 episode, bo qua ban tin trung, khong gui SMS lap. |
| EC-02 | Sai thu tu (Out-of-order) | Su kien cu/tre den sau khi ho so da completed, withdrawn hoac expired | Kiem tra timestamp va Terminal State; bo qua su kien tre, khong ghi de lui trang thai va khong mo lai episode da dong. |
| EC-03 | Ngoai le (Race condition) | Timer den han gui SMS dung luc phat sinh rut ho so (withdrawn), opt-out hoac doi so lien he | Pre-send check trang thai moi nhat va safety status ngay truoc khi goi SMS Adapter; chan gui ngay, khong ban tin sai trang thai hoac sai SĐT. |
| EC-04 | Ngoai le (Doi so giua chung) | Dang co tin nhan cho gui/retry cho SĐT cu thi khach doi sang SĐT moi | Huy job/retry tro SĐT cu, khong gui thong tin ho so sang SĐT cu, dong bo lai SĐT moi truoc khi xu ly tiep. |
| EC-05 | Ngoai le (Het han 7 ngay & Pause) | Ho so cham moc 7 ngay khi dang PAUSED_EXTERNAL hoac chien dich vua bat lai sau tam dung | Ho so qua 7 ngay chuyen EXPIRED va dong luong; chi xu ly tiep cac ho so con hieu luc trong khung 7 ngay. |
| EC-06 | Ngoai le (Kill-Switch / Queue Pause / API loi) | Bat Kill-Switch, Queue Pause, hoac safety API loi/sai dinh dang | Chan day tin tuc thi, ghi audit log, chuyen Safe Hold (tao user task), nha idempotency claim va giu bien khi redeliver. |
| EC-07 | Ngoai le (Dieu kien gui & Retry vuot nguong) | Du lieu qua han (STALE_DATA_OVER_60S), ngoai khung gio (OUTSIDE_LEGAL_HOURS), hoac vuot nguong retry gateway | Chan/suppressed dung ma ly do hoac dua vao hang xu ly ngoai le (TASK-5501 / OPEN) de xu ly theo quy trinh. |
| EC-08 | Yeu cau nhan vien ho tro | Khach yeu cau gap nhan vien ho tro hoac ho so can can thiep thu cong / review Safe Hold | Tam dung luong nhac tu dong cho buoc do, chuyen day du ngu canh (requestId, customerId, phoneNumber, trang thai, ly do) cho nhan vien ho tro va ghi log. |
