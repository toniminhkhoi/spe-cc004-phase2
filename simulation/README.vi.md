# Mô-đun Mô phỏng Hàng đợi Sự kiện Rời rạc (Phần 5 - Simulation)

**English version:** [README.md](README.md)

Mô-đun này xây dựng bộ mô phỏng sự kiện rời rạc (Discrete-Event Simulation – DES) hoàn chỉnh dựa trên khung làm việc **BkiTevSim** môn học CO3007, vận hành thuần túy trên cơ chế Coroutine và Event Loop (`BkSysCoLogicalProcess`, `BkSysCoEventLoop`). 

Hệ thống phục vụ trực tiếp hai mục tiêu lớn của Đề tài Giai đoạn 2:
1. **Kiểm chứng mô hình (Verification - Phần 6):** Kiểm tra độ chính xác của công cụ mô phỏng đối chiếu với nghiệm giải tích của 6 mô hình lý thuyết hàng đợi đơn ($M/M/1$, $M/M/1/K$, $M/M/\infty$, $M/M/n/n$, $M/M/c$, $M/M/c/K$).
2. **Kiểm định thực nghiệm (Validation - Phần 7):** Mô phỏng chuỗi đáp ứng của 3 cơ chế bất đồng bộ thực tế (Single-thread event loop, Multi kernel thread, Multi virtual thread) theo các tham số đo đạc thu được từ Phần 1–4.

---

## 1. Cấu trúc thư mục

```text
simulation/
├── bkitevsim/                        # Thư viện gốc BkiTevSim (được giữ nguyên bản gốc)
│   ├── core/                         # logical_coProcess.py, event.py, simulation.py
│   ├── dispatchers/                  # Bộ điều phối tuần tự và phân tán
│   └── queues/                       # ladder_queue.py, priority_queue.py
├── configs/
│   ├── verify_6models.example.json   # 60 kịch bản (6 mô hình x 10 seed) kiểm chứng 6 mô hình lý thuyết (Phần 6)
│   └── validate_sweep.example.json   # Ma trận quét tải 63 lượt chạy cho 3 cơ chế (Phần 7)
├── co_engine.py                      # Lõi mô phỏng Coroutine: ModelConfig, 4 CoLP, Event Loop runner
├── run_sim.py                        # Trình thực thi dòng lệnh CLI hỗ trợ --config và --sweep
├── test_sim.py                       # Bộ kiểm thử 9 unit tests xác thực các bất biến hàng đợi
├── README.vi.md                      # Tài liệu kỹ thuật tiếng Việt (tài liệu này)
└── README.md                         # Tài liệu kỹ thuật tiếng Anh
```

---

## 2. Kiến trúc Hệ thống & Vòng lặp Sự kiện Coroutine

Hệ thống mô phỏng ánh xạ toàn bộ quy trình tiếp nhận và xử lý HTTP request thành mạng lưới 4 Tiến trình Logic Coroutine (`BkSysCoLogicalProcess`). Tất cả các mốc thời gian, độ trễ và hàng đợi đều vận hành trên trục **thời gian ảo (virtual time)**, hoàn toàn độc lập với thời gian vật lý của máy tính (wall-clock time).

```text
                      +-------------------+
                      |   ArrivalSource   |  (LP 0)
                      +-------------------+
                                |  REQ_ARRIVE (stage=1)
                                v
               +-------> +-------------------+ <-------+
               |         |     CpuServer     |         |
               |         +-------------------+         |
REQ_ARRIVE     |            |             |            |
(stage=2)      |   IO_START |             | REQ_DONE   |
               |            v             v            |
               |    +---------------+  +---------------+
               +--- |    IoDelay    |  |  MetricsSink  | (LP 3)
                    +---------------+  +---------------+
                         (LP 2)           ^
                                          | REQ_DROP / REQ_DONE
                                          +---------------------+
```

### 2.1. Phân công trách nhiệm 4 CoLP

