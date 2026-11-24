# Validation và phân tích (Phần 7)

**English:** [README.md](README.md)

Kiểm tra **mô hình đúng với thực tế** ("build the right system"): mô phỏng khớp số đo thật của **từng** cơ chế.

## Việc cần làm

- Đọc số đo thô từ `data/raw/`, tổng hợp vào `data/processed/`.
- Tính trung bình và khoảng tin cậy cho mỗi mức λ.
- Chạy lại mô hình (Phần 5) với thông số đo được, so với số đo thật.
- Vẽ biểu đồ so sánh 3 cơ chế.
- Cơ chế nào không validate được thì không dùng mô phỏng để kết luận về nó; ghi rõ hạn chế.

Có thể chuẩn bị script trước với dữ liệu giả, nhưng phải ghi rõ là dữ liệu giả và không đưa vào báo cáo.

## Chạy

_(lệnh chạy, tham số)_

## Bàn giao phần 1

Gói `data/processed/mech1-revised/` liên kết raw qua plan và manifest, có CI từng nhóm, flags từng lần và plots riêng cơ chế 1. Đọc [đặc tả](../docs/design/service-spec.md) và trạng thái dữ liệu; không ghép pilot cũ 5 ms với workload mới, không coi CI transient overload là CI trạng thái dừng. Các lần bị flag vẫn được giữ trong aggregate để người phân tích quyết định công khai.
