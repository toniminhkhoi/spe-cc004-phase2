# SPE-CC-004, Phase 2 (CO3007)

**English:** [README.md](README.md)

Repository của nhóm SPE-CC-004, môn CO3007 Đánh giá hiệu năng hệ thống, học kỳ HK261.

> Giữ repository ở chế độ **Private**. Giấy phép BkiTevSim chỉ cho phép dùng cá nhân để học CO3007.

## 1. Hệ thống nhóm xây dựng

Một service HTTP bất đồng bộ chạy trên event loop, cài đặt bằng ba cơ chế đồng thời, đo bằng
bộ sinh tải vòng hở, mô hình hóa bằng BkiTevSim, kiểm chứng (verification) với các công thức
hàng đợi và kiểm định (validation) với số đo thật.

```
            tải Poisson vòng hở                          log thô               bảng tóm tắt
 loadgen.py ─────────────────────────► service ──────► data/raw/ ──summarize.py──► data/processed/
 (CPU 8-11)    GET /work?cpu_ms&io_ms  (CPU 0,2,4,6)   (126 lần đo)                  │
                                       mech1 / mech2 / mech3                         ▼
 simulation/ (mô hình hàng đợi BkiTevSim) ◄── cùng seed thời điểm đến ── analysis/run_analysis.py ──► bảng,
      ▲                                                                                        biểu đồ kiểm định
 verification/ (6 mô hình hàng đợi có công thức đóng)
```

### 1.1 Service (cùng một hợp đồng cho cả ba cơ chế)

Hợp đồng đầy đủ: [docs/design/service-spec.vi.md](docs/design/service-spec.vi.md).

| Mục | Giá trị |
|---|---|
| Request công việc | `GET /work?cpu_ms=<S>&io_ms=<D>`: rút thời gian CPU T ~ Exp(trung bình S), bận chờ đến khi luồng đã dùng T thời gian CPU, rồi chờ D ms mà không giữ luồng CPU, rồi trả `{"cpu_ms": ..., "io_ms": ...}` (`cpu_ms` là thời gian thực của pha CPU) |
| Health | `GET /health`: trạng thái cơ chế (số luồng, GIL hoặc virtual thread, đồng hồ CPU) và `cpu_work_stats` (số request, tổng thời gian CPU rút ra và đã dùng) |
| Cấu hình | `--port` / `PORT` và `--threads` / `THREADS` (bắt buộc), `--host`, `--backlog` (mặc định 511), `--extra_fields`; tham số dòng lệnh ưu tiên hơn biến môi trường, biến môi trường ưu tiên hơn file `.env` cạnh server |
| Lỗi | 400 khi thiếu hoặc sai tham số, 404 / 405 cho đường dẫn hoặc phương thức khác |

### 1.2 Các cơ chế

| Cơ chế | Cài đặt | Số server CPU c | Cách đo thời gian CPU | Thư mục |
|---|---|---|---|---|
| 1 Đơn luồng | Python asyncio, một event loop, không có executor | 1 | `time.thread_time()` | [services/mech1-single](services/mech1-single) |
| 2 Nhiều luồng nhân | Python 3.14t (tắt GIL), event loop + pool 4 luồng nhân | 4 | `time.thread_time()` | [services/mech2-kernel](services/mech2-kernel) |
| 3 Nhiều luồng ảo | Java 25, Spring Boot 4.2, Project Loom, 4 carrier thread | 4 | `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` qua FFM API | [services/mech3-virtual](services/mech3-virtual) |

Pha CPU dừng theo **thời gian CPU của luồng**, không theo thời gian thực, nên luồng bị chiếm
CPU vẫn làm đủ phần việc của nó. Mỗi thư mục có `check_mechanism.py` (kiểm tra bão hòa vòng
kín) để chứng minh cơ chế thật sự hoạt động: trạng thái GIL, số luồng nhân hoặc luồng ảo được
dùng, số core dùng, throughput so với 1/S và c/S.

### 1.3 Bộ sinh tải và đo (`loadgen/`)