* **`ArrivalSourceCoLP` (LP 0 - Trạm sinh tải mở):** Vận hành một coroutine tự nhường quyền bằng cú pháp `await self.wait_until(t_scheduled)`. Hỗ trợ sinh khoảng cách thời gian theo phân phối Poisson (mũ) hoặc tiền định (đều). Request được tự động đánh nhãn `phase = "warmup"` hoặc `"measure"`.
* **`CpuServerCoLP` (LP 1 - Trạm tính toán CPU):** Quản lý $c$ server CPU song song ($c = 1, 4, \dots$ hoặc $c = \infty$) kèm một hàng đợi FIFO không giới hạn (hoặc giới hạn sức chứa $K$). Tích phân diện tích bận $\int B(t)dt$ và độ dài hàng đợi $\int Q(t)dt$ chính xác trong cửa sổ đo $[T_{\text{warmup}}, T_{\text{warmup}} + T_{\text{duration}})$.
* **`IoDelayCoLP` (LP 2 - Trạm trễ I/O):** Đại diện cho pha `asyncio.sleep` hoặc `Thread.sleep` (vô hạn server $G/D/\infty$). Request hoàn tất I/O sau thời gian $D + \delta_{\text{timer}}$.
* **`MetricsSinkCoLP` (LP 3 - Trạm thu gom & Tổng hợp):** Tiếp nhận các request thành công, trễ quá hạn (timeout) hoặc bị tràn hàng đợi (dropped). Tính toán các chỉ số thống kê (Percentile, Mean, Throughput, Loss) tương thích với cấu trúc của `loadgen/summarize.py`.

### 2.2. Vòng đời sự kiện (`Event`)

1. **`REQ_ARRIVE` (LP 0 $\to$ LP 1, `stage = 1`):** Nếu hệ thống đầy ($K$ request đang phục vụ hoặc chờ), gửi ngay `REQ_DROP` sang LP 3. Nếu còn server CPU rảnh, chiếm 1 server và lên lịch `CPU_DONE`; ngược lại chèn vào đuôi hàng đợi CPU.
2. **`CPU_DONE` (LP 1 $\to$ LP 1):** Khi xong CPU pha 1: nếu cấu hình có $D > 0$, gửi `IO_START` sang LP 2; nếu $D = 0$, gửi `REQ_DONE` sang LP 3. Đồng thời, lấy request tiếp theo trong hàng đợi (nếu có) lên chạy.
3. **`IO_START` $\to$ `IO_DONE` (LP 2 $\to$ LP 2):** Giữ request trong trạm trễ. Khi hết thời gian I/O:
   * Nếu `post_io_returns_to_cpu = True`: Đổi `stage = 2` và gửi `REQ_ARRIVE` quay lại xếp hàng tại LP 1.
   * Nếu `post_io_returns_to_cpu = False`: Bỏ qua LP 1 và gửi thẳng `REQ_DONE` sang LP 3.
4. **`REQ_DONE` / `REQ_DROP` ($\to$ LP 3):** Ghi nhận trạng thái hoàn tất. Nếu độ trễ $R = t_{\text{done}} - t_{\text{arrive}} > T_{\text{timeout}}$, đánh dấu là `timeout`; ngược lại là `ok`.

---

## 3. Ánh xạ 3 Cơ chế Bất đồng bộ Thực tế

Căn cứ từ mã nguồn các web service thực nghiệm xây dựng ở Phần 1–3:

