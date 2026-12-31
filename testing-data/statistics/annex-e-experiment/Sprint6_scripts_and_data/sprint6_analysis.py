"""Sprint 6 - Kiem thu phan nhom thu nghiem & tinh chi so hieu qua (Annex E).

Dau vao : <data>/experiment_assignment.csv, historical_applications.csv, historical_events.csv
          <out>/itt_results.json  (tu itt_analysis.py, Sprint 5)
          holdout_suppression.py  (thuat toan gan nhom, dung de TINH LAI bucket)
Dau ra  : <out6>/sprint6_results.json, summary_table.csv, 3 bieu do PNG
Chay    : python3 sprint6_analysis.py data out out6 holdout_suppression.py
Chi dung thu vien chuan; matplotlib chi de ve bieu do.
"""
import csv, importlib.util, json, math, os, sys
from collections import Counter, defaultdict
from datetime import datetime
from statistics import NormalDist, mean, pstdev, stdev

data_dir, itt_dir, out_dir, holdout_path = sys.argv[1:5]
os.makedirs(out_dir, exist_ok=True)
rd = lambda n: list(csv.DictReader(open(os.path.join(data_dir, n), encoding="utf-8")))
asg, apps, evs = rd("experiment_assignment.csv"), rd("historical_applications.csv"), rd("historical_events.csv")
itt = json.load(open(os.path.join(itt_dir, "itt_results.json"), encoding="utf-8"))
spec = importlib.util.spec_from_file_location("hs", holdout_path)
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
iso = lambda s: datetime.strptime(s.replace("Z", ""), "%Y-%m-%dT%H:%M:%S")
chi2_p = lambda c: math.erfc(math.sqrt(c / 2))          # df = 1

# ----------------------------------------------------------------- A. kiem tra phan nhom
app_by_key = {a["applicant_key"]: a for a in apps}
n_t = sum(1 for a in asg if a["arm"] == "TREATMENT"); n_c = sum(1 for a in asg if a["arm"] == "CONTROL")
bp = int(asg[0]["treatment_share_bp"]); share = bp / 10000
N = n_t + n_c
exp_t, exp_c = N * share, N * (1 - share)
srm_chi2 = (n_t - exp_t) ** 2 / exp_t + (n_c - exp_c) ** 2 / exp_c
srm_p = chi2_p(srm_chi2)
rederive_bad = sum(1 for a in asg
                   if H.hash_bucket(a["applicant_key"]) != int(a["hash_bucket"])
                   or H.arm_from_bucket(int(a["hash_bucket"]), bp) != a["arm"])
cohort_of_assigned = Counter(app_by_key[a["applicant_key"]]["cohort_label"] for a in asg)
eligible_keys = {a["applicant_key"] for a in apps if a["cohort_label"] == "ELIGIBLE"}
asg_keys = [a["applicant_key"] for a in asg]
arm_mismatch = sum(1 for a in asg if app_by_key[a["applicant_key"]]["arm"] != a["arm"])
arm_on_nonelig = sum(1 for a in apps if a["cohort_label"] != "ELIGIBLE" and a["arm"] not in ("", None))
other_cohort_sizes = Counter(a["cohort_label"] for a in apps)
checks = [
    ("C1", "Mỗi applicant_key chỉ có đúng 1 dòng gán nhóm", len(asg_keys) == len(set(asg_keys)), f"{len(asg_keys)} dòng, {len(set(asg_keys))} khóa khác nhau"),
    ("C2", "Chỉ hồ sơ ELIGIBLE được gán nhóm (không rò rỉ nhóm loại trừ / chưa đủ điều kiện / không rõ nguồn)", set(asg_keys) == eligible_keys and arm_on_nonelig == 0, f"{len(eligible_keys)} ELIGIBLE, {len(asg_keys)} được gán, {arm_on_nonelig} hồ sơ khác nhóm có nhóm"),
    ("C3", "Nhóm trong bảng gán khớp nhóm trong bảng hồ sơ", arm_mismatch == 0, f"{arm_mismatch} dòng lệch"),
    ("C4", "Tính lại HMAC-SHA256 bucket và nhóm từ applicant_key cho đúng kết quả đã lưu (gán ổn định, xác định)", rederive_bad == 0, f"{rederive_bad} dòng lệch / {len(asg)}"),
    ("C5", "Chỉ có 1 experiment_id, 1 treatment_share_bp, 1 algorithm_version (đóng băng cấu hình)", len({a['experiment_id'] for a in asg}) == 1 and len({a['treatment_share_bp'] for a in asg}) == 1 and len({a['algorithm_version'] for a in asg}) == 1, f"{asg[0]['experiment_id']}; {bp} bp; {asg[0]['algorithm_version']}"),
    ("C6", "Không có sample-ratio mismatch (SRM chi-square, df = 1, cảnh báo nếu p < 0,001)", srm_p >= 0.001, f"chi2 = {srm_chi2:.3f}, p = {srm_p:.4f}; kỳ vọng {exp_t:.0f}/{exp_c:.0f}, thực tế {n_t}/{n_c}"),
]
# ----------------------------------------------------------------- B. can bang (ELIGIBLE)
by_app_ev = defaultdict(list)
for e in evs:
    by_app_ev[e["application_id"]].append(e)