| File | Vai trò |
|---|---|
| `loadgen.py` | Một mức tải: thời điểm đến Poisson theo lịch tuyệt đối (t_sched,i = t_sched,i-1 + G_i), vòng hở, `TCPConnector(limit=0)`, pha khởi động và pha đo, lấy mẫu CPU của service bằng psutil |
| `run_official_sweep.py` | Quy trình 126 lần đo chính thức: kế hoạch (mức tải, lần lặp) xáo trộn, seed = base_seed + i, ghim service bằng taskset, khởi động lại sau mỗi lần quá tải, khởi động JIT cho cơ chế 3 |
| `sweep.py` | Nhiều mức tải trên một service đang chạy (dùng khi phát triển) |
| `summarize.py` | Mỗi lần đo một dòng tóm tắt: R trung bình và các phân vị, X, P_fail, U_cpu, độ trễ gửi và CV khoảng cách đến |
| `check_timer.py` | Đo độ dài thật của `asyncio.sleep` trên máy |
| `dev_server.py` | Server thử cho các script, không phải service được đo |

Thiết lập chính thức: Intel Core i7-13620H, Windows 11 + WSL2 Ubuntu 24.04.2 LTS, service trên
CPU logic 0, 2, 4, 6, bộ sinh tải trên CPU 8-11; S = 10 ms, D = 0 và 40 ms,
λ = 20, 50, 80, 110, 200, 320, 440 req/s, 3 lần lặp, khởi động 3 s, cửa sổ đo 15 s, timeout 10 s,
base_seed 1000, `--spin-ms 2`. Chi tiết: mục 7 và 9 của báo cáo.

### 1.4 Mô phỏng (`simulation/`)

Mô hình sự kiện rời rạc trên BkiTevSim (`bkitevsim/`, bản gốc, không sửa) gồm bốn logical
process: nguồn đến, trạm CPU (c server, FIFO, có thể giới hạn K), trạm trễ I/O (vô hạn server,
trễ cố định D) và bộ thu số liệu. Sau khi chờ I/O, request quay lại trạm CPU ở cơ chế 1 và 3
(event loop hoặc carrier phải chạy tiếp nó) và đi thẳng ra ở cơ chế 2. File chính:
`co_engine.py` (engine), `run_sim.py` (dòng lệnh), `test_sim.py` (9 test).

### 1.5 Kiểm chứng (`verification/`)

Chạy bộ mô phỏng trên M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K và trên cấu trúc trạm CPU
+ trễ cố định, mỗi kịch bản 10 lần lặp, rồi so mỗi khoảng tin cậy Student-t 95% với công thức
đóng (`theory.py`). Kết quả: 127/129 phép so khoảng tin cậy và 49/49 phép kiểm tra chính xác
đạt (mục 11 của báo cáo).

### 1.6 Kiểm định và phân tích (`analysis/`)

`run_analysis.py` đọc các lần đo thô (`ingest.py`, gắn cờ chất lượng theo độ trễ gửi và ΔCV),
chạy mô phỏng với cùng seed thời điểm đến (`sim_bridge.py`), so mô phỏng với số đo ở các điểm
ổn định (`validate.py`) và vẽ biểu đồ (`charts.py`). Tỉ lệ đạt của mô hình đã hiệu chỉnh:
cơ chế 1 66,7%, cơ chế 2 91,7%, cơ chế 3 58,3% (mục 12 đến 14 của báo cáo).

## 2. Cấu trúc repository

```
.
├── docs/
│   ├── design/service-spec.md   hợp đồng service chung và máy đo
│   └── report/latex/            báo cáo Phase 2 (main.tex, mỗi mục một file trong sections/)
├── services/      mech1-single, mech2-kernel, mech3-virtual                    (Part 1, 2, 3)
├── loadgen/       bộ sinh tải, sweep chính thức, tóm tắt, MEASURING.md         (Part 4)
├── simulation/    mô hình hàng đợi BkiTevSim                                   (Part 5)
├── verification/  so công thức hàng đợi với bộ mô phỏng                        (Part 6)
├── analysis/      kiểm định với số đo, thống kê, biểu đồ                       (Part 7)
└── data/
    ├── raw/<mech>/io<D>/   126 lần đo × 3 file: _requests.csv, _cpu.csv, _meta.json
    └── processed/          mech{1,2,3}_io{0,40}_summary.csv, bench_logs/ (hiệu chỉnh,
                            cấu hình sweep, log khởi động và khởi động lại), verification/,
                            part7-validation/ (chưa hiệu chỉnh), part7-validation-calibrated/ (chính thức)
```

