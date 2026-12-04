# Dữ liệu

**English:** [README.md](README.md)

Toàn bộ số đo chính thức: 3 cơ chế × 2 workload ($D$ = 0 và 40 ms) × 7 mức tải × 3 lần lặp
= 126 lần chạy, trên máy Intel i7-13620H (xem báo cáo, Mục 9).

## raw/ (có commit)

Mỗi cơ chế và workload một thư mục, `raw/<mech>/io<D>/`; mỗi lần chạy có ba file do
`loadgen.py` ghi: `<mech>_io<D>_r<rate>_rep<k>_requests.csv`, `_cpu.csv` và `_meta.json`
(126 lần chạy × 3 file = 378 file, tổng khoảng 36 MB). Thu thập bằng
[loadgen/run_official_sweep.py](../loadgen/run_official_sweep.py).

## processed/ (có commit)

| Đường dẫn | Nội dung |
|---|---|
| `mech{1,2,3}_io{0,40}_summary.csv` | kết quả của `loadgen/summarize.py`, mỗi lần chạy một dòng (126 lần) |
| `bench_logs/` | hiệu chỉnh và bằng chứng: log `check_mechanism.py`, `check_timer.py`, ảnh chụp `/health`, log khởi động và log restart sau quá tải (`*_startup.log`, `*_events.log`), topology CPU, kiểm tra `--spin-ms`, lần đo khoảng trễ cố định, sáu file cấu hình sweep |
| `part7-validation/` | validation với mô hình chưa hiệu chỉnh, kèm biểu đồ |
| `part7-validation-calibrated/` | validation với mô hình đã hiệu chỉnh (chính thức), kèm biểu đồ |
| `verification/` | các lần chạy và kết quả kiểm tra của Phần 6 |
