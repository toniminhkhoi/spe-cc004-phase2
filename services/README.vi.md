# Services

**English:** [README.md](README.md)

Cùng **một service**, viết bằng 3 cơ chế. Giao thức và workload phải thống nhất; overhead runtime/HTTP khác nhau vẫn là yếu tố gây nhiễu cần ghi nhận.

## Giao diện chung theo mô tả nhóm

- Một endpoint, ví dụ `GET /work`.
- Mỗi request làm: phần tính toán CPU, rồi phần chờ I/O (sleep bất đồng bộ), rồi trả về JSON ngắn.
- Các tham số (thời gian CPU, thời gian chờ I/O, cổng, số luồng...) truyền qua **biến môi trường hoặc query string**, không viết cứng.
- Tên tham số và định dạng JSON trả về: thống nhất giữa 3 phần trước khi viết code, ghi lại vào bảng dưới.

| Tham số | Ý nghĩa | Đơn vị | Truyền qua |
|---|---|---|---|
| _(chờ chốt)_ | | | |

## Hiệu chỉnh phần CPU

Bản cơ chế 2 và phần 1 hiện lấy mẫu thời lượng mũ rồi busy-wait bằng đồng hồ đơn điệu, không chuẩn hóa bằng số vòng lặp. Mỗi phần cần hiệu chỉnh mean/CV thực đo và timer; không tự đổi riêng một cơ chế sang workload khác.

## Mỗi thư mục cần có

- Code service.
- Cách cài đặt và chạy (README).
- Bằng chứng cơ chế đã bật đúng (log hoặc output kiểm tra).

## Hợp đồng để tích hợp

[Đặc tả service](../docs/design/service-spec.md) ghi API đang dùng ở cơ chế 2 và phần 1, đồng hồ, phân phối và đề xuất cấu hình. Chưa coi các lựa chọn mới là quyết định đã duyệt của nhóm. CPU hiện busy-wait theo thời gian, không cần chỉnh số vòng lặp; cần hiệu chỉnh mean/CV thực đo và timer.

PORT và THREADS là cấu hình bắt buộc theo thông báo nhóm; cơ chế 1 chỉ nhận THREADS=1. /work trả cpu_ms và io_ms, tắt worker/cpu_wait_ms trong benchmark chung. Xem docs/design/service-spec.md để phân biệt hợp đồng service với thông số thí nghiệm còn đề xuất.

Cập nhật 26/11/2026: nhóm đã chốt CPU busy-wait dừng theo CPU time của luồng; phần 1 dùng thread_time, còn cpu_ms response vẫn đo elapsed CPU-phase bằng perf_counter. Xem đặc tả song ngữ hiện tại; không dùng số đo clock cũ để validation clock mới.
