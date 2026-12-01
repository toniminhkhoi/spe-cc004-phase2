# Verification (Phần 6)

**English:** [README.md](README.md)

Kiểm tra **code mô phỏng đúng** ("build the system right"): chạy bộ mô phỏng của Phần 5 (`simulation/co_engine.py`) trên sáu mô hình hàng đợi chuẩn, rồi so kết quả với công thức lý thuyết.

| File | Vai trò |
|---|---|
| `theory.py` | Giá trị lý thuyết ở trạng thái dừng cho M/M/1, M/M/1/K, M/M/∞, M/M/n/n, M/M/c, M/M/c/K, và M/M/c nối tiếp trễ cố định (cấu trúc của cơ chế 2) |
| `stats.py` | Phân vị Student t và khoảng tin cậy (chỉ dùng thư viện chuẩn) |
| `test_theory.py` | Unit test cho `theory.py` và `stats.py` |
| `run_verify.py` | Chạy mô phỏng cho từng kịch bản, tính khoảng tin cậy và so với lý thuyết |
| `configs/verify.json` | Các kịch bản và độ dài mỗi lần chạy |

## Ký hiệu

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| λ | tốc độ đến | req/s |
| S | thời gian phục vụ trung bình của phần CPU | s |
| μ | tốc độ phục vụ của một server, μ = 1/S | req/s |
| c | số server | – |
| K | sức chứa của hệ thống (đang chờ + đang phục vụ) | job |
| a | tải đưa vào, a = λ/μ | – |
| ρ | tải trên mỗi server, ρ = a/c | – |
| D | thời gian chờ I/O cố định | s |
| L, L_q | số job trung bình theo thời gian trong trạm CPU, trong hàng đợi | job |
| W, W_q | thời gian phản hồi trung bình, thời gian chờ trước khi được phục vụ (job được nhận) | s |
| U | độ bận, số server bận trung bình / c | – |
| P_b | xác suất một job đến bị từ chối | – |
| X | thông lượng, số job xong trong cửa sổ đo / độ dài cửa sổ | req/s |
| R_p90 | phân vị 90 của thời gian phản hồi | s |
| R | số lần lặp độc lập | – |

## Phương pháp

### 1. Kiểm tra giá trị tham chiếu

`theory.py` là "thước đo" cho bộ mô phỏng, nên phải kiểm tra nó trước (`test_theory.py`):

- giá trị tính tay (M/M/1 với λ = 50, μ = 100; Erlang B với n = 4, a = 3);
- công thức của các trường hợp riêng khớp với tổng tổng quát của M/M/c/K: M/M/1/K = M/M/c/K với c = 1, M/M/n/n = M/M/c/K với K = c;
- M/M/1/K và M/M/c/K tiến về M/M/1 và M/M/c khi K lớn;
- định luật Little L = X·W và W = W_q + S đúng cho mọi mô hình;
- phân vị t khớp bảng tra (df = 2, 9, 29).

### 2. Kịch bản

Mỗi mô hình trong sáu mô hình chạy ở ba mức tải: nhẹ, vừa, nặng (lớn hơn 1 với các mô hình có K hữu hạn, vì chúng vẫn ổn định). S = 10 ms ở mọi kịch bản, bằng S trong service contract; c = 4 và K = 12 theo số lõi đề xuất. Các giá trị nằm trong [configs/verify.json](configs/verify.json).

Thêm hai cấu trúc để kiểm tra những phần của engine mà sáu mô hình không dùng tới:

- **tandem**: trạm CPU rồi tới trễ cố định D = 40 ms, với `post_io_returns_to_cpu = false` (cấu trúc của cơ chế 2). Thời gian phản hồi của mỗi job bằng thời gian phản hồi M/M/c cộng đúng D, nên W và R_p90 tăng thêm D, còn mọi chỉ số của trạm CPU giữ nguyên.
- **feedback**: như trên, nhưng `post_io_returns_to_cpu = true` (cơ chế 1 và 3). Không có công thức đóng, nên chỉ kiểm tra các định luật đúng với mọi trạm work-conserving: định luật độ bận U = λS/c, cân bằng luồng X = λ, và định luật Little L = λ_obs · (W_q1 + S + W_q2) trên chính đầu ra của bộ mô phỏng.

### 3. Độ dài mỗi lần chạy và số lần lặp

- Khởi động 100 s, cửa sổ đo 1000 s, R = 10 lần lặp độc lập cho mỗi kịch bản.
- Lần lặp r của kịch bản i dùng arrival seed `base_seed + 1000·i + r`, service seed = arrival seed + 100000, nên mọi dòng ngẫu nhiên đều khác nhau.
- Khởi động: trường hợp ổn định nặng nhất (M/M/1, ρ = 0,9) có thời gian phản hồi trung bình 100 ms; 100 s khoảng gấp 1000 lần.
- Cửa sổ đo được chọn để nửa độ rộng khoảng tin cậy 95 % của W chỉ cỡ vài phần trăm giá trị trung bình ở các trường hợp nặng; nửa độ rộng thực tế có trong bảng kết quả.

### 4. Tiêu chí "khớp"

