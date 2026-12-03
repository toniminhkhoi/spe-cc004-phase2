# Cơ chế 3: Nhiều virtual thread (Phần 3)

**English:** [README.md](README.md)

Nền tảng: **Java 25 + Spring Boot 4.2 + Project Loom** (`spring.threads.virtual.enabled=true`).

| Tệp | Vai trò |
|---|---|
| `src/main/java/com/spe/mech3/Mech3Application.java` | Khởi động, đọc cấu hình CLI / env / `.env`, thiết lập số carrier thread (`THREADS`) |
| `src/main/java/com/spe/mech3/WorkController.java` | `GET /work`, `GET /health`, xử lý lỗi JSON (`400`/`404`/`405`) |
| `src/test/java/com/spe/mech3/WorkControllerTest.java` | Kiểm thử hợp đồng API & cấu hình |
| `check_mechanism.py` | Kiểm tra bão hòa vòng kín và xác nhận chạy trên virtual thread |

## Giao diện (giống mọi cơ chế)

| Request | Response |
|---|---|
| `GET /work?cpu_ms=<float>&io_ms=<float>` | `200 {"cpu_ms": <thời gian wall pha CPU qua System.nanoTime(), ms>, "io_ms": <io_ms>}` |
| thiếu hoặc sai `cpu_ms` / `io_ms` | `400 {"error": ...}` |
| `GET /health` | `200` + JSON: runtime, `virtual_threads_enabled`, `threads`, `process_cpu_s`, `wall_s` (`System.nanoTime()`), số request trên virtual thread, `cpu_work_stats` (số request và tổng của target đã lấy mẫu và của CPU time thực sự đã dùng, tính bằng ms; cùng tên trường với cơ chế 1 và 2) |

Khi bật `--extra_fields` / `EXTRA_FIELDS=1`, `/work` trả thêm `worker` (id của virtual thread) và `is_virtual`. **Mặc định tắt** trong các lần đo chung.

## Tham số

| Tham số | Truyền qua | Ý nghĩa |
|---|---|---|
| `--port` / `PORT` | CLI / env | Cổng HTTP (`1..65535`). Bắt buộc, không có mặc định |
| `--threads` / `THREADS` | CLI / env | `c`, số carrier thread của Loom (`jdk.virtualThreadScheduler.parallelism`). Bắt buộc, không có mặc định |
| `--host` / `HOST` | CLI / env | Địa chỉ bind, mặc định `127.0.0.1` |
| `--backlog` / `BACKLOG` | CLI / env | Hàng đợi lắng nghe TCP (`server.tomcat.accept-count`), mặc định `511` |
| `--extra_fields` / `EXTRA_FIELDS=1` | CLI / env | Bật các trường chẩn đoán trên `/work` (mặc định tắt) |
| `--seed` / `SEED` | CLI / env | Seed RNG tùy chọn cho lấy mẫu phân phối mũ phần CPU |
| `--env_file` | CLI | Đọc các dòng `KEY=VALUE` từ tệp này (mặc định: `.env` nếu có; mẫu: [.env.example](.env.example)) |

Thứ tự ưu tiên: tham số CLI > biến môi trường shell > tệp `.env`.

## Cài đặt

- **JDK**: Java 25 (đã kiểm thử trên OpenJDK `25.0.5.1`).
- **Công cụ build**: Maven Wrapper (`./mvnw`, đi kèm sẵn trong thư mục này; không cần cài `mvn` toàn cục).

Chạy kiểm thử tự động:
```bash
cd services/mech3-virtual
./mvnw test
```

## Chạy

```bash
cd services/mech3-virtual
./mvnw spring-boot:run -Dspring-boot.run.arguments="--port 8080 --threads 4"
# hoặc sao chép .env.example thành .env, điền PORT/THREADS rồi chạy:
./mvnw spring-boot:run
```

