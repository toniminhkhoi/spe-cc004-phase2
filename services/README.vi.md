# Services

**English:** [README.md](README.md)

Cùng một service, viết bằng ba cơ chế. Hợp đồng đầy đủ ở
[docs/design/service-spec.vi.md](../docs/design/service-spec.vi.md); README của mỗi thư mục là
user manual của service đó.

| Mục | Giá trị |
|---|---|
| Request công việc | `GET /work?cpu_ms=<S>&io_ms=<D>`: pha CPU $T \sim$ Exp(trung bình S ms), busy-wait đến khi luồng đã dùng đủ T CPU time, rồi chờ D ms không giữ luồng CPU, rồi trả `{"cpu_ms": ..., "io_ms": ...}` |
| Health | `GET /health`: trạng thái cơ chế (số luồng, GIL hoặc virtual thread, đồng hồ CPU, `cpu_work_stats`) |
| Cấu hình | `PORT` và `THREADS` lấy từ biến môi trường hoặc `.env` (cơ chế 1 chỉ nhận `THREADS=1`) |
| Lỗi | 400 khi thiếu hoặc sai tham số, 404 / 405 với đường dẫn hoặc phương thức khác |

| Cơ chế | Thư mục | Kiểm tra cơ chế đã bật |
|---|---|---|
| 1 Single thread (Python asyncio) | [mech1-single](mech1-single) | `check_mechanism.py` |
| 2 Kernel thread (Python 3.14t, tắt GIL) | [mech2-kernel](mech2-kernel) | `check_mechanism.py` |
| 3 Virtual thread (Java 25, Loom) | [mech3-virtual](mech3-virtual) | `check_mechanism.py` |