feat = {}
for a in apps:
    if a["cohort_label"] != "ELIGIBLE": continue
    es = by_app_ev[a["application_id"]]
    start = min(iso(e["event_time"]) for e in es if e["event_type"] == "APPLICATION_STARTED")
    pre = [e for e in es if iso(e["event_time"]) <= iso(a["index_time"])]
    cnt = Counter(e["event_type"] for e in pre)
    feat[a["application_id"]] = dict(
        arm=a["arm"],
        hours_started_to_index=(iso(a["index_time"]) - start).total_seconds() / 3600,
        events_before_assignment=len(pre),
        evidence_accepted=cnt["EVIDENCE_ACCEPTED"],
        contact_pref_updated=cnt["CONTACT_PREFERENCE_UPDATED"],
        status_age_seconds=float(a["status_age_seconds"]))
labels = {"hours_started_to_index": "Số giờ từ lúc bắt đầu hồ sơ đến lúc gán nhóm", "events_before_assignment": "Số sự kiện trước khi gán nhóm",
          "evidence_accepted": "Số sự kiện EVIDENCE_ACCEPTED trước khi gán", "contact_pref_updated": "Số sự kiện CONTACT_PREFERENCE_UPDATED trước khi gán",
          "status_age_seconds": "Tuổi trạng thái nguồn (giây)"}
balance = []
for k, lab in labels.items():
    t = [f[k] for f in feat.values() if f["arm"] == "TREATMENT"]; c = [f[k] for f in feat.values() if f["arm"] == "CONTROL"]
    sd = math.sqrt((stdev(t) ** 2 + stdev(c) ** 2) / 2) if (len(t) > 1 and len(c) > 1) else 0
    smd = (mean(t) - mean(c)) / sd if sd else 0.0
    balance.append(dict(key=k, label=lab, mean_t=mean(t), mean_c=mean(c), smd=smd))
# ----------------------------------------------------------------- C. kinh te Annex E
P = dict(eligible_per_month=3000, contribution_vnd=250000, fixed_vnd=8_000_000, msg_cost_vnd=800, assist_tasks=200, assist_min=6,
         assist_rate=200_000, investment_vnd=600_000_000, L_million=0.0)
monthly_msg = P["msg_cost_vnd"] * P["eligible_per_month"]
monthly_assist = P["assist_tasks"] * P["assist_min"] / 60 * P["assist_rate"]
monthly_cost = P["fixed_vnd"] + monthly_msg + monthly_assist
pT, pC = itt["rate"]["treatment"], itt["rate"]["control"]
d_pp = itt["diff_pp"]["estimate"]; lo_pp, hi_pp = itt["diff_pp"]["ci95"]
def econ(pp, real=1.0):
    gross = pp / 100 * P["eligible_per_month"] * P["contribution_vnd"] * real
    net = gross - monthly_cost - P["L_million"] * 1e6
    return dict(extra_accounts=pp / 100 * P["eligible_per_month"] * real, gross=gross, net=net,
                payback=(P["investment_vnd"] / net if net > 0 else None))