Ghim nhân CPU trên Linux (theo cấu hình `c = 4` nhân dùng chung):
```bash
taskset -c 0,2,4,6 ./mvnw spring-boot:run -Dspring-boot.run.arguments="--port 8080 --threads 4"
```

> **Dev cục bộ trên Windows:** dùng `mvnw.cmd` thay cho `./mvnw` (lưu ý `clock_gettime` chỉ có trên POSIX nên trên Windows sẽ fallback về `System.nanoTime()`; các lần đo chính thức cần chạy trên Linux/WSL2).

## Kiểm tra cơ chế (chạy trước khi đo)

```bash
python3 check_mechanism.py --port 8080 --cpu_ms 10 --duration 5 --warmup 2
```

Script chạy một pha khởi động JIT rồi thực hiện kiểm tra bão hòa vòng kín (`K = 2*C` client đồng thời, `io_ms = 0`), báo cáo thông lượng `X` so với `1/S` và `C/S`, số nhân CPU trung bình sử dụng, số request chạy trên virtual thread, và S kèm CV. S là CPU time thực sự đã dùng cho mỗi request, lấy từ `cpu_work_stats` trong `/health`. Trung bình của `cpu_ms` trong phản hồi chỉ in để tham khảo: đó là thời gian thực, nên lớn hơn S mỗi khi carrier phải chờ lõi (ví dụ nhiều carrier hơn số lõi).

### Kết quả kiểm tra mẫu (máy dev cục bộ, KHÔNG phải máy đo chính thức)

Java `25.0.5.1`, Spring Boot `4.2.0`, `THREADS = 4`, `cpu_ms = 10`, `io_ms = 0`, `K = 8`, `warmup = 2 s`, `duration = 5 s` (đo bằng script cũ, khi đó lấy trung bình `cpu_ms` làm S):

- `virtual_threads_enabled`: `True` (`1798` request trên virtual thread, `0` non-virtual)
- `mean server cpu_ms (S)`: `10.351 ms` (`CV = 0.981`, kỳ vọng `~ 1.0` với phân phối mũ)
- `throughput X`: `358.3 req/s` (`1/S = 96.6`, `C/S = 386.4`, tăng tốc `3.71x`)
- `avg cores used`: `4.14`

## Khởi động (warm-up)

Trình biên dịch JIT của JVM cần 1–2 giây đầu để tối ưu hóa các đoạn mã nóng. Cả `check_mechanism.py` (`--warmup 2`) và bộ tạo tải dùng chung của Phần 4 (`--warmup`) đều gắn nhãn và loại bỏ giai đoạn warm-up khỏi số liệu tổng hợp.

## Hiệu chỉnh phần CPU

Trong OpenJDK, `ThreadMXBean.getCurrentThreadCpuTime()` trả về `-1` trên virtual thread. Vì vậy `WorkController` đọc `clock_gettime(CLOCK_THREAD_CPUTIME_ID)` thông qua FFM API của Java 25 (`java.lang.foreign`, với `--enable-native-access=ALL-UNNAMED` cấu hình sẵn trong `pom.xml`) để busy-wait đo đúng thời gian CPU thực của carrier thread thay vì thời gian đồng hồ treo tường; đồng thời `System.nanoTime()` (tương đương `time.perf_counter()` trong Python) ghi nhận thời gian wall trả về ở `cpu_ms` và `/health` (`wall_s`), còn `check_mechanism.py` in kèm thời gian wall `perf_counter` bên cạnh thời gian CPU của tiến trình. Việc hiệu chỉnh kiểm tra CPU time trung bình thực sự đã dùng cho mỗi request (`cpu_work_stats`) khớp `S` và `CV ≈ 1.0`. Với 4 carrier trên 4 lõi, trung bình thời gian thực của `cpu_ms` gần bằng giá trị này (`10.351 ms`, `CV = 0.981` ở trên); với 8 carrier trên 4 lõi, trung bình thời gian thực là 18,7 ms trong khi CPU time đã dùng vẫn là 9,9 ms, nên chỉ giá trị CPU time mới là S.
