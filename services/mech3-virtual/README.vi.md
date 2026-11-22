# Cơ chế 3: Nhiều virtual thread (Phần 3)

**English:** [README.md](README.md)

Đo service theo hướng dẫn [loadgen/MEASURING.vi.md](../../loadgen/MEASURING.vi.md).

Nền tảng: Java Spring Boot + Project Loom. Java 21 trở lên, nên dùng 24 trở lên.

## Kiểm tra cơ chế

- Bật `spring.threads.virtual.enabled=true`.
- In thông tin thread trong request (`Thread.currentThread()`) để xác nhận đang chạy trên virtual thread.
- Tránh khối `synchronized` trong đường xử lý request (có thể gây *pinning*).

## Cài đặt

_(điền phiên bản JDK, Spring Boot, công cụ build)_

## Chạy

_(lệnh chạy, các tham số)_

## Khởi động (warm-up)

JIT cần thời gian tối ưu code. Ghi rõ cách bỏ giai đoạn khởi động khi đo.

## Hiệu chỉnh phần CPU

_(lệnh hiệu chỉnh, kết quả đo, máy đo)_
