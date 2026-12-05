# Dac ta Vong doi Episode, 9 Trang thai Ho so & 7 Stop Events

## 1. Bang anh xa 9 trang thai ho so sang trang thai episode
| Trang thai ho so (Source) | Trang thai episode | Nhom trang thai | Quy tac chuyen doi & hanh vi he thong |
|---|---|---|---|
| started | ACTIVE | Dang mo | Khoi tao episode, gan requestId/customerId/phoneNumber, kiem tra dieu kien gui truoc khi vao luong nhac. |
| progressing | ACTIVE | Dang xu ly | Khach dang thao tac/dien ho so; reset timer nhac hien tai de tranh gui chong cheo khi khach dang lam. |
| awaiting applicant | ACTIVE_WAITING_USER | Cho khach hang | Kich hoat chuoi nhac nho khach bo sung thong tin/chung tu theo moc cau hinh, van qua kiem tra safety & suppression. |
| awaiting bank | PAUSED_EXTERNAL | Cho ngan hang | Tam dung gui tin thuc giuc khach khi ho so dang cho phia ngan hang/tham dinh; khong day SMS ngoai luong. |
| completed | COMPLETED | Terminal | Kich hoat stop event hoan tat ho so; huy toan bo timer/job dang cho, dong episode, khong gui them SMS. |
| rejected | TERMINATED_STOPPED | Terminal | Ho so bi tu choi; dung ngay luong khoi phuc va dong episode, khong gui tin nhac. |
| withdrawn | TERMINATED_STOPPED | Terminal | Khach chu dong rut ho so; dung chuoi gui tin ngay lap tuc va dong episode. |
| expired | EXPIRED | Terminal | Qua han ho so hoac cham moc 7 ngay; dong episode, khoa retry va chan moi lan gui moi. |
| blocked | STOPPED_COMPLIANCE | Terminal/Hold | Bi chan/tam giu tuan thu hoac dinh OPT_OUT_LIST / HOLDOUT_GROUP; chan gui tin va ghi ro ly do dung. |

## 2. Quy dinh chi tiet 7 su kien dung khan cap (stop events)
1. Hoan tat ho so (EVENT_APP_COMPLETED): Ho so sang completed -> huy timer/message dang cho, dong episode o COMPLETED, khong gui them SMS.
2. Rut ho so (EVENT_APP_WITHDRAWN): Khach rut ho so hoac trang thai withdrawn -> ngat luong ngay lap tuc, khong goi dispatch, chuyen TERMINATED_STOPPED.
3. Tu choi nhan tin (EVENT_USER_OPT_OUT): Khach opt-out / rut dong y (OPT_OUT_LIST) -> gan co chan gui, huy job cho trong queue, ghi ly do dung tuan thu.
4. Doi so lien he (EVENT_PHONE_CHANGED): So dien thoai thay doi -> huy job/retry tro so cu, khong gui tin ho so sang so cu, dong bo so moi truoc khi xu ly tiep.
5. Tam giu tuan thu (EVENT_COMPLIANCE_HOLD): Ho so sang blocked hoac canh bao tuan thu/rui ro -> chan gui tin ngay, khoa retry, chuyen STOPPED_COMPLIANCE.
6. Het han 7 ngay (EVENT_WINDOW_EXPIRED_7D): Vuot moc 7 ngay tu luc mo episode hoac het han hieu luc -> chuyen EXPIRED, don dep timer/job, khoa gui/retry.
7. Tam dung chien dich (EVENT_CAMPAIGN_PAUSED): Tam dung chien dich hoac bat queuePaused / killSwitchActive -> chan day tin ra gateway ngay, ghi audit log, giu trang thai goc de danh gia khi mo lai.

## 3. Quy tac chuyen doi & Safety Control bat buoc
- Khong mo lai trang thai ket thuc (COMPLETED, TERMINATED_STOPPED, EXPIRED, STOPPED_COMPLIANCE) cho su kien tre hoac su kien co do uu tien thap hon.
- Camunda 8 worker goi GET /api/v1/safety/status truoc suppression va ngay truoc dispatch; neu killSwitchActive/queuePaused bat hoac loi safety API thi chuyen Safe Hold, nha idempotency claim va dong bo bien quy trinh.
- Bat Kill-Switch tu dong ep queuePaused = true; tat Kill-Switch khong tu mo lai queue; tin da duoc SMS provider chap nhan khong the thu hoi.
