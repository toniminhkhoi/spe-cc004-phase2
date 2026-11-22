# Services

**English:** [README.md](README.md)

Cùng **một service**, viết bằng 3 cơ chế. Khác biệt đo được phải do **cơ chế**, không phải do code.

## Giao diện chung (đề xuất, chờ họp chốt)

- Một endpoint, ví dụ `GET /work`.
- Mỗi request làm: phần tính toán CPU, rồi phần chờ I/O (sleep bất đồng bộ), rồi trả về JSON ngắn.
- Các tham số (thời gian CPU, thời gian chờ I/O, cổng, số luồng...) truyền qua **biến môi trường hoặc query string**, không viết cứng.
- Tên tham số và định dạng JSON trả về: thống nhất giữa 3 phần trước khi viết code, ghi lại vào bảng dưới.

| Tham số | Ý nghĩa | Đơn vị | Truyền qua |
|---|---|---|---|
| _(chờ chốt)_ | | | |

## Hiệu chỉnh phần CPU

Phần CPU chuẩn hóa theo **thời gian**: mỗi ngôn ngữ tự chỉnh số vòng lặp sao cho thời gian khi không có tải bằng nhau. Mỗi thư mục cần có script hiệu chỉnh và ghi lại kết quả đo hiệu chỉnh.

## Mỗi thư mục cần có

- Code service.
- Cách cài đặt và chạy (README).
- Bằng chứng cơ chế đã bật đúng (log hoặc output kiểm tra).