## 3. Hướng dẫn sử dụng

Mọi lệnh chạy từ thư mục gốc của repository. Phép đo phải chạy trên Linux hoặc WSL2 (trên
Windows, đồng hồ CPU của luồng và `asyncio.sleep` có độ phân giải khoảng 15,6 ms). Trong WSL2,
để bản clone ở thư mục home của Linux, không để dưới `/mnt/c`.

### 3.1 Yêu cầu

| Phần | Cần |
|---|---|
| Cơ chế 1, bộ sinh tải | Python 3.10+; `pip install -r loadgen/requirements.txt` (aiohttp, psutil) |
| Cơ chế 2 | Python 3.14t free-threaded (`uv python install 3.14t`); `python3.14t -c "import sys; print(sys._is_gil_enabled())"` phải in `False` |
| Cơ chế 3 | JDK 25; có sẵn Maven Wrapper (`./mvnw`, trên Windows là `mvnw.cmd`) |
| Mô phỏng, kiểm chứng | Python 3.10+, chỉ thư viện chuẩn |
| Biểu đồ phân tích | `pip install -r analysis/requirements.txt` (matplotlib) |
| Báo cáo | pdfLaTeX (MiKTeX hoặc TeX Live) |

### 3.2 Chạy và kiểm tra service

```bash
# cơ chế 1
taskset -c 0,2,4,6 python3 services/mech1-single/server.py --port 8081 --threads 1
# cơ chế 2
taskset -c 0,2,4,6 python3.14t services/mech2-kernel/server.py --port 8082 --threads 4
# cơ chế 3
(cd services/mech3-virtual && ./mvnw -q package -DskipTests)
taskset -c 0,2,4,6 java --enable-native-access=ALL-UNNAMED \
    -jar services/mech3-virtual/target/mech3-0.0.1-SNAPSHOT.jar --port 8083 --threads 4

curl "http://127.0.0.1:8081/work?cpu_ms=10&io_ms=40"
curl http://127.0.0.1:8081/health
taskset -c 8,9,10,11 python3 services/mech1-single/check_mechanism.py --port 8081 --cpu_ms 10 --duration 5
```

Chạy service sau lệnh `ulimit -n $(ulimit -Hn)` để khi quá tải không bị giới hạn bởi số file
descriptor. Với cơ chế 2, `PYTHON_GIL=1` cho lần chạy đối chứng có GIL. Tìm PID của service qua
`/health` (trường `pid`, cơ chế 1), `pgrep -f mech2-kernel/server.py` hoặc `pgrep -f "java.*mech3"`.

### 3.3 Đo

Một mức tải (để URL trong ngoặc kép):

```bash
python3 loadgen/loadgen.py --url "http://127.0.0.1:8082/work?cpu_ms=10&io_ms=40" \
    --rate 200 --duration 15 --warmup 3 --timeout 10 --seed 1000 --spin-ms 2 \
    --service-pid <PID> --cpu-interval 0.5 --pin-cpus 8,9,10,11 \
    --out-dir data/raw/test --tag mech2_io40_r200_rep1
python3 loadgen/summarize.py data/raw/test --csv data/raw/test/summary.csv
```

Sweep chính thức (tự khởi động, ghim và khởi động lại service):

```bash
python3 loadgen/run_official_sweep.py all --dry-run   # in kế hoạch đã xáo trộn và các điểm khởi động lại
python3 loadgen/run_official_sweep.py mech2           # hoặc mech1, mech3, all
```

