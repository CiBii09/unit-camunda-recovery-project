"""Quet PII cho file CSV du lieu demo. Hai lop:
 (1) allowlist: cac cot dinh danh phai dung dinh dang gia lap (PERSON####, APP####, BANK_SYN_A ...);
 (2) regex: so dien thoai VN, email, CCCD/CMND 9 hoac 12 chu so, IP, URL, so the 13-19 chu so trong MOI o.
Tra ve ma thoat 1 neu co vi pham. Chay: python3 scan_pii.py <file.csv> [<file2.csv> ...]
"""
import csv, re, sys
ALLOW = {"Applicant_ID": r"PERSON\d{4}", "Application_ID": r"APP\d{4}", "Record_ID": r"REC\d{4}", "Event_ID": r"EVT\d{5}",
         "Bank_ID": r"BANK_SYN_A", "Product": r"VND_PERSONAL", "Dataset_Type": r"SYNTHETIC_NOT_BANK_LABELED", "Source_Version": r"v\d+"}
RX = {"email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "sdt_vn": r"(?<!\d)(?:\+?84|0)[1-9]\d{8,9}(?!\d)",
      "cccd_cmnd": r"(?<!\d)(?:\d{9}|\d{12})(?!\d)", "the_13_19_so": r"(?<!\d)\d{13,19}(?!\d)", "url": r"https?://", "ip": r"(?<!\d)\d{1,3}(?:\.\d{1,3}){3}(?!\d)"}
bad = 0
for path in sys.argv[1:]:
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
    n = 0
    for i, r in enumerate(rows, 2):
        for k, v in r.items():
            if k in ALLOW and not re.fullmatch(ALLOW[k], v or ""):
                print(f"{path}:{i} {k}={v!r} khong dung dinh dang gia lap"); bad += 1
            for name, rx in RX.items():
                # cot so thuan (Event_Time_UTC la so serial Excel dang thap phan) khong xet the/cccd
                if k in ("Event_Time_UTC", "Ingestion_Time_UTC", "Event_Sequence"): continue
                if re.search(rx, v or ""):
                    print(f"{path}:{i} {k}={v!r} khop mau {name}"); bad += 1
        n += 1
    print(f"{path}: {n} dong, {len(rows[0]) if rows else 0} cot, vi pham: {bad}")
sys.exit(1 if bad else 0)
