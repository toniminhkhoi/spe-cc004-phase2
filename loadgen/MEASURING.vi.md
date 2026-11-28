# Đo một service (hướng dẫn cho Phần 1–3)

**English:** [MEASURING.md](MEASURING.md)

Cả 3 cơ chế phải được đo **theo cùng một cách**. Làm đúng các bước dưới đây, chỉ đổi những gì bước 4 cho phép đổi. Chi tiết công cụ: [README.vi.md](README.vi.md).

Các giá trị ghi dạng `<...>` do buổi họp thiết kế chốt và ghi trong `docs/design/`. Không tự chọn.

## 0. Service của bạn cần có

Đúng theo đặc tả chung [docs/design/service-spec.vi.md](../docs/design/service-spec.vi.md), tóm tắt:

- `GET /work?cpu_ms=<S>&io_ms=<D>` trả về HTTP 200 kèm `{"cpu_ms": ..., "io_ms": ...}`. Thiếu query thì trả 400.
- `PORT` và `THREADS` lấy từ biến môi trường hoặc `.env`, không viết cứng.
- Khi khởi động in PID và trạng thái cơ chế (số luồng, trạng thái GIL, virtual thread), để chứng minh cơ chế đã bật đúng (bước 7).

## 1. Chuẩn bị máy

