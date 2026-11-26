# Services

**Tiếng Việt:** [README.vi.md](README.vi.md)

The same protocol and workload across three mechanisms. Runtime and HTTP implementation overhead remain potential confounders and must be reported.

## Common interface supplied by the group

- One endpoint, for example `GET /work`.
- Each request does: a CPU part, then an I/O wait part (asynchronous sleep), then returns a short JSON.
- Parameters (CPU time, I/O wait time, port, number of threads...) are passed via **environment variables or query string**, never hard-coded.
- Parameter names and the JSON response format: agree on them across the 3 parts before writing code, and record them in the table below.

| Parameter | Meaning | Unit | Passed via |
|---|---|---|---|
| _(to be decided)_ | | | |

## Calibrating the CPU part

The existing mechanism 2 and mechanism 1 services use an exponential CPU-demand sample and a thread-CPU-time busy-wait. Calibrate the observed mean/CV and timer behavior rather than tune a fixed iteration count. See the [integration contract](../docs/design/service-spec.md); workload proposals still require group agreement.

## Each folder must contain

- The service code.
- Installation and run instructions (README).
- Evidence that the mechanism is enabled correctly (log or check output).

PORT và THREADS là cấu hình bắt buộc theo thông báo nhóm; cơ chế 1 chỉ nhận THREADS=1. /work trả cpu_ms và io_ms, tắt worker/cpu_wait_ms trong benchmark chung. Xem docs/design/service-spec.md để phân biệt hợp đồng service với thông số thí nghiệm còn đề xuất.

Cập nhật 26/11/2026: nhóm đã chốt CPU busy-wait dừng theo CPU time của luồng; phần 1 dùng thread_time, còn cpu_ms response vẫn đo elapsed CPU-phase bằng perf_counter. Xem đặc tả song ngữ hiện tại; không dùng số đo clock cũ để validation clock mới.