| Tham số mô phỏng | Cơ chế 1: Single-thread Event Loop | Cơ chế 2: Multi Kernel Thread | Cơ chế 3: Multi Virtual Thread |
| :--- | :---: | :---: | :---: |
| **Công nghệ thực tế** | Python `asyncio` (1 thread) | Python 3.14t (free-threaded, GIL tắt) | Java 25 Spring Boot + Loom |
| **Số server CPU (`servers_c`)** | `1` | `4` | `4` |
| **Trạm I/O (`io_dist`)** | `deterministic` ($G/D/\infty$) | `deterministic` ($G/D/\infty$) | `deterministic` ($G/D/\infty$) |
| **Quay lại CPU sau I/O (`post_io_returns_to_cpu`)** | `True` | `False` | `True` |
| **Giải thích cơ chế vận hành** | Pha CPU chạy trực tiếp trên event loop; callback sau `asyncio.sleep` phải quay lại cạnh tranh event loop với request mới. | Pha CPU được giao cho `ThreadPoolExecutor(max_workers=4)`; callback sau `sleep` do main event loop xử lý độc lập. | Virtual thread giải phóng carrier thread khi I/O; sau khi hết I/O phải re-mount lại một trong 4 carrier thread để hoàn tất. |

---

## 4. Các Lưu ý Kỹ thuật & Bản vá Thư viện

* **Khắc phục lỗi quay vòng chu kỳ của `LadderQueue`:** Trong `bkitevsim/queues/ladder_queue.py`, chỉ số bucket được tính qua phép chia dư `int(timestamp / bucket_width) % 1024`. Khi thời gian mô phỏng vượt quá $1024 \times \text{bucket\_width}$, các sự kiện ở tương lai bị xếp vào bucket của quá khứ, gây đảo lộn thứ tự nhân quả. Bản cấu hình đặt mặc định `bucket_width = 1e9` để ngăn chặn hoàn toàn lỗi quay vòng mà không can thiệp vào mã nguồn gốc.
* **Cơ chế Coroutine hợp tác tránh lỗi `wait_for`:** Tránh sử dụng hàm `wait_for(timeout)` của `logical_coProcess.py` do hàm này dùng thời gian thực và chứa lỗi biến chưa khai báo. `ArrivalSourceCoLP` sử dụng trực tiếp `await self.wait_until(t)` theo thời gian ảo, trong khi các LP xử lý áp dụng kiến trúc hướng sự kiện `handle_event()`.
* **Chốt tích phân thời gian cuối kỳ:** `BkSysCoEventLoop` không tự động gọi `lp.finalize()` khi cạn sự kiện. Hàm `run_co_simulation()` chủ động duyệt toàn bộ các LP để gọi `finalize()`, đảm bảo tính đúng diện tích sử dụng tài nguyên đến hết thời gian ảo quy định.
* **Cảnh báo kết thúc vô hại:** Dòng log `No events or timers left before end_time; stranded LPs: {}` phát sinh do điều kiện kiểm tra ngược nhánh rỗng trong `bkitevsim`. Dòng log này xuất hiện khi tất cả LP đã hoàn thành sạch sẽ và không ảnh hưởng đến độ chính xác dữ liệu.

---

## 5. Đặc tả Cấu hình JSON & Dữ liệu Đầu ra CSV

### 5.1. Tham số cấu hình chính (`ModelConfig`)

* `rate` ($\lambda$): Tốc độ đến trung bình của luồng request mở (req/s).
* `cpu_mean_s` ($S$): Thời gian phục vụ CPU trung bình của mỗi tác vụ (giây).
* `io_mean_s` ($D$): Thời gian chờ trễ I/O yêu cầu (giây).
* `servers_c` ($c$): Số lượng server CPU làm việc song song (`null` cho $\infty$ server).
* `system_capacity_k` ($K$): Sức chứa tối đa tại trạm CPU (`null` cho hàng đợi vô hạn).
* `warmup_s`, `duration_s`: Thời gian khởi động làm nóng và thời gian đo đạc chính thức (giây).
* `timeout_s`: Ngưỡng ngắt kết nối quá hạn (giây).
* `arrival_seed`, `service_seed`: Hạt giống ngẫu nhiên độc lập cho luồng đến và thời gian phục vụ.
* `post_io_returns_to_cpu`: Có yêu cầu xếp hàng CPU lượt hai sau pha I/O hay không (`boolean`).

