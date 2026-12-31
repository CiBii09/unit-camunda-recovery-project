"""Tao tai lieu mo ta du lieu + phuong phap do luong (Word + Markdown de dan len Confluence)."""
import json, sys
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm

d = sys.argv[1]            # thu muc chua cac json
out_docx, out_md = sys.argv[2], sys.argv[3]
R = json.load(open(f"{d}/itt_results.json", encoding="utf-8"))
B = json.load(open(f"{d}/../data/build_summary.json", encoding="utf-8"))
P = json.load(open(f"{d}/replay_check.json", encoding="utf-8"))
S = json.load(open(f"{d}/selftest.json", encoding="utf-8"))
pc = lambda x: f"{x*100:.2f}%".replace(".", ",")
nm = lambda x, k=2: f"{x:.{k}f}".replace(".", ",")
et = B["event_types"]

blocks = []
H1 = lambda t: blocks.append(("h1", t))
H2 = lambda t: blocks.append(("h2", t))
Pp = lambda t: blocks.append(("p", t))
BL = lambda items: blocks.append(("bl", items))
TB = lambda head, rows, widths=None: blocks.append(("tb", head, rows, widths))
CD = lambda t: blocks.append(("code", t))

blocks.append(("title", "Dữ liệu lịch sử đối soát, phân nhóm so sánh và khung đo lường hiệu quả (ITT)"))
Pp("Sprint 5 · Người 8 (Statistician / Data Analyst) · Dự án UNIT Vietnam Onboarding Abandonment Recovery (Camunda 8)")
Pp("Lưu ý quan trọng: toàn bộ dữ liệu trong tài liệu này là dữ liệu TỔNG HỢP (nhãn SYNTHETIC_NOT_BANK_LABELED). Kết quả mở tài khoản được sinh theo một mô hình khai báo công khai để kiểm thử quy trình xử lý dữ liệu replay và script ITT. Các con số ở mục 7 không phải bằng chứng về hiệu quả thực tế của việc nhắn tin nhắc hồ sơ.")

H1("1. Mục đích và phạm vi")
BL(["Chuẩn hóa tập dữ liệu lịch sử mẫu phục vụ chạy lại đối chứng (historical replay), gồm đủ 12 loại sự kiện, nhóm đủ điều kiện, nhóm bị loại trừ/chặn và nhóm thiếu nguồn.",
    "Mô tả logic phân nhóm ngẫu nhiên ổn định theo mã người nộp đơn (Treatment và Control) và cửa sổ quan sát 14 ngày được khóa cố định.",
    "Mô tả công thức tính tỷ lệ hoàn tất mở tài khoản thanh toán cá nhân VND (được nguồn có thẩm quyền xác nhận) theo Intention-to-Treat (ITT), khoảng tin cậy và các chỉ số chi phí, tác hại.",
    "Phạm vi không gồm: đo hiệu quả thật (cần dữ liệu sự kiện mở tài khoản trong 14 ngày từ ngân hàng), và gửi tin thật."])

H1("2. Nguồn và tính chất dữ liệu")
BL(["Nền: 02_Test_Data_1000.csv do QA tạo (1.000 hồ sơ, 1.000 người nộp, nhãn kỳ vọng Eligible 300, Excluded 300, NotYetEligible 200, Unknown 200).",
    "Từ mỗi hồ sơ, build_dataset.py dựng một lịch sử sự kiện nhiều bước (trước thời điểm quyết định nhắc T0) và, với nhóm đủ điều kiện, các sự kiện kết quả trong 14 ngày sau T0.",
    "Mọi giá trị ngẫu nhiên dùng seed cố định (S5-REPLAY-v1), nên chạy lại cho kết quả giống hệt.",
    "Kết quả mở tài khoản được sinh theo mô hình khai báo trong build_dataset.py: tỷ lệ nền 20% trong 14 ngày, +5 điểm phần trăm nếu tin nhắn tới nơi (theo giả định 8.2), 77,78% tin tới nơi ở nhóm Treatment (lấy từ Delivered % của lần chạy cuối Postman 5.4, tính trên biên nhận DLR đã nhận), 97% hoàn tất được nguồn có thẩm quyền xác nhận, 3% hoàn tất sau cửa sổ 14 ngày, 4% rút hồ sơ, 25% hồ sơ chưa hoàn tất hết hạn (sự kiện hết hạn đặt ở ngày thứ 7 sau T0, theo RFP và đặc tả episode), opt-out 2% ở nhóm được nhắc và 0,2% ở các trường hợp còn lại.",
    "Ngoài ra có các ca biên cố định để kiểm thử quy tắc: 3 hoàn tất chưa được nguồn có thẩm quyền xác nhận (không được tính) và 2 hoàn tất đúng thời điểm T0 + 14 ngày (nằm ngoài cửa sổ)."])

