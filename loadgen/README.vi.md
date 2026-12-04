# Bộ tạo tải và đo đạc (Phần 4)

**English:** [README.md](README.md)

Bộ tạo tải HTTP open-loop với luồng đến Poisson, lấy mẫu % CPU của tiến trình service, script chạy nhiều mức tải, và script tóm tắt nhanh kết quả.

**Phần 1–3: làm theo [MEASURING.vi.md](MEASURING.vi.md) để đo service của mình.**

| File | Dùng để |
|---|---|
| `loadgen.py` | Chạy **một** mức tải, ghi kết quả thô |
| `sweep.py` | Chạy nhiều mức λ × số lần lặp theo file cấu hình JSON (giữ một PID cố định) |
| `run_official_sweep.py` | Wrapper tái lập quy trình 126 lần đo chính thức: chạy `loadgen.py` từng run theo đúng lịch shuffle của `sweep.py`, tự restart service sau các run quá tải ($\rho \ge 1$) và chạy JIT warm-up cho Mech 3 (hỗ trợ `--dry-run`) |
| `summarize.py` | Tóm tắt một hoặc nhiều lần chạy, kiểm tra luồng đến |
| `check_timer.py` | Đo xem `asyncio.sleep` thật sự ngủ bao lâu trên máy này (chạy trên máy đo) |
| `dev_server.py` | Server giả để thử script. **Không phải** service được đo |
| `sweep.example.json` | Cấu hình mẫu để chạy thử với `dev_server.py` (các số trong đó không phải quyết định thí nghiệm) |

## Cách hoạt động

- Trước khi chạy, gửi thử một request tới URL. Nếu không nhận được HTTP 2xx (sai URL, thiếu query, service chưa chạy) thì dừng ngay. Kết quả lần thử ghi trong `_meta.json` (`precheck`).
- Request thứ *i* được hẹn gửi lúc T<sub>i</sub> = T<sub>i-1</sub> + X<sub>i</sub>, với X<sub>i</sub> lấy ngẫu nhiên theo phân phối mũ tham số λ (`--rate`). Như vậy luồng đến là Poisson.
- Mỗi request được gửi đúng thời điểm hẹn, **không chờ** phản hồi của các request trước (open-loop). Không giới hạn số kết nối mở.
- Một lần chạy chia làm giai đoạn khởi động `[0, warmup)` và cửa sổ đo `[warmup, warmup + duration)`. Mỗi request được gắn nhãn giai đoạn để lúc phân tích bỏ phần khởi động.
- Gửi xong request cuối, bộ tạo tải chờ mọi request xong hoặc hết `--timeout`.
- Seed ngẫu nhiên luôn được ghi lại, nên chạy lại được với đúng các thời điểm đến cũ.

## Cài đặt

Python 3.10 trở lên.

```bash
cd loadgen
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## Chạy trên WSL2 (Ubuntu)

Đo thật thì chạy trên Linux hoặc WSL2, không chạy trên Windows (xem [Độ chính xác khi gửi](#độ-chính-xác-khi-gửi)).

**Cài đặt một lần** (trong terminal Ubuntu):
```bash
sudo apt update && sudo apt install -y python3.12-venv python3-pip
cd ~
git clone https://github.com/toniminhkhoi/spe-cc004-phase2.git
cd spe-cc004-phase2/loadgen
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Để repo trong thư mục nhà của Linux (`~`), không để trong `/mnt/c` hay `/mnt/f`: truy cập file ở đó chậm, và sẽ dùng chung `.venv` với Windows.

**Mỗi lần dùng:**
```bash
wsl -d Ubuntu                      # gõ trong PowerShell / cmd của Windows
cd ~/spe-cc004-phase2/loadgen
source .venv/bin/activate
python summarize.py --help         # kiểm tra chạy được
```

- Sửa code bằng VS Code: gõ `code ~/spe-cc004-phase2` trong Ubuntu (dùng extension WSL của VS Code).
- Bản repo trên Windows và bản trong WSL là hai bản riêng. Sửa ở bản nào thì commit và push từ bản đó, rồi `git pull` ở bản kia.
- Chạy **cả** service **và** bộ tạo tải trong WSL2. Không chạy lẫn Windows với WSL2, vì request sẽ đi qua mạng ảo giữa hai bên và bị cộng thêm độ trễ.

## Chạy một mức tải

```bash
python loadgen.py --url "http://HOST:PORT/work?cpu_ms=S_MS&io_ms=D_MS" --rate LAMBDA --duration D --warmup W \
    --timeout T --out-dir ../data/raw/RUN_DIR --tag RUN_NAME \
    --service-pid SERVICE_PID --cpu-interval S --seed N
```

URL theo [đặc tả service](../docs/design/service-spec.vi.md) phải có đủ query. **Đặt URL trong dấu nháy kép**: không có nháy, shell hiểu `&` là "chạy nền" và cắt mất phần sau.

| Tham số | Ý nghĩa | Bắt buộc |
|---|---|---|
| `--url` | URL cần gửi | có |
| `--rate` | λ, số request mỗi giây | có |
| `--duration` | Độ dài cửa sổ đo, giây | có |
| `--warmup` | Độ dài giai đoạn khởi động trước cửa sổ đo, giây (0 = không có) | có |
| `--timeout` | Thời gian chờ tối đa mỗi request, giây. Quá thời gian này thì ghi là lỗi | có |
| `--out-dir`, `--tag` | Thư mục kết quả và tiền tố tên file | có |
| `--seed` | Seed ngẫu nhiên. Bỏ trống thì tự sinh và ghi vào `_meta.json` | không |
| `--arrivals` | `poisson` (mặc định) hoặc `deterministic` (cách đều 1/λ, để gỡ lỗi) | không |
| `--service-pid` | PID tiến trình service cần đo CPU. Lặp lại được | không |
| `--cpu-interval` | Chu kỳ lấy mẫu CPU, giây. Cần có để ghi CPU | không |
| `--pin-cpus` | Gắn bộ tạo tải vào các lõi này, ví dụ `6,7` (Linux, Windows) | không |
| `--spin-ms` | Xem [Độ chính xác khi gửi](#độ-chính-xác-khi-gửi) | không (mặc định 0) |
| `--save-body` | Lưu 200 ký tự đầu của phản hồi (ví dụ để kiểm tra có `cpu_ms` và `io_ms`) | không |

Tìm PID của service: Linux `pgrep -f <tên>`, Windows `Get-Process <tên>` trong PowerShell.

## Chạy nhiều mức tải

Chép `sweep.example.json`, điền các giá trị nhóm đã chốt, rồi:

```bash
python sweep.py my_sweep.json --dry-run          # chỉ in kế hoạch chạy
python sweep.py my_sweep.json --service-pid PID  # chạy thật
```

- Mỗi cặp (mức λ, lần lặp) là một lần chạy. Lần chạy thứ *i* dùng seed `base_seed + i`.
- `"shuffle": true` chạy các mức theo thứ tự ngẫu nhiên (có seed), để máy nóng dần hay việc chạy nền không trùng với chiều tăng λ.
- `pause` là thời gian nghỉ giữa hai lần chạy để service xử lý hết request còn tồn.
- Tên kết quả: `<name>_r<rate>_rep<k>` (dấu chấm trong rate đổi thành `p`, ví dụ `r12p5`).

## File kết quả

Ghi vào `--out-dir`, thường đặt trong `data/raw/` (không commit lên git).

**`<tag>_requests.csv`**: mỗi request một dòng. Mọi thời điểm tính bằng giây kể từ lúc bắt đầu chạy (đồng hồ độ phân giải cao).

| Cột | Ý nghĩa |
|---|---|
| `req_id` | Số thứ tự |
| `phase` | `warmup` hoặc `measure` |
| `scheduled_s` | Thời điểm hẹn gửi |
| `sent_s` | Thời điểm thật sự giao request cho HTTP client |
| `done_s` | Thời điểm nhận đủ phản hồi, hoặc lúc gặp lỗi |
| `latency_s` | `done_s - sent_s` (thời gian phản hồi phía client) |
| `status` | Mã HTTP, để trống nếu lỗi |
| `error` | Trống, `timeout`, hoặc loại lỗi kết nối |
| `body` | Nội dung phản hồi, chỉ có khi dùng `--save-body` |

**`<tag>_cpu.csv`**: mỗi lần lấy mẫu, mỗi đối tượng một dòng.

| Cột | Ý nghĩa |
|---|---|
| `t_s` | Thời điểm lấy mẫu |
| `target` | PID của service, `loadgen` (chính bộ tạo tải) hoặc `system` |
| `cpu_pct` | Với tiến trình: % CPU cộng trên các lõi (2 lõi bận hết = 200). Với `system`: trung bình trên mọi lõi (0–100) |
| `num_threads`, `rss_bytes` | Số thread và bộ nhớ đang dùng của tiến trình |

**`<tag>_meta.json`**: mọi tham số, seed đã dùng, thời điểm bắt đầu và thông tin máy (hệ điều hành, số lõi, RAM, phiên bản thư viện).

## Kiểm tra một lần chạy

```bash
python summarize.py ../data/raw/RUN_DIR [thêm đường dẫn...] [--csv summary.csv]
```

Đường dẫn có thể là một thư mục (mọi lần chạy trong đó), tiền tố của một lần chạy, hoặc bất kỳ file kết quả nào của lần chạy.

Chỉ dùng các request `measure`. Script in ra số lượng (sent; ok = HTTP 2xx; failed), thông lượng, thời gian phản hồi mean / p50 / p90 / p99 / max (cách nearest-rank), % CPU trung bình, và:

- `gap_sched_*`, `gap_sent_*`: trung bình và hệ số biến thiên (CV = độ lệch chuẩn / trung bình) của khoảng cách giữa các thời điểm hẹn gửi và gửi thật. Với luồng Poisson, khoảng cách trung bình phải gần 1/λ và CV gần 1.
- `lag_*`: `sent_s - scheduled_s`, request rời bộ tạo tải trễ bao lâu.

Nếu `gap_sent_cv` lệch xa `gap_sched_cv`, hoặc `lag_p99` lớn so với thời gian phục vụ, nghĩa là bộ tạo tải không giữ đúng lịch, không nên dùng lần chạy đó.

## Độ chính xác khi gửi

Bộ hẹn giờ của hệ điều hành dùng cho `asyncio.sleep` có thể thô (trên Windows thường khoảng 15,6 ms). Khi đó request bị gửi theo cụm thay vì đúng thời điểm hẹn. `--spin-ms X` cho bộ tạo tải ngủ tới X ms trước thời điểm gửi, rồi canh bằng đồng hồ độ phân giải cao. Đổi lại, bộ tạo tải tốn tối đa một lõi CPU.

Kiểm tra trên máy của nhóm (Windows 11, Python 3.11, 22/11/2026, với `dev_server.py`, λ = 100):

| `--spin-ms` | `gap_sched_cv` | `gap_sent_cv` | `lag_p99` |
|---|---|---|---|
| 0 | 0,960 | 1,185 | 22,0 ms |
| 20 | 0,960 | 0,961 | 3,4 ms |

Kiểm tra chính lệnh ngủ (`python check_timer.py --sleep-ms 1 5 10 --samples 200`, cùng máy, cùng ngày):

| Hẹn ngủ | Windows 11, Python 3.11 (mean / p99) | WSL2 Ubuntu 24.04, Python 3.12 (mean / p99) |
|---|---|---|
| 1 ms | 15,70 / 16,59 ms | 1,11 / 1,15 ms |
| 5 ms | 15,60 / 16,64 ms | 5,13 / 5,21 ms |
| 10 ms | 15,67 / 16,62 ms | 10,14 / 10,21 ms |

Giá trị `--spin-ms` phải chọn và kiểm tra lại trên máy đo bằng `summarize.py`.

## Giới hạn khi quá tải sâu

Bộ tạo tải là một tiến trình với một event loop. Nó giữ đúng lịch khi chỉ có vài trăm request đang mở cùng lúc. Khi service đã sụp và hàng nghìn request đang chờ, vòng lặp còn phải xử lý các phản hồi trả về dồn theo cụm, nên request bắt đầu bị gửi trễ.

Kiểm tra trên máy của nhóm (WSL2, 28/11/2026, `cpu_ms=10&io_ms=40`, c = 4, `--spin-ms 2`, seed 42). `lag_p99` theo từng 2 giây của lần chạy:

| Service, λ = 440 | Số request đang mở cùng lúc | `lag_p99` | Cả lần chạy: `gap_sent_cv` / `gap_sched_cv`, `lag_p99` |
|---|---|---|---|
| mech2 (X = 393, OK hết) | tăng dần tới khoảng 720 | tối đa 4,9 ms | 1,011 / 1,001, 0,88 ms |
| mech3 (X = 145, 82% OK) | tới khoảng 720 | 0,2–0,7 ms | 1,466 / 1,001, 53 ms |
| | 1.400–4.200 | 16–143 ms ở một số cửa sổ | |

Ở λ ≤ 320, mọi lần chạy của cả hai cơ chế đều có `lag_p99` ≤ 0,21 ms.

Cách dùng những lần chạy như vậy:

- Lần chạy không qua quy tắc lọc thì không dùng để lấy số liệu (R, X khi khớp mô hình), như mọi lần chạy khác.
- Vẫn có thể dùng nó cho kết luận định tính "service sụp ở đây": độ trễ gửi (vài chục ms) nhỏ hơn rất nhiều so với thời gian phản hồi (vài giây), nên không thể giải thích việc thông lượng tụt.
- Khi báo cáo, ghi kèm số request đang mở, để người đọc thấy từ đâu bộ tạo tải không còn chính xác.

## Quy tắc khi đo thật

- Cùng máy, cùng cấu hình bộ tạo tải, cùng số lõi cho service ở cả 3 cơ chế.
- Bộ tạo tải không dùng chung lõi với service: dùng `--pin-cpus` và giới hạn service vào các lõi khác (`taskset` trên Linux, `start /affinity` trên Windows), hoặc chạy bộ tạo tải trên máy khác. Xem `cpu_loadgen` và `cpu_system` trong bản tóm tắt.
- Trên Windows, vấn đề bộ hẹn giờ cũng ảnh hưởng tới **lệnh sleep bất đồng bộ bên trong service** (phần chờ I/O giả lập). Nên đo trên Linux, hoặc đo thời gian sleep thật rồi dùng giá trị đó trong mô hình.
- Mỗi kết nối đang mở chiếm một file descriptor. Trên Linux, giới hạn mặc định thường là 1024 cho mỗi tiến trình, nên khi quá tải, service bị lỗi vì giới hạn này chứ không phải vì hàng đợi. Chạy service sau lệnh `ulimit -n $(ulimit -Hn)`. `loadgen.py` tự nâng giới hạn của nó, cảnh báo nếu giới hạn của service từ 1024 trở xuống, và ghi cả hai vào `_meta.json`.
- `latency_s` đo ở phía client, nên gồm cả thời gian mạng và độ trễ bên trong bộ tạo tải.
