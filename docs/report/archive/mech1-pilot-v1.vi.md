Bản lịch sử pilot 5 ms; không mô tả source hoặc kết quả hiện tại.

# Báo cáo phần 1 Cơ chế single thread

## Phạm vi và mục tiêu

Phần 1 hiện thực một service HTTP bất đồng bộ bằng Python asyncio và khảo sát ảnh hưởng của tải đến thời gian đáp ứng, thông lượng và sử dụng CPU. Mỗi request thực hiện một pha CPU liên tục, sau đó chờ I/O giả lập. Mục tiêu là tạo baseline một worker CPU để so sánh với kernel thread và virtual thread, trong khi giữ giao thức và phân phối công việc tương thích.

Các số đo dưới đây thuộc pilot phát triển. Chúng chứng minh khả năng chạy và mô tả hành vi của bản hiện thực trên máy thử; không thay thế validation mô hình BkiTevSim, không đại diện cho kết quả so sánh ba cơ chế và chưa phải cấu hình thí nghiệm do nhóm phê duyệt.

## Ký hiệu

| Ký hiệu | Định nghĩa | Đơn vị |
|---|---|---|
| λ | Cường độ đến được cấu hình ở client | request/s |
| S | Trung bình thời lượng CPU được yêu cầu | s/request |
| T | Thời lượng CPU lấy mẫu cho một request | s |
| D | Thời gian chờ I/O được yêu cầu | s |
| μ = 1/S | Tốc độ phục vụ CPU lý tưởng | request/s |
| ρ = λS | Mức sử dụng danh định của một worker | không thứ nguyên |
| R | Thời gian đáp ứng từ lúc client gửi đến khi nhận đủ phản hồi | s |
| X | Số phản hồi thành công hoàn tất trong cửa sổ đo chia độ dài cửa sổ | request/s |
| U | Δprocess CPU time / Δwall time | số lõi trung bình |
| CV | Độ lệch chuẩn mẫu chia trung bình mẫu | không thứ nguyên |

## Kiến trúc và thuật toán

```mermaid
flowchart LR
    C[Client open loop Poisson] --> H[HTTP accept và parse]
    subgraph P[Service một tiến trình một event loop]
        H --> Q[Hàng công việc sẵn sàng của event loop]
        Q --> B[CPU busy wait không await]
        B --> I[await asyncio.sleep]
        I --> Q
        Q --> J[Gửi JSON sau khi I/O hoàn tất]
    end
    J --> C
```

Mỗi connection có một coroutine xử lý tuần tự các request keep-alive. Nhiều connection có thể có request đang chờ đồng thời, nhưng chỉ một coroutine thực thi Python trên event loop tại một thời điểm. Pha CPU không chứa `await`, vì vậy chặn event loop cho đến khi hoàn tất. Trong pha I/O, coroutine nhường quyền, cho phép xử lý request khác. Đây là concurrency của chờ I/O, không phải parallelism CPU [1].

Với `cpu_ms > 0`, chương trình lấy mẫu từ phân phối mũ có trung bình bằng tham số, rồi busy-wait bằng đồng hồ `perf_counter`. Sau đó chờ D bằng `asyncio.sleep`. Trả HTTP 200 với `cpu_ms` và `io_ms`; tùy chọn `worker` dùng cho kiểm tra định danh native thread. `--seed` phục vụ tái lập chuỗi giả ngẫu nhiên trong cùng runtime; không chứng minh workload giống từng request giữa các ngôn ngữ [3].

Để tương thích mechanism 2, CPU phase dựa trên thời gian trôi qua. `perf_counter` đo cả thời gian thread bị OS tạm ngừng; `process_time` đo CPU time của tiến trình và được dùng riêng để tính U [2]. Vì vậy S yêu cầu không hoàn toàn bằng CPU demand thực khi máy bị tranh chấp tài nguyên. Không sửa riêng cơ chế 1 sang thread CPU clock vì điều đó thay đổi workload so với cơ chế 2.

