# Mô hình mô phỏng (Phần 5)

**English:** [README.md](README.md)

Mô hình hàng đợi cho 3 cơ chế, dùng thông số đo được từ hệ thống thật.

> Công cụ mô phỏng là BkiTevSim. Giải nén mã nguồn vào `simulation/bkitevsim/` (repo private, chỉ dùng trong nhóm).

## Giả thuyết mô hình (phải tự lập luận và kiểm chứng)

- Phần CPU là "server": cơ chế 1 có 1 server; cơ chế 2 và 3 cần xác định năng lực CPU hiệu dụng từ worker/carrier, số lõi cấp và số đo; không đồng nhất số virtual thread với số server CPU.
- Phần chờ I/O không chiếm worker CPU. Service hiện chờ cố định: delay station xác định, không mặc định M/M/∞; chỉ mô tả M/D/∞ khi arrivals tới trạm thỏa giả thiết Poisson. Xem [đặc tả tích hợp](../docs/design/service-spec.md) về callback event loop và sáu mô hình chuẩn.

## Cấu trúc dự kiến

- Loại sự kiện nào, LP nào, gửi nhận ra sao.
- Tham số đầu vào: λ, thời gian phục vụ trung bình của phần CPU và phần I/O, số server, thời gian mô phỏng, seed.
- Đầu ra: thời gian phản hồi từng request, thông lượng, độ bận server.

## Lưu ý BkiTevSim

- `wait_for(timeout)` trong `logical_coProcess.py` tính timeout theo **wall-clock**, và có lỗi biến `EVENT_TIMEOUT_ERROR` chưa khai báo. Không dùng timeout này để đo thời gian trong mô phỏng.
- Tách thời gian mô phỏng khỏi wall-clock.

## Chạy

_(lệnh chạy, tham số)_
