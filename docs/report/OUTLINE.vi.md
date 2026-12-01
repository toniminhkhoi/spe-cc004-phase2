# Dàn ý báo cáo Phase 2

**English:** [OUTLINE.md](OUTLINE.md)

File này là **dàn ý**, không phải bài viết. Mỗi mục ghi: ai viết, cần có gì, số liệu lấy từ đâu, hình nào cần chèn và làm hình đó thế nào. Ai phụ trách mục nào thì tự viết mục đó bằng lời của mình (xem [README.vi.md](README.vi.md)).

Hạn nộp: hết ngày 3/12/2026.

## A. Bài tập lớn này là gì

- **Đề gốc** (`hk261_dasyn_asspe.pdf`): xây dựng mô phỏng sự kiện rời rạc (DES) để mô hình hóa và đánh giá hệ thống có giao tiếp, thao tác bất đồng bộ. Ánh xạ tham số bài toán thật sang tham số hàng đợi. Làm theo quy trình 10 bước (Mục 1 của đề).
- **Phase 2 của nhóm** (giao lại ngày 19/11): so sánh 3 cơ chế bất đồng bộ trên cùng một service HTTP:

  | Cơ chế | Cách chạy phần CPU | Code |
  |---|---|---|
  | 1 Single thread | 1 event loop Python asyncio, c = 1 | `services/mech1-single` |
  | 2 Nhiều kernel thread | Python 3.14t tắt GIL, pool c = 4 kernel thread | `services/mech2-kernel` |
  | 3 Nhiều virtual thread | Java 25 Spring Boot + Loom, c = 4 carrier thread | `services/mech3-virtual` |

- **Cách làm:** đo hệ thống thật bằng bộ tạo tải open-loop Poisson (Phần 4), dựng mô hình hàng đợi trên BkiTevSim (Phần 5), **verify** mô phỏng với công thức (Phần 6), **validate** mô phỏng với số đo thật (Phần 7). Chỉ so sánh 3 cơ chế bằng mô phỏng sau khi verify và validate đạt.
- **BkiTevSim** chỉ dùng ở Phần 5–7 (mô phỏng). Phần 1–4 là đo hệ thống thật, không dùng BkiTevSim.
- **Hồ sơ nộp** (Mục 6.2 của đề): `Spe-Ass-final-SPE-CC-004.zip` gồm bài Phase 1, sơ đồ kiến trúc và class diagram, mô tả workload, mô tả thí nghiệm, validation và evaluation, user manual.
- **Chấm Phase 3** (Mục 7.2 của đề) xem: thiết kế bước 1–7, quy trình thí nghiệm bước 8, phân tích thống kê và trình bày bước 9–10. Vì vậy báo cáo phải đi đủ 10 bước và mỗi bước dễ tìm.

## B. Quy ước về hình

Có 3 loại hình, mỗi loại làm một cách:

