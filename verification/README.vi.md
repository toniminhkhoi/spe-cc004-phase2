# Verification (Phần 6)

**English:** [README.md](README.md)

Kiểm tra **code mô phỏng đúng** ("build the system right"): kết quả mô phỏng khớp công thức lý thuyết hàng đợi.

## Việc cần làm

- Script tính giá trị lý thuyết cho đủ 6 mô hình: M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K.
- Chạy mô phỏng của Phần 5 với cùng tham số, nhiều lần lặp, tính khoảng tin cậy.
- So sánh: giá trị lý thuyết có nằm trong khoảng tin cậy của mô phỏng không.
- Tiêu chí "khớp" phải ghi rõ cách chọn và lý do.

## Chạy

_(lệnh chạy, tham số)_

## Đầu vào từ phần 1

Xem [đặc tả tích hợp](../docs/design/service-spec.md). Kiểm thử HTTP và kiểm tra single-thread không thay verification sáu mô hình. Ca λS≥1 của service là hữu hạn, không so với công thức kỳ vọng dừng của M/M/1.