H1("3. Cấu trúc bộ dữ liệu")
H2("3.1. Các file")
TB(["File", "Nội dung", "Số dòng"], [
    ["historical_events.csv", "Một dòng cho mỗi sự kiện, đúng chuẩn common_event.schema.json của Backend", f"{B['events']:,}".replace(",", ".")],
    ["historical_applications.csv", "Một dòng cho mỗi hồ sơ: nhãn nhóm, nhóm thí nghiệm, kết quả (dùng để đối soát)", f"{B['applications']:,}".replace(",", ".")],
    ["experiment_assignment.csv", "Bảng gán nhóm đã đóng băng, xuất từ SQLite của module Holdout", "300"],
    ["experiment.db", "SQLite của module Holdout (nguồn sự thật của việc chia nhóm)", "-"],
], [4.2, 9.5, 2.3])
H2("3.2. historical_events.csv")
TB(["Cột", "Ý nghĩa"], [
    ["bank, applicant_key, application_id", "Khóa nghiệp vụ. applicant_key là mã định danh ẩn danh (mã tham chiếu), không chứa thông tin cá nhân"],
    ["event_id", "Mã sự kiện duy nhất (HEVT + số hồ sơ + số thứ tự)"],
    ["event_type", "Một trong 12 loại sự kiện (bảng 4.2)"],
    ["source, schema_version", "HIST_REPLAY_SYNTH, v1"],
    ["event_time, ingestion_time", "Thời gian xảy ra và thời gian tiếp nhận, ISO 8601, UTC"],
    ["sequence", "Số thứ tự liên tục 1..n theo từng hồ sơ (không có khoảng trống)"],
    ["account_type, source_confirmed", "Chỉ có ở APPLICATION_COMPLETED: VND_PAYMENT, và đã được nguồn có thẩm quyền xác nhận (kèm mã hồ sơ) hay chưa"],
    ["channel, opt_out", "Chỉ có ở CONTACT_PREFERENCE_UPDATED: kênh SMS, có từ chối nhận tin hay không"],
], [5.0, 11.0])
H2("3.3. historical_applications.csv")
TB(["Cột", "Ý nghĩa"], [
    ["cohort_label, label_reason", "Nhãn nhóm (bảng 4.1) và lý do theo QA"],
    ["opaque_ref", "Mã tham chiếu mờ REF-XXXXXXXXXXXX = HMAC-SHA256(khóa tham chiếu, application_id), 12 ký tự đầu"],
    ["source_status_available, status_age_seconds", "Có đọc được trạng thái hồ sơ từ nguồn không, và tuổi của trạng thái (giây)"],
    ["arm, hash_bucket", "TREATMENT hoặc CONTROL, và bucket 0 đến 9.999 (chỉ nhóm đủ điều kiện)"],
    ["index_time, window_end", "Thời điểm gán nhóm (T0) và T0 + 14 ngày (cuối cửa sổ, không tính)"],
    ["sms_delivered", "1 nếu tin nhắn nhắc tới nơi (chỉ Treatment)"],
    ["verified_completion_in_window", "1 nếu hoàn tất mở tài khoản VND được nguồn có thẩm quyền xác nhận trong cửa sổ"],
    ["opt_out_in_window", "1 nếu từ chối nhận tin trong cửa sổ"],
    ["n_events, dataset_type, outcome_source", "Số sự kiện; SYNTHETIC_NOT_BANK_LABELED; DGP_SYNTHETIC"],
], [5.4, 10.6])

