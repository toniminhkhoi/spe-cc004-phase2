# Báo cáo phần 1 Cơ chế single thread

## Mục tiêu và phạm vi

Phần 1 hiện thực service HTTP một luồng xử lý CPU và công cụ đo để làm baseline khi nhóm so với kernel thread và virtual thread. Service là hệ thống thực dùng thời gian thực để đo; không phải simulator BkiTevSim. Sáu hàng đợi chuẩn và cơ chế timestamp/LP/causality của đề thuộc phần mô phỏng và verification của nhóm [1].

Trạng thái bàn giao: **source service và công cụ chạy toàn tuyến đã được kiểm tra tích hợp**. Số liệu smoke chứng minh công cụ hoạt động, không thay bộ số đo cuối trên máy chung hoặc kết luận validation. [Đặc tả nhóm](../design/service-spec.vi.md) quy định hợp đồng; giá trị số trong file example là cấu hình phát triển, chưa tự đánh dấu là thiết kế thí nghiệm cả nhóm đã duyệt.

## Đối chiếu yêu cầu đề và quy trình đánh giá

| Căn cứ | Đóng góp phần 1 | Ranh giới với phần khác |
|---|---|---|
| Mục 1 trang 2, bước 1–2 | Xác định mục tiêu, boundary client/server, API và outcomes | Nhóm thống nhất ranh giới so sánh |
| Bước 3–5 | Metrics, tham số và study factors dưới đây | Cơ chế là factor chung khi ghép phần 1–3 |
| Bước 6–8 | Đo hệ thống thật, workload tổng hợp, cấu hình và lặp | Mô phỏng/verification có thiết kế riêng |
| Bước 9–10 | Summary, CI theo lần chạy, flags và đồ thị | Phần 7 validate và so ba cơ chế |
| Mục 2.1 trang 2 | Baseline thực một worker CPU | Phần 5/6 hiện thực và verify đủ sáu hàng đợi |
| Mục 5.1 trang 8–9 | Cung cấp hệ thống thật để đối chiếu | Simulator phải dùng clock ảo, không busy-wait/sleep thực để tiến thời gian |
| Mục 6.2 trang 9 | Source, kiến trúc, sơ đồ kiểu/lớp, workload, thí nghiệm, manual | Ghép với Phase 1 và kết quả các phần khác |

## Metrics và ký hiệu

| Ký hiệu | Định nghĩa | Đơn vị |
|---|---|---|
| λ | Tốc độ đến cấu hình; phải kiểm tra lịch gửi thực | request/s |
| S | Trung bình CPU demand yêu cầu | s/request |
| T | Mẫu CPU demand của một request | s |
| D | Thời gian chờ I/O yêu cầu, xác định | s |
| ρ=λS | Mức sử dụng danh định của một worker | không thứ nguyên |
| R | Từ client gửi tới nhận đủ response | s |
| X | Response thành công của request measure hoàn tất trong cửa sổ / độ dài cửa sổ | request/s |
| U | Δprocess CPU time / Δwall time trong kiểm tra bão hòa | số lõi trung bình |
| CV | Độ lệch chuẩn mẫu / trung bình mẫu | không thứ nguyên |

Query/JSON dùng ms; timestamp/latency trong CSV client dùng giây. Metrics gồm R mean/p50/p90/p99/max, X, CPU%, lỗi/timeout, CPU-target/consumed moments, send lag và CV khoảng đến. CPU% tiến trình cộng trên các CPU logic; không nhầm với phần trăm trung bình toàn máy.

## Kiến trúc và sơ đồ lớp

```mermaid
flowchart LR
    L[Loadgen phần 4] --> H[HTTP handler]
    subgraph P[Một process một event loop]
        H --> C[CPU busy wait theo thread CPU clock]
        C --> I[await asyncio.sleep]
        I --> Q[Chờ event loop sẵn sàng]
        Q --> J[Gửi JSON]
    end
    J --> L
    L --> F[CSV request CPU và metadata]
    F --> A[Summary CI chất lượng và bàn giao]
```

