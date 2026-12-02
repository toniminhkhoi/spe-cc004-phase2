# Dữ liệu

**English:** [README.md](README.md)

- `raw/`: số đo thô từ bộ tạo tải. **Không commit** (đã chặn trong `.gitignore`). Chia sẻ qua Google Drive hoặc GitHub Release, ghi link vào đây.
- `processed/`: số liệu đã tổng hợp, dung lượng nhỏ, được commit.

## Quy ước đặt tên file

_(chờ chốt, ví dụ: `<co-che>_<ti-le-cpu-io>_<lambda>_<lan-lap>.csv`)_

## Link dữ liệu thô

_(điền sau)_

## Dữ liệu phần 1

`raw/mech1-revised/` và `processed/mech1-revised/` là thí nghiệm phát triển có cấu hình mới. Raw gồm CSV, metadata, log và snapshot; manifest trong processed kiểm tra tính toàn vẹn. Raw chưa upload, chưa có link chia sẻ. `mech1-pilot` là dữ liệu lịch sử 5 ms, không trộn vào kết quả mới; đọc `status.json` của từng gói trước khi sử dụng. Trạng thái completed chỉ nói script chạy xong, không xác nhận validation.

## Bản CPU-time hiện tại

Source/công cụ đã kiểm tra tích hợp tại processed/mech1-handoff-check-20261126, đọc handoff-status.json và integration-check.json. Đây là 8 lượt smoke, không phải benchmark cuối. Profile smoke.example.json xuất mech1-smoke-v1; pilot.example.json xuất mech1-thread-cpu-v1. Các gói mech1-pilot/mech1-revised là lịch sử. Raw cho gói bàn giao ở raw/mech1-handoff-check-20261126, chưa upload; manifest không thay thế raw.
