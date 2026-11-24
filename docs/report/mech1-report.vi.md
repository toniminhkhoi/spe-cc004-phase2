# Báo cáo phần 1 Cơ chế single thread

## Mục tiêu và vị trí trong bài tập

Phần 1 hiện thực và đo một service HTTP trên một luồng CPU. Nó cung cấp hệ thống thực cùng dữ liệu cho phần 5 mô phỏng, phần 6 verification và phần 7 validation. Service dùng workload tổng hợp để kiểm soát tỷ lệ CPU/chờ I/O; chưa đại diện cho một ứng dụng nghiệp vụ cụ thể. Việc so sánh ba cơ chế là thiết kế nhóm, còn PDF gốc tập trung vào đánh giá hệ thống hàng đợi và mô phỏng sự kiện rời rạc [1].

| Yêu cầu đề gốc | Đóng góp của phần 1 | Phần phối hợp |
|---|---|---|
| Mục 1, trang 2: quy trình 10 bước | Ranh giới, dịch vụ, metric, tham số và thiết kế đo dưới đây | Nhóm duyệt bước 1–8; phần 7 phân tích chung |
| Mục 2.1, trang 2: sáu hàng đợi | Cung cấp baseline thực một worker; không tự nhận đã hiện thực sáu mô hình | Phần 5 và 6 |
| Mục 5.1, trang 8–9: DES và clock ảo | Service wall-clock là đối tượng đối chiếu | Phần 5 điều khiển timestamp/LP/causality |
| Mục 6.2, trang 9: kiến trúc, class diagram, workload, experiments, evaluation, manual | Sơ đồ, source, bộ kiểm tra, cấu hình, dữ liệu, đồ thị và manual phần 1 | Ghép với Phase 1 và hồ sơ các phần khác |
| Mục 7.2, trang 10: số đo, diễn giải thống kê, trực quan | Mean, phân vị, CPU, thông lượng, CI và flags từng lần | Phần 7 so ba cơ chế và validate |

## Thiết kế đánh giá theo bước 1 đến 8

| Bước | Nội dung của phần 1 |
|---|---|
| 1 Goals/boundaries | Khảo sát độ trễ, thông lượng và CPU của service một worker; ranh giới thời gian R ở client gồm transport, scheduling và xử lý |
| 2 Services/outcomes | GET /work, GET /health; hoàn tất, lỗi HTTP, timeout/kết nối thất bại |
| 3 Metrics | R mean/p50/p90/p99/max, X, process CPU%, lỗi, CPU-phase mean/CV và sai lệch lịch gửi |
| 4 Parameters | CPU mean, I/O duration, λ, runtime, affinity, backlog, timer, timeout, warmup, thời lượng và seeds |
| 5 Factors | λ và I/O duration; cơ chế là factor chung khi ghép phần 1–3 |
| 6 Technique | Đo hệ thống thật; M/M/1 chỉ là baseline phân tích, DES thuộc phần 5 |
| 7 Workload | Poisson arrivals open-loop; CPU mũ theo thời gian; I/O cố định |
| 8 Experiment | Cùng công cụ sweep, đảo thứ tự có seed, lặp theo cấu hình, phân biệt tải dưới ngưỡng và quá tải hữu hạn |

Các lựa chọn workload do người làm phần 1 đề xuất theo yêu cầu chủ phần; chưa được trình bày như quyết định đã được cả nhóm duyệt. [Đặc tả tích hợp](../design/service-spec.md) ghi giao thức, khác biệt hiện hữu và ranh giới bàn giao.

## Ký hiệu và đơn vị

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| λ | Tốc độ đến cấu hình; cần đối chiếu với actual sends | request/s |
| S | Trung bình thời lượng CPU yêu cầu | s/request |
| T | Thời lượng CPU lấy mẫu của một request | s |
| D | Thời gian chờ I/O yêu cầu | s |
| c | Số worker CPU trong mô hình tham chiếu; phần 1 có c=1 | worker |
| ρ=λS | Mức sử dụng danh định của một worker | không thứ nguyên |
| R | Từ client gửi đến nhận đủ response | s |
| X | Số response thành công của request measure hoàn tất trong cửa sổ, chia độ dài cửa sổ | request/s |
| U | Δprocess CPU time / Δwall time trong kiểm tra bão hòa | số lõi trung bình |
| CV | Độ lệch chuẩn mẫu chia trung bình mẫu | không thứ nguyên |

