Sprint 5 - Du lieu lich su doi soat va khung do luong ITT (DU LIEU TONG HOP)
Chay (thu muc nay): 
  python build_dataset.py 02_Test_Data_1000.csv data      (can file QA 02_Test_Data_1000.csv)
  python itt_analysis.py data out
  python itt_analysis.py --selftest
  python replay_check.py <thu_muc_backend> data out       (can backend/src va backend/schemas cua nhom)
  python build_xlsx.py data out/itt_results.json out/ITT_Metrics.xlsx
Ket qua mo tai khoan la gia lap theo mo hinh khai bao trong build_dataset.py, khong phai bang chung hieu qua that.
