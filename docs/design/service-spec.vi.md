# Đặc tả service và bàn giao giữa các phần

**English:** [service-spec.md](service-spec.md)

Trạng thái: **hợp đồng service theo nội dung nhóm do chủ phần cung cấp**, tham chiếu `origin/mech2` commit `16ef18b` và `origin/mech1` commit `5bb8e4e`. Cơ chế 1/2 dùng Python, cơ chế 3 dùng Java. CPU, I/O, endpoint và JSON được giữ theo thông báo nhóm; giá trị S, D, λ, máy đo và thời lượng thí nghiệm vẫn là đề xuất, chưa coi là thông số nhóm đã duyệt. Không sửa source cơ chế 2 hoặc 3 trong nhánh phần 1.

File này nằm trên `main` để cả ba cơ chế và bộ tạo tải dùng chung. Xem [Quy trình sửa đặc tả](#quy-trình-sửa-đặc-tả).

## Phạm vi và căn cứ đề bài

PDF `hk261_BKsyspeEvsim.pdf`, mục 2.1 trang 2, yêu cầu sáu mô hình hàng đợi. Mục 5.1 trang 8–9 yêu cầu điều khiển sự kiện, nhân quả và thời gian mô phỏng; mục 6.2 trang 9 yêu cầu kiến trúc, sơ đồ lớp, workload, thí nghiệm, validation/evaluation và manual. Ba service HTTP là thiết kế của nhóm để thu dữ liệu thực nghiệm phục vụ validation; không thay thế bộ mô phỏng.

Mục tiêu: so sánh độ trễ, thông lượng và CPU khi cùng loại công việc chạy với ba cơ chế. Ranh giới phép đo HTTP gồm chờ client/OS/socket, hàng đợi thực thi, pha CPU, chờ I/O và gửi phản hồi. Runtime và HTTP overhead khác nhau giữa các ngôn ngữ là yếu tố gây nhiễu cần công bố; cùng API không bảo đảm chỉ có cơ chế khác nhau.

## Hợp đồng bắt buộc cho phép so sánh

| Thuộc tính | Hợp đồng service từ nhóm |
|---|---|
| Endpoint công việc | `GET /work?cpu_ms=<S_ms>&io_ms=<D_ms>` |
| Kiểm tra hoạt động | `GET /health` trả HTTP 200; JSON có thể khác theo runtime |
| HTTP | HTTP/1.1, keep-alive, GET không có request body |
| Đầu vào | Hai số hữu hạn không âm; tên và đơn vị giống nhau |
| CPU | Lấy mẫu T_ms ~ Exponential(mean=S_ms), busy-wait cho tới khi **luồng đã dùng đủ T_ms thời gian CPU** (Python `time.thread_time()`, Java cần xác minh CPU clock dùng được với virtual thread, xem lưu ý bên dưới). Không dừng theo thời gian thực: khi luồng bị hệ điều hành hoặc GIL tạm dừng, thời gian thực vẫn chạy nhưng việc chưa làm xong |
| CPU bằng 0 | Không lấy mẫu phân phối mũ |
| Thứ tự | CPU trước, chờ I/O sau, cuối cùng gửi JSON |
| I/O | Chờ không chiếm worker CPU, thời gian yêu cầu cố định D_ms |
| Response mặc định | `200 {"cpu_ms": <elapsed CPU-phase ms>, "io_ms": <requested D_ms>}` |
| Đầu vào thiếu/sai | HTTP 400 với trường `error`; không so sánh nguyên văn thông báo lỗi |
| Đường dẫn/phương thức khác | 404 / 405 |
| Cấu hình bắt buộc | `PORT`, `THREADS` qua môi trường hoặc `.env`; CLI tương đương vẫn hỗ trợ như cơ chế 2. Phần 1 bắt buộc `THREADS=1`, không tự dùng mặc định khi thiếu |
| Chẩn đoán | `worker` và `cpu_wait_ms` tắt trong phép đo chung; `/work` chỉ có hai trường đã thống nhất |

`cpu_ms` response là thời gian thực trôi qua của pha CPU, không phải CPU time thuần hay thời gian đáp ứng HTTP. Nếu luồng không bị tạm dừng thì nó bằng T; phần chênh cho biết luồng đã chờ lõi hoặc GIL bao lâu trong pha CPU. Phải dùng đơn vị và nghĩa này thống nhất để giữ workload đang có. Mẫu T có thể ngắn hơn/lớn hơn S. I/O chỉ mô phỏng bằng timer, chưa có thao tác DB, đĩa hoặc mạng ngoài thực sự.

`cpu_wait_ms` chưa là trường chung: mechanism 2 đo từ submit vào executor; mechanism 1 không quan sát toàn bộ chờ event loop bằng timestamp đầu handler. Thiếu trường phải được hiểu là chưa đo, không được tự điền 0. Phần 1 từ chối tham số lặp và framing không hợp lệ nghiêm hơn bản cơ chế 2; các request benchmark hợp lệ không bị ảnh hưởng. Kiểm thử tương thích chỉ kiểm tra đường công việc và schema cốt lõi, không chứng minh các HTTP stack tương đương hoàn toàn.

## Cấu hình workload do phần 1 đề xuất

| Tham số | Giá trị và lý do |
|---|---|
| S | 10 ms; tăng khoảng cách với jitter ms từng thấy ở pilot 5 ms |
| D | 0 ms để tách CPU; 40 ms để có ca chờ I/O lớn hơn S bốn lần |
| λ phần 1 | 20, 50, 80, 110 request/s; ρ danh định 0.2, 0.5, 0.8, 1.1 |
| Thời lượng phát triển | Warmup 3 s, đo 15 s, lặp 3; chưa chứng minh hội tụ ở gần bão hòa |
| Tải đến | Open-loop Poisson, dùng nguyên `loadgen.py`/`sweep.py` của phần 4 |
| Seed đến | `base_seed + i` theo thứ tự sweep gốc, cùng base_seed/rates/repetitions/shuffle cho ba cơ chế |
| Seed CPU | Có thể cấu hình nhưng không bảo đảm chuỗi giống giữa runtime; báo cả phân phối thực đo |
| λ ≥ 1/S | Đo quá tải hữu hạn của phần 1, không có CI trạng thái dừng M/M/1 |

Khi chốt máy có c lõi phục vụ CPU, đề nghị nhóm dùng cùng tập λ tuyệt đối bao phủ cả vùng gần 1/S và c/S để tránh chỉ làm bão hòa cơ chế 1. Không tự dùng tập λ riêng ở từng cơ chế rồi so trực tiếp các điểm khác tải. Chọn c theo số lõi vật lý cấp chung và workload, không theo số virtual thread được tạo. Phần 1 vẫn một worker dù được cấp nhiều lõi. Mọi lần chạy phải ghi affinity, topology, runtime, trạng thái GIL/carrier nếu áp dụng và nguồn cấu hình.

## Số luồng CPU c và dãy λ chung

c lấy theo code hiện có của từng cơ chế:

| Cơ chế | c | Nguồn |
|---|---|---|
| 1 Single thread | 1 | `THREADS=1` bắt buộc trong code phần 1 (`origin/mech1`) |
| 2 Kernel thread | 4 | `THREADS=4` trong `services/mech2-kernel/.env.example` và lần kiểm tra mẫu C = 4 (`origin/mech2`) |
| 3 Virtual thread | 4 carrier thread (đề xuất) | Chưa có code. Đề xuất bằng cơ chế 2 để hai cơ chế nhiều luồng có cùng ngân sách lõi |

Với S = 10 ms, điểm bão hòa danh định là 1/S = 100 req/s cho cơ chế 1 và c/S = 400 req/s cho cơ chế 2 và 3.

Dãy λ chung (đề xuất): lấy cùng các mức ρ phần 1 đã dùng (0.2, 0.5, 0.8, 1.1) cho cả hai mức năng lực, rồi gộp lại:

| Năng lực | λ (req/s) |
|---|---|
| 1/S = 100 | 20, 50, 80, 110 |
| c/S = 400 | 80, 200, 320, 440 |
| **Dãy chung** | **20, 50, 80, 110, 200, 320, 440** |

Cả ba cơ chế chạy đủ dãy này với cùng `base_seed`, `repetitions`, `shuffle`. Ở λ ≥ 200, cơ chế 1 quá tải nặng (ρ từ 2 đến 4.4): kết quả chỉ mô tả lần chạy hữu hạn, sẽ có nhiều timeout. Cần đặt `--timeout` và `ulimit -n` đủ lớn (xem `loadgen/MEASURING.vi.md`).

Nếu nhóm đổi c, S hoặc các mức ρ thì tính lại bảng này.

## Ánh xạ cho phần 5 mô phỏng

- Arrivals: lịch Poisson dự kiến và lịch gửi thực có thể khác nhau; kiểm tra jitter trước khi giả định arrivals Poisson đến server.
- CPU: một server không ngắt giữa request ở phần 1; c worker ở phần 2 nhưng thông lượng còn bị giới hạn bởi lõi và scheduling. Chưa mặc định worker count bằng effective capacity.
- I/O cố định là delay station xác định, có thể mô tả M/D/∞ nếu đầu vào đáp ứng giả thiết M; không phải M/M/∞. Một hệ ghép có arrivals nội bộ chưa chắc Poisson, nên tên Kendall ở từng trạm chỉ là giả thiết cần kiểm tra.
- Phần 1: CPU chặn event loop, nên callback trả response sau I/O cũng có thể đợi CPU của request khác. Mô hình chỉ cộng `R_CPU + D` có thể bỏ sót độ trễ này.
- TCP backlog là hàng kết nối chờ accept, không phải sức chứa K của hàng công việc. Cả ba service hiện chưa có giới hạn K job theo hợp đồng; các mô hình hữu hạn trong đề cần test riêng với admission/drop được định nghĩa rõ.
- Các mô hình sáu hàng đợi chuẩn được verification độc lập. Không ép service thực thành đủ sáu mô hình chỉ vì đề yêu cầu hiện thực chúng trong simulator.
- DES dùng timestamp/virtual time do dispatcher quản lý; không chèn busy-wait hoặc `asyncio.sleep` thực để tiến thời gian mô phỏng.

## Bàn giao theo vai trò

| Phần | Nhận từ phần 1 | Cần trả lại hoặc thống nhất |
|---|---|---|
| 2 Kernel thread | API, workload, metadata và quy tắc đo | Xác nhận clock, GIL-off, c và cùng cấu hình client; thay ví dụ `node loadgen.js` cũ bằng công cụ phần 4 khi tích hợp |
| 3 Virtual thread | Cùng endpoint, phân phối CPU/I/O và schema mặc định | Kiểm tra virtual thread thật và ngân sách carrier/lõi; không coi số virtual thread là số server CPU |
| 4 Tạo tải | Config sweep nguyên schema, PID, URL đủ query, worker tùy chọn | Chốt lịch đến, seed, keep-alive, timer, lag/CV và cách tính X; không gửi `/work` thiếu tham số |
| 5 Mô phỏng | Calibration CPU, D yêu cầu, per-request R và thông tin health/timer | Mô hình causal phản ánh event loop; mapping thời gian và đơn vị; dùng clock ảo |
| 6 Verification | Các giả thiết baseline CPU-only và phạm vi test service | Verification đủ sáu mô hình bằng công thức/trace; unit test HTTP không thay việc này |
| 7 Validation và phân tích | CSV gốc, metadata, summary, CI theo lần chạy, flags chất lượng | Kiểm tra hội tụ, điều kiện so sánh, timeouts, sai lệch mô phỏng và plots ba cơ chế |
| Ghép báo cáo | Phần 1 có sơ đồ, workload, kết quả và user manual | Ghép với Phase 1, class diagrams simulator, validation và tài liệu nhóm; không trình pilot như kết quả cuối |

## Đầu ra và kiểm tra chất lượng

CSV request/CPU và `_meta.json` giữ nguyên schema bộ đo phần 4. Mỗi gói phần 1 thêm `plan.json`, sweep JSON, calibration, bằng chứng một worker, hashes source, raw manifest, bảng từng lần, CI và cờ chất lượng. Mọi giá trị lý thuyết ghi riêng, không điền thay số đo. Lỗi và lần chạy không đạt giữ lại trong bảng, không âm thầm bỏ.

Ngưỡng sàng lọc lần chạy (lựa chọn kỹ thuật, không phải kiểm định thống kê có sẵn trong đề). ρ = λ·S/c là tải danh định tính từ λ dự kiến:

| Tải | `lag_p99` | \|CV_sent − CV_scheduled\| |
|---|---|---|
| ρ < 1 (chưa bão hòa) | ≤ 0.1·S | ≤ 0.1 |
| ρ ≥ 1 (quá tải) | ≤ 0.01·R_mean (đề xuất, chờ nhóm xác nhận) | ≤ 0.1 |

Vì sao hai quy tắc: khi quá tải, bộ tạo tải giữ hàng trăm kết nối mở (N = λ·R), xử lý dồn dập phản hồi làm vài lần gửi trễ 1–2 ms. So với S thì không đạt 0.1·S, nhưng so với thời gian phản hồi thì không đáng kể, không làm đổi kết quả. Đo trên máy đề xuất (cơ chế 2, c = 4, S = 10 ms, D = 40 ms, `--spin-ms 2`, 24/11/2026):

| λ | ρ | `lag_p99` | R_mean | lag / R |
|---|---|---|---|---|
| 320 | 0.8 | 0.15 ms | 62 ms | 0.2% |
| 440 | 1.1 | 1.59 ms | 1879 ms | 0.08% |

Không có `--spin-ms`, λ = 320 cho `lag_p99` 1.21 ms (không đạt 0.1·S) vì hôm đó bộ hẹn giờ WSL2 thô hơn. Dùng `"spin_ms": 2` trong config sweep chung và kiểm tra lại trên máy đo trước mỗi đợt. Ngay cả khi qua ngưỡng, vẫn cần kiểm tra actual offered rate, warmup, cỡ mẫu đuôi và các điều kiện validation khác. Các CI ở ca quá tải chỉ mô tả các lần chạy hữu hạn cùng thời lượng, không ước lượng kỳ vọng dừng.

## Máy đo chung

Máy thử của phần 1 chỉ báo hai lõi vật lý trong topology WSL. Nếu dành một lõi cho loadgen thì service chỉ còn một lõi, chưa phù hợp để chứng minh CPU parallelism với c>1. Phép so sánh cuối cần máy có ít nhất c+1 lõi vật lý.

Đề xuất đo **cả ba cơ chế trên cùng một máy**:

| Mục | Giá trị |
|---|---|
| CPU | AMD Ryzen 5 5600X, 6 lõi vật lý / 12 luồng (`lscpu`) |
| Hệ điều hành | WSL2 Ubuntu 24.04 trên Windows 11 |
| Bộ tạo tải | Đã chạy thử trên máy này: λ = 100, lag p99 0.11 ms, CV gửi thật = CV lịch = 0.96 |

Trong WSL trên máy này, CPU logic 2k và 2k+1 là cùng lõi vật lý k (`lscpu -e=CPU,CORE`). Chia lõi:

| Dùng cho | CPU logic | Lõi vật lý |
|---|---|---|
| Service (mọi cơ chế) | `taskset -c 0,2,4,6` | 0, 1, 2, 3 (4 lõi = c) |
| Để trống | 1, 3, 5, 7 | anh em SMT của lõi service, để luồng khác không chen vào lõi đó |
| Bộ tạo tải | `--pin-cpus 8,9,10,11` | 4, 5 |

Service bị giới hạn đúng 4 CPU nên năng lực tối đa là 4 lõi, khớp c = 4. Cơ chế 1 vẫn một worker dù được cấp 4 lõi.

Trước mỗi đợt đo, kiểm tra lại `lscpu -e=CPU,CORE` và ghi vào metadata; nếu cách đánh số khác thì đổi bảng trên.

## Quy trình sửa đặc tả

- File chính thức là `docs/design/service-spec.md` (tiếng Anh) và `service-spec.vi.md` (tiếng Việt) trên `main`. Sửa bản nào thì sửa luôn bản kia. Các nhánh cơ chế đọc từ đây, không giữ bản riêng.
- Muốn sửa: tạo nhánh, sửa, mở PR vào `main`, báo cả nhóm. Sửa một mục thường kéo theo cả ba service, bộ tạo tải và mô hình phần 5.
- Số liệu pilot của từng phần để trong `data/processed/` của nhánh phần đó, không trộn vào PR sửa đặc tả.

## Lưu ý CPU clock cho virtual thread

Theo tài liệu Java SE 25, ThreadMXBean.getCurrentThreadCpuTime() trả -1 khi gọi từ virtual thread. Source origin/mech3 hiện có nhánh native CLOCK_THREAD_CPUTIME_ID và fallback wall-clock; người làm cơ chế 3 cần xác nhận nhánh CPU clock thực chạy, không dùng fallback wall-clock cho phép so sánh CPU-demand. Không sửa source phần 3 từ nhánh phần 1.

Phần 1 cung cấp thêm cpu_work_stats qua /health để hiệu chỉnh CPU demand thật mà không thêm trường vào /work. cpu_ms trong response vẫn là elapsed CPU-phase ms, không dùng thay S khi luồng phải chờ CPU.

Sources: https://docs.python.org/3/library/time.html#time.thread_time ; https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html#getCurrentThreadCpuTime().
