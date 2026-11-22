# Cơ chế 2: Nhiều kernel thread (Phần 2)

**English:** [README.md](README.md)

Đo service theo hướng dẫn [loadgen/MEASURING.vi.md](../../loadgen/MEASURING.vi.md).

Nền tảng: Bun.js (Workers) hoặc Python ≥ 3.13 free-threaded _(chờ chốt)_.

## Kiểm tra cơ chế

- Bun: mặc định JavaScript chạy một luồng. Phải dùng **Workers** để có nhiều luồng thật; ghi rõ cách chia request cho các worker.
- Python: dùng bản `python3.13t` / `python3.14t`. Khi khởi động in ra `sys._is_gil_enabled()`, kết quả phải là `False`.

## Cài đặt

_(điền phiên bản runtime, lệnh cài)_

## Chạy

_(lệnh chạy, các tham số, số luồng)_

## Hiệu chỉnh phần CPU

_(lệnh hiệu chỉnh, kết quả đo, máy đo)_
