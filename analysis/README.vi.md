# Validation và phân tích (Phần 7)

**English:** [README.md](README.md)

Phần 7 kiểm tra **tính hợp lệ của mô hình** (*validation*: "build the right system"): đối chiếu kết quả mô phỏng BkiTevSim (Phần 5) với số đo thực trên máy chung của **từng** cơ chế, tính khoảng tin cậy Student-$t$ 95% theo các lần lặp và vẽ biểu đồ so sánh 3 cơ chế.

---

## 1. Cấu trúc thư mục

```text
analysis/
├── configs/
│   ├── analysis.json              # Cấu hình tham số hóa (mức tải, CI, ngưỡng lọc, tiêu chí validation)
│   └── calibrated_overrides.json  # Tham số hiệu chuẩn độc lập trước sweep (check_timer + check_mechanism)
├── stats_utils.py                 # Phân vị Student-t (t_ppf) thuần Python, CI trung bình,
│                                  # CI hiệu số paired-t (CRN) và Welch-Satterthwaite
├── ingest.py                      # Đọc dữ liệu thô Phần 4 hoặc summary CSV, sàng lọc chất lượng,
│                                  # kiểm tra warm-up, trích xuất calibration và tổng hợp CI
├── sim_bridge.py                  # Tạo --config khớp seed cho Phần 5 (CRN), gọi simulation/run_sim.py
├── validate.py                    # So sánh mô phỏng vs đo thực theo từng điểm tải + kết luận từng cơ chế
├── charts.py                      # Vẽ biểu đồ PNG bằng matplotlib (hỗ trợ bật SVG/PDF qua config)
├── run_analysis.py                # CLI tổng chạy toàn tuyến Phần 7
├── test_analysis.py               # Bộ unit test và integration test tự động (10 test)
├── requirements.txt               # matplotlib để xuất biểu đồ PNG (tính toán thống kê dùng stdlib)
├── README.md                      # Hướng dẫn tiếng Anh
└── README.vi.md                   # Hướng dẫn tiếng Việt (file này)
```

---

## 2. Yêu cầu môi trường

- **Python 3.10+** (thư viện chuẩn cho toàn bộ tính toán thống kê và bảng validation).
- **`matplotlib`** (`pip install -r analysis/requirements.txt`) để xuất biểu đồ `.png` ghép vào báo cáo.

---

## 3. Chạy kiểm thử và tái lập Phần 7

Từ thư mục gốc repository:

```bash
# Chạy bộ unit test tự động
python3 -m unittest analysis/test_analysis.py -v
```

### Cách A: Từ dữ liệu đo thô Phần 4 + tự chạy mô phỏng Phần 5 khớp seed (khuyên dùng)

```bash
# Mô hình chưa hiệu chuẩn (S = 10 ms danh định, overhead = 0, timer bias = 0)
python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --raw-dir data/raw --run-sim --sim-dir simulation \
  --out-dir data/processed/part7-validation

# Mô hình hiệu chuẩn độc lập (check_timer.py + check_mechanism.py)
python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --raw-dir data/raw --run-sim --sim-dir simulation \
  --sim-overrides analysis/configs/calibrated_overrides.json \
  --out-dir data/processed/part7-validation-calibrated
```

### Cách B: Từ các file summary CSV đã commit (không cần `data/raw/`)

```bash
python3 analysis/run_analysis.py \
  --config analysis/configs/analysis.json \
  --measured-csv data/processed/mech1_io0_summary.csv \
  --measured-csv data/processed/mech1_io40_summary.csv \
  --measured-csv data/processed/mech2_io0_summary.csv \
  --measured-csv data/processed/mech2_io40_summary.csv \
  --measured-csv data/processed/mech3_io0_summary.csv \
  --measured-csv data/processed/mech3_io40_summary.csv \
  --sim-csv data/processed/part7-validation-calibrated/sim_matched_summary.csv \
  --sim-overrides analysis/configs/calibrated_overrides.json \
  --out-dir data/processed/part7-repro
```

Bắt buộc có `--sim-overrides`: tham số này thêm độ trễ cố định không thuộc CPU của mô hình đã hiệu chỉnh (Calibrated A+B). Thiếu nó thì kết quả là của Calibrated A (cơ chế 3 đạt 9/12 thay vì 7/12). Kết quả được ghi vào thư mục riêng để không ghi đè kết quả chính thức trong `part7-validation-calibrated/`; so sánh hai thư mục để kiểm tra việc tái lập. File summary CSV không có đủ mọi trường của log thô, nên cột `runs_with_any_flags` trong `aggregate_measured.csv` (các cờ nhẹ) có thể khác; tỉ lệ đạt và `validation_comparison.csv` thì khớp. Cách A tái lập chính xác mọi file.