Service không xuất `cpu_wait_ms=0`: phần chờ trước khi event loop chạy handler không quan sát được bằng timestamp đặt ngay đầu handler. Các thành viên phải thống nhất cách đo hàng đợi nếu muốn dùng chỉ số này xuyên ba cơ chế. Trường chẩn đoán mặc định tắt để giữ schema mặc định giống cơ chế 2.

## Giao diện và cấu hình

`GET /work?cpu_ms=S_ms&io_ms=D_ms` nhận số hữu hạn không âm; đầu vào thiếu, không hợp lệ hoặc lặp trả 400. `GET /health` trả 200 kèm runtime, PID, trạng thái GIL, một CPU worker, process CPU time và số công việc theo thread. Đường dẫn và phương thức không hỗ trợ trả 404 và 405. HTTP/1.1 hỗ trợ keep-alive. Service chỉ dành cho thí nghiệm GET; không hỗ trợ chunked request.

Port bắt buộc qua CLI hoặc môi trường. Host, backlog, file cấu hình, trường chẩn đoán và seed đều có thể cấu hình. Một tiến trình service không tạo thread pool, process pool hay worker; số worker CPU luôn bằng một. Lệnh chạy và thứ tự ưu tiên cấu hình được ghi trong README của service.

## Cơ sở lý thuyết

Xét baseline CPU-only lý tưởng: arrivals Poisson, thời gian phục vụ CPU độc lập phân phối mũ, một server, không giới hạn hàng đợi và ρ < 1. Cân bằng birth–death cho p(n+1) = ρp(n), cùng tổng xác suất bằng một cho p(n) = (1−ρ)ρ^n. Từ tổng chuỗi hình học suy ra L = ρ/(1−ρ). Áp dụng L = λR được:

\[
R_{CPU}=\frac{S}{1-\rho},\qquad
W_q=\frac{\lambda S^2}{1-\rho},\qquad X\approx\lambda.
\]

Giới hạn thông lượng CPU lý tưởng là 1/S. Với S = 0.005 s, μ = 200 req/s; λ = 40, 100, 160 tương ứng ρ = 0.2, 0.5, 0.8 và R_CPU = 6.25, 10, 25 ms. Đây là giá trị suy ra từ giả thiết, không phải số đo.

Mô hình M/M/1 chỉ là baseline: arrivals HTTP tới pha CPU có thể bị gom cụm vì event loop bận; parsing, serialization và socket handling cũng dùng cùng worker. Với I/O > 0, có thể dùng R_CPU + D như xấp xỉ đầu tiên của hệ có delay station. Nó không phải công thức chính xác cho service này: timer đã hết hạn vẫn có thể đợi busy-wait của request khác trước khi event loop gửi phản hồi. Hiện tượng này phải được giữ khi xây mô hình chi tiết hoặc giải thích sai lệch validation. Khi ρ ≥ 1, mô hình vô hạn không có phân bố dừng; không diễn giải trung bình của lần chạy hữu hạn như kỳ vọng dừng.

## Kiểm thử và xác minh cơ chế

Sáu kiểm thử đạt trên Windows Python 3.11 và Ubuntu WSL Python 3.10: validation; lấy mẫu và thứ tự CPU trước I/O; nhường event loop khi chờ I/O; HTTP keep-alive, routing và schema; định danh duy nhất của worker; từ chối framing âm. Các kiểm thử chỉ kiểm chứng các hành vi đã nêu, không phải chứng nhận đầy đủ chuẩn HTTP.

Kiểm tra bão hòa dùng client riêng với tám thread, CPU mean 5 ms, I/O = 0, thời gian 10 s. Đo CPU/wall và định danh worker bổ sung bằng chứng thực nghiệm cho cấu trúc single-thread của source. Kiểm tra I/O đồng thời dùng tám request CPU = 0 và I/O = 100 ms. Các kết quả được lưu nguyên trong `mechanism.json`.

## Thiết kế pilot