scen = {"rfp_full": econ(5.0, 1.0), "rfp_half": econ(5.0, 0.5),
        "obs_point": econ(d_pp), "obs_lo": econ(lo_pp), "obs_hi": econ(hi_pp)}
need_pp = (P["investment_vnd"] / 18 + monthly_cost + P["L_million"] * 1e6) / (P["eligible_per_month"] * P["contribution_vnd"]) * 100
need_txt = math.ceil(need_pp * 100) / 100     # lam tron LEN 2 so le (6,364 -> 6,37) khop 8.1 muc 11.2
trial_cost = P["msg_cost_vnd"] * n_t
trial_extra = (pT - pC) * n_t
res = dict(
    data_source="Dữ liệu replay mô phỏng Sprint 5 (SYNTHETIC_NOT_BANK_LABELED); thay bằng log trial thật của Backend khi có",
    assignment=dict(n_treatment=n_t, n_control=n_c, treatment_bp=bp, srm_chi2=srm_chi2, srm_p=srm_p, rederive_mismatch=rederive_bad,
                    cohorts=dict(other_cohort_sizes), checks=[dict(id=i, name=n, passed=bool(p), detail=d) for i, n, p, d in checks]),
    balance=balance, itt=itt, params=P,
    monthly=dict(msg=monthly_msg, assist=monthly_assist, fixed=P["fixed_vnd"], total=monthly_cost),
    scenarios=scen, need_uplift_pp_18m=need_pp, need_uplift_pp_18m_rounded_up=need_txt,
    trial=dict(msg_cost=trial_cost, extra_accounts=trial_extra,
               cost_per_extra=(trial_cost / trial_extra if trial_extra > 0 else None),
               value_extra=trial_extra * P["contribution_vnd"]))
