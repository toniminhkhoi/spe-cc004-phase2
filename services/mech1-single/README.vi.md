# Cơ chế 1 Single thread

**English:** [README.md](README.md)

Phần 1 dùng Python 3.10+, một tiến trình và một event loop. CPU chạy trực tiếp trên luồng event loop; chờ I/O bằng `asyncio.sleep`. Không có CPU executor, worker pool hoặc process con trong service. [Hợp đồng nhóm](../../docs/design/service-spec.vi.md) là căn cứ API/workload; S, D, ma trận tải và máy đo trong các file ví dụ vẫn là cấu hình phát triển cần thống nhất khi đo chung.

## Chạy thủ công trên PowerShell

Tại thư mục gốc repository:

```powershell
python services/mech1-single/server.py --port 8081 --threads 1
```

Giữ terminal này mở. Terminal thứ hai:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8081/health'
Invoke-RestMethod 'http://127.0.0.1:8081/work?cpu_ms=10&io_ms=40'
```

Có thể chép `.env.example` thành `.env` cạnh `server.py`, rồi chạy `python services/mech1-single/server.py`. CLI ưu tiên hơn biến môi trường, biến môi trường ưu tiên hơn `.env`. Dừng bằng Ctrl+C. Service không cần package ngoài thư viện chuẩn.

| CLI | Môi trường | Ý nghĩa |
|---|---|---|
| `--port` | `PORT` | Bắt buộc, số nguyên 1..65535 |
| `--threads` | `THREADS` | Bắt buộc bằng 1; khác 1 bị từ chối |
| `--host` | `HOST` | Mặc định 127.0.0.1; dùng 0.0.0.0 nếu client ở máy khác |
| `--backlog` | `BACKLOG` | Số nguyên dương, mặc định 511; không phải sức chứa K job |
| `--seed` | `SEED` | Seed CPU RNG, mặc định ngẫu nhiên |
| `--extra-fields` | `EXTRA_FIELDS=1` | Chỉ dành cho kiểm tra riêng; benchmark chung phải tắt |
| `--no-extra-fields` | | Tắt chẩn đoán dù môi trường đang bật |
| `--env_file` | | Chọn file KEY=VALUE; mặc định `.env` cạnh server |

## Hành vi và hai đồng hồ

`GET /work?cpu_ms=S&io_ms=D` nhận hai số hữu hạn không âm. Service tự lấy mẫu T theo phân phối mũ trung bình S ms, busy-wait cho đủ T theo `time.thread_time()`, rồi chờ I/O cố định D ms và gửi JSON. S=0 không lấy mẫu mũ. CPU không có await nên chỉ một công việc CPU chạy tại một thời điểm; lúc chờ I/O coroutine nhường event loop.

Response mặc định đúng hai trường `cpu_ms`, `io_ms`. `cpu_ms` response là elapsed CPU-phase theo `perf_counter`, không phải CPU demand hoặc latency HTTP; nó có thể chứa thời gian OS tạm dừng luồng. Client vẫn đo R theo wall clock. Không đổi toàn bộ đồng hồ sang thread_time. `/health.cpu_work_stats` chứa các moments của target và thread CPU time đã tiêu thụ để hiệu chỉnh, không thêm trường vào `/work`.

Thiếu/sai/âm/NaN/vô cực hoặc lặp tham số công việc trả 400. Đường dẫn khác trả 404, phương thức khác trả 405. HTTP/1.1 có keep-alive; benchmark dùng GET không body. Không hỗ trợ chunked request. `cpu_wait_ms` không được tự điền 0 khi chưa đo được toàn bộ chờ event loop.

## Kiểm thử và kiểm tra riêng

```powershell
python -m unittest discover -s services/mech1-single -v
python services/mech1-single/check_mechanism.py --port 8081 --cpu_ms 10 --duration 10
python services/mech1-single/calibrate.py --port 8081 --cpu-ms 10 --io-ms 40 --samples 300 --io-samples 50 --out calibration.json
```

`--threads` chỉ dành cho server, không truyền cho checker/calibration client. Checker dùng nhiều thread ở tiến trình client riêng để tạo tải; service vẫn một luồng CPU. Kiểm thử tương thích đọc source tham chiếu `origin/cpu-time-busy-wait`, nên chạy `git fetch origin` trước. Đây là kiểm tra API, không đo tốc độ cơ chế 2 trên Python có GIL.

Calibration báo `cpu_service_ms` từ delta CPU-work moments và `cpu_phase_ms` từ wall time. I/O-only HTTP roundtrip chứa transport/scheduling, không phải thời gian sleep thuần. Cần chạy trên service không có client khác. Polling và clock accounting có thể làm CPU time vượt target; phải đọc mean/CV và hiệu chỉnh trên máy đo cuối.

## Chạy toàn tuyến trên Linux hoặc WSL

Chạy service và loadgen cùng phía Linux/WSL. Dừng service thủ công nếu nó đang giữ cổng dự định dùng. Chuẩn bị:

```bash
sudo apt install python3-aiohttp python3-psutil
# Hoặc dùng venv và pip install aiohttp psutil
git fetch origin
lscpu -e=CPU,CORE,SOCKET
```

Sửa `service_cpus` và `pin_cpus` theo topology máy. File ví dụ dùng 0 và 2 vì WSL máy thử báo chúng thuộc hai core khác nhau; không áp dụng máy móc cho mọi máy. Khi so ba cơ chế cần cùng ngân sách lõi, client trên core khác, runtime và cấu hình client được ghi lại.

Bắt đầu bằng cấu hình kiểm tra ngắn (8 lượt; không phải số đo cuối):

```bash
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/smoke.example.json --dry-run
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/smoke.example.json
```

Runner tự khởi động service, hiệu chỉnh, kiểm tra cơ chế/timer, chạy sweep chung và tổng hợp. `--dry-run` hiển thị cả lệnh client. `PORT`/`THREADS` được truyền cho server; client nhận host/port và tham số đo của riêng nó.

| Cấu hình | Mục đích | Thư mục processed |
|---|---|---|
| `configs/smoke.example.json` | Kiểm tra chức năng toàn tuyến: S=10, D=0/40, λ=10/20, 2 lặp, đo 2 s | `data/processed/mech1-smoke-v1/` |
| `configs/pilot.example.json` | Pilot dài hơn: λ=20/50/80/110, 3 lặp, đo 15 s | `data/processed/mech1-thread-cpu-v1/` |

Config lưu toàn bộ giá trị và lý do. λ=110 của baseline S=10 ms là ca quá tải hữu hạn danh định, không có kỳ vọng dừng M/M/1. Khi nhóm chốt thiết kế cuối, thay thông số qua JSON, không sửa logic service.

Runner lấy nguyên bộ tải từ commit đã resolve của `origin/loadgen`. Dùng `--loadgen-ref <commit>` để tái lập phiên bản, hoặc `--loadgen-dir <thư-mục>` để thử bản của phần 4. Runner giữ source thực thi trong filesystem tạm Linux, lưu snapshot/hash và không sao chép `.env` cá nhân. Cấu hình đầy đủ nằm trong plan/sweep JSON.

Output đã tồn tại thì runner dừng trước khi chạy: đổi cả `name` và `out_dir` trong bản config mới. Không xóa hoặc ghi đè bằng chứng cũ. Khi lỗi, đọc log được in trong thông báo và `status.json`. `state=complete` nghĩa là pipeline đo đã chạy xong, không phải validation đã thành công.

## Phân tích và đồ thị

Cài dependencies phân tích riêng, không cài vào service:

```bash
python3 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r services/mech1-single/requirements-analysis.txt
.venv-analysis/bin/python services/mech1-single/analyze_pilot.py data/processed/mech1-smoke-v1 --plot
```

Trên Windows dùng `.venv-analysis\Scripts\python.exe` thay cho `.venv-analysis/bin/python`. Có thể phân tích trên Windows nhưng số đo vẫn thu ở Linux. Với config pilot, thay đường dẫn đầu vào thành `data/processed/mech1-thread-cpu-v1`.

Analyzer kiểm tra manifest, giữ mọi lần chạy và tạo `run-quality.csv`, `aggregate.csv`, `quality.json`, `model-inputs.json` và `performance.png/pdf`. CI Student-t dùng đơn vị lần chạy. Khi một lần không có thành công, mean latency/CI tương ứng không được suy diễn: CSV dùng `nan`/ô CI trống và gắn cờ, không âm thầm bỏ lần đó. Đồ thị giữ CI thiếu như thiếu, không thay bằng số đo giả. CI của các p99 từng lần không phải CI cho p99 gộp.

## Kiểm thử tích hợp có thể chạy lại

Trong Linux có aiohttp, psutil, scipy; cài matplotlib nếu cần kiểm tra cả xuất hình:

```bash
MECH1_RUN_INTEGRATION=1 python3 -m unittest discover -s services/mech1-single -v
```

Bài tích hợp tạo tên output mới, chọn cổng rảnh và CPU không trùng, chạy runner thật qua 8 lượt rồi analyzer. Nó xác minh schema hai trường, một worker, CPU clock, raw hashes và từ chối ghi đè. Khi không bật biến môi trường, bài tích hợp được skip để bộ kiểm thử thường chạy nhanh. Đây là kiểm tra chức năng, không phải kiểm định chất lượng benchmark.

## Bàn giao theo vai trò

- Phần 2/3: hợp đồng CPU demand theo thread CPU clock, response elapsed, I/O cố định và schema mặc định. Java phải xác minh CPU clock hoạt động trên virtual thread.
- Phần 4: giữ schema CSV/metadata và thuật toán sweep chung; các giá trị JSON có thể đổi khi nhóm chốt máy đo.
- Phần 5: dùng `model-inputs.json`, calibration và hành vi callback event loop. Không lấy elapsed `cpu_ms` làm S khi có chờ CPU; không mặc định I/O cố định là M/M/∞.
- Phần 6/7: unit/integration test không thay verification sáu hàng đợi hoặc validation mô hình. Chỉ dùng số đo qua kiểm tra chất lượng và đúng clock/máy/workload.

Các gói `mech1-pilot`, `mech1-revised`, `mech1-contract-smoke` là lịch sử trước CPU-time workload; không trộn với dữ liệu mới. Raw nằm trong `data/raw/<name>/` và không commit; processed chứa kết quả nhỏ và manifest. Raw chưa được upload tới kênh chung. [Báo cáo phần 1](../../docs/report/mech1-report.vi.md) ghi rõ mức sẵn sàng bàn giao và giới hạn số liệu.