```mermaid
classDiagram
    class Config {
        +str host
        +int port
        +int backlog
        +bool extra_fields
        +int seed
        +int threads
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
    server ..> StreamReader : reads HTTP
    server ..> StreamWriter : writes HTTP
    server ..> Server : creates with asyncio
```

Config là dataclass thật, seed có thể không đặt; server trong sơ đồ là module chứa hàm, không phải lớp tự định nghĩa. Các kiểu Server/StreamReader/StreamWriter thuộc asyncio. Sơ đồ lớp simulator do phần 5 cung cấp riêng.

Không có executor, CPU worker pool hay process con trong service. CPU không có await nên một request chiếm event loop tới khi hoàn tất pha CPU. Khi chờ I/O, coroutine nhường quyền. Sau khi timer hết hạn, callback trả response vẫn có thể chờ CPU của request khác [2].

## Hợp đồng workload và cấu hình

GET `/work?cpu_ms=S_ms&io_ms=D_ms`: lấy mẫu T_ms ~ Exponential(mean=S_ms), busy-wait cho đủ T theo `time.thread_time()`, tiếp theo await sleep D, rồi trả hai trường `cpu_ms`, `io_ms`. S=0 không lấy mẫu mũ. Input thiếu, lặp, không hữu hạn hoặc âm trả 400; đường dẫn/phương thức không hỗ trợ trả 404/405. HTTP/1.1 có keep-alive; benchmark dùng GET không body.

Hai đồng hồ có vai trò khác nhau. Thread CPU time quyết định lượng việc đã thực hiện, không tính khoảng luồng không được chạy. `perf_counter` đo elapsed CPU-phase trả về `cpu_ms`; latency client vẫn là wall time [3]. Vì vậy output `cpu_ms` không phải S dưới contention. Độ phân giải và polling có thể làm CPU time thực đo vượt target. `/health.cpu_work_stats` lưu moments target/consumed cho calibration mà không thay đổi JSON công việc.

PORT và THREADS bắt buộc; phần 1 chỉ nhận THREADS=1. Host/backlog/seed cấu hình ngoài source. CLI ưu tiên hơn môi trường, môi trường ưu tiên hơn `.env`. Chẩn đoán worker/cpu_wait_ms tắt trong benchmark; worker chỉ bật khi kiểm tra riêng. Không điền CPU queue wait bằng 0 khi chưa đo. Seed CPU không bảo đảm chuỗi request giống nhau giữa các ngôn ngữ [4].

## Baseline lý thuyết và giới hạn mô hình

Với arrivals Poisson độc lập, CPU service mũ, một server, hàng đợi vô hạn và ρ<1, M/M/1 có p(n)=(1−ρ)ρ^n. Từ L=ρ/(1−ρ) và L=λR suy ra:

\[
R_{CPU}=\frac{S}{1-\rho},\qquad W_q=\frac{\lambda S^2}{1-\rho},\qquad \mu=1/S.
\]

Với S=10 ms, R_CPU lý tưởng ở λ=20/50/80 là 12.5/20/50 ms. Đây là baseline theo giả thiết, không phải dự báo chính xác cho HTTP service: parsing/JSON/socket dùng cùng luồng, arrivals tới CPU có thể bị gom cụm, CPU-clock accuracy và overhead phải hiệu chỉnh.

I/O cố định là delay station xác định, không mặc định M/M/∞. Chỉ gọi M/D/∞ khi arrivals tới trạm đáp ứng giả thiết M; hệ ghép cần kiểm chứng. Xấp xỉ R_CPU+D bỏ sót chờ callback sau I/O. TCP backlog không phải K job. Khi λS≥1, mô hình vô hạn không có phân bố dừng: kết quả chạy hữu hạn chỉ là transient, không đưa vào công thức kỳ vọng dừng.

## Công cụ và thiết kế thực nghiệm

