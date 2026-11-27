# Cơ chế 2: Nhiều kernel thread (Phần 2)

**English:** [README.md](README.md)

Nền tảng: **Python 3.14 bản free-threaded** (`python3.14t`, không có GIL, PEP 779). Chỉ dùng thư viện chuẩn.

| File | Vai trò |
|---|---|
| `server.py` | Service |
| `check_mechanism.py` | Kiểm tra cơ chế có chạy song song thật không (trạng thái GIL, số lõi dùng, thông lượng khi bão hòa) |

## Giao tiếp (giống mọi cơ chế)

| Request | Response |
|---|---|
| `GET /work?cpu_ms=<float>&io_ms=<float>` | `200 {"cpu_ms": <thời gian thực của phần CPU, ms>, "io_ms": <io_ms>}` |
| thiếu hoặc sai `cpu_ms` / `io_ms` | `400 {"error": ...}` |
| `GET /health` | `200` + JSON: trạng thái GIL, C, bước nhảy của `thread_time()`, CPU time của process, số request mỗi luồng, `cpu_work_stats` (dùng cho `check_mechanism.py`) |

### Phần CPU hoạt động thế nào

Mỗi request rút S ~ Exp(`cpu_ms`) rồi busy-wait cho tới khi **luồng của nó đã tiêu tốn đủ S ms CPU** (`time.thread_time()`). Nhờ vậy S là một lượng việc cố định (service demand). Nếu luồng bị hệ điều hành tạm dừng, nó vẫn làm tiếp cho tới khi thật sự làm đủ S ms việc. Nếu dừng theo đồng hồ thực (`perf_counter`), luồng bị tạm dừng sẽ "xong" sớm, và thông lượng có thể vượt giới hạn vật lý khi C > số lõi.

`cpu_ms` trả về là **thời gian thực** của phần CPU (`perf_counter`), giống cơ chế 1. Nó bằng S khi luồng không bị tạm dừng, và lớn hơn S khi luồng phải chờ lõi. Thời gian CPU thật sự đã dùng được cộng dồn trong `/health` → `cpu_work_stats` (cùng tên khóa với cơ chế 1: `count`, `target_ms_sum`, `target_ms_sq_sum`, `cpu_ms_sum`, `cpu_ms_sq_sum`).

**Chỉ đo trên Linux.** Trên Windows, `thread_time()` nhảy theo bước khoảng 15.6 ms, nên mọi busy-wait bị làm tròn lên một bước và S không còn là phân phối mũ. Service đo bước nhảy này lúc khởi động và in cảnh báo nếu nó từ 1 ms trở lên.

Khi chạy với `--extra_fields`, `/work` trả thêm `cpu_wait_ms` (thời gian chờ tới lượt có luồng CPU rảnh) và `worker` (native thread id). Đây là các trường đề xuất, **mặc định tắt** cho tới khi nhóm thống nhất.

## Tham số

| Tham số | Truyền qua | Ý nghĩa |
|---|---|---|
| `--port` / `PORT` | CLI / env | Cổng HTTP. Bắt buộc, không có mặc định |
| `--threads` / `THREADS` | CLI / env | C, số kernel thread xử lý CPU. Bắt buộc, không có mặc định |
| `--host` / `HOST` | CLI / env | Địa chỉ lắng nghe, mặc định `127.0.0.1`. Dùng `0.0.0.0` nếu bộ tạo tải chạy ở máy khác |
| `--backlog` / `BACKLOG` | CLI / env | Hàng chờ kết nối TCP, mặc định 511 (bằng mặc định của Node.js `http`, cơ chế 1) |
| `--extra_fields` / `EXTRA_FIELDS=1` | CLI / env | Xem ở trên |
| `--env_file` | CLI | Nạp các dòng `KEY=VALUE` từ file này. Mặc định dùng `.env` cạnh `server.py`, nếu có (mẫu: [.env.example](.env.example)) |
| `cpu_ms`, `io_ms` | query string | Thời gian CPU trung bình S và thời gian chờ I/O D_io, đơn vị ms |

## Cài đặt

Bản Python 3.14 free-threaded:

- **Windows:** `pymanager install 3.14t`, rồi chạy bằng `python3.14t`.
- **Linux / WSL:** `uv python install 3.14t`. Chạy bằng `uv run --python 3.14t python ...`, hoặc gọi đường dẫn do `uv python find 3.14t` in ra.

Kiểm tra bản vừa cài:
```bash
python3.14t -c "import sys; print(sys.version); print(sys._is_gil_enabled())"   # phải in False
```

## Chạy

```bash
python3.14t server.py --port <cổng> --threads <C>
# hoặc: copy .env.example thành .env (cạnh server.py), điền giá trị, rồi chỉ cần
python3.14t server.py
```
Thứ tự ưu tiên: tham số CLI, rồi biến đã đặt sẵn trong shell, rồi file `.env`. Không đặt `PYTHON_GIL` trong `.env` được, vì Python đọc biến này trước khi `server.py` chạy. Hãy đặt nó trong shell.

Khi khởi động, service in `sys._is_gil_enabled()` sau khi đã import xong mọi module. Kết quả phải là `False`. Nếu một C extension tự bật lại GIL, service sẽ in cảnh báo.