- Chạy trên Linux hoặc WSL2, không chạy trên Windows. Cách cài: [README.vi.md, Chạy trên WSL2](README.vi.md#chạy-trên-wsl2-ubuntu).
- Dùng đúng máy đo đã chốt. Tắt các chương trình nặng (trình duyệt, IDE đang index, cập nhật hệ thống).
- Laptop: cắm sạc và dùng cùng một chế độ nguồn cho mọi lần đo.
- Chốt cách chia lõi một lần và dùng cho cả 3 cơ chế:
  lõi cho service = `<lõi service>`, lõi cho bộ tạo tải = `<lõi loadgen>` (không trùng nhau).

## 2. Chạy service trên lõi của nó

Linux / WSL2:
```bash
ulimit -n $(ulimit -Hn)              # cho phép mở nhiều kết nối (mặc định 1024 là quá ít khi quá tải)
taskset -c <lõi service> <lệnh chạy service>
pgrep -f <tên service>        # PID
```

Windows (PowerShell). `ProcessorAffinity` là mặt nạ bit: bit k = lõi k, ví dụ lõi 0–3 = `0x0F`.
```powershell
$p = Start-Process -FilePath <exe> -ArgumentList '<tham số>' -PassThru
$p.ProcessorAffinity = <mặt nạ lõi service>
$p.Id                          # PID
```

Lưu ý theo cơ chế:
- **Cơ chế 1 (Node.js / asyncio):** một tiến trình, không dùng `cluster`. Dù được cấp nhiều lõi, code JavaScript / Python vẫn chạy trên một thread.
- **Cơ chế 2 (Bun Workers / Python 3.13t+):** mọi worker phải nằm trong **một tiến trình** để một PID bao hết. Nếu thiết kế của bạn chạy nhiều tiến trình, truyền từng PID bằng `--service-pid` lặp lại.
- **Cơ chế 3 (Java Loom):** PID là tiến trình `java`. JIT cần thời gian khởi động, đã được tính trong `warmup`; không rút ngắn riêng cho Java.

## 3. Chạy thử nhanh (khoảng một phút)

```bash
cd loadgen
python loadgen.py --url "http://127.0.0.1:<port>/work?cpu_ms=<S>&io_ms=<D>" --rate <mức thấp> --duration <ngắn> --warmup 0 \
    --timeout <timeout> --out-dir ../data/raw/<mech>/smoke --tag smoke --service-pid <PID> \
    --cpu-interval <chu kỳ CPU> --spin-ms <spin ms> --save-body
python summarize.py ../data/raw/<mech>/smoke/smoke
```
Thay mọi `<...>` bằng giá trị thật, ví dụ `--service-pid 23989`.
**Giữ URL trong dấu nháy kép.** Nếu không, shell hiểu `&` là "chạy nền", cắt mất `io_ms`, và service trả 400.
`loadgen.py` gửi thử một request trước và dừng nếu không nhận được HTTP 2xx, nên sai URL sẽ báo lỗi ngay trong một giây thay vì sau cả lần chạy.
Kiểm tra: không có dòng `WARNING` về giới hạn mở file, `failed` = 0, cột `body` có `cpu_ms` và `io_ms`, `cpu_pid<PID>` có số liệu.

## 4. File cấu hình sweep

Chép `sweep.example.json` thành `sweeps/<mech>_<ratio>.json` và điền:

| Khóa | Giá trị |
|---|---|
| `name` | `<mech>_<ratio>`, ví dụ `mech1_io40` (mech1 / mech2 / mech3) |
| `url` | URL service **có đủ query**, ví dụ `"http://127.0.0.1:<port>/work?cpu_ms=<S>&io_ms=<D>"` (trong JSON không bị lỗi `&` như trên shell) |
| `out_dir` | `../data/raw/<mech>/<ratio>` |
| `service_pid` | để `[]`, truyền `--service-pid` trên dòng lệnh (mỗi lần khởi động PID đổi) |
| `pin_cpus` | `"<lõi loadgen>"` |
| các khóa còn lại | giá trị đã chốt: `rates`, `repetitions`, `duration`, `warmup`, `timeout`, `pause`, `base_seed`, `cpu_interval`, `spin_ms` |

`base_seed` **giống nhau** cho cả 3 cơ chế, nên cả 3 nhận đúng cùng một chuỗi thời điểm đến. Giữa các cơ chế chỉ khác `name`, `url`, `out_dir`. Commit file cấu hình (nhỏ), nó là bằng chứng đã chạy gì.

## 5. Chạy

```bash
python sweep.py sweeps/<mech>_<ratio>.json --dry-run
python sweep.py sweeps/<mech>_<ratio>.json --service-pid <PID>
```

- Khởi động lại service khi đổi tỉ lệ CPU/I/O, không khởi động lại giữa các mức λ (trừ khi quy trình đã chốt nói khác).
- Nếu service bị sập giữa chừng: ghi lại, khởi động lại, chỉ chạy lại các lần còn thiếu.

## 6. Kiểm tra mọi lần chạy trước khi bàn giao

```bash
python summarize.py ../data/raw/<mech>/<ratio> --csv ../data/processed/<mech>_<ratio>_summary.csv
```

Một lần chạy chỉ dùng được khi:
- `gap_sent_cv` gần `gap_sched_cv`, và `lag_p99` nằm trong ngưỡng theo mức tải: so với S khi chưa bão hòa, so với thời gian phản hồi trung bình khi quá tải (ngưỡng ở [service-spec.vi.md, Đầu ra và kiểm tra chất lượng](../docs/design/service-spec.vi.md#đầu-ra-và-kiểm-tra-chất-lượng));
- `cpu_loadgen` không vượt quá số lõi đã gắn, và bộ tạo tải không chạy trên lõi của service;
- `failed` = 0 khi chưa bão hòa (khi đã bão hòa thì có lỗi là bình thường, đó là kết quả chứ không phải bug).

Khi quá tải sâu (hàng nghìn request đang mở cùng lúc), chính bộ tạo tải bị trễ lịch và lần chạy không qua kiểm tra lag. Không dùng lần chạy đó để lấy số liệu; chỉ dùng để minh chứng service đã sụp. Xem [README.vi.md, Giới hạn khi quá tải sâu](README.vi.md#giới-hạn-khi-quá-tải-sâu).

Ghi lại mọi điều bất thường (sập, chạy lại, có việc chạy nền) trong `data/README.vi.md`, cạnh link dữ liệu.

## 7. Bàn giao

- Dữ liệu thô: tải `data/raw/<mech>/` lên drive chung, ghi link vào `data/README.vi.md`.
- Commit: file cấu hình sweep, `data/processed/<mech>_<ratio>_summary.csv`, và bằng chứng cơ chế đã bật (log khởi động, hoặc kết quả `/health` nếu service có).
- Trong README của service, ghi: phiên bản runtime, lệnh chạy, mặt nạ lõi, và kết quả hiệu chỉnh phần CPU.
