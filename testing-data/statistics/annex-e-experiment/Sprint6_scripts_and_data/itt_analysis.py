"""
Sprint 5 - Tinh ty le hoan tat mo tai khoan thanh toan VND xac thuc theo ITT (Intention-to-Treat).

ITT: phan tich TAT CA nguoi duoc chia nhom (Treatment / Control) theo nhom DUOC GAN, bat ke tin co toi noi hay khong.
Ket qua (1 neu co) = su kien APPLICATION_COMPLETED, account_type = VND_PAYMENT, source_confirmed = true (xac nhan boi nguon co tham quyen, theo RFP),
                     voi assigned_at <= event_time < assigned_at + 14 ngay (cua so khoa co dinh).

Dau vao : data/historical_events.csv, data/experiment_assignment.csv, data/historical_applications.csv
Dau ra  : out/itt_results.json  (+ bieu do neu co matplotlib)
Chay    : python itt_analysis.py data out
          python itt_analysis.py --selftest      (kiem chung script bang mo phong, hieu ung da biet)
Chi dung thu vien chuan (numpy/matplotlib chi dung cho --selftest va bieu do).
"""
import csv, json, math, os, sys
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import NormalDist

N = NormalDist()
Z = N.inv_cdf(0.975)          # 1.959964
WINDOW_DAYS = 14
N_PER_ARM_8_2 = 1094          # ket qua G*Power o tai lieu 8.2 (cong thuc dong ~1.091-1.092 do khac phuong phap)


# ------------------------------------------------------------------ cong thuc thong ke
def wilson(x, n, z=Z):
    if n == 0:
        return (float("nan"), float("nan"))
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def newcombe_diff(x1, n1, x2, n2, z=Z):
    """CI 95% cho p1 - p2 (Newcombe 1998, phuong phap 10, hybrid score)."""
    p1, p2 = x1 / n1, x2 / n2
    l1, u1 = wilson(x1, n1, z)
    l2, u2 = wilson(x2, n2, z)
    d = p1 - p2
    return d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def risk_ratio(x1, n1, x2, n2, z=Z):
    """RR = p1/p2, CI theo log (Katz). Tra ve None neu x = 0."""
    if x1 == 0 or x2 == 0:
        return None
    rr = (x1 / n1) / (x2 / n2)
    se = math.sqrt((1 - x1 / n1) / x1 + (1 - x2 / n2) / x2)
    return rr, rr * math.exp(-z * se), rr * math.exp(z * se)


def z_test_p(x1, n1, x2, n2):
    """Kiem dinh z hai ty le (phuong sai gop), hai phia."""
    p = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return float("nan"), float("nan")
    z = (x1 / n1 - x2 / n2) / se
    return z, 2 * (1 - N.cdf(abs(z)))


def power_two_prop(p1, p2, n1, n2, alpha=0.05):
    """Cung cong thuc voi 8.2 / Sprint 4 (xap xi chuan, phuong sai khong gop)."""
    za = N.inv_cdf(1 - alpha / 2)
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return N.cdf(abs(p2 - p1) / se - za)


def n_per_arm(p1, p2, alpha=0.05, power=0.80):
    za, zb = N.inv_cdf(1 - alpha / 2), N.inv_cdf(power)
    return math.ceil((za + zb) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p2 - p1) ** 2)


def srm_chi2_p(n_t, n_c, share_t=0.5):
    n = n_t + n_c
    et, ec = n * share_t, n * (1 - share_t)
    chi2 = (n_t - et) ** 2 / et + (n_c - ec) ** 2 / ec
    return chi2, math.erfc(math.sqrt(chi2 / 2))      # df = 1