### 5.2. Các trường dữ liệu trong CSV tổng kết

* **Nhận diện & Cấu hình:** `run`, `engine`, `model_label`, `mechanism`, `rate`, `servers_c`, `system_capacity_k`, `cpu_ms`, `io_ms`, `post_io_feedback`, `seed`, `service_seed`.
* **Số đếm & Thông lượng:** `sent`, `ok`, `failed`, `timeouts`, `dropped`, `drop_prob`, `throughput_rps`, `completed_rate_rps`.
* **Độ trễ phản hồi (trên các request `ok`):** `lat_mean`, `lat_p50`, `lat_p90`, `lat_p99`, `lat_max`.
* **Hàng đợi & Sử dụng tài nguyên:** `mean_Wq_cpu1`, `mean_Wq_post_io`, `mean_Lq`, `mean_L_cpu`, `rho`, `cpu_service` (chuẩn % trên tổng số lõi), `max_active_io`.
* **Kiểm định mô phỏng:** `gap_sched_mean`, `gap_sched_cv`, `events_processed`, `wall_time_s`.

---

## 6. Sổ tay Hướng dẫn Sử dụng (User Manual)

### 6.1. Yêu cầu môi trường

* Linux (Ubuntu 22.04 LTS / 24.04 LTS hoặc tương đương) / macOS.
* Python 3.10 trở lên (`python3 --version`).
* Chỉ sử dụng thư viện chuẩn tích hợp sẵn của Python, không yêu cầu cài đặt gói bổ sung qua `pip`.

### 6.2. Kiểm tra bộ Unit Test nội bộ

Chạy 9 bài kiểm thử đơn vị tự động từ thư mục gốc của repository:

```bash
python3 -m unittest simulation/test_sim.py -v
```

*Xác nhận kết quả đạt chuẩn:*
```text
Ran 9 tests in ...s
OK
```

### 6.3. Thực hiện kiểm chứng 6 mô hình lý thuyết (Phần 6 - Verification)

Thực thi 60 kịch bản đối chiếu giữa mô phỏng và công thức giải tích ($M/M/1$, $M/M/1/K$, $M/M/\infty$, $M/M/n/n$, $M/M/c$, $M/M/c/K$):

```bash
python3 simulation/run_sim.py \
  --config simulation/configs/verify_6models.example.json \
  --csv data/processed/sim_verify_6models.csv
```

Terminal sẽ hiển thị tiến độ từ `[1/60]` đến `[60/60]` và ghi nhận file kết quả tổng hợp tại đường dẫn được chỉ định.

### 6.4. Thực hiện quét ma trận tải xác thực 3 cơ chế (Phần 7 - Validation)

Thực hiện ma trận quét $7 \text{ mức tải} \times 3 \text{ lần lặp} \times 3 \text{ cơ chế} = 63 \text{ lượt chạy}$:

```bash
python3 simulation/run_sim.py \
  --sweep simulation/configs/validate_sweep.example.json \
  --csv data/processed/sim_validate_summary.csv
```

### 6.5. Tùy chọn xuất vết chi tiết từng Request (`--save-requests`)

Khi cần phân tích phân phối độ trễ chi tiết hoặc so khớp vết (trace-driven comparison) ở Phần 7, truyền thêm tùy chọn `--save-requests`:

```bash
python3 simulation/run_sim.py \
  --sweep simulation/configs/validate_sweep.example.json \
  --csv data/processed/sim_validate_summary.csv \
  --save-requests data/processed/sim_validate_requests/
```

Mỗi kịch bản mô phỏng sẽ xuất ra một file CSV riêng biệt (ví dụ `mech1_io40_r80_rep1_requests.csv`) chứa chi tiết thời điểm đến, thời gian chờ, thời gian chạy CPU và trạng thái kết thúc của từng request.