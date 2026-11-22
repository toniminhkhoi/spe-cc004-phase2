# SPE-CC-004 – Phase 2 (CO3007)

**English:** [README.md](README.md)

Repo của nhóm SPE-CC-004, môn CO3007 – Đánh giá hiệu năng hệ thống, HK261.

**Đề tài Phase 2:** thiết kế, hiện thực, đo đạc và mô phỏng một hệ thống bất đồng bộ dùng event loop, so sánh 3 cơ chế:

| Cơ chế | Mô tả | Thư mục |
|---|---|---|
| 1 | Single thread (Node.js hoặc Python asyncio) | [services/mech1-single](services/mech1-single) |
| 2 | Nhiều kernel thread (Bun.js Workers hoặc Python free-threaded) | [services/mech2-kernel](services/mech2-kernel) |
| 3 | Nhiều virtual thread (Java Spring + Project Loom) | [services/mech3-virtual](services/mech3-virtual) |

Công cụ mô phỏng phải được **verify** (so với công thức lý thuyết) và **validate** (so với số đo thật) trước khi dùng để so sánh.

**Hạn nộp Phase 2:** hết ngày 3/12/2026.

> Repo để **Private**. Giấy phép BkiTevSim chỉ cho dùng cá nhân để học CO3007.

## Cấu trúc

```
.
├── docs/
│   ├── meetings/      biên bản họp
│   ├── design/        thiết kế bước 1–8 (goals, metrics, workload, experiment design...)
│   └── report/        báo cáo cuối, sơ đồ kiến trúc, user manual
├── services/          3 service cùng logic, mỗi cơ chế một thư mục   (Phần 1, 2, 3)
├── loadgen/           bộ tạo tải open-loop + thu số đo               (Phần 4)
├── simulation/        mô hình hàng đợi trên bộ mô phỏng              (Phần 5)
├── verification/      công thức lý thuyết, so với mô phỏng           (Phần 6)
├── analysis/          validation, khoảng tin cậy, biểu đồ            (Phần 7)
└── data/
    ├── raw/           số đo thô (KHÔNG commit, xem data/README.vi.md)
    └── processed/     số liệu đã tổng hợp, dung lượng nhỏ
```

## Phân công

| Phần | Nội dung | Người phụ trách | Nhánh |
|---|---|---|---|
| 1 | Cơ chế 1: service + đo | _(điền sau khi vote)_ | `mech1` |
| 2 | Cơ chế 2: service + đo | | `mech2` |
| 3 | Cơ chế 3: service + đo | | `mech3` |
| 4 | Bộ tạo tải + đo đạc | | `loadgen` |
| 5 | Mô hình mô phỏng | | `simulation` |
| 6 | Verification | | `verification` |
| 7 | Validation + phân tích | | `analysis` |
| – | Soát cuối (ký hiệu, nguồn số liệu) | | – |
| – | Ghép bài và nộp | | – |

## Quy trình làm việc với Git

1. Mỗi phần làm trên **nhánh riêng** (tên nhánh như bảng trên), tạo từ `main`:
   ```bash
   git checkout main
   git pull
   git checkout -b <ten-nhanh>
   ```
2. Commit nhỏ. **Commit message viết bằng tiếng Anh**, ghi rõ làm gì.
3. Push nhánh lên và mở **Pull Request** vào `main`. Cần ít nhất **1 người khác Approve** mới được merge.
4. Mỗi phần việc là một **Issue** trên GitHub, PR ghi `Closes #<số issue>`.
5. Không commit file dữ liệu lớn, file build, môi trường ảo (đã có `.gitignore`).

## Quy tắc chung (rút kinh nghiệm Phase 1)

- Mọi ký hiệu, thuật ngữ phải **định nghĩa trước khi dùng**.
- Mọi con số phải có **nguồn**: đo được, tính được, hoặc nhóm tự chọn và ghi lý do.
- **Mọi thứ có tham số**: thời gian CPU, thời gian chờ I/O, λ, số luồng... truyền vào qua tham số hoặc biến môi trường, không viết cứng trong code.
- Ai làm phần nào **tự viết phần đó** trong báo cáo và user manual, bằng lời của mình.
- Không thêm khái niệm ngoài đề nếu không thật sự cần.

## Các câu hỏi đang chờ thầy trả lời

- [ ] Dùng BkiTevSim hay được dùng công cụ mô phỏng khác?
- [ ] Có cần hiện thực đủ 6 mô hình hàng đợi (Mục 2.1 đề gốc) không?
- [ ] Hồ sơ nộp có giữ như Mục 6.2 đề gốc không?
