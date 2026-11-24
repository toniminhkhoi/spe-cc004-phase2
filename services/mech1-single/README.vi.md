# Cơ chế 1 Single thread

**English:** [README.md](README.md)

Service Python 3.10+ dùng thư viện chuẩn, một tiến trình và một event loop trên main thread. CPU chạy inline; chờ I/O bằng `asyncio.sleep`. Không có CPU executor, worker pool hoặc subprocess trong service. Hợp đồng tham chiếu từ `origin/mech2` commit `16ef18b`; [đặc tả và bàn giao](../../docs/design/service-spec.md) ghi rõ phần tương thích và đề xuất chưa được nhóm chốt.

## Chạy service

```bash
python3 services/mech1-single/server.py --port 8081 --threads 1
curl 'http://127.0.0.1:8081/work?cpu_ms=10&io_ms=40'
curl 'http://127.0.0.1:8081/health'
```

`cpu_ms` đầu vào là trung bình phân phối mũ theo ms. Service lấy mẫu rồi busy-wait theo `perf_counter`, tiếp đó chờ cố định `io_ms`. Response mặc định gồm `cpu_ms` elapsed của pha CPU và `io_ms` yêu cầu. CPU elapsed có thể chứa thời gian OS tạm ngừng thread; không phải CPU time thuần hoặc latency HTTP. Sleep không bảo đảm callback hoàn tất đúng sau D khi event loop đang bận CPU.

| CLI | Môi trường | Ý nghĩa |
|---|---|---|
| `--port` | `PORT` | Bắt buộc, 1..65535 |
| `--threads` | `THREADS` | Bắt buộc bằng 1; khác 1 bị từ chối để giữ đúng single thread |
| `--host` | `HOST` | Mặc định 127.0.0.1 |
| `--backlog` | `BACKLOG` | Dương, mặc định 511; backlog kết nối, không phải K job |
| `--extra-fields` hoặc `--extra_fields` | `EXTRA_FIELDS=1` | Thêm native `worker` vào JSON; mặc định tắt |
| `--no-extra-fields` | | Tắt chẩn đoán kể cả môi trường đang bật |
| `--seed` | `SEED` | Seed lấy mẫu CPU; mặc định ngẫu nhiên |
| `--env_file` | | Đọc file KEY=VALUE; mặc định `.env` cạnh server nếu có |

CLI ưu tiên hơn môi trường, môi trường ưu tiên hơn file `.env`. Có [.env.example](.env.example). Seed CPU chỉ tái lập chuỗi trong cùng cơ chế và thứ tự request; không chứng minh common random numbers giữa runtime khác nhau. HTTP/1.1 có keep-alive, GET không body là giao thức benchmark. Đầu vào thiếu, âm, NaN, vô cực hoặc lặp trả 400; endpoint khác 404, phương thức khác 405. Không hỗ trợ chunked request. `--extra-fields` không xuất `cpu_wait_ms`: handler không đo được toàn bộ chờ event loop trước khi nó chạy.

## Kiểm thử và kiểm tra cơ chế

```bash
python3 -m unittest discover -s services/mech1-single -v
python3 services/mech1-single/check_mechanism.py --port 8081 --cpu_ms 10 --duration 10 --out mechanism.json
python3 services/mech1-single/calibrate.py --port 8081 --cpu-ms 10 --io-ms 40 --samples 300 --io-samples 50 --out calibration.json
```

Kiểm thử tương thích cần `origin/mech2` có sẵn sau `git fetch origin`. Nó chạy CPU work nhỏ trên Python thông thường chỉ để so status/schema, không đo parallelism của cơ chế 2. Checker là tiến trình client riêng có nhiều thread; không làm service đa luồng. Bằng chứng gồm native worker duy nhất, CPU/wall xấp xỉ một lõi khi bão hòa và lô I/O có thời gian gần một lần sleep thay vì cộng tuần tự. Calibration dùng request tuần tự ít tải: mean/CV của CPU phase và I/O-only HTTP roundtrip; roundtrip chứa overhead, không được gọi là thời gian sleep thuần.

## Chạy thí nghiệm có cấu hình

Service không cần package ngoài. Bộ đo chung cần aiohttp/psutil. Trong Ubuntu có thể cài `sudo apt install python3-aiohttp python3-psutil`, hoặc dùng venv và `pip install aiohttp psutil`.

```bash
git fetch origin
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/pilot.example.json --dry-run
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/pilot.example.json
```