Runner lấy nguyên loadgen/sweep/summarize/timer của phần 4 tại commit đã resolve, hoặc thư mục công cụ được chỉ định. CPU service và client dùng masks không trùng; topology/runtime/config/source hashes được ghi. Runtime source được sao chép vào filesystem Linux, bỏ `.env` cá nhân. Giới hạn file descriptor được nâng trước khi tạo service. Mỗi D khởi động service mới với cùng seed; giữa các mức λ dùng nguyên thứ tự/seed sweep của phần 4.

`--threads` chỉ truyền cho server, không truyền cho calibration/checker client. `--dry-run` in cả lệnh client. Config được kiểm tra trước khi chạy, gồm số nguyên, bool, nested sample counts và masks. Output tồn tại thì dừng; logs và trạng thái thất bại được giữ để chẩn đoán.

| Profile | Workload | Mục đích |
|---|---|---|
| smoke.example.json | S=10 ms, D=0/40 ms, λ=10/20, 2 lặp, warmup 0.2 s, đo 2 s | Kiểm tra pipeline nhanh, không đủ để kết luận hiệu năng |
| pilot.example.json | S=10 ms, D=0/40 ms, λ=20/50/80/110, 3 lặp, warmup 3 s, đo 15 s | Pilot phát triển; λ=110 là transient danh định |

Calibration báo consumed CPU mean/CV riêng với elapsed phase. I/O-only HTTP roundtrip chứa transport/scheduling, không phải sleep thuần. Checker kiểm tra một native worker, U và throughput; client của checker có nhiều thread trong process riêng. Các dấu hiệu này hỗ trợ kiểm tra cơ chế, không thay validation mô hình.

Analyzer giữ mọi lượt, chỉ tính latency trên request thành công và báo lỗi riêng. Một lượt không có thành công tạo mean latency `nan`, CI trống và flag; không loại lượt đó để tạo CI đẹp hơn. CI Student-t dùng n trung bình lần chạy: mean ± t((1+confidence)/2,n−1)·s/√n [5]. CI của các p99 từng lần không phải CI phân vị gộp. Với transient, CI chỉ mô tả các đợt hữu hạn cùng thời lượng.

## Kiểm chứng bàn giao toàn tuyến

Bản sửa được kiểm tra trên WSL bằng **22 test, không có test lỗi hoặc skip**, gồm test tích hợp dùng service và bộ tải thật. Test tích hợp chạy 8 lượt S=10 ms, D=0/40 ms, λ=10/20 và hai lần lặp, sau đó chạy analyzer và xuất PNG/PDF. Đây là bằng chứng chức năng, không phải số đo benchmark cuối.

Các bước đã kiểm tra: startup, calibration CPU-time, một worker CPU, sweep phần 4, JSON đúng hai trường, raw hashes, từ chối ghi đè và summary/CI/plot. Đã kiểm tra thêm tình huống clock mô phỏng làm 10 ms CPU nhưng mất 16 ms wall; CPU work không bị cắt theo wall time. Regression thiếu success không gây crash hoặc tạo CI latency giả.

Bằng chứng: [integration-check.json](../../data/processed/mech1-handoff-check-20261126/integration-check.json), [plan.json](../../data/processed/mech1-handoff-check-20261126/plan.json), [quality.json](../../data/processed/mech1-handoff-check-20261126/quality.json), [model-inputs.json](../../data/processed/mech1-handoff-check-20261126/model-inputs.json). Hash các source thực sự được kiểm tra nằm trong integration-check và provenance.

Pipeline thu được 286 response mẫu thành công, không có lỗi HTTP/timeout trong 8 lượt. Có 8 lượt bị flag lịch gửi theo ngưỡng phát triển; điều này không phủ nhận đường chạy chức năng, nhưng phải được xem xét khi chọn số đo validation. Không tự đổi `validation_ready` thành true vì test tích hợp pass.

![Đồ thị kiểm tra chức năng, không phải kết quả benchmark cuối](../../data/processed/mech1-handoff-check-20261126/performance.png)