Thời gian trên wire dùng ms trong query/JSON. CSV client dùng giây. CPU% tiến trình cộng trên các CPU logic, một lõi bận tương ứng xấp xỉ 100%; không nhầm với phần trăm trung bình toàn máy.

## Kiến trúc và sơ đồ lớp

```mermaid
flowchart LR
    L[Loadgen phần 4] --> H[HTTP connection handler]
    subgraph P[Service một process một event loop]
        H --> C[CPU busy wait không await]
        C --> I[await asyncio.sleep]
        I --> Q[Chờ event loop sẵn sàng]
        Q --> J[Gửi JSON]
    end
    J --> L
    L --> F[CSV request CPU và metadata]
    F --> A[Summary và bàn giao phần 5 đến 7]
```

```mermaid
classDiagram
    class Config {
        +str host
        +int port
        +int threads
        +int backlog
        +bool extra_fields
        +int seed
    }
    class server {
        <<module>>
        serve(cfg)
        handle_connection(reader, writer, cfg)
        route(method, target, cfg)
        handle_work(query, cfg)
        handle_health(cfg)
    }
    class StreamReader {
        readuntil(separator)
        readexactly(n)
    }
    class StreamWriter {
        write(data)
        drain()
        close()
    }
    class Server {
        serve_forever()
    }
    server ..> Config : uses
    server ..> StreamReader : receives HTTP
    server ..> StreamWriter : sends HTTP
    server ..> Server : creates with asyncio
```

`Config` là dataclass thật; `server` trong sơ đồ là module chứa hàm, không phải lớp do source định nghĩa. `Server`, `StreamReader`, `StreamWriter` là kiểu runtime asyncio. Các lớp simulator như LogicalProcess/Event/Dispatcher thuộc sơ đồ của phần 5, không được vẽ như thể service đã hiện thực chúng.

Pha CPU chạy đến hết trên luồng event loop. Khi chờ I/O, coroutine nhường quyền để công việc khác tiến triển. Khi timer hết hạn, response vẫn có thể chờ pha CPU của request khác. Do đó concurrency của I/O không đồng nghĩa CPU parallelism [2].

## Hợp đồng và thuật toán công việc

`GET /work?cpu_ms=S_ms&io_ms=D_ms` kiểm tra đầu vào hữu hạn không âm. Với S>0, lấy mẫu mũ trung bình S rồi busy-wait bằng `perf_counter`; với S=0 không lấy mẫu. Sau đó `await asyncio.sleep(D_ms/1000)`, trả JSON `cpu_ms` elapsed của CPU phase và `io_ms` yêu cầu. Tùy chọn `worker` cho native thread ID; schema mặc định khớp cơ chế 2. Seed CPU là tham số, không bảo đảm chuỗi mẫu giống giữa các runtime [4].

`GET /health` báo runtime, GIL nếu có, PID, seed, loại phân phối, đồng hồ, một CPU worker và CPU time tiến trình. Service không tạo executor hoặc process con. Số thread ở client checker không thay đổi cơ chế trong service. HTTP/1.1 có keep-alive; benchmark dùng GET không body. Trường chờ hàng đợi CPU không được tự điền 0 khi chưa đo.

`perf_counter` là thời gian trôi qua, bao gồm thread bị OS tạm ngừng; nó không bằng CPU demand thuần. `process_time` được dùng riêng cho U [3]. Giữ cùng clock semantics với cơ chế 2 giúp tránh đổi nghĩa workload riêng ở phần 1; khác biệt overhead runtime vẫn phải công bố. CPU sampling được tính trong khoảng pha CPU giống thứ tự bản tham chiếu. Một số validation đầu vào của phần 1 nghiêm hơn nhưng không làm đổi request workload hợp lệ.