Đo trên Linux/WSL; source thực thi được sao chép vào thư mục tạm Linux. Runner lấy nguyên `loadgen.py`, `sweep.py`, `summarize.py`, `check_timer.py` từ một commit đã resolve của `origin/loadgen`. Dùng `--loadgen-ref <commit-or-ref>` để chọn phiên bản, hoặc `--loadgen-dir <working-tree-loadgen-folder>` để thử bản của người làm phần 4; hashes công cụ được lưu trong cả hai trường hợp. Runner không fetch/merge tự động.

Config ví dụ: S=10 ms, D=0/40 ms, λ=20/50/80/110, warmup 3 s, đo 15 s, lặp 3, spin 3 ms và pause 2 s. Đây là đề xuất phát triển do người làm phần 1 chọn có lý do trong đặc tả, chưa là thiết kế nhóm đã duyệt. λ=110 là transient overload danh định, không có kết quả dừng của M/M/1. Các con số đều sửa qua JSON; script không chứa ma trận workload cố định.

Phải sửa `service_cpus` và `pin_cpus` theo `lscpu -e=CPU,CORE,SOCKET`. Máy thử báo CPU 0/1 cùng core 0 và CPU 2/3 cùng core 1; config chọn 0 và 2. Runner từ chối mask trùng hoặc CPU không sẵn có. Topology WSL là thông tin guest, không xác nhận mọi nhiễu từ Windows đã được loại bỏ. Khi so ba cơ chế, cấp cùng ngân sách lõi và đặt bộ tạo tải trên lõi khác; không lấy kết quả một lõi của phần 1 so tùy ý với máy khác.

Runner nâng giới hạn file descriptor, hiệu chỉnh CPU, kiểm tra cơ chế, kiểm tra timer, rồi khởi động mới service cho từng D với cùng seed. Không khởi động lại giữa các mức λ; dùng nguyên thứ tự/seed sweep phần 4. Đầu ra đã tồn tại thì dừng; sửa `name` và `out_dir` trong config để tạo thí nghiệm mới, không xóa dữ liệu cũ. Logs lưu cả khi thất bại. `status.json` chỉ báo hoàn tất thực thi, không tự đánh dấu validation thành công.

## Phân tích và đồ thị

```bash
python -m venv .venv-analysis
# Windows: .venv-analysis\Scripts\python -m pip install -r services/mech1-single/requirements-analysis.txt
# Linux: .venv-analysis/bin/python -m pip install -r services/mech1-single/requirements-analysis.txt
python services/mech1-single/analyze_pilot.py data/processed/mech1-contract-v1 --plot
```

Lệnh cuối phải dùng Python của venv đã cài dependencies; ví dụ Windows `.venv-analysis\Scripts\python ...`, Linux `.venv-analysis/bin/python ...`. Có thể phân tích trên Windows; số đo vẫn thu ở Linux. Analyzer đọc workload từ metadata, kiểm tra raw manifest, giữ mọi lần chạy, tính Student-t CI với n thực tế và tạo `run-quality.csv`, `aggregate.csv`, `quality.json`, `performance.png/pdf`. Cột latency tính trên request thành công; nếu có timeout phải đọc tỷ lệ lỗi cùng latency để tránh thiên lệch. CI p99 giữa các lần không phải CI phân vị gộp. Dependency/version của bước phân tích được ghi riêng.

## Bàn giao

- [Báo cáo phần 1](../../docs/report/mech1-report.vi.md) chứa kiến trúc, sơ đồ lớp/kiểu, lý thuyết, phương pháp và trạng thái số liệu.
- `data/raw/mech1-revised/`: CSV/metadata/log/snapshot source; không commit.
- `data/processed/mech1-revised/`: cấu hình, calibration, provenance, summary, chất lượng, CI, đồ thị và hashes; có thể commit.
- `mech1-pilot` là pilot cũ 5 ms, giữ làm lịch sử, không trộn với số liệu mới.
- Người làm phần 5 dùng tham số/phân phối đã đo, phần 6 verify sáu hàng đợi chuẩn, phần 7 validate mô hình với raw data. Unit test của service không thay verification/validation simulator.

Raw data chưa được upload tới kênh chung của nhóm. Không có merge/push nhánh khác trong quy trình này.

## Hợp đồng nhóm đang áp dụng

Nhóm đã cung cấp API, CPU mũ busy-wait và I/O cố định; phần 1 bắt buộc PORT/THREADS, với THREADS=1. Cấu hình đo mới `mech1-contract-v1` tắt extra_fields. `worker` chỉ dành cho kiểm tra riêng khi bật chủ động, không dùng trong benchmark chung. Các số S=10, D=40 và ma trận tải vẫn là đề xuất. Gói `mech1-revised` là số đo trước thông báo nhóm, có diagnostics bật và source khác bản hiện tại; không dùng như bằng chứng của schema hai trường đã chốt.