H1("4. Nhãn trạng thái và phân bố")
H2("4.1. Nhãn nhóm (cohort_label)")
TB(["Nhãn", "Số hồ sơ", "Ý nghĩa"], [
    ["ELIGIBLE", str(B["cohorts"]["ELIGIBLE"]), "Đủ điều kiện nhận nhắc; được gán Treatment hoặc Control"],
    ["EXCLUDED", str(B["cohorts"]["EXCLUDED"]), "Bị loại trừ hoặc chặn (đã hoàn tất, rút, từ chối, nằm trong danh sách chặn, định danh bị giữ, v.v.); không gán nhóm"],
    ["NOT_YET_ELIGIBLE", str(B["cohorts"]["NOT_YET_ELIGIBLE"]), "Chưa đủ điều kiện (mới ngừng 6 giờ, quá 7 ngày, đã nhắc 2 lần, chưa đủ 48 giờ từ lần nhắc trước)"],
    ["SOURCE_UNKNOWN", str(B["cohorts"]["SOURCE_UNKNOWN"]), "Thiếu nguồn hoặc không xác định (nguồn gián đoạn, trạng thái quá 60 giây, không đọc được tùy chọn liên hệ, quyền liên hệ không rõ); giữ an toàn, không nhắc"],
], [3.8, 2.2, 10.0])
H2("4.2. Sự kiện theo loại")
TB(["event_type", "Số sự kiện"], [[k, f"{v:,}".replace(",", ".")] for k, v in sorted(et.items(), key=lambda kv: -kv[1])] + [["Tổng (12 loại)", f"{sum(et.values()):,}".replace(",", ".")]], [8.0, 3.0])
H2("4.3. Nhóm thí nghiệm")
TB(["Nhóm", "Số người", "Ghi chú"], [
    ["TREATMENT", str(R["n"]["treatment"]), "Được phép nhắc; ITT tính cả người không nhận được tin"],
    ["CONTROL (Holdout)", str(R["n"]["control"]), "Không nhắc"],
    ["Không gán nhóm", "700", "EXCLUDED, NOT_YET_ELIGIBLE, SOURCE_UNKNOWN"],
], [4.0, 3.0, 9.0])

H1("5. Ẩn danh và mã tham chiếu")
BL(["Bộ dữ liệu không có cột số điện thoại, email, họ tên, số căn cước (cả ba file CSV chỉ dùng mã mờ).",
    "applicant_key là mã mờ do ngân hàng cấp (trong dữ liệu mẫu có dạng PERSON####); phân nhóm dùng chính mã này nên chia nhóm tái lập được và không cần dữ liệu cá nhân.",
    "opaque_ref dùng cho tham chiếu ngoài hệ thống (ví dụ Help Queue, báo cáo). Khóa HMAC tham chiếu và khóa chia nhóm phải lưu ở secret manager, không đưa lên Git; các giá trị trong mã nguồn chỉ là giá trị minh họa."])

H1("6. Phân nhóm ngẫu nhiên ổn định và khóa 14 ngày")
BL(["Chia nhóm bằng module holdout_suppression.py (Sprint 2): bucket = HMAC-SHA256(khóa, experiment_id + applicant_key) mod 10.000; bucket nhỏ hơn treatment_bp thì TREATMENT, còn lại CONTROL. Mặc định treatment_bp = 5.000 (50/50); cấu hình 90/10 dùng 9.000.",
    "Ổn định: bảng experiment_assignment có ràng buộc UNIQUE(experiment_id, applicant_key) và dùng INSERT OR IGNORE; gọi lại cho cùng người luôn trả đúng nhóm cũ, kể cả khi đổi treatment_bp sau đó. Ở Sprint 4, đối soát R15 xác nhận 1.000/1.000 bản ghi giữ nguyên nhóm giữa hai lần giao.",
    "Khóa theo người, không theo hồ sơ: một người chỉ nằm trong một nhóm suốt thí nghiệm.",
    "Cửa sổ quan sát: [assigned_at, assigned_at + 14 ngày). Đầu cửa sổ tính, cuối cửa sổ không tính. Sự kiện hoàn tất sau cửa sổ không được tính vào kết quả.",
    "Chỉ người đủ điều kiện tại T0 và không nằm trong danh sách chặn mới được gán nhóm. Quyết định này diễn ra trước khi biết nhóm nên đối xứng cho cả hai nhóm."])