## Mô hình tham chiếu và giới hạn ánh xạ

Với arrivals Poisson độc lập, CPU service time mũ, một server không giới hạn hàng đợi và ρ<1, phân bố dừng M/M/1 là p(n)=(1−ρ)ρ^n. Suy ra L=ρ/(1−ρ), rồi Little cho:

\[
R_{CPU}=\frac{S}{1-\rho},\quad
W_q=\frac{\lambda S^2}{1-\rho},\quad
X\approx\lambda,\quad \mu=1/S.
\]

Với S=10 ms, các giá trị lý tưởng ở λ=20/50/80 là R_CPU=12.5/20/50 ms. Đây là kết quả lý thuyết theo giả thiết, không phải dự báo chính xác cho HTTP service. Parsing/socket/JSON dùng cùng luồng, request đến pha CPU có thể bị gom cụm, và preemption làm elapsed khác CPU time thuần.

I/O hiện cố định: delay station có thời gian xác định, không phải M/M/∞. Có thể gọi M/D/∞ khi arrivals tới trạm thật sự đáp ứng giả thiết M; trong hệ ghép cần kiểm chứng lại. Xấp xỉ R_CPU+D bỏ qua chờ callback sau I/O ở event loop. Backlog TCP không phải K job. Việc verify sáu mô hình chuẩn trong đề tách khỏi việc validate mô hình ứng dụng thực.

Ở λ=110, ρ danh định=1.1, hệ M/M/1 vô hạn không có trạng thái dừng. Số đo chỉ mô tả đợt tải hữu hạn với thời lượng/cửa sổ/drain đã ghi. Không đưa số này vào kết luận “R trung bình dừng” hoặc tính công thức 1/(1−ρ). Ngưỡng bão hòa thực còn phụ thuộc overhead và tài nguyên thực cấp cho service.

## Kiểm thử và phương pháp đo

Kiểm thử bao gồm API/schema, validation, thứ tự CPU/I/O, khả năng nhường event loop, keep-alive, định danh worker, lỗi framing, ưu tiên cấu hình và tương thích cơ bản với source cơ chế 2. Kiểm thử HTTP không thay verification simulator bằng công thức/trace theo mục 5.1 của đề.

Calibration low-load gửi 300 request CPU-only và 50 request CPU=0/I/O=40 ms tuần tự. Đầu ra gồm CPU-phase mean/CV và mẫu; I/O-only HTTP roundtrip chứa transport/scheduling, không gọi là thời gian ngủ thuần. Công cụ timer phần 4 được chạy riêng và log nguyên kết quả. Kiểm tra bão hòa riêng dùng mean CPU 10 ms, I/O=0, 8 client và 10 s, ghi worker và U. Thử chồng lấp I/O dùng tám request CPU=0/I/O=100 ms như một diagnostic riêng.

Thí nghiệm đề xuất mới: S=10 ms; D=0/40 ms; λ=20/50/80/110 req/s; warmup 3 s; cửa sổ 15 s; 3 lần lặp; pause 2 s; timeout 15 s. Tổng 24 lần. Đây là pilot phát triển để thử các vùng tải, chưa là thiết kế chính thức được nhóm duyệt. Ba lặp và thời lượng này chưa đủ chứng minh hội tụ hay độ tin cậy phân vị đuôi.

Runner dùng nguyên công cụ ở một commit `origin/loadgen` đã resolve, không tạo thuật toán Poisson/seed riêng. Cùng base seed và kế hoạch sweep cho hai D, service khởi động mới với cùng seed cho từng D; không restart giữa các mức λ. Số mẫu CPU tiêu thụ theo thứ tự xử lý có thể khác nhau, nên không khẳng định common random numbers cho CPU. Lịch dự kiến giống seed không bảo đảm lịch gửi thực giống nhau; cần kiểm tra lag và CV.