---

## 4. Kết quả đầu ra

Trong `--out-dir` (`data/processed/part7-validation/` và `data/processed/part7-validation-calibrated/`):

- `runs_measured.csv`: toàn bộ 126 lượt đo thực kèm $\rho$, chế độ (`stable` / `finite_transient_overload`), tỷ lệ lỗi và cờ chất lượng (không âm thầm loại bỏ lượt nào).
- `aggregate_measured.csv`: trung bình, độ lệch chuẩn và khoảng tin cậy Student-$t$ 95% theo `(mechanism, workload, rate)`.
- `matched_sim_config.json`: cấu hình Phần 5 khớp từng `arrival_seed` (Common Random Numbers).
- `validation_comparison.csv`, `validation_summary.json`, `validation_summary.md`: bảng đối chiếu từng điểm tải và kết luận validation theo từng cơ chế.
- `charts/`: 6 nhóm biểu đồ dạng `.png` ($\bar{R}/R_{p99}$, thông lượng $X$ & lỗi, lõi CPU $U_{\text{cpu}}$ vs $\lambda S$, đối chiếu mô phỏng vs đo thực, sai số tương đối vùng ổn định, và tác động I/O $D=0$ vs $D=40\text{ ms}$).

Dữ liệu và báo cáo đi kèm:
- `data/processed/mech{1,2,3}_{io0,io40}_summary.csv`: file tổng hợp của `loadgen/summarize.py` cho cả 126 lượt đo.
- `data/processed/bench_logs/`: log đo trước sweep (`check_timer.txt`, `mech{1,2,3}_check.txt`, `/health`) làm bằng chứng hiệu chuẩn độc lập.
- `docs/report/latex/sections/12-validation.tex`, `13-results.tex`, `14-conclusion.tex`, `15d-manual-analysis.tex`: các mục báo cáo của Phần 7.

---

## 5. Tóm tắt kết quả (126 lượt đo thực trên máy chung)

Đánh giá riêng trên các điểm ổn định ($\rho = \lambda S / c < 1$) với 3 ngưỡng kỹ thuật đồng thời $|\epsilon_{\bar{R}}| \le 15\%$, $|\epsilon_X| \le 10\%$, $|\epsilon_{U_{\text{cpu}}}| \le 15\%$ (`VALIDATED`: $\ge 75\%$; `PARTIAL`: $50\text{–}74\%$; `NOT_VALIDATED`: $< 50\%$):

| Cơ chế | Bộ tham số | Kết luận | Điểm ổn định đạt | TB $|\epsilon_{\bar{R}}|$ | TB $|\epsilon_X|$ | TB $|\epsilon_U|$ | Paired-$t$ $0 \in \text{CI}(\Delta\bar{R})$ |
|---|---|---|---:|---:|---:|---:|---:|
| Cơ chế 1 ($c=1$) | Chưa hiệu chuẩn | **PARTIAL** | 4/6 | 13.0% | 0.3% | 3.8% | 6/6 |
| Cơ chế 1 ($c=1$) | Hiệu chuẩn độc lập | **PARTIAL** | 4/6 | 12.3% | 0.2% | 3.2% | 6/6 |
| Cơ chế 2 ($c=4$) | Chưa hiệu chuẩn | **VALIDATED** | 11/12 | 6.3% | 0.0% | 4.6% | 4/12 |
| Cơ chế 2 ($c=4$) | Hiệu chuẩn độc lập | **VALIDATED** | 11/12 | 5.5% | 0.0% | 3.6% | 6/12 |
| Cơ chế 3 ($c=4$) | Chưa hiệu chuẩn | **PARTIAL** | 7/12 | 10.4% | 0.1% | 8.0% | 10/12 |
| Cơ chế 3 ($c=4$) | Hiệu chuẩn độc lập | **PARTIAL** | 8/12 | 6.9% | 0.1% | 6.0% | 12/12 |

Vì Cơ chế 1 và 3 đạt mức `PARTIAL` (`allow_simulation_conclusions = false`), mọi kết luận so sánh 3 cơ chế trong báo cáo đều dựa trực tiếp trên 126 lượt đo thực.