H1("7. Phương pháp đo lường (ITT)")
H2("7.1. Định nghĩa kết quả và tập phân tích")
BL(["Tập phân tích ITT: toàn bộ người được gán nhóm, phân tích theo nhóm ĐƯỢC GÁN, không theo nhóm thực nhận. Người nhóm Treatment không nhận được tin vẫn tính ở Treatment.",
    "Kết quả (1 nếu có): sự kiện APPLICATION_COMPLETED với account_type = VND_PAYMENT và source_confirmed = true, xảy ra trong cửa sổ 14 ngày. Định nghĩa theo RFP: hoàn tất là tài khoản thanh toán cá nhân do ngân hàng duyệt đã được mở, được xác nhận bởi sự kiện từ nguồn có thẩm quyền và mã hồ sơ; nộp hồ sơ, xác minh danh tính, nhấp liên kết và nhận tin chỉ là sự kiện trung gian, kích hoạt giao dịch và sử dụng về sau là kết quả khác. Ngược lại là 0, kể cả hồ sơ rút hoặc hết hạn."])
H2("7.2. Công thức")
CD("pT = xT / nT ;  pC = xC / nC\n"
   "Độ lệch chuẩn (biến nhị phân): SD = √[p(1-p)] cho từng nhóm\n"
   "Chênh lệch tuyệt đối (ITT) = pT - pC\n"
   "Wilson (mỗi nhóm):  tâm = (p + z²/2n) / (1 + z²/n)\n"
   "                    nửa rộng = z·√(p(1-p)/n + z²/4n²) / (1 + z²/n)\n"
   "CI 95% cho pT - pC (Newcombe, hybrid score):\n"
   "  dưới = d - √[(pT - lT)² + (uC - pC)²]\n"
   "  trên = d + √[(uT - pT)² + (pC - lC)²]       (l, u: cận Wilson)\n"
   "Mức tăng tương đối: RR = pT / pC ; CI theo log: RR·exp(±z·√[(1-pT)/xT + (1-pC)/xC])\n"
   "Kiểm định z (phương sai gộp): z = (pT - pC) / √[p̄(1-p̄)(1/nT + 1/nC)] ; p hai phía\n"
   "SRM: χ² = Σ (quan sát - kỳ vọng)² / kỳ vọng, df = 1 ; cảnh báo nếu p < 0,001\n"
   "Power = Φ( |p2 - p1| / √[p1(1-p1)/n1 + p2(1-p2)/n2] - z(1-α/2) )   (cùng công thức với 8.2)")
H2("7.3. Chỉ số chi phí và tác hại")
BL(["Tác hại: tỷ lệ từ chối nhận tin (opt-out) trong cửa sổ ở từng nhóm, chênh lệch và CI Newcombe; số opt-out tăng thêm trên 1.000 người được nhắc.",
    "Chi phí: tổng chi phí nhắn tin nhóm Treatment = chi phí mỗi người đủ điều kiện được nhắc × số người Treatment. Mặc định dùng 800 VND mỗi người đủ điều kiện, là chi phí nhắn tin trung bình mỗi hồ sơ (không phải đơn giá mỗi tin hay mỗi đoạn tin). Nguồn: RFP Annex E (trang 25 của file PDF) ghi \"VND 800 average messaging cost per eligible applicant including segmentation and retries\" và \"These are assumptions, not quotations\"; tài liệu 8.1 dùng cùng số (800 VND × 3.000 người = 2,4 triệu VND). Đây là giả định minh họa, thay bằng chi phí thật khi nhà cung cấp hoặc ngân hàng xác nhận.",
    "Chi phí trên mỗi tài khoản tăng thêm = tổng chi phí SMS / [(pT - pC) · nT]. Chỉ có nghĩa khi mức tăng dương và có CI loại trừ 0; nếu không, chỉ báo cáo kèm cảnh báo."])

H1("8. Kết quả chạy thử trên dữ liệu tổng hợp")
Pp("Chỉ dùng để kiểm thử quy trình xử lý dữ liệu; không diễn giải như hiệu quả thật.")
TB(["Chỉ số", "Treatment", "Control"], [
    ["Số người được gán", str(R["n"]["treatment"]), str(R["n"]["control"])],
    ["Hoàn tất mở TK VND (được xác nhận) trong 14 ngày", str(R["completed"]["treatment"]), str(R["completed"]["control"])],
    ["Tỷ lệ hoàn tất", pc(R["rate"]["treatment"]), pc(R["rate"]["control"])],
    ["Wilson 95%", f"{pc(R['wilson_95']['treatment'][0])} đến {pc(R['wilson_95']['treatment'][1])}", f"{pc(R['wilson_95']['control'][0])} đến {pc(R['wilson_95']['control'][1])}"],
    ["Opt-out trong cửa sổ", f"{R['harm_opt_out']['treatment']} ({pc(R['harm_opt_out']['rate_treatment'])})", f"{R['harm_opt_out']['control']} ({pc(R['harm_opt_out']['rate_control'])})"],
], [7.0, 4.5, 4.5])
dp, ci, rr = R["diff_pp"], R["diff_pp"]["ci95"], R["rel_uplift"]
BL([f"Chênh lệch ITT: {nm(dp['estimate'])} điểm phần trăm, CI 95% từ {nm(ci[0])} đến {nm(ci[1])}; RR = {nm(rr['rr'],3)} (CI {nm(rr['ci95'][0],3)} đến {nm(rr['ci95'][1],3)}); p = {nm(R['p_value_two_sided'],3)}.",
    f"SRM: χ² = {nm(R['srm']['chi2'])}, p = {nm(R['srm']['p'],4)}, trên ngưỡng cảnh báo 0,001 nên chia nhóm 165/135 không có dấu hiệu lỗi.",
    f"Power của mẫu {R['n']['treatment']}/{R['n']['control']} cho mức tăng +5 điểm phần trăm chỉ khoảng {nm(R['power_at_observed_n_for_5pp']*100,1)}%; cần tối thiểu 1.094 người mỗi nhóm (8.2). Vì vậy CI rất rộng và bao cả 0, kết quả này không cho phép kết luận.",
    "Dữ liệu được sinh với hiệu ứng ITT thật khoảng +3,9 điểm phần trăm (5 điểm nhân 77,78% tin tới nơi). Ước lượng 1,75 điểm nằm trong sai số mẫu của n = 300, đúng như power thấp cho thấy."])

H1("9. Kiểm chứng và đối soát")
TB(["Kiểm tra", "Kết quả"], [
    ["Script ITT kiểm chứng bằng mô phỏng (4.000 thử nghiệm, 1.094 mỗi nhóm), hiệu ứng thật +5 điểm", f"CI 95% bao đúng hiệu ứng {S['effect_5pp']['coverage_ci95']*100:.1f}% lần; phát hiện có ý nghĩa {S['effect_5pp']['rejection_rate']*100:.1f}% (kỳ vọng khoảng 80%)"],
    ["Mô phỏng A/A (không có hiệu ứng)", f"Tỷ lệ báo có ý nghĩa sai {S['null_AA']['rejection_rate']*100:.2f}% (kỳ vọng khoảng 5%); CI bao đúng {S['null_AA']['coverage_ci95']*100:.1f}%"],
    ["Kết quả tính từ sự kiện so với cột kết quả ở bảng hồ sơ", f"{R['data_checks']['reconcile_mismatch_with_application_table']} hồ sơ lệch trên 300 người được gán"],
    ["Quy tắc cửa sổ 14 ngày", f"{R['data_checks']['events_in_window_excluded_late']} hoàn tất sau hoặc đúng cuối cửa sổ bị loại; {R['data_checks']['completions_unverified_not_counted']} hoàn tất chưa được nguồn có thẩm quyền xác nhận không được tính"],
    ["Bảng tính ITT_Metrics.xlsx so với script Python", "15/15 chỉ số khớp (dung sai 1e-6)"],
    ["Replay qua EventProcessor thật của Backend", f"{P['events']:,} sự kiện: {P['status']['ACCEPTED']:,} ACCEPTED, {P['status']['SAFE_HOLD']} SAFE_HOLD, 0 REJECTED; không có lỗi chuỗi sự kiện".replace(",", ".")],
], [8.2, 7.8])
Pp(f"Chi tiết replay: toàn bộ {P['status']['SAFE_HOLD']} sự kiện SAFE_HOLD thuộc nhóm SOURCE_UNKNOWN (trạng thái quá 60 giây: {P['reasons']['Application status is stale']}; không có bản ghi trạng thái do nguồn gián đoạn: {P['reasons']['Application status not found']}), tương ứng 100 hồ sơ. Các nhóm còn lại không có SAFE_HOLD. Đây là chạy cục bộ bằng code Backend trên dữ liệu tổng hợp, chưa phải POST /events trên hệ thống đang chạy.")

