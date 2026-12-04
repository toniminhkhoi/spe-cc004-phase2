# SPE-CC-004, Phase 2 (CO3007)

**English:** [README.md](README.md)

Repo của nhóm SPE-CC-004, môn CO3007 Đánh giá hiệu năng hệ thống, HK261.

**Đề tài:** một service HTTP bất đồng bộ chạy trên event loop, được đo và mô hình hóa với ba
cơ chế. Mỗi request tốn một lượng CPU theo phân phối mũ có trung bình S, sau đó chờ một
khoảng cố định D để giả lập I/O, rồi trả về một JSON ngắn.

| Cơ chế | Hiện thực | Thư mục |
|---|---|---|
| 1 Single thread | Python asyncio, một event loop | [services/mech1-single](services/mech1-single) |
| 2 Nhiều kernel thread | Python 3.14t (tắt GIL), event loop + pool 4 luồng | [services/mech2-kernel](services/mech2-kernel) |
| 3 Nhiều virtual thread | Java 25, Spring Boot, Project Loom, 4 carrier thread | [services/mech3-virtual](services/mech3-virtual) |

Các service được đo bằng bộ tạo tải open-loop Poisson, mô hình hóa trên BkiTevSim; bộ mô
phỏng được verify với công thức của sáu mô hình hàng đợi, và mô hình được validate với số đo
thật. Báo cáo nằm ở [docs/report/latex](docs/report/latex).

> Repo để **Private**. Giấy phép BkiTevSim chỉ cho dùng cá nhân để học CO3007.

## Thành viên

| STT | Thành viên | MSSV | Phần |
|---|---|---|---|
| 1 | Nguyễn Tuấn Ngọc | 2352815 | Thiết kế Phase 1; soát cuối Phase 2 |
| 2 | Nguyễn Lê Khải Tú | 2453384 | Thiết kế Phase 1; soát cuối Phase 2 |
| 3 | Bế Nguyễn Đăng Khoa | 2352548 | Phần 2: cơ chế 2 |
| 4 | Huỳnh Vỹ Quốc | 2353025 | Phần 1: cơ chế 1 |
| 5 | Phạm Lê Minh Khôi | 2352622 | Phần 4: bộ tạo tải và đo đạc |
| 6 | Trịnh Võ Minh Tuấn | 2453370 | Phần 3: cơ chế 3 |
| 7 | Nguyễn Tuấn Kiệt | 2352652 | Phần 6: verification |
| 8 | Trần Anh Quân | 2353014 | Phần 7: validation và phân tích |
| 9 | Trần Đức Phú | 2452971 | Phần 5: mô hình mô phỏng |

## Cấu trúc

```
.
├── docs/
│   ├── design/service-spec.vi.md  đặc tả service chung và máy đo
│   └── report/latex/              báo cáo Phase 2 (LaTeX, mỗi mục một file)
├── services/      3 service, mỗi cơ chế một thư mục                    (Phần 1, 2, 3)
├── loadgen/       bộ tạo tải open-loop, chạy sweep, tổng hợp           (Phần 4)
├── simulation/    mô hình hàng đợi trên BkiTevSim                      (Phần 5)
├── verification/  so công thức hàng đợi với bộ mô phỏng                (Phần 6)
├── analysis/      validation với số đo, thống kê, biểu đồ              (Phần 7)
└── data/
    ├── raw/        126 lần đo thô chính thức (xem data/README.vi.md)
    └── processed/  file tổng hợp, log hiệu chỉnh, kết quả validation
```

## User manual

README của mỗi thư mục là user manual của phần đó: cách cài, cách chạy, cách kiểm tra.
Bắt đầu từ [docs/design/service-spec.vi.md](docs/design/service-spec.vi.md) (service phải làm
gì), rồi [loadgen/MEASURING.vi.md](loadgen/MEASURING.vi.md) (cách đo một service). Mục 15 của
báo cáo gom các lệnh chạy.

Toàn bộ số đo chính thức chạy trên một máy: laptop Intel Core i7-13620H, WSL2 Ubuntu 24.04
(service trên CPU 0, 2, 4, 6; bộ tạo tải trên CPU 8 đến 11). Xem đặc tả và Mục 9 của báo cáo.

## Quy tắc nhóm đã theo (rút kinh nghiệm Phase 1)

- Ký hiệu nào cũng được định nghĩa trước khi dùng (báo cáo, Phụ lục A).
- Số nào cũng có nguồn: đo được (file nào), tính được (công thức nào), hoặc nhóm tự chọn kèm
  lý do.
- Mọi thứ là tham số: thời gian CPU, thời gian I/O, tốc độ đến, số luồng truyền qua tham số
  hoặc biến môi trường, không viết cứng.
- Ai làm phần nào tự viết phần đó trong báo cáo và user manual.
- Commit message viết bằng tiếng Anh. Toàn bộ nhánh làm việc đã được merge vào `main` ngày
  2/12/2026; `main` là bản nộp.