Với mỗi chỉ số: lấy trung bình qua R lần lặp và khoảng tin cậy Student t hai phía 95 % với R − 1 bậc tự do (các lần lặp độc lập, nên trung bình của từng lần là i.i.d.). Kiểm tra đạt nếu giá trị lý thuyết nằm trong khoảng.

Lý do chọn: đây là phép kiểm tra chuẩn cho câu hỏi "bộ mô phỏng có ước lượng kỳ vọng này mà không bị lệch không". Một ngưỡng cố định như "sai dưới 5 %" thì phải tự giải thích vì sao chọn 5 %, và không tính tới việc mỗi chỉ số nhiễu nhiều hay ít.

Hệ quả: dù bộ mô phỏng đúng, mỗi khoảng vẫn có xác suất khoảng 5 % không chứa giá trị thật. Với N phép kiểm tra khoảng, trượt vài cái là bình thường. Vì vậy báo cáo ghi thêm P(trượt ít nhất m trên N) theo mô hình Binomial(N; 0,05); giá trị nhỏ (< 0,05) nghĩa là số lần trượt quá nhiều để coi là ngẫu nhiên. Cách tính này coi các phép kiểm tra là độc lập; đây chỉ là gần đúng, vì các chỉ số trong cùng một kịch bản có tương quan.

Các chỉ số mà lý thuyết cho bằng đúng 0 (L_q và W_q trong M/M/∞ và M/M/n/n, số job bị từ chối khi không có K, thời gian chờ sau I/O khi không có feedback) và bảo toàn job (sent = ok + dropped) được kiểm tra chính xác ở từng lần lặp.

### 5. Giới hạn

- Phần này chỉ cho thấy engine tái tạo đúng sáu mô hình và trạm trễ cố định. Nó **không** cho thấy mô hình nào mô tả đúng các service thật; đó là việc của validation (Phần 7).
- R_p90 chỉ được so ở nơi có công thức đóng (M/M/1, M/M/∞ và tandem với c = 1).
- Cấu trúc feedback chỉ được kiểm tra qua các định luật tổng quát, không có công thức đóng đầy đủ.

## Chạy

Python 3.10 trở lên, chỉ dùng thư viện chuẩn. Chạy từ thư mục gốc của repo:

```bash
python -m unittest verification/test_theory.py -v
python verification/run_verify.py --config verification/configs/verify.json \
    --out data/processed/verification --jobs 8
```

`--jobs` là số tiến trình chạy song song (mỗi tiến trình một lần mô phỏng). `--only TÊN ...` chỉ chạy một số kịch bản. Config đầy đủ gồm 22 × 10 = 220 lần chạy.

File đầu ra trong `--out`:

| File | Nội dung |
|---|---|
| `verify_runs.csv` | Mỗi lần chạy một dòng: dòng tóm tắt của bộ mô phỏng, thêm `scenario`, `model`, `rep` |
| `verify_checks.csv` | Mỗi phép kiểm tra một dòng: lý thuyết, trung bình mô phỏng, khoảng tin cậy, sai số tương đối, đạt hay không |
| `verify_report.md` | Như trên, dạng bảng Markdown, kèm số liệu tổng hợp |

Mã thoát là 1 nếu có phép kiểm tra chính xác nào không đạt.

## Kết quả

Chạy ngày 01/12/2026 với config trên (22 kịch bản × 10 lần lặp, mất 1134 s với `--jobs 12`). Bảng đầy đủ: [data/processed/verification/verify_report.md](../data/processed/verification/verify_report.md).

| | Kết quả |
|---|---|
| Kiểm tra khoảng tin cậy | 127 / 129 chứa giá trị lý thuyết |
| Kiểm tra chính xác (giá trị 0, bảo toàn job) | 49 / 49 đạt |
| P(trượt ≥ 2 trên 129) nếu bộ mô phỏng đúng | 0,990 |
| Sai số tương đối lớn nhất của một trung bình | 7,3 % (P_b của M/M/1/K ở ρ = 0,5, lý thuyết 4,9·10⁻⁴; sự kiện hiếm, nửa độ rộng khoảng tin cậy 23 %, giá trị lý thuyết vẫn nằm trong khoảng) |
| Sai số tương đối lớn nhất của các chỉ số còn lại | < 2 % |

Hai lần trượt:

| Kịch bản | Chỉ số | Lý thuyết | Mô phỏng (khoảng tin cậy 95 %) |
|---|---|---|---|
| M/M/1, ρ = 0,9 | U | 0,9000 | 0,8965 ± 0,0029 |
| M/M/n/n, a = 1 | X | 98,46 | 98,24 ± 0,14 |

Cả hai lệch dưới 0,4 %, và 2 lần trượt trên 129 còn ít hơn mức ≈ 6,5 lần dự kiến ở mức tin cậy 95 %. Trong mỗi kịch bản đó, các chỉ số còn lại (L, W, P_b...) đều nằm trong khoảng. Vì vậy hai lần trượt được coi là dao động do lấy mẫu, không phải lỗi.

Kết luận: với sáu mô hình và trạm trễ cố định, ước lượng của bộ mô phỏng phù hợp với giá trị lý thuyết. Cấu trúc feedback thỏa định luật độ bận, cân bằng luồng và định luật Little.