H1("10. Giới hạn và việc cần dữ liệu thật")
BL(["Kết quả mở tài khoản là tổng hợp, nên chưa đo được hiệu quả khôi phục thật. Cần Backend cung cấp sự kiện APPLICATION_COMPLETED (tài khoản thanh toán VND đã mở, có xác nhận từ nguồn có thẩm quyền và mã hồ sơ) trong 14 ngày sau khi gán nhóm cho từng người; khi có, dán vào cùng cấu trúc cột và chạy lại script.",
    "Chỉ nhóm đủ điều kiện có sự kiện kết quả trong bộ dữ liệu; các nhóm còn lại không được theo dõi tiếp (một người ở nhóm Chưa đủ điều kiện có thể đủ điều kiện sau này, nằm ngoài phạm vi).",
    "Số SMS tới nơi trong bảng tính lấy từ cột sms_delivered; hệ thống thật cần lấy từ log cổng SMS hoặc dispatch_decision_log.",
    "Chi phí nhắn tin dùng giả định minh họa 800 VND mỗi hồ sơ đủ điều kiện (RFP Annex E, 8.1). Đến ngày 11/12/2026, tài liệu và code của nhóm chưa có đơn giá SMS theo đoạn tin, phí sender hay phí template (RFP mục 12, COM 02 yêu cầu nêu các khoản này). Khi có, nhập vào ô vàng B9 của sheet Chi_phi_tac_hai. Chỉ số khiếu nại chưa có nguồn nên chưa tính.",
    "Cỡ mẫu hiện có 165/135 chỉ đạt power khoảng 17,6%; cần tối thiểu 1.094 người mỗi nhóm cho mức tăng +5 điểm phần trăm.",
    "Cột Event_Sequence của file QA gốc là số thứ tự dòng toàn cục; bộ dữ liệu lịch sử này đánh lại sequence theo từng hồ sơ.",
    "Tỷ lệ chia nhóm: theo tài liệu 8.4, mặc định 50:50 (treatment_bp = 5000, khớp Annex E 8.1 đến 8.3, cỡ mẫu 1.094 mỗi nhóm). Ví dụ 90:10 trong mô tả công việc cần cỡ mẫu 5.594 / 622 hoặc chấp nhận power khoảng 44,5%, nên chỉ dùng nếu Hội đồng phê duyệt và đóng băng trước khi thử nghiệm bắt đầu. Backend dùng khóa HOLDOUT_SECRET riêng (từ 32 byte) nên cách chia thật khác bộ demo; theo Backend (16/12/2026), khi triển khai production khóa được lưu trong Secret Manager và cấp cho Backend qua biến môi trường; khóa không được commit lên Git. Script ITT đọc tỷ lệ từ bảng gán nhóm nên chạy được cả hai cấu hình. Cột Holdout_Roster 900/100 trong báo cáo kiểm toán của QA là nhãn kiểm thử riêng, không phải bảng gán nhóm của thí nghiệm.",
    "Định nghĩa kết quả: RFP đã định nghĩa hoàn tất như mục 7.1. Schema Backend của APPLICATION_COMPLETED chỉ ràng buộc event_type; hai trường account_type và source_confirmed trong dataset do nhóm dữ liệu thêm để mô phỏng. Theo xác nhận của Backend (16/12/2026), sự kiện APPLICATION_COMPLETED có kèm mã hồ sơ. Backend chưa xác nhận sự kiện có mang xác nhận từ nguồn có thẩm quyền rằng tài khoản đã mở; trường source_confirmed do nhóm dữ liệu thêm để mô phỏng, cần Backend bổ sung hoặc xác nhận khi nối nguồn thật.",
    "Hết hạn: RFP, đặc tả episode (EVENT_WINDOW_EXPIRED_7D) và kịch bản QA EC-05 đều quy định hết hạn sau 7 ngày. Sự kiện APPLICATION_EXPIRED trong dữ liệu mô phỏng đã đặt ở ngày thứ 7 sau T0. Cửa sổ ITT quan sát kết quả vẫn là 14 ngày và không bị ảnh hưởng.",
    "Tỷ lệ tin tới nơi 77,78% lấy từ lần chạy cuối của Postman Sub-task 5.4 (Delivered % tính trên các biên nhận DLR đã nhận, còn 17 tin chưa có DLR), nên chỉ là cận trên của tỷ lệ delivered/sent và đến từ cổng SMS giả lập, không phải số liệu nhà cung cấp thật; báo cáo SMS Gateway Gate G4 (15% thành công, tức 15 trên 100 yêu cầu; 85 yêu cầu bị HTTP 429) là kết quả kiểm thử giới hạn tần suất trên cổng giả lập (15 yêu cầu mỗi 5 giây), và các biên nhận DELIVERED trong bài test do script tự gửi, nên không dùng làm tỷ lệ tin tới nơi thực tế.",
    "Module holdout_suppression.py cần hàm assign() nhận tham số secret để ExperimentService của Backend gọi được; bản kèm theo gói này đã bổ sung (14/14 test đạt)."])

