# Cơ chế 1: Single thread (Phần 1)

**English:** [README.md](README.md)

Đo service theo hướng dẫn [loadgen/MEASURING.vi.md](../../loadgen/MEASURING.vi.md).

Nền tảng: Node.js hoặc Python asyncio _(chờ chốt)_.

## Kiểm tra cơ chế

- Node.js: chạy bình thường, **không** dùng `cluster` hay `worker_threads`.
- Python asyncio: một event loop, không đẩy phần CPU sang thread pool.

## Cài đặt

_(điền phiên bản runtime, lệnh cài)_

## Chạy

_(lệnh chạy, các tham số)_

## Hiệu chỉnh phần CPU

_(lệnh hiệu chỉnh, kết quả đo, máy đo)_