json.dump(res, open(os.path.join(out_dir, "sprint6_results.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

# ----------------------------------------------------------------- D. bang tong hop CSV
rows = [("Nhóm", "Chỉ số", "Giá trị", "Ghi chú")]
f = lambda x, d=2: f"{x:.{d}f}"
rows += [("Phân nhóm", "Treatment / Control", f"{n_t} / {n_c}", f"Kỳ vọng {exp_t:.0f} / {exp_c:.0f} (treatment_bp = {bp})"),
         ("Phân nhóm", "SRM chi-square (p)", f"{f(srm_chi2,3)} ({f(srm_p,4)})", "Không lệch tỷ lệ chia (p ≥ 0,001)"),
         ("Phân nhóm", "Kiểm tra gán nhóm đạt", f"{sum(1 for c in checks if c[2])}/{len(checks)}", "")]
rows += [("ITT", "Tỷ lệ hoàn tất Treatment", f"{f(pT*100)}% ({itt['completed']['treatment']}/{itt['n']['treatment']})", f"Wilson 95%: {f(itt['wilson_95']['treatment'][0]*100)}% đến {f(itt['wilson_95']['treatment'][1]*100)}%"),
         ("ITT", "Tỷ lệ hoàn tất Control", f"{f(pC*100)}% ({itt['completed']['control']}/{itt['n']['control']})", f"Wilson 95%: {f(itt['wilson_95']['control'][0]*100)}% đến {f(itt['wilson_95']['control'][1]*100)}%"),
         ("ITT", "Chênh lệch (điểm %)", f(d_pp), f"Newcombe 95%: {f(lo_pp)} đến {f(hi_pp)}"),
         ("ITT", "RR", f(itt["rel_uplift"]["rr"], 3), f"95%: {f(itt['rel_uplift']['ci95'][0],3)} đến {f(itt['rel_uplift']['ci95'][1],3)}"),
         ("ITT", "p-value (hai phía)", f(itt["p_value_two_sided"], 4), "Không có ý nghĩa thống kê"),
         ("ITT", "Power tại cỡ mẫu hiện có (5 điểm %)", f"{f(itt['power_at_observed_n_for_5pp']*100,1)}%", "Cần 1.094 mỗi nhóm để đạt 80%"),
         ("Tác hại", "Opt-out Treatment / Control", f"{itt['harm_opt_out']['treatment']} / {itt['harm_opt_out']['control']}", f"Chênh {f(itt['harm_opt_out']['diff_pp'][0])} điểm %, CI {f(itt['harm_opt_out']['diff_pp'][1])} đến {f(itt['harm_opt_out']['diff_pp'][2])}"),
         ("Chi phí (trial)", "Chi phí nhắn tin nhóm Treatment (VND)", f"{trial_cost:,.0f}", f"800 VND × {n_t} người (giả định RFP Annex E)"),
         ("Chi phí (trial)", "Tài khoản tăng thêm (ước lượng)", f(trial_extra), "CI của chênh lệch bao 0"),
         ("Chi phí (trial)", "Chi phí mỗi tài khoản tăng thêm (VND)", f"{trial_cost/trial_extra:,.0f}" if trial_extra > 0 else "N/A", "Chỉ mang tính tham khảo vì CI bao 0")]
def fm(x): return f"{x/1e6:,.2f}"
rows += [("Annex E (tháng)", "Chi phí vận hành mỗi tháng (triệu VND)", fm(monthly_cost), "8 + 2,4 + 4,0 (chưa gồm Camunda, L = 0)"),
         ("Annex E (tháng)", "RFP: tăng 5 điểm %, đạt toàn bộ: đóng góp ròng (triệu VND/tháng)", fm(scen["rfp_full"]["net"]), "Khớp 23,1 của tài liệu 8.1"),
         ("Annex E (tháng)", "RFP: tăng 5 điểm %, đạt một nửa (triệu VND/tháng)", fm(scen["rfp_half"]["net"]), "Khớp 4,35 của tài liệu 8.1"),
         ("Annex E (tháng)", "Quan sát: đóng góp ròng tại ước lượng (triệu VND/tháng)", fm(scen["obs_point"]["net"]), f"CI: {fm(scen['obs_lo']['net'])} đến {fm(scen['obs_hi']['net'])}"),
         ("Annex E (cổng)", "Mức tăng cần cho cổng hoàn vốn 18 tháng (điểm %)", f(need_txt, 2), "L = 0, đạt toàn bộ; 8.1 mục 11.2 ghi 6,37"),
         ("Annex E (cổng)", "Kết luận cổng 18 tháng", "Chưa kết luận được", f"Ước lượng {f(d_pp)} < {f(need_txt)} điểm %, nhưng CI lên tới {f(hi_pp)}")]
with open(os.path.join(out_dir, "summary_table.csv"), "w", newline="", encoding="utf-8-sig") as fh:
    csv.writer(fh).writerows(rows)

# ----------------------------------------------------------------- E. bieu do
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
BLUE, ORANGE, INK, MUTE, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e3e3e3"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": MUTE,
                     "xtick.color": MUTE, "ytick.color": MUTE, "axes.spines.top": False, "axes.spines.right": False})
def clean(ax):
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
# 1. ITT voi CI
fig, ax = plt.subplots(figsize=(7, 4.6), dpi=200)
for i, (k, col, lab) in enumerate((("treatment", BLUE, "Treatment"), ("control", ORANGE, "Control"))):
    p = itt["rate"][k] * 100; lo, hi = (x * 100 for x in itt["wilson_95"][k])
    ax.bar(i, p, width=0.5, color=col)
    ax.errorbar(i, p, yerr=[[p - lo], [hi - p]], color=INK, capsize=6, lw=1.5)
    ax.text(i, hi + 1.2, f"{p:.1f}%  ({itt['completed'][k]}/{itt['n'][k]})", ha="center", color=INK, fontweight="bold")
ax.set_xticks([0, 1]); ax.set_xticklabels(["Treatment (được nhắc)", "Control (không nhắc)"])
ax.set_ylabel("Tỷ lệ hoàn tất mở tài khoản trong 14 ngày (%)"); ax.set_ylim(0, 42); clean(ax)
ax.set_title("ITT: tỷ lệ hoàn tất theo nhóm được gán (thanh sai số = Wilson 95%)", color=INK, fontsize=11, loc="left")
ax.text(0.5, -0.17, f"Chênh lệch +{d_pp:.2f} điểm %, Newcombe 95%: {lo_pp:.2f} đến +{hi_pp:.2f}; p = {itt['p_value_two_sided']:.3f}. Dữ liệu mô phỏng.",
        transform=ax.transAxes, ha="center", color=MUTE, fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(out_dir, "chart1_itt.png")); plt.close(fig)
# 2. SRM
fig, ax = plt.subplots(figsize=(7, 4.2), dpi=200)
xs = [0, 1]; w = 0.34
ax.bar([x - w / 2 for x in xs], [exp_t, exp_c], w, color="#c9c9c9", label="Kỳ vọng")
ax.bar([x + w / 2 for x in xs], [n_t, n_c], w, color=[BLUE, ORANGE], label="Thực tế")
for x, e, a in zip(xs, [exp_t, exp_c], [n_t, n_c]):
    ax.text(x - w / 2, e + 3, f"{e:.0f}", ha="center", color=MUTE); ax.text(x + w / 2, a + 3, f"{a}", ha="center", color=INK, fontweight="bold")
ax.set_xticks(xs); ax.set_xticklabels(["Treatment", "Control"]); ax.set_ylabel("Số hồ sơ được gán"); ax.set_ylim(0, 190); clean(ax)
ax.set_title("Kiểm tra SRM: số người được gán so với kỳ vọng 50:50", color=INK, fontsize=11, loc="left")
ax.text(0.5, -0.17, f"chi-square = {srm_chi2:.2f}, p = {srm_p:.3f} (cảnh báo nếu p < 0,001) → không có SRM", transform=ax.transAxes, ha="center", color=MUTE, fontsize=9)
ax.legend(frameon=False, loc="upper right")
fig.tight_layout(); fig.savefig(os.path.join(out_dir, "chart2_srm.png")); plt.close(fig)
# 3. Dong gop rong moi thang
fig, ax = plt.subplots(figsize=(8, 4.8), dpi=200)
names = ["RFP: +5 điểm %,\nđạt toàn bộ", "RFP: +5 điểm %,\nđạt một nửa", "Quan sát:\nước lượng"]
vals = [scen["rfp_full"]["net"] / 1e6, scen["rfp_half"]["net"] / 1e6, scen["obs_point"]["net"] / 1e6]
cols = ["#8fb9ea", "#8fb9ea", BLUE]
ax.bar(range(3), vals, width=0.5, color=cols)
lo, hi = scen["obs_lo"]["net"] / 1e6, scen["obs_hi"]["net"] / 1e6
ax.errorbar(2, vals[2], yerr=[[vals[2] - lo], [hi - vals[2]]], color=INK, capsize=6, lw=1.5)
for i, v in enumerate(vals):
    ax.text(i - (0.36 if i == 2 else 0), v + (2 if v >= 0 else -7), f"{v:,.2f}", ha="center", color=INK, fontweight="bold")
ax.axhline(0, color=INK, lw=1)
ax.set_xticks(range(3)); ax.set_xticklabels(names); ax.set_ylabel("Đóng góp ròng mỗi tháng (triệu VND, L = 0)"); clean(ax)
ax.set_title("Annex E: đóng góp ròng mỗi tháng sau chi phí vận hành 14,4 triệu VND", color=INK, fontsize=11, loc="left")
ax.text(0.5, -0.2, f"Quan sát: CI {lo:,.1f} đến {hi:,.1f}. Cổng 18 tháng cần ≥ {need_txt:.2f} điểm % (L = 0). Giả định minh họa của RFP, dữ liệu mô phỏng.",
        transform=ax.transAxes, ha="center", color=MUTE, fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(out_dir, "chart3_economics.png")); plt.close(fig)
print(json.dumps({c[0]: c[2] for c in checks}), "need_pp", round(need_pp, 3))
for k, v in scen.items(): print(k, {a: (round(b, 1) if b is not None else None) for a, b in v.items()})
for b in balance: print(b["key"], round(b["mean_t"], 2), round(b["mean_c"], 2), round(b["smd"], 3))