Runner ghi snapshot source thực thi, hashes, logs, metadata client, trạng thái thành công/thất bại và manifest. Nó từ chối ghi đè output. CPU service/client được chọn 0/2; topology WSL báo core khác nhau. Việc đó không loại bỏ hoàn toàn tranh chấp tài nguyên với host Windows. Pilot cũ chọn 0/1, thuộc cùng core theo topology hiện kiểm tra; chỉ giữ làm lịch sử, không trộn hai pilot.

Latency được tổng hợp trên request measure thành công; timeout/lỗi giữ lại và báo riêng để tránh thiên lệch survivor. X chỉ đếm request measure hoàn tất trong cửa sổ; drain sau cửa sổ vẫn có latency nhưng không cộng vào X. Vì warmup request không cộng X, cửa sổ ngắn có hiệu ứng biên. Raw schema không thay đổi so với phần 4.

Khoảng tin cậy Student-t theo n trung bình lần chạy: mean ± t((1+confidence)/2,n−1)·s/√n. Không coi hàng nghìn request trong cùng hàng đợi là hàng nghìn mẫu độc lập. Giả thiết gần chuẩn/độc lập của trung bình cần được đánh giá ở thí nghiệm dài hơn. CI của trung bình các p99 từng lần không phải CI phân vị p99 gộp. Với ca quá tải, CI chỉ là mô tả các lần hữu hạn cùng thời lượng [5].

## Kết quả và trạng thái chất lượng trước hợp đồng nhóm mới

Môi trường thực đo: Linux-6.6.87.2-microsoft-standard-WSL2-x86_64-with-glibc2.35; Python 3.10.12; bộ tải commit `2378698584d8`. Máy WSL trên host i3-1115G4, RAM guest theo provenance; topology guest báo CPU 0/1 ở core 0, CPU 2/3 ở core 1. Thí nghiệm dùng service CPU 0 và loadgen CPU 2. Host vẫn dùng cho IDE/thao tác phát triển; đây chưa phải phiên đo phòng thí nghiệm đã cô lập tải nền.

Calibration CPU-only: 300 mẫu, mean pha CPU = **11.419 ms**, CV = **0.934**, so với S yêu cầu 10 ms. Mẫu ngẫu nhiên hữu hạn và elapsed chứa preemption, nên không tự xem chênh lệch này là lỗi phân phối hoặc CPU demand bằng đúng 10 ms. Low-load mean là tham số đầu vào thực nghiệm ban đầu cho người làm mô hình; phải kiểm tra lại theo máy và mức tải.

Kiểm tra bão hòa: **88.74 req/s**, CPU-phase mean 10.932 ms, U=1.005 lõi, 1 native worker xử lý CPU; lỗi=0. Tám request I/O-only hoàn tất trong 103.66 ms, so với 800 ms nếu sleep tuần tự. Đây là bằng chứng cơ chế trong điều kiện đã thử, không phải validation simulator.

| D ms | λ req/s | Chế độ danh định | R mean ± CI95% ms | Mean p99 từng lần ms | X req/s | Lỗi | Lần có flag |
|---:|---:|---|---:|---:|---:|---:|---:|
| 0 | 20 | Dưới ngưỡng lý tưởng | 15.27 ± 4.32 | 65.33 | 18.98 | 0 | 2 |
| 0 | 50 | Dưới ngưỡng lý tưởng | 29.88 ± 16.77 | 132.17 | 49.71 | 0 | 3 |
| 0 | 80 | Dưới ngưỡng lý tưởng | 116.87 ± 170.69 | 459.81 | 79.42 | 0 | 3 |
| 0 | 110 | Transient overload | 1973.98 ± 1825.69 | 4825.99 | 86.24 | 0 | 3 |
| 40 | 20 | Dưới ngưỡng lý tưởng | 58.49 ± 4.04 | 113.18 | 18.93 | 0 | 1 |
| 40 | 50 | Dưới ngưỡng lý tưởng | 81.97 ± 4.49 | 231.54 | 49.53 | 0 | 3 |
| 40 | 80 | Dưới ngưỡng lý tưởng | 202.33 ± 42.55 | 630.59 | 78.02 | 0 | 3 |
| 40 | 110 | Transient overload | 4656.01 ± 4477.98 | 8707.25 | 62.71 | 0 | 3 |