H1("11. Cách chạy lại")
CD("python build_dataset.py 02_Test_Data_1000.csv data          # dựng dữ liệu (cần holdout_suppression.py)\n"
   "python itt_analysis.py data out                              # ITT, CI, bieu do, itt_results.json\n"
   "python itt_analysis.py --selftest                            # kiểm chứng script bằng mô phỏng\n"
   "python replay_check.py <thư_mục_backend> data out            # replay qua EventProcessor (cần backend/src và backend/schemas)\n"
   "python build_xlsx.py data out/itt_results.json out/ITT_Metrics.xlsx")
Pp("build_dataset.py và itt_analysis.py chỉ cần thư viện chuẩn của Python (itt_analysis.py cần thêm numpy và matplotlib cho phần tự kiểm chứng và biểu đồ). replay_check.py cần thư mục backend của nhóm. build_xlsx.py cần openpyxl.")

# =========================================================== render DOCX
doc = Document()
sec = doc.sections[0]
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin = sec.bottom_margin = Cm(2.0)
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.font.size = Pt(11.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
NAVY = RGBColor(0x2B, 0x2D, 0x6E)
for name, size in (("Heading 1", 15), ("Heading 2", 12.5)):
    s = doc.styles[name]
    s.font.name, s.font.size, s.font.bold, s.font.color.rgb = "Times New Roman", Pt(size), True, NAVY
    s.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), color)
    tcPr.append(sh)


for b in blocks:
    k = b[0]
    if k == "title":
        p = doc.add_paragraph(); r = p.add_run(b[1]); r.bold = True; r.font.size = Pt(18); r.font.color.rgb = NAVY
    elif k == "h1":
        doc.add_heading(b[1], level=1)
    elif k == "h2":
        doc.add_heading(b[1], level=2)
    elif k == "p":
        doc.add_paragraph(b[1])
    elif k == "bl":
        for t in b[1]:
            doc.add_paragraph(t, style="List Bullet")
    elif k == "code":
        p = doc.add_paragraph()
        r = p.add_run(b[1]); r.font.name = "Consolas"; r.font.size = Pt(9.5)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        pPr = p._p.get_or_add_pPr(); sh = OxmlElement("w:shd")
        sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), "F2F2F2"); pPr.append(sh)
    elif k == "tb":
        head, rows, widths = b[1], b[2], b[3]
        t = doc.add_table(rows=1, cols=len(head)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(head):
            c = t.rows[0].cells[i]; c.text = ""
            r = c.paragraphs[0].add_run(h); r.bold = True; r.font.color.rgb = RGBColor(255, 255, 255)
            shade(c, "2B2D6E")
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = str(v)
        if widths:
            for row in t.rows:
                for i, w_ in enumerate(widths):
                    row.cells[i].width = Cm(w_)
        for row in t.rows:
            for c in row.cells:
                for p in c.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(10.5)
        doc.add_paragraph()
doc.save(out_docx)

# =========================================================== render MARKDOWN
md = []
for b in blocks:
    k = b[0]
    if k == "title": md.append(f"# {b[1]}\n")
    elif k == "h1": md.append(f"\n## {b[1]}\n")
    elif k == "h2": md.append(f"\n### {b[1]}\n")
    elif k == "p": md.append(b[1] + "\n")
    elif k == "bl": md.append("\n".join(f"- {t}" for t in b[1]) + "\n")
    elif k == "code": md.append("```\n" + b[1] + "\n```\n")
    elif k == "tb":
        md.append("| " + " | ".join(b[1]) + " |\n|" + "---|" * len(b[1]) + "\n" +
                  "\n".join("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |" for r in b[2]) + "\n")
open(out_md, "w", encoding="utf-8").write("\n".join(md))
print("ok", out_docx, out_md)