Runner sao chép source và bộ đo vào thư mục tạm trên filesystem Linux, lấy bộ đo nguyên từ `origin/loadgen`, ghi hash và commit để truy vết. Service và loadgen ở hai CPU logic riêng; loopback loại bớt biến động mạng ngoài. Cả hai kiểu tải dùng S = 5 ms; D = 0 và 20 ms. Mỗi kiểu có ba mức λ và ba lần lặp, tổng 18 lần; thứ tự đảo bằng seed 261. Warmup 2 s, cửa sổ đo 10 s, timeout 10 s, nghỉ 1 s giữa các lần, lấy mẫu CPU mỗi 0.5 s, không spin phía client.

Client tạo khoảng đến phân phối mũ với seed `26100 + λ + chỉ số lần lặp`, không chờ phản hồi request trước. Các seed đến được dùng lại giữa hai kiểu tải. CPU RNG của service đặt seed 261 một lần; không khởi động lại giữa các lần đo nên không khẳng định các lần có chuỗi CPU theo request giống nhau. Service bật `worker` trong pilot để kiểm tra; phép so sánh cuối cần cùng chính sách chẩn đoán ở cả ba cơ chế.

Mỗi request lưu scheduled, sent, done, status, error và response body. Chỉ request gắn nhãn measure được dùng cho latency. X đếm số request measure hoàn tất trong cửa sổ; các request drain sau cửa sổ vẫn có latency và trạng thái riêng. Các lần có lỗi phải được báo cáo; không âm thầm bỏ timeout khỏi kết luận hiệu năng.

Với ba trung bình theo lần chạy, khoảng tin cậy xấp xỉ 95% là m ± t(0.975,2)·s/√3, t = 4.30265273. Đơn vị thống kê là lần chạy, không phải từng request có tương quan hàng đợi. Ba lần ngắn cho ước lượng còn yếu; giả định độc lập và gần chuẩn của trung bình cần thí nghiệm dài hơn để đánh giá. CI của trung bình p99 giữa các lần không phải CI cho phân vị p99 của toàn bộ phân phối.

## Kết quả thực nghiệm

Môi trường đo: `Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.35`, Python `3.10.12`, CPU `	: 11th Gen Intel(R) Core(TM) i3-1115G4 @ 3.00GHz`, `MemTotal:        3859704 kB`. Timestamp UTC gốc ghi trong provenance; các lần chạy có metadata riêng. Affinity mask và thứ tự chạy ở `plan.json`.

Kiểm tra bão hòa hoàn thành 1904 request không lỗi, X = 189.91 req/s; CPU phase trung bình 5.094 ms và CV = 0.988; U = 0.997 lõi; X·S đo = 0.967. Đúng một native worker xử lý CPU. Lô tám request I/O hoàn tất sau 104.27 ms so với mốc tuần tự 800 ms. Kết quả phù hợp với baseline một worker và khả năng chồng lấp I/O trong cấu hình đã thử.

| Tải | λ req/s | R trung bình ± CI95% ms | Trung bình p99 ms | X req/s | Lỗi |
|---|---:|---:|---:|---:|---:|
| cpu | 40 | 9.88 ± 0.98 | 46.21 | 37.87 | 0 |
| cpu | 100 | 16.90 ± 5.41 | 81.95 | 99.20 | 0 |
| cpu | 160 | 69.29 ± 19.24 | 232.77 | 162.90 | 0 |
| mixed | 40 | 31.72 ± 3.31 | 63.86 | 37.77 | 0 |
| mixed | 100 | 41.67 ± 5.45 | 117.83 | 99.00 | 0 |
| mixed | 160 | 109.25 ± 97.19 | 333.38 | 160.37 | 0 |

CI95% của R được tính trên ba trung bình lần chạy. Cột p99 là trung bình ba phân vị từng lần, không phải p99 gộp. `aggregate.csv` giữ cả half-width CI của p99, X và lag để không làm mất thông tin bất định.