![Thời gian đáp ứng và thông lượng cơ chế 1](../../data/processed/mech1-revised/performance.png)

Đường đứng đánh dấu công suất danh định 100 req/s, không phải công suất thực đã xác nhận. Error bar là CI theo ba lần chạy. CI Student-t xấp xỉ có thể vượt xuống dưới 0 khi n ít và biến động lớn; đó không phải quan sát latency âm, mà là dấu hiệu ước lượng trung bình còn yếu. Phần bên phải ngưỡng chỉ là đợt tải hữu hạn; không diễn giải đường nối như đường cong hiệu năng dừng. File PDF cùng hình nằm cạnh PNG để ghép báo cáo.

Hoàn tất 24 lần, tổng lỗi measure=0. Lag p99 lớn nhất=759.068 ms; chênh CV gửi thực/dự kiến lớn nhất=1.678. Có 21 lần bị flag timing theo ngưỡng phát triển 0.1S và chênh CV 0.1. Sáu lần λ=110 được đánh dấu transient riêng dù có/không lỗi HTTP. Tất cả các lần đều giữ trong aggregate, gồm cả các lần không đạt sàng lọc; đọc `run-quality.csv` trước khi chọn dữ liệu để validation.

Pilot mới vẫn có các lần không đạt tiêu chí timing đã chọn. Chưa dùng cả bảng làm bộ validation cuối; người làm phần 4/7 cần hiệu chỉnh lịch gửi hoặc chọn máy ổn định hơn, rồi chạy lại công khai theo cấu hình mới. Không bỏ các lần bị flag để làm đẹp kết quả.

Với mean CPU calibration 11.419 ms, nghịch đảo tương ứng khoảng 87.57 req/s, thấp hơn mức danh định 100 req/s. Đây chỉ là xấp xỉ từ elapsed calibration, chưa là công suất thực đã xác nhận; cần đối chiếu với số đo bão hòa và điều kiện máy. Không quy toàn bộ sai lệch của R so với baseline M/M/1 cho simulator khi còn overhead, event-loop callback và nhiễu host.



### Chẩn đoán lịch gửi sau pilot

Bốn lần ngắn riêng, cùng S=10 ms, D=40 ms, seed đến 26100 và masks 0/2, thử spin 0/3 ms tại λ=50/110. Mỗi lần warmup 1 s, đo 8 s; không có lặp nên không kết luận cấu hình tối ưu. Không trộn bốn lần này vào 24 lượt chính.

| Spin ms | λ req/s | Lag p99 ms | Chênh CV actual/scheduled |
|---:|---:|---:|---:|
| 0 | 50 | 5.057 | 0.014 |
| 0 | 110 | 2.294 | 0.008 |
| 3 | 50 | 1.012 | -0.001 |
| 3 | 110 | 6.146 | -0.013 |

Spin 3 ms cải thiện một trường hợp nhưng làm xấu trường hợp còn lại; các phép thử không xác định được duy nhất nguyên nhân từ bộ tạo tải hay scheduling/host. Vì vậy không tự sửa công cụ phần 4 hoặc chọn lại tham số chỉ để qua ngưỡng. Cần hiệu chỉnh trên máy đo cuối, giữ cùng cấu hình client giữa ba cơ chế.

Máy thử chỉ báo hai lõi vật lý trong topology WSL. Nếu dành một lõi cho loadgen thì service chỉ còn một lõi, chưa phù hợp để chứng minh CPU parallelism với c>1. Phép so sánh cuối nên dùng máy có ít nhất c+1 lõi vật lý, hoặc loadgen trên máy riêng với điều kiện mạng chung cho mọi cơ chế.

## Hạn chế và phần việc bàn giao

Đây là số đo cơ chế 1, chưa có so sánh cùng điều kiện với cơ chế 2/3 và chưa có kết quả mô phỏng. Không suy ra thứ hạng ba cơ chế hoặc xác nhận mô hình khớp chỉ vì HTTP không lỗi. Nhóm cần chốt máy, ngân sách lõi, phân phối chung, các mức λ bao phủ công suất các cơ chế, thời lượng/hội tụ, diagnostics và tiêu chí sai lệch. Điều này được ghi trong [đề xuất gửi nhóm](../design/group-proposal.vi.md).