| Loại | Làm bằng gì | Lưu ở đâu |
|---|---|---|
| **Sơ đồ** (kiến trúc, luồng request, sequence, class diagram) | Vẽ bằng [draw.io](https://app.diagrams.net) hoặc PlantUML. Class diagram Python sinh bằng `pyreverse`, Java bằng PlantUML hoặc IntelliJ (Diagrams → Show Diagram) | `docs/report/latex/figures/`, commit cả file nguồn (`.drawio`, `.puml`) lẫn file xuất (`.png`/`.svg`) |
| **Biểu đồ số liệu** | **Sinh bằng script** Python (matplotlib) đọc từ `data/processed/*.csv`. Không chụp màn hình Excel, không vẽ tay | Script ở `analysis/`, ảnh ra `docs/report/latex/figures/` |
| **Ảnh chụp màn hình** (bằng chứng: log khởi động, `/health`, `htop`, kết quả test) | Chụp terminal | `docs/report/latex/figures/` |

Quy tắc chung:
- Đặt tên theo mục: `H<mục>.<số>_<tên-ngắn>.png`, ví dụ `H13.1_R_vs_lambda.png`.
- Mỗi hình có **chú thích** ghi: hình cho thấy gì, dữ liệu lấy từ file nào, đo ngày nào, commit nào.
- Biểu đồ: trục có tên và đơn vị; mỗi cơ chế giữ **cùng một màu** trong mọi hình; có thanh khoảng tin cậy nếu có lặp; xuất PNG 300 dpi hoặc SVG.
- Ảnh chụp terminal: nền sáng, chữ đủ to, cắt sát nhưng phải thấy **cả lệnh lẫn kết quả**; không cắt bỏ dòng lỗi hay cảnh báo. Kết quả dài thì dán dạng chữ (khối code) thay vì chụp.
- Không chụp ảnh code. Cần trích code thì dán dạng chữ, ngắn.
- Mọi biểu đồ phải sinh lại được bằng một lệnh. Ghi lệnh đó trong user manual của Phần 7.

## C. Dàn ý báo cáo

Quy ước cho mọi mục:
- Ký hiệu nào cũng phải có trong bảng ký hiệu (Phụ lục 1) trước khi dùng.
- Số nào cũng ghi nguồn: đo được (file nào), tính được (công thức nào), hay nhóm tự chọn (lý do gì).
- Không dùng dữ liệu pilot làm kết quả cuối.
- Ghi đúng nghĩa từng loại lỗi: timeout ở client, kết nối bị từ chối, HTTP 400. Không gộp chung thành "drop".

### 0. Trang đầu
- Tên đề tài, nhóm SPE-CC-004, môn CO3007, HK261.
- Bảng thành viên: họ tên, MSSV, phần phụ trách, nhánh và PR tương ứng.

### 1. Mục tiêu và ranh giới hệ thống (bước 1)
- Người viết: _(điền)_.
- Câu hỏi nghiên cứu: với cùng một loại công việc CPU + chờ I/O, 3 cơ chế khác nhau thế nào về thời gian phản hồi, thông lượng, mức dùng CPU, và từ mức tải nào thì bão hòa.
- Ranh giới: từ lúc bộ tạo tải gửi request tới lúc nhận đủ phản hồi. Gồm: mạng loopback, hàng đợi kết nối, hàng đợi chờ luồng, pha CPU, chờ I/O, gửi phản hồi.
- Ngoài ranh giới: database, mạng thật, đĩa (I/O chỉ giả lập bằng timer).
- **Hình H1.1: ranh giới hệ thống.** Vẽ draw.io: khối bộ tạo tải → (loopback) → khối service có 2 ô "pha CPU" và "chờ I/O" → phản hồi về bộ tạo tải. Khoanh nét đứt quanh phần nằm trong ranh giới, ghi rõ R được đo từ đâu tới đâu.

### 2. Dịch vụ và kết quả có thể xảy ra (bước 2)
- Dịch vụ: `GET /work?cpu_ms=&io_ms=`, `GET /health`.
- Kết quả của một request: thành công (HTTP 200), lỗi đầu vào (400), timeout ở client, lỗi kết nối. Nói rõ cái nào xuất hiện trong thí nghiệm và vì sao.
- Nguồn: `docs/design/service-spec.md`.
- **Hình H2.1 (tùy chọn): ví dụ request và phản hồi.** Dán dạng chữ kết quả của `curl -s "http://127.0.0.1:<port>/work?cpu_ms=10&io_ms=40"` và một lần gọi thiếu tham số trả 400. Không cần chụp.

### 3. Chỉ số đo (bước 3)
- Thời gian phản hồi R: trung bình, p50, p90, p99. Định nghĩa: `done_s − sent_s` đo ở client.
- Thông lượng X: số request thành công chia thời lượng cửa sổ đo.
- Mức dùng CPU của service: số lõi trung bình.
- Tỉ lệ lỗi.
- Với mỗi chỉ số: định nghĩa, đơn vị, cách đo, file nào chứa nó.
- **Hình H3.1: dòng thời gian một lần chạy.** Vẽ draw.io: trục thời gian có giai đoạn warmup, cửa sổ đo, giai đoạn chờ request cuối; đánh dấu `scheduled_s`, `sent_s`, `done_s` của một request và chỉ ra R, lag nằm ở đâu. Hình này giúp người chấm hiểu ngay các cột trong CSV.

### 4. Tham số (bước 4)
- Tham số hệ thống: cơ chế, c, runtime và phiên bản, số lõi cấp cho service, máy đo.
- Tham số workload: λ, S, D, phân phối thời gian đến (Poisson), phân phối CPU (mũ, trung bình S), D cố định.
- Bảng: tham số, ký hiệu, giá trị, nguồn. Dùng bảng, không cần hình.

### 5. Yếu tố nghiên cứu (bước 5)
- Thay đổi: cơ chế (3 mức), λ (7 mức), D (2 mức: 0 và 40 ms).
- Giữ cố định: S, c, máy, cách chia lõi, cấu hình bộ tạo tải.
- Lý do chọn từng mức: λ theo ρ = 0,2; 0,5; 0,8; 1,1 cho năng lực 1/S và c/S (xem đặc tả); D = 0 để tách phần CPU, D = 40 để có I/O lớn hơn S.
- Bảng ma trận thí nghiệm: cơ chế × D × λ × số lần lặp, tổng số lần chạy. Dùng bảng, không cần hình.

### 6. Kỹ thuật đánh giá (bước 6)
- Dùng cả ba: đo, mô phỏng, giải tích. Vai trò của từng cái.
- Verification ("build the system right") và validation ("build the right system"): định nghĩa theo Mục 5.1 của đề, áp dụng ở đâu.
- Tách thời gian mô phỏng khỏi wall-clock trong BkiTevSim.
- **Hình H6.1: quy trình đánh giá.** Vẽ draw.io: hệ thống thật → đo (Phần 1–4) → tham số đo được → mô hình BkiTevSim (Phần 5) → verification với công thức (Phần 6) và validation với số đo (Phần 7) → so sánh 3 cơ chế. Đánh dấu chỗ nào là verification, chỗ nào là validation.

### 7. Mô tả workload (bước 7, hồ sơ 6.2)
- Người viết: Khôi + chủ đặc tả.
- Mỗi request: lấy T ~ Exp(trung bình S), busy-wait đến khi luồng dùng đủ T ms CPU, rồi chờ D ms không chiếm luồng, rồi trả JSON.
- Vì sao busy-wait phải dừng theo CPU time của luồng chứ không theo thời gian thực. Bằng chứng: 8 luồng trên 4 CPU, dừng theo thời gian thực cho X = 506 req/s, vượt giới hạn 400; dừng theo CPU time cho X = 390–395. Trình bày bằng bảng nhỏ.
- Tải đến: Poisson open-loop, cùng `base_seed` cho cả 3 cơ chế. Vì sao không dùng closed-loop.
- Nguồn S = 10 ms và D: ghi lý do nhóm chọn.
- **Hình H7.1: khoảng cách giữa các request so với phân phối mũ.** Script đọc `<tag>_requests.csv` của một lần chạy chính thức, tính hiệu các `scheduled_s` liên tiếp và các `sent_s` liên tiếp, vẽ histogram (hoặc CDF) của cả hai, chồng đường phân phối mũ với trung bình 1/λ. Ghi CV của mỗi đường trong chú thích.
- **Hình H7.2: phân phối thời gian CPU thật.** Chụp terminal kết quả `check_mechanism.py` của cơ chế 2 (dòng "mean CPU consumed (S)" và "CV"), hoặc dán dạng chữ. Cho thấy S đo được ≈ 10 ms, CV ≈ 1.

### 8. Kiến trúc và class diagram (hồ sơ 6.2)
Mỗi người vẽ phần của mình, theo cùng một khung 3 hình: kiến trúc, đường đi của một request, class diagram.
- **8.1 Cơ chế 1 (Quốc)**
  - H8.1a kiến trúc: draw.io, 1 tiến trình, 1 event loop, các coroutine, chỗ busy-wait chặn loop.
  - H8.1b sequence một request: PlantUML hoặc draw.io: accept → đọc request → busy-wait (chặn loop) → `asyncio.sleep(D)` (nhả loop) → gửi phản hồi.
  - H8.1c class/module diagram: `pyreverse -o png -p mech1 services/mech1-single/` (cài bằng `pip install pylint`, cần Graphviz). Nếu file quá rối, vẽ tay bằng PlantUML chỉ các lớp chính.
- **8.2 Cơ chế 2 (Khoa)**
  - H8.2a kiến trúc: event loop (luồng chính) + `ThreadPoolExecutor` c luồng, GIL tắt, 4 lõi.
  - H8.2b sequence: event loop nhận request → submit vào pool → luồng pool busy-wait → event loop `sleep(D)` → phản hồi.
  - H8.2c class diagram: `pyreverse -o png -p mech2 services/mech2-kernel/server.py`.
- **8.3 Cơ chế 3 (Tuấn)**
  - H8.3a kiến trúc: Tomcat → virtual thread mỗi request → c carrier thread (ForkJoinPool) → 4 lõi.
  - H8.3b sequence: virtual thread mount lên carrier → busy-wait → `Thread.sleep(D)` (unmount, nhả carrier) → mount lại → phản hồi.
  - H8.3c class diagram: IntelliJ (chuột phải package → Diagrams → Show Diagram → Export to image) hoặc PlantUML cho `Mech3Application`, `WorkController`, `NativeThreadCpuClock`.
- **8.4 Bộ tạo tải (Khôi)**
  - H8.4a kiến trúc: `sweep.py` gọi `loadgen.py` cho từng (λ, lần lặp); `loadgen.py` gồm bộ lập lịch Poisson, client HTTP, bộ lấy mẫu CPU; ghi ra `_requests.csv`, `_cpu.csv`, `_meta.json`; `summarize.py` đọc và ra bảng tóm tắt.
  - H8.4b sequence gửi một request: tính `scheduled_s` → ngủ tới gần thời điểm → spin → gửi (ghi `sent_s`) → nhận (ghi `done_s`).
  - H8.4c class/module diagram: `pyreverse -o png -p loadgen loadgen/`.
- **8.5 Mô hình mô phỏng (Phần 5)**
  - H8.5a mạng LP: draw.io, 4 LP (nguồn, CPU, trễ I/O, thu kết quả) và các loại sự kiện trên mũi tên (`REQ_ARRIVE`, `CPU_DONE`, `IO_START`, `IO_DONE`, `REQ_DONE`, `REQ_DROP`); có nhánh quay lại CPU cho cơ chế 1 và 3.
  - H8.5b ánh xạ sang Hình 2 của đề (Arrival Event, Server, Processing Event): bảng hoặc sơ đồ 2 cột.
  - H8.5c class diagram: `pyreverse -o png -p sim simulation/co_engine.py`, giữ các lớp `BkSysCoLogicalProcess`, `Event` của BkiTevSim để thấy quan hệ kế thừa.
  - H8.5d sequence vòng lặp sự kiện: dựa trên Hình 5 của đề, vẽ lại cho một request đi qua 4 LP.

### 9. Mô tả thí nghiệm (bước 8, hồ sơ 6.2)
- Người viết: Khôi.
- Máy: Ryzen 5 5600X, WSL2 Ubuntu 24.04. Chia lõi: service `0,2,4,6`, để trống `1,3,5,7`, bộ tạo tải `8,9,10,11`. Lý do.
- Cấu hình sweep đã chốt: dãy λ, số lần lặp, warmup, thời lượng, timeout, pause, seed, `spin_ms`. Link file `sweeps/*.json`.
- Thứ tự chạy, khởi động lại service khi nào.
- Kiểm tra chất lượng từng lần chạy: CV gửi so với CV lịch, `lag_p99` theo mức tải, CPU bộ tạo tải. Ngưỡng và lý do (đây là lựa chọn của nhóm).
- Giới hạn bộ tạo tải khi quá tải sâu, kèm số liệu (xem `loadgen/README.md`). Lần chạy nào dùng cho số liệu, lần nào chỉ để minh họa việc sụp.
- **Hình H9.1: chia lõi.** Chụp terminal `lscpu -e=CPU,CORE` trên máy đo, kèm sơ đồ draw.io 6 lõi vật lý tô màu: service / để trống / bộ tạo tải.
- **Hình H9.2: bằng chứng cơ chế đã bật (mỗi cơ chế một ảnh).** Chụp terminal ngay sau khi khởi động: log khởi động (PID, số luồng, trạng thái GIL hoặc virtual thread) và kết quả `curl -s http://127.0.0.1:<port>/health`.
- **Hình H9.3: service dùng đủ lõi khi bão hòa.** Trong lúc chạy `check_mechanism.py` (io_ms = 0), mở `htop` trong terminal khác, chụp phần thanh CPU từng lõi: cơ chế 2 và 3 thấy 4 lõi service đầy, cơ chế 1 chỉ 1 lõi. Ghi rõ lõi nào là của service.
- **Hình H9.4: kiểm tra chất lượng các lần chạy.** Script đọc summary CSV, vẽ `lag_p99` theo λ (trục y log) cho 3 cơ chế, kẻ đường ngưỡng; đánh dấu lần chạy bị loại.
- **Hình H9.5: giới hạn bộ tạo tải khi quá tải sâu.** Script đọc `_requests.csv` của lần chạy cơ chế 3 ở λ = 440, chia theo từng 2 giây, vẽ số request đang mở và `lag_p99` trên cùng trục thời gian (2 trục y).

### 10. Mô hình hàng đợi (Phần 5)
- 6 mô hình theo Mục 2.1 của đề: tham số, cách hiện thực trên BkiTevSim.
- Ánh xạ cho từng cơ chế:
  - Cơ chế 1: 1 server CPU. Lưu ý: CPU chặn cả event loop nên phần gửi phản hồi sau I/O cũng phải chờ. Mô hình xử lý thế nào.
  - Cơ chế 2 và 3: c server CPU, rồi trạm trễ D cố định (giống M/D/∞, không phải M/M/∞ vì D cố định).
- Giả thiết nào chưa kiểm chứng thì ghi rõ.
- **Hình H10.1: sơ đồ hàng đợi của từng cơ chế.** Vẽ draw.io theo ký hiệu như Hình 1 của đề (hàng đợi là hình chữ nhật có vạch, server là hình tròn): cơ chế 1 (1 server, có vòng quay lại sau I/O), cơ chế 2 (c server rồi trạm trễ), cơ chế 3 (c server, có vòng quay lại). Ba sơ đồ đặt cạnh nhau.

### 11. Verification (Phần 6)
- Bảng: mô hình, tham số, giá trị lý thuyết, trung bình mô phỏng, khoảng tin cậy, có nằm trong khoảng không.
- Số lần lặp, độ dài mỗi lần, bỏ giai đoạn đầu bao lâu.
- Tiêu chí "khớp" và lý do chọn.
- **Hình H11.1: lý thuyết so với mô phỏng cho 6 mô hình.** Script đọc CSV kết quả của `run_sim.py --config verify_6models...`, vẽ mỗi mô hình một cột: điểm là trung bình mô phỏng chia giá trị lý thuyết, thanh là khoảng tin cậy 95%, kẻ đường ngang tại 1. Làm cho R và L (2 hình con).
- **Hình H11.2: R theo ρ.** Chạy M/M/1 và M/M/c ở nhiều mức ρ (ví dụ 0,1 đến 0,9), vẽ đường lý thuyết liền và điểm mô phỏng có thanh khoảng tin cậy.
- **Hình H11.3 (tùy chọn): bằng chứng chạy.** Chụp terminal `python -m unittest simulation/test_sim.py -v` thấy toàn bộ test đạt.

### 12. Validation (Phần 7)
- Với từng cơ chế: R và X đo được (có khoảng tin cậy) so với mô phỏng dùng tham số đo được.
- Chỉ dùng các lần chạy qua kiểm tra chất lượng.
- Cơ chế nào không validate được thì ghi lý do, và không dùng mô phỏng để kết luận về nó.
- **Hình H12.1: R đo được so với mô phỏng, mỗi cơ chế một hình con.** Script: trục x là λ, điểm có thanh khoảng tin cậy là số đo, đường là mô phỏng (cũng có dải khoảng tin cậy). Chỉ vẽ các λ dùng cho số liệu; λ = 440 nếu có thì vẽ khác kiểu (rỗng) và ghi chú.
- **Hình H12.2: X đo được so với mô phỏng**, cùng cách như H12.1.
- **Hình H12.3 (tùy chọn): CDF thời gian phản hồi** ở một mức λ (ví dụ 320): đường đo và đường mô phỏng (từ `--save-requests`) cho từng cơ chế.

### 13. Kết quả và phân tích (bước 9)
- So sánh ở cùng λ tuyệt đối. Điểm bão hòa thực so với danh định (1/S và c/S).
- Ghi nhận đã thấy trong thử nghiệm (phải xác nhận lại bằng dữ liệu chính thức): năng lực thực của cơ chế 2 và 3 dưới 400 req/s; cơ chế 3 có R cao hơn cơ chế 2 ở λ = 320 và sụp ở λ = 440.
- Giải thích bằng cơ chế (vì sao), không chỉ mô tả số.
- Các hình dưới đây sinh bằng một script ở `analysis/`, đọc summary CSV chính thức; 3 cơ chế trên cùng một hình, cùng màu như các mục trước; có thanh khoảng tin cậy qua các lần lặp. Làm cho cả D = 40 và D = 0.
  - **H13.1: R trung bình theo λ.** Kẻ đường dọc tại 1/S và c/S.
  - **H13.2: R p99 theo λ** (trục y log nếu chênh lệch lớn).
  - **H13.3: X theo λ.** Kẻ đường y = λ và đường ngang tại 1/S, c/S để thấy chỗ X không theo kịp λ.
  - **H13.4: số lõi CPU service dùng theo λ** (cột `cpu_pid<PID>` chia 100).
  - **H13.5: tỉ lệ lỗi theo λ** (chỉ cần nếu có lỗi).
  - **H13.6: CDF thời gian phản hồi ở λ = 320** cho 3 cơ chế.
  - **H13.7 (định tính): diễn biến khi quá tải.** Ở λ = 440, vẽ theo thời gian số request đang mở của 3 cơ chế, cho thấy cơ chế nào sụp. Ghi rõ đây chỉ là minh họa.

### 14. Kết luận và hạn chế (bước 10)
- Trả lời câu hỏi ở mục 1.
- Hạn chế: khác runtime (Python và Java) lẫn vào so sánh; WSL2; một máy đo; I/O giả lập; giới hạn bộ tạo tải khi quá tải sâu; giả thiết mô hình chưa kiểm chứng.
- Có thể có 1 bảng tóm tắt: mỗi cơ chế, năng lực thực, R ở λ = 320, ưu và nhược. Không cần hình mới.

### 15. User manual (hồ sơ 6.2)
- Mỗi phần một mục, do chủ phần viết: cài đặt, lệnh chạy, tham số, đầu ra, cách kiểm tra đã chạy đúng.
- Có thể dẫn tới README của từng thư mục, nhưng bản nộp phải đọc được độc lập.
- Lệnh và kết quả dán dạng chữ. Chỉ chụp màn hình khi cần cho thấy giao diện (ví dụ `htop`).
- Phần 7 ghi lệnh sinh lại toàn bộ biểu đồ.

### Phụ lục
1. Bảng ký hiệu (λ, S, μ, D, c, ρ, R, X, N, …), mỗi ký hiệu: ý nghĩa, đơn vị.
2. Commit được dùng cho từng phần.
3. Link dữ liệu thô, danh sách file summary.
4. Bài Phase 1 (đính kèm nguyên bản).

## D. Danh sách hình (để đánh dấu khi làm xong)

| Hình | Nội dung | Loại | Người làm | Xong |
|---|---|---|---|---|
| H1.1 | Ranh giới hệ thống | sơ đồ | _(điền)_ | ☐ |
| H2.1 | Ví dụ request/phản hồi (tùy chọn) | chữ | _(điền)_ | ☐ |
| H3.1 | Dòng thời gian một lần chạy | sơ đồ | Khôi | ☐ |
| H6.1 | Quy trình đánh giá | sơ đồ | _(điền)_ | ☐ |
| H7.1 | Khoảng cách giữa request so với phân phối mũ | biểu đồ | Khôi | ☐ |
| H7.2 | Thời gian CPU thật, CV | chụp/chữ | Khoa | ☐ |
| H8.1a–c | Cơ chế 1: kiến trúc, sequence, class | sơ đồ | Quốc | ☐ |
| H8.2a–c | Cơ chế 2: kiến trúc, sequence, class | sơ đồ | Khoa | ☐ |
| H8.3a–c | Cơ chế 3: kiến trúc, sequence, class | sơ đồ | Tuấn | ☐ |
| H8.4a–c | Bộ tạo tải: kiến trúc, sequence, module | sơ đồ | Khôi | ☐ |
| H8.5a–d | Mô phỏng: mạng LP, ánh xạ Hình 2, class, sequence | sơ đồ | Phần 5 | ☐ |
| H9.1 | Chia lõi | chụp + sơ đồ | Khôi | ☐ |
| H9.2 | Cơ chế đã bật (×3) | chụp | Quốc, Khoa, Tuấn | ☐ |
| H9.3 | `htop` khi bão hòa (×3) | chụp | Quốc, Khoa, Tuấn | ☐ |
| H9.4 | Kiểm tra chất lượng lần chạy | biểu đồ | Khôi | ☐ |
| H9.5 | Giới hạn bộ tạo tải khi quá tải sâu | biểu đồ | Khôi | ☐ |
| H10.1 | Sơ đồ hàng đợi 3 cơ chế | sơ đồ | Phần 5 | ☐ |
| H11.1 | Lý thuyết so với mô phỏng, 6 mô hình | biểu đồ | Phần 6 | ☐ |
| H11.2 | R theo ρ | biểu đồ | Phần 6 | ☐ |
| H11.3 | Kết quả unit test (tùy chọn) | chụp | Phần 6 | ☐ |
| H12.1–3 | Validation R, X, CDF | biểu đồ | Phần 7 | ☐ |
| H13.1–7 | Kết quả so sánh 3 cơ chế | biểu đồ | Phần 7 | ☐ |