Một lần đo dùng được khi `gap_sent_cv` gần `gap_sched_cv` và `lag_p99` nhỏ so với thời gian phục
vụ. Quy trình từng bước cho ba cơ chế: [loadgen/MEASURING.vi.md](loadgen/MEASURING.vi.md).

### 3.4 Mô phỏng và kiểm chứng

```bash
python3 -m unittest simulation/test_sim.py -v
python3 simulation/run_sim.py --sweep simulation/configs/validate_sweep.example.json \
    --csv data/processed/sim_validate_summary.csv

python3 -m unittest verification/test_theory.py -v
python3 verification/run_verify.py --config verification/configs/verify.json \
    --out data/processed/verification --jobs 8
```

### 3.5 Kiểm định

```bash
python3 -m unittest analysis/test_analysis.py -v
python3 analysis/run_analysis.py --config analysis/configs/analysis.json \
    --raw-dir data/raw --run-sim --sim-dir simulation \
    --sim-overrides analysis/configs/calibrated_overrides.json \
    --out-dir data/processed/part7-validation-calibrated
```

Bỏ `--sim-overrides` và dùng `--out-dir data/processed/part7-validation` thì lệnh trên cho kết
quả chưa hiệu chỉnh. Để kiểm tra lại kết quả chính thức mà không chạy mô phỏng, dùng output mô
phỏng đã commit và ghi ra thư mục riêng:

```bash
python3 analysis/run_analysis.py --config analysis/configs/analysis.json --raw-dir data/raw \
    --sim-csv data/processed/part7-validation-calibrated/sim_matched_summary.csv \
    --sim-overrides analysis/configs/calibrated_overrides.json \
    --out-dir data/processed/part7-repro
```

Output chính: `runs_measured.csv` (126 lần đo kèm cờ chất lượng), `aggregate_measured.csv`
(khoảng tin cậy 95%), `validation_comparison.csv`, `validation_summary.md`, `charts/`.

### 3.6 Các test khác

```bash
python3 -m unittest discover -s services/mech1-single -v
(cd services/mech3-virtual && ./mvnw test)
```

### 3.7 Biên dịch báo cáo

```bash
cd docs/report/latex
pdflatex main.tex && pdflatex main.tex     # chạy hai lần để điền tham chiếu
```

Dùng pdfLaTeX, không dùng XeLaTeX (tên tiếng Việt dùng bảng mã font T5).

## 4. Vị trí các mục bắt buộc

| Mục bắt buộc (mục 6.2 của đề) | Ở đâu |
|---|---|
| Sơ đồ kiến trúc và sơ đồ lớp | mục 8 của báo cáo |
| Mô tả workload | mục 7 của báo cáo |
| Mô tả thí nghiệm | mục 9 của báo cáo |
| Kiểm chứng | mục 11 của báo cáo |
| Kiểm định và đánh giá | mục 12 đến 14 của báo cáo |
| Hướng dẫn sử dụng | mục 15 của báo cáo và mục 3 của README này |

## 5. Thành viên

| STT | Thành viên | MSSV | Phần |
|---|---|---|---|
| 1 | Nguyễn Tuấn Ngọc | 2352815 | Thiết kế Phase 1; soát cuối Phase 2 |
| 2 | Nguyễn Lê Khải Tú | 2453384 | Thiết kế Phase 1; soát cuối Phase 2 |
| 3 | Bế Nguyễn Đăng Khoa | 2352548 | Part 2: cơ chế 2 |
| 4 | Huỳnh Vỹ Quốc | 2353025 | Part 1: cơ chế 1 |
| 5 | Phạm Lê Minh Khôi | 2352622 | Part 4: bộ sinh tải và đo |
| 6 | Trịnh Võ Minh Tuấn | 2453370 | Part 3: cơ chế 3 |
| 7 | Nguyễn Tuấn Kiệt | 2352652 | Part 6: kiểm chứng |
| 8 | Trần Anh Quân | 2353014 | Part 7: kiểm định và phân tích |
| 9 | Trần Đức Phú | 2452971 | Part 5: mô hình mô phỏng |