Ghim lõi (dùng cùng cách chia lõi cho cả 3 cơ chế):
```bash
# Linux: service chạy trên lõi 0..k-1, bộ tạo tải chạy trên các lõi còn lại
taskset -c 0-<k-1> python3.14t server.py --port <cổng> --threads <C>
```
Trên Windows, dùng `cmd /c start "mech2" /affinity <mặt nạ hex> python3.14t server.py ...` thay cho `taskset`. Máy có Hyper-Threading, nên CPU logic 2i và 2i+1 thường là cùng một lõi vật lý.

Đo bằng bộ tạo tải chung, ví dụ bộ tạo tải của demo:
```bash
node loadgen.js --lambda <λ> --duration <giây> --cpu_ms <S> --io_ms <D_io> --mechanism mech2_python --port <cổng> --out <csv>
```

## Kiểm tra cơ chế (làm trước khi đo)

```bash
python check_mechanism.py --port <cổng> --cpu_ms <S> --duration <giây> [--concurrency K] [--cores k]
```
Đây là phép thử bão hòa closed-loop: K luồng client (mặc định 2·C), `io_ms = 0`. Script in ra:
- S = thời gian CPU trung bình thật sự đã dùng cho mỗi request, hệ số biến thiên của nó (≈ 1 nếu là phân phối mũ), và `cpu_ms` trung bình theo thời gian thực;
- thông lượng X, so với các giới hạn 1/S, C/S và, nếu có `--cores`, min(C, số lõi)/S;
- số lõi trung bình process đã dùng, bằng (CPU time của process) / (thời gian thực);
- số kernel thread khác nhau đã xử lý request.

X không bao giờ được vượt min(C, số lõi)/S.

**Thí nghiệm đối chứng bật GIL**: chạy cùng code nhưng ép bật GIL. Khi không có GIL, X phải gần min(C, số lõi)/S. Khi có GIL, X phải tụt về khoảng 1/S và số lõi đã dùng về khoảng 1.
```bash
PYTHON_GIL=1 python3.14t server.py --port <cổng> --threads <C>          # Linux
```

### Lần kiểm tra mẫu (máy dev, KHÔNG phải máy đo chính thức)

Máy: WSL 2 Ubuntu 26.04 trên Windows 10, Xeon X5650 (6 lõi / 12 luồng, Hyper-Threading bật), Python 3.14 free-threaded cài qua uv. Service ghim bằng `taskset -c 0-3` (4 CPU ảo), client chạy trên CPU 4–11. `cpu_ms` = 10 và các giá trị C chỉ là giá trị thử, chưa phải giá trị nhóm chốt. Thời gian chạy 8 s, K = 2·C.

| | A: C = 4, GIL tắt | B: C = 8, GIL tắt | C: C = 4, GIL bật |
|---|---|---|---|
| `sys._is_gil_enabled()` | False | False | True |
| bước nhảy `thread_time()` | 0.0011 ms | 0.0011 ms | 0.0010 ms |
| S (CPU thật sự đã dùng), CV | 10.028 ms, 0.993 | 9.858 ms, 1.008 | 9.944 ms, 1.008 |
| `cpu_ms` trung bình (thời gian thực) | 10.279 ms | 19.936 ms | 20.716 ms |
| thông lượng X | 381.7 req/s | 388.2 req/s | 94.7 req/s |
| giới hạn min(C, số lõi)/S | 398.9 req/s | 405.8 req/s | 402.3 req/s |
| tăng tốc X/(1/S) | 3.83 | 3.83 | 0.94 |
| số lõi trung bình đã dùng | 3.99 | 3.99 | 1.02 |
| số kernel thread khác nhau | 4 | 8 | 4 |

- A: 4 luồng trên 4 lõi chạy song song. `cpu_ms` theo thời gian thực ≈ S vì luồng hầu như không bị tạm dừng.
- B: 8 luồng chia nhau 4 lõi. Mỗi luồng được khoảng nửa lõi, nên `cpu_ms` ≈ 2·S, và X dừng ở giới hạn của 4 lõi chứ không phải 8/S.
- C: khi bật GIL vẫn có 4 luồng của hệ điều hành, nhưng mỗi lúc chỉ một luồng được chạy code Python, nên X ≈ 1/S.

## Hiệu chỉnh phần CPU

Phần CPU được chuẩn hóa theo **thời gian CPU**: busy-wait trên `time.thread_time()` cho tới khi đã tiêu tốn đủ S ms CPU. Không có số vòng lặp nào cần chỉnh. Hiệu chỉnh ở đây là dùng `check_mechanism.py` trên máy đo để kiểm tra:
- bước nhảy của `thread_time()` nhỏ hơn 1 ms rất nhiều;
- thời gian CPU trung bình thật sự đã dùng khớp với `cpu_ms` yêu cầu;
- hệ số biến thiên của nó gần 1 (phân phối mũ).

Trong lần kiểm tra mẫu ở trên: dùng 10.028 ms CPU khi `cpu_ms=10`, CV = 0.993.

_(Điền kết quả hiệu chỉnh trên máy đo chính thức.)_