Phần 5 nhận calibration, D yêu cầu, CSV latency và bản đồ event loop để xây DES theo clock ảo. Phần 6 kiểm tra sáu hàng đợi chuẩn bằng công thức và trace. Phần 7 đọc mọi lần chạy, kiểm tra chất lượng và hội tụ, xử lý timeout, rồi mới validate/so sánh ba cơ chế. Các cờ pilot không phải kiểm định thống kê hoặc quyết định duyệt của nhóm.

`data/raw/mech1-revised/` lưu bằng chứng gốc, chưa upload tới kênh chung; manifest chỉ phát hiện thay đổi, không thay thế chia sẻ dữ liệu. `data/processed/mech1-revised/` lưu kết quả nhỏ, cấu hình và plots. Dữ liệu cũ ở `mech1-pilot` giữ nguyên và có status lịch sử. Báo cáo cũ được lưu ở `archive/mech1-pilot-v1.vi.md`. Source phần 1 được bàn giao trên nhánh mech1; không merge nhánh thành viên khác trong phần việc này.

## User manual và tái lập

Hướng dẫn đầy đủ ở [README phần 1](../../services/mech1-single/README.vi.md). Service chỉ cần Python 3.10+. Runner Linux/WSL dùng aiohttp/psutil của bộ tạo tải; thống kê/đồ thị dùng môi trường riêng, dependencies trong `requirements-analysis.txt`.

```bash
git fetch origin
python3 -m unittest discover -s services/mech1-single -v
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/pilot.example.json --dry-run
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/pilot.example.json
```

Chọn output mới và CPU masks phù hợp trước khi chạy lại; không xóa/ghi đè bằng chứng cũ. Sau đó dùng Python đã cài dependencies phân tích để chạy `analyze_pilot.py data/processed/mech1-contract-v1 --plot`. Kiểm tra raw hashes, logs, plan, quality và phiên bản công cụ trước khi tái sử dụng kết quả.

## Tài liệu tham khảo

1. Phuong-Duy Nguyen, The Queuing Systems-based Performance Evaluation Project, 19/10/2026, PDF được cung cấp `hk261_BKsyspeEvsim.pdf`, mục 1, 2.1, 5.1, 6.2 và 7.2. Phần sau trang 10 là tài liệu API BkiTevSim.
2. Python documentation, Developing with asyncio, Concurrency and Multithreading. https://docs.python.org/3/library/asyncio-dev.html
3. Python documentation, time.perf_counter và time.process_time. https://docs.python.org/3/library/time.html
4. Python documentation, random.Random, seed và expovariate. https://docs.python.org/3/library/random.html
5. SciPy documentation, scipy.stats.t. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.t.html
6. Repository nhóm: cơ chế 2 commit `16ef18b`; commit bộ tải và hashes source cụ thể ghi ở provenance. Công thức M/M/1 trong báo cáo được suy ra từ giả thiết phân bố dừng nêu rõ, không thay số đo.

## Cập nhật theo thông báo nhóm

API và hành vi service đã được chủ phần cung cấp từ thông báo nhóm: cơ chế 1/2 Python, cơ chế 3 Java; CPU busy-wait mũ, I/O sleep cố định không giữ worker CPU; /work trả đúng cpu_ms và io_ms trong phép đo chung. Source phần 1 hiện bắt buộc PORT/THREADS, THREADS phải bằng 1. Cấu hình mới mech1-contract-v1 tắt worker/cpu_wait_ms. Các bảng số đo trong báo cáo thuộc snapshot mech1-revised trước cập nhật, có diagnostics bật; không tự coi là số đo bản hiện tại. Chưa chạy lại ma trận tải để thay các kết quả lịch sử. Giá trị S/D/λ và điều kiện máy vẫn cần nhóm chốt; hợp đồng service không đồng nghĩa thiết kế thí nghiệm đã chốt.
