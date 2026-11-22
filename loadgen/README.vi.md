# Bộ tạo tải và đo đạc (Phần 4)

**English:** [README.md](README.md)

**Nên làm trước**, vì Phần 1–3 cần để đo.

## Yêu cầu

- **Open-loop**: gửi theo tốc độ λ cố định, không đợi phản hồi mới gửi tiếp. Không dùng `wrk` mặc định (closed-loop).
- Khoảng cách giữa hai request ngẫu nhiên theo **phân phối mũ** (luồng đến Poisson).
- Chạy nhiều mức λ, mỗi mức lặp nhiều lần; bỏ giai đoạn khởi động.
- Ghi lại cho mỗi request: thời điểm gửi, thời điểm nhận, mã trả về.
- Ghi % CPU của tiến trình service trong lúc đo.
- Bộ tạo tải không tranh CPU với service (ghi rõ cách tách lõi hoặc tách máy).

Công cụ: k6 (`constant-arrival-rate`) hoặc script tự viết _(chờ chốt)_. Cần kiểm tra công cụ chọn có tạo được khoảng cách giữa các request theo phân phối mũ không, hay chỉ gửi đều.

## Tham số

| Tham số | Ý nghĩa |
|---|---|
| _(URL, λ, thời gian đo, thời gian warm-up, số lần lặp, seed...)_ | |

## Định dạng file kết quả

_(mô tả các cột CSV; file ghi vào `data/raw/`)_

## Chạy

_(lệnh chạy)_
