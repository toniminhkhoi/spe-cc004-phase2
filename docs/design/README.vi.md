# Thiết kế (bước 1–8)

**English:** [README.md](README.md)

Ghi lại các quyết định thiết kế đã chốt trong buổi họp. Mỗi mục ghi lý do hoặc nguồn.

**Đặc tả service chung:** [service-spec.vi.md](service-spec.vi.md) (endpoint, CPU/I/O, JSON, c, dãy λ, máy đo).

| Bước | Nội dung | File | Trạng thái |
|---|---|---|---|
| 1 | Goals & boundaries | | chưa chốt |
| 2 | Services & outcomes | | chưa chốt |
| 3 | Metrics | | chưa chốt |
| 4 | Parameters | | chưa chốt |
| 5 | Factors | | chưa chốt |
| 6 | Evaluation technique | | chưa chốt |
| 7 | Workload | | chưa chốt |
| 8 | Experiment design | | chưa chốt |

## Các điểm cần chốt trong buổi họp

1. Kiểu service (A/B/C/D) và các tỉ lệ CPU/I/O sẽ thử.
2. Phần CPU là thao tác gì, tính theo thời gian hay theo số vòng lặp.
3. Máy đo (số lõi, RAM, hệ điều hành) và cách giới hạn số lõi cho service.
4. Các chỉ số đo.
5. Các mức λ, thời gian mỗi lần đo, số lần lặp.

## Bảng ký hiệu

Mọi ký hiệu dùng trong báo cáo phải có ở đây trước.

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| | | |

## Đề xuất tích hợp phần 1

[Đặc tả service và bàn giao](service-spec.md) tổng hợp hợp đồng đang hiện thực và lựa chọn workload đề xuất. [Nội dung gửi nhóm](group-proposal.vi.md) liệt kê các điểm cần thống nhất. Các bước 1–8 ở bảng trên chưa được tự đánh dấu là nhóm đã duyệt.
