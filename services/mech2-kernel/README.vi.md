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
| `GET /work?cpu_ms=<float>&io_ms=<float>` | `200 {"cpu_ms": <thời gian CPU đo trong luồng CPU, ms>, "io_ms": <io_ms>}` |
| thiếu hoặc sai `cpu_ms` / `io_ms` | `400 {"error": ...}` |
| `GET /health` | `200` + JSON: trạng thái GIL, C, CPU time của process, số request mỗi luồng (dùng cho `check_mechanism.py`) |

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
python check_mechanism.py --port <cổng> --cpu_ms <S> --duration <giây> [--concurrency K]
```
Đây là phép thử bão hòa closed-loop: K luồng client (mặc định 2·C), `io_ms = 0`. Script in ra:
- thông lượng X, so với hai giới hạn 1/S và C/S;
- số lõi trung bình process đã dùng, bằng (CPU time của process) / (thời gian thực);
- số kernel thread khác nhau đã xử lý request.

**Thí nghiệm đối chứng bật GIL**: chạy cùng code nhưng ép bật GIL. Khi không có GIL, X phải gần C/S và số lõi gần C (khi C ≤ số lõi được cấp). Khi có GIL, cả hai phải tụt về khoảng 1/S và 1 lõi.
```bash
PYTHON_GIL=1 python3.14t server.py --port <cổng> --threads <C>          # Linux
$env:PYTHON_GIL=1; python3.14t server.py --port <cổng> --threads <C>    # PowerShell
```

### Lần kiểm tra mẫu (máy dev, KHÔNG phải máy đo chính thức)

Máy: Windows 10, Xeon X5650 (6 lõi / 12 luồng), Python 3.14.10 free-threaded, không ghim lõi. C = 4 và `cpu_ms` = 5 chỉ là giá trị thử, chưa phải giá trị nhóm chốt. Thời gian chạy 5 s, K = 8.

| | GIL tắt | GIL bật (`PYTHON_GIL=1`) |
|---|---|---|
| `sys._is_gil_enabled()` | False | True |
| `cpu_ms` trung bình đo ở server | 5.002 ms | 4.796 ms |
| thông lượng X | 767.3 req/s | 193.0 req/s |
| giới hạn 1/S, C/S | 199.9, 799.7 req/s | 208.5, 833.9 req/s |
| tăng tốc X/(1/S) | 3.84 | 0.93 |
| số lõi trung bình đã dùng | 4.26 | 1.00 |
| số kernel thread khác nhau | 4 | 4 |

Khi bật GIL vẫn có 4 luồng của hệ điều hành, nhưng mỗi lúc chỉ một luồng được chạy code Python.

**Lưu ý cho thí nghiệm đối chứng:** `cpu_ms` là thời gian thực đo trong luồng CPU. Khi bật GIL, nó tính cả thời gian luồng phải chờ giành GIL. Trong một lần thử bật GIL với `cpu_ms=10`, `cpu_ms` trung bình đo được là 10.92 ms. Vì vậy khi bật GIL, `cpu_ms` không còn là thời gian phục vụ "sạch".

## Hiệu chỉnh phần CPU

Phần CPU được chuẩn hóa theo **thời gian**: busy-wait trên `time.perf_counter()` cho đến khi đủ S ms. Không có số vòng lặp nào cần chỉnh. Vì vậy hiệu chỉnh ở đây là kiểm tra hai điều: `cpu_ms` trung bình server báo về có khớp `cpu_ms` yêu cầu không, và hệ số biến thiên của nó có gần 1 không (phân phối mũ). `check_mechanism.py` in ra giá trị trung bình. Trong lần kiểm tra mẫu ở trên, nó là 5.002 ms khi `cpu_ms=5`.

_(Điền kết quả hiệu chỉnh trên máy đo chính thức.)_