Hình chỉ minh họa pipeline xuất được số liệu/CI; thời gian 2 s và hai lặp không đủ cho suy luận đuôi hoặc so cơ chế. File performance.pdf cạnh PNG phục vụ ghép tài liệu. Các gói mech1-pilot/mech1-revised/mech1-contract-smoke dùng clock hoặc schema cũ là dữ liệu lịch sử, không trộn vào kết quả mới.

## Bàn giao và giới hạn

| Người nhận | Nội dung có thể sử dụng | Điều kiện tiếp theo |
|---|---|---|
| Phần 2/3 | API, phân phối, clock semantics, cấu hình và test schema | Đo cùng workload/máy/lõi; Java xác nhận CPU clock của virtual thread, không rơi về wall fallback |
| Phần 4 | Runner/config dùng nguyên sweep và raw schema | Chốt lịch tải, timer, seeds, timeout và tiêu chí chất lượng chung |
| Phần 5 | Source hành vi event loop, CPU calibration, D và model-inputs | Dùng DES clock ảo; mô hình chờ callback và kiểm tra giả thiết |
| Phần 6 | Baseline lý thuyết và test ứng dụng | Verify đủ sáu mô hình chuẩn bằng công thức/trace; không coi unit test HTTP là verification simulator |
| Phần 7 | CSV/metadata, hashes, flags, CI và plots | Validation trên số đo đủ dài, cùng điều kiện; xử lý timeout và hội tụ |

Source và công cụ phần 1 đủ để bàn giao cho bước tích hợp. Bộ dữ liệu benchmark cuối vẫn cần đo trên máy chung. Máy thử báo hai core vật lý WSL; dành một core cho loadgen thì không còn ngân sách để chứng minh c>1 CPU parallelism. Runtime/HTTP overhead giữa Python/Java vẫn là yếu tố gây nhiễu cần công bố.

Raw ở data/raw/<name> không commit và chưa upload tới kênh chung; processed/manifest không thay thế việc chia sẻ raw. Người phân tích có thể tái tạo bằng runner/config hoặc nhận raw qua kênh nhóm. Không sửa/merge source của thành viên khác trong phần việc này.

## User manual và tái lập

[Manual tiếng Việt](../../services/mech1-single/README.vi.md) và [English](../../services/mech1-single/README.md) là hướng dẫn hiện tại. Trong Linux/WSL có aiohttp/psutil/scipy/matplotlib:

```bash
git fetch origin
MECH1_RUN_INTEGRATION=1 python3 -m unittest discover -s services/mech1-single -v
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/smoke.example.json --dry-run
python3 services/mech1-single/run_pilot.py --config services/mech1-single/configs/smoke.example.json
python3 services/mech1-single/analyze_pilot.py data/processed/mech1-smoke-v1 --plot
```

Service chỉ cần thư viện chuẩn; bộ đo và phân tích dùng dependencies riêng. Khi dùng venv, gọi đúng Python của venv. Chọn CPU masks theo topology máy; để chạy lại một profile đã có kết quả, tạo config với name/out_dir mới. Không ghi đè bằng chứng cũ.

## Tài liệu tham khảo

1. Phuong-Duy Nguyen, The Queuing Systems-based Performance Evaluation Project, 19/10/2026, hk261_BKsyspeEvsim.pdf được cung cấp: mục 1, 2.1, 5.1, 6.2 và 7.2. Phần sau trang 10 là API BkiTevSim.
2. Python documentation, Developing with asyncio. https://docs.python.org/3/library/asyncio-dev.html
3. Python documentation, time.thread_time và time.perf_counter. https://docs.python.org/3/library/time.html
4. Python documentation, random.Random và expovariate. https://docs.python.org/3/library/random.html
5. SciPy documentation, scipy.stats.t. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.t.html
6. Source tham chiếu của nhóm: cpu-time-busy-wait, thay đổi 1513a5f; phiên bản loadgen đã dùng là 06426a4e7a20af1d98299ce3536537ae6c85b5b6, ghi cùng hashes trong provenance. ThreadMXBean Java SE 25 không đo trực tiếp virtual thread: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html#getCurrentThreadCpuTime().