Tổng lỗi measure: 0. Lag p99 lớn nhất giữa các lần = 4.862 ms, so với S yêu cầu 5 ms. CV khoảng đến scheduled nằm trong [0.895, 1.033], actual send trong [0.899, 1.050]. Trung bình CPU loadgen cao nhất của một lần là 11.39%. Các số này phải được xem cùng từng dòng `summary.csv`; không áp dụng một ngưỡng pass/fail tùy tiện cho tất cả workload.

Khi đọc bảng, so sánh CPU-only với R lý tưởng 6.25, 10 và 25 ms ở ba mức tải để định lượng overhead và sai lệch. Với workload mixed, thời gian phản hồi chứa cả D và độ trễ callback sau timer, nên không quy mọi chênh lệch so với R_CPU + D cho lỗi mô phỏng. Pilot ngắn chỉ cho bằng chứng bước đầu; không dùng CI giữa các lần để che biến động trong từng lần chạy.


Lag p99 lớn nhất gần bằng S, nên pilot chưa đáp ứng yêu cầu lịch gửi chính xác so với thời gian phục vụ để dùng cho validation định lượng cuối cùng. Cần kiểm tra timer và thử cấu hình spin của bộ tạo tải hoặc máy đo ổn định hơn trước khi chốt số liệu. CPU-only tại λ = 160 có R khoảng 69.29 ms, cao hơn baseline 25 ms; dữ liệu này không xác nhận mô hình M/M/1 khớp service. Workload mixed tại cùng mức có CI rộng, cho thấy ba lần ngắn chưa đủ để kết luận về đuôi phân phối.

## Giới hạn và bàn giao

Pilot không chạy đồng thời cơ chế 2 hoặc 3; không suy ra thứ hạng các cơ chế. WSL chia sẻ CPU với host Windows; affinity chỉ tách CPU logic và chưa xác minh tách lõi vật lý. Warmup 2 s và 10 s đo là lựa chọn phát triển; phân vị đuôi, tải gần bão hòa và khoảng tin cậy cần thời gian dài hơn và nhiều lặp hơn trong thiết kế chính thức. Chưa khảo sát overload λ ≥ μ. `io_ms` là thời gian yêu cầu, không phải thời gian ngủ thực đo được; nên đo timer trên máy cuối và cân nhắc bổ sung trường thực đo chung.

Trước khi nộp: nhóm duyệt đặc tả service, workload và máy đo; chạy đủ ba cơ chế trên cùng ngân sách lõi và cấu hình client; ghi nhận timer, nhiệt độ/tải nền khi có thể; thực hiện verification và validation của các phần phụ trách tương ứng. Framework ZIP BkiTevSim là công cụ phần 5, không được sửa hay đưa vào runtime phần 1.

User manual: `services/mech1-single/README.vi.md`. Source, checker, kiểm thử, runner và script tổng hợp được bàn giao trên nhánh `mech1`. Raw CSV và metadata ở `data/raw/mech1-pilot/` theo quy tắc gitignore; `summary.csv`, `aggregate.csv`, `plan.json`, `mechanism.json` và `provenance.json` ở `data/processed/mech1-pilot/`. Cần chuyển raw data qua kênh chung của nhóm trước khi người khác tái phân tích; chưa có dữ liệu upload tự động.

## Tài liệu tham khảo

1. Python documentation, Developing with asyncio, Concurrency and Multithreading và Running Blocking Code. https://docs.python.org/3/library/asyncio-dev.html
2. Python documentation, time.perf_counter và time.process_time. https://docs.python.org/3/library/time.html
3. Python documentation, random.Random, seed và expovariate. https://docs.python.org/3/library/random.html
4. Repository của nhóm: `origin/mech2`, commit `16ef18b`, `server.py` và `check_mechanism.py`; bộ tạo tải và commit cụ thể ghi trong provenance. Các công thức baseline được suy ra trong mục Cơ sở lý thuyết, không dùng làm số đo thay thế.