# ------------------------------------------------------------------ doc du lieu
def parse_z(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def parse_assigned(s):
    return datetime.fromisoformat(s)      # module Holdout ghi isoformat khong mui gio (UTC theo quy uoc)


def load_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def is_true(v):
    return str(v).strip().lower() in {"true", "1"}


def compute(data_dir, window_days=WINDOW_DAYS):
    events = load_csv(os.path.join(data_dir, "historical_events.csv"))
    assign = load_csv(os.path.join(data_dir, "experiment_assignment.csv"))
    apps = {a["applicant_key"]: a for a in load_csv(os.path.join(data_dir, "historical_applications.csv"))}

    arm_of, t_assign, share_bp = {}, {}, set()
    for a in assign:
        arm_of[a["applicant_key"]] = a["arm"]
        t_assign[a["applicant_key"]] = parse_assigned(a["assigned_at"])
        share_bp.add(int(a["treatment_share_bp"]))
    if len(share_bp) != 1:
        raise SystemExit("Ty le chia nhom khong dong nhat trong bang gan nhom: " + str(share_bp))
    share_t = share_bp.pop() / 10_000

    by_key = defaultdict(list)
    for e in events:
        by_key[e["applicant_key"]].append(e)

    stats = {"events_in_window_excluded_late": 0, "completions_unverified_not_counted": 0}
    n = {"TREATMENT": 0, "CONTROL": 0}
    x = {"TREATMENT": 0, "CONTROL": 0}
    optout = {"TREATMENT": 0, "CONTROL": 0}
    mismatch = []
    for key, arm in arm_of.items():
        t0 = t_assign[key]
        t1 = t0 + timedelta(days=window_days)
        n[arm] += 1
        done = opt = 0
        for e in by_key.get(key, []):
            t = parse_z(e["event_time"])
            if e["event_type"] == "APPLICATION_COMPLETED" and e["account_type"] == "VND_PAYMENT" and t >= t0:
                if not (t < t1):
                    stats["events_in_window_excluded_late"] += 1
                elif is_true(e["source_confirmed"]):
                    done = 1
                else:
                    stats["completions_unverified_not_counted"] += 1
            if e["event_type"] == "CONTACT_PREFERENCE_UPDATED" and is_true(e["opt_out"]) and t0 < t < t1:
                opt = 1
        x[arm] += done
        optout[arm] += opt
        a = apps.get(key)
        if a and (int(a["verified_completion_in_window"]) != done or int(a["opt_out_in_window"]) != opt):
            mismatch.append(key)

    sms_sent = {"TREATMENT": 0, "CONTROL": 0}
    for key, arm in arm_of.items():
        a = apps.get(key)
        if a:
            sms_sent[arm] += int(a["sms_delivered"])

    nt, nc, xt, xc = n["TREATMENT"], n["CONTROL"], x["TREATMENT"], x["CONTROL"]
    pt, pc = xt / nt, xc / nc
    lo, hi = newcombe_diff(xt, nt, xc, nc)
    zt, pv = z_test_p(xt, nt, xc, nc)
    chi2, srm_p = srm_chi2_p(nt, nc, share_t)
    rr = risk_ratio(xt, nt, xc, nc)
    ot, oc = optout["TREATMENT"], optout["CONTROL"]
    olo, ohi = newcombe_diff(ot, nt, oc, nc)
    res = {
        "window_days": window_days, "treatment_share": share_t,
        "n": {"treatment": nt, "control": nc},
        "completed": {"treatment": xt, "control": xc},
        "rate": {"treatment": pt, "control": pc},
        "wilson_95": {"treatment": wilson(xt, nt), "control": wilson(xc, nc)},
        "diff_pp": {"estimate": (pt - pc) * 100, "ci95": (lo * 100, hi * 100)},
        "rel_uplift": None if rr is None else {"rr": rr[0], "ci95": (rr[1], rr[2]),
                                               "uplift_pct": (rr[0] - 1) * 100},
        "z": zt, "p_value_two_sided": pv,
        "srm": {"chi2": chi2, "p": srm_p, "alert_if_p_below": 0.001},
        "power_at_observed_n_for_5pp": power_two_prop(0.20, 0.25, nt, nc),   # gia dinh 8.2: nen 20%, +5 diem %
        "n_per_arm_needed_8_2": N_PER_ARM_8_2,
        "n_per_arm_closed_form_approx": n_per_arm(0.20, 0.25),
        "harm_opt_out": {"treatment": ot, "control": oc,
                         "rate_treatment": ot / nt, "rate_control": oc / nc,
                         "diff_pp": ((ot / nt - oc / nc) * 100, olo * 100, ohi * 100)},
        "sms_delivered": sms_sent,
        "sms_delivered_per_arm_rate": {"treatment": sms_sent["TREATMENT"] / nt},
        "data_checks": dict(stats, reconcile_mismatch_with_application_table=len(mismatch)),
        "disclaimer": "Du lieu va ket qua TONG HOP (DGP mo ta trong build_dataset.py); khong phai bang chung hieu qua that.",
    }
    return res


def cost_per_incremental(res, cost_per_sms_vnd=None):
    """Chi phi / tai khoan tang them = tong chi phi SMS / (so tai khoan tang them do nhac). None neu chua co don gia."""
    if cost_per_sms_vnd is None:
        return None
    inc = (res["rate"]["treatment"] - res["rate"]["control"]) * res["n"]["treatment"]
    cost = res["sms_delivered"]["TREATMENT"] * cost_per_sms_vnd
    return None if inc <= 0 else cost / inc


# ------------------------------------------------------------------ kiem chung bang mo phong
def selftest(trials=4000, seed=7):
    import numpy as np
    rng = np.random.default_rng(seed)
    out = {}
    for name, p_t in (("effect_5pp", 0.25), ("null_AA", 0.20)):
        n = N_PER_ARM_8_2
        xt = rng.binomial(n, p_t, trials)
        xc = rng.binomial(n, 0.20, trials)
        sig = cover = 0
        for a, b in zip(xt, xc):
            lo, hi = newcombe_diff(int(a), n, int(b), n)
            cover += (lo <= (p_t - 0.20) <= hi)
            sig += (z_test_p(int(a), n, int(b), n)[1] < 0.05)
        out[name] = {"n_per_arm": n, "trials": trials, "coverage_ci95": cover / trials,
                     "rejection_rate": sig / trials}
    out["note"] = ("effect_5pp: rejection_rate xap xi power 80%; null_AA: rejection_rate xap xi 5% (sai so loai I); "
                   "coverage ky vong ~95%.")
    return out


def make_chart(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=160)
    lab = ["Control\n(Holdout)", "Treatment"]
    r = [res["rate"]["control"] * 100, res["rate"]["treatment"] * 100]
    ci = [res["wilson_95"]["control"], res["wilson_95"]["treatment"]]
    err = [[r[i] - ci[i][0] * 100 for i in (0, 1)], [ci[i][1] * 100 - r[i] for i in (0, 1)]]
    ax.bar(lab, r, color=["#9FB0CE", "#2F4B8A"], width=0.5)
    ax.errorbar(lab, r, yerr=err, fmt="none", ecolor="#222", capsize=5, lw=1.4)
    for i, v in enumerate(r):
        ax.text(i, v / 2, f"{v:.1f}%", ha="center", color="white", fontsize=12, fontweight="bold")
    ax.set_ylabel("Hoàn tất mở TK VND xác thực trong 14 ngày (%)")
    ax.set_title("ITT: tỷ lệ hoàn tất theo nhóm được gán (CI Wilson 95%)\nDữ liệu tổng hợp, không phải kết quả đo", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        print(json.dumps(selftest(), indent=1))
    else:
        d, o = sys.argv[1], sys.argv[2]
        os.makedirs(o, exist_ok=True)
        res = compute(d)
        json.dump(res, open(os.path.join(o, "itt_results.json"), "w"), indent=1, ensure_ascii=False)
        try:
            make_chart(res, os.path.join(o, "itt_chart.png"))
        except Exception as exc:
            print("Khong ve duoc bieu do:", exc)
        print(json.dumps(res, indent=1, ensure_ascii=False))
