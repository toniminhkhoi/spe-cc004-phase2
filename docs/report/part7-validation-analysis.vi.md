# Mục 12, 13, 14 & 15.4: Validation, Kết quả, Kết luận và Hướng dẫn (Phần 7)

**English:** [part7-validation-analysis.md](part7-validation-analysis.md)  
**Bản LaTeX ghép thẳng vào báo cáo nhóm (`origin/report`):** [part7-validation-analysis.tex](part7-validation-analysis.tex)

Đồng bộ hoàn toàn ký hiệu, đơn vị và số thứ tự mục theo báo cáo nhóm ($\lambda, S, D, c$, tải CPU danh nghĩa trên mỗi luồng $\rho = \lambda S / c$, $\bar{R}, R_{p99}, X, U_{\text{cpu}}$ tính theo **lõi**, $P_{\text{fail}}, \ell_{p99}, W, \tau, T_{\text{out}}, \delta_{\text{timer}}, \delta_{\text{rtt}}$).

---

## Cập nhật các chỗ tích hợp vào báo cáo nhóm (`origin/report`)

- **Bảng 0.1:** `8 | Trần Anh Quân | 2353014 | Part 7: validation and analysis`
- **Tóm tắt (Abstract):** Trên 4 lõi vật lý với $S = 10\text{ ms}$ và $D = 40\text{ ms}$, cơ chế 1 bão hòa quanh $100\text{ req/s}$ ($X_{\max} = 84.2\text{ req/s}$), còn cơ chế 2 và 3 giữ 0% lỗi tới $320\text{ req/s}$. Tại $\lambda = 320\text{ req/s}$ ($D = 40\text{ ms}$), cơ chế 2 có trung bình mẫu thấp hơn ($60.8 \pm 4.2\text{ ms}$, $R_{p99} = 128.6\text{ ms}$) so với cơ chế 3 ($101.8 \pm 58.5\text{ ms}$, $R_{p99} = 468.3\text{ ms}$), tuy nhiên khoảng tin cậy 95% của hai cơ chế chồng lấn tại $n = 3$ ($[43.3, 160.3]\text{ ms}$ ở cơ chế 3, chưa khác biệt có ý nghĩa thống kê); khi quá tải ($\lambda = 440\text{ req/s}$), cơ chế 2 giữ độ trễ thấp hơn rõ rệt ($1284.4 \pm 255.4$ vs $3678.5 \pm 244.8\text{ ms}$) và thông lượng cao hơn ($384.8$ vs $315.5\text{ req/s}$), phù hợp với giả thuyết về tranh chấp remount lên carrier thread sau I/O cùng chi phí CPU framework cao hơn của cơ chế 3.
- **Tài liệu tham khảo (`main.tex`):** Bỏ mục `\bibitem{jain}` thừa (không còn chỗ nào trích dẫn Jain cho ngưỡng kiểm định).
- **Mục 5:** $3 \times 7 \times 2 = 42$ cấu hình, lặp $n = 3$ lần với seed khác nhau (**tổng 126 lượt đo**).
- **Bảng 7.1 (Wall clock vs CPU time):** Giữ nguyên số đo nhưng ghi chú rõ **đo trên AMD Ryzen 5 5600X** (24/11 và 28/11) để minh họa lỗi code cũ độc lập với máy đo chính.
- **Mục 9.1, 9.2, 9.3 & 9.5 (Máy đo chính Intel i7-13620H):** Intel Core i7-13620H có **10 lõi vật lý / 16 CPU logic** (**6 P-core có SMT** trên CPU `0–11` + **4 E-core không SMT** trên CPU `12–15`; Hyper-V trong WSL2 ánh xạ thành 8 lõi ảo x 2 luồng trong `lscpu -e=CPU,CORE`, xem `evidence_lscpu.png`). Chia lõi: service `taskset -c 0,2,4,6` (4 P-core 0–3), để trống anh em SMT `1,3,5,7`, loadgen `--pin-cpus 8,9,10,11` (2 P-core 4–5), 4 E-core `12–15` không dùng. Đo `--spin-ms` trên Intel WSL2 (`mech2, λ = 320, D = 40`): `--spin-ms 0` cho $\ell_{p99} = 1.26\text{ ms}$ (`CV = 1.012`), còn `--spin-ms 2` giảm xuống $0.13\text{ ms}$ (`CV = 0.992`). Hình 9.1 vẽ lại từ lượt chính thức `seed = 1010` (`fig9_1_overload_lag_intel.png`). Bằng chứng log + `/health` + tải CPU bão hòa: `data/processed/bench_logs/evidence_{lscpu,mech1,mech2,mech3}.png`. Trên 90 lượt ổn định (tải danh nghĩa $\rho < 1$): trung vị $\ell_{p99} = 0.356\text{ ms}$, $\max |\Delta\text{CV}| = 0.0013$, **89/90 lượt (98.9%)** đạt mọi tiêu chí Mục 9.4.
- **Phụ lục A & B:** Ghi rõ $\rho = \lambda S / c$ là tải CPU **danh nghĩa** trên mỗi luồng, bổ sung $\delta_{\text{rtt}}$, và cập nhật commit `origin/mech3 d480e00` (kiểm tra CPU thực) cùng `origin/simulation 122a01f`.

---

## 12 Validation (Phần 7)

Đối chiếu mô hình BkiTevSim đã verify (`origin/simulation` `122a01f`) với 126 lượt đo thực bằng **Common Random Numbers** (ghép cặp chuỗi thời điểm đến Poisson qua `arrival_seed`; nhu cầu CPU $T \sim \text{Exp}(S)$ sinh độc lập bởi từng runtime và `service_seed`), tính khoảng tin cậy Student-$t$ 95% ($n = 3$, $t_{0.975,2} = 4.303$), sai số tuyệt đối $\Delta\bar{Y}$ (ms), sai số tương đối $\epsilon$ (%), và paired-$t$ CI. Tiêu chí đạt từng điểm ổn định (tải danh nghĩa $\rho = \lambda S / c < 1$) là $|\epsilon_{\bar{R}}| \le 15\%$, $|\epsilon_X| \le 10\%$, $|\epsilon_{U_{\text{cpu}}}| \le 15\%$ (`VALIDATED` $\ge 75\%$, `PARTIAL` $50\text{–}74\%$): đây là ngưỡng kỹ thuật do nhóm tự chọn (không trích từ giáo trình). Trên cả 30 điểm ổn định, thông lượng $X$ đạt **30/30** (TB $|\epsilon_X| \le 0.24\%$, max $0.67\%$) và $U_{\text{cpu}}$ đạt **28/30** (chỉ trượt Cơ chế 3 tại $\lambda = 20$ do nền CPU JVM ~0.04 lõi), nên kết luận thực chất được quyết định bởi $\bar{R}$.

Đánh giá **3 bộ tham số** (giữ nguyên $S = 10\text{ ms}$, không khớp vào phần dư sweep):
1. **Chưa hiệu chuẩn:** overhead $= 0$, timer bias $= 0$, fixed delay $= 0$.
2. **Hiệu chuẩn A (CPU overhead thật + timer bias):** thêm $\delta_{\text{timer}} = 0.53\text{ ms}$ (`check_timer.py`) và CPU overhead thực từ `check_mechanism.py`. Riêng Cơ chế 3 đã chạy lại trên `origin/mech3 d480e00` (15 s, 5.509 request OK, `mech3_check.txt`), tách rõ CPU thật $\bar{S}_{\text{consumed}} = 10.131\text{ ms}$ khỏi thời gian thực $10.543\text{ ms}$ ($+0.412\text{ ms}$ chờ lõi), nâng overhead thực từ cận dưới cũ $0.42\text{ ms}$ lên **$0.59\text{ ms/req}$** (chia $70/30$ thành `0.41 / 0.18 ms`).
3. **Hiệu chuẩn A+B (+ khoảng trễ cố định không chiếm CPU đo riêng ở $\lambda = 5$):** đo trong lượt riêng trên Intel WSL2 (`fixed_delay_check_intel.csv`, $\lambda = 5\text{ req/s}$, seed `9000..9002`, lọc request cô lập $W_q = 0$, trừ $\Delta S_{\text{cpu}}$) thu được $\delta_{\text{rtt}} = 0.90\text{ ms}$ (Cơ chế 1), $1.79\text{ ms}$ (Cơ chế 2), và $1.62\text{ ms}$ (Cơ chế 3), cộng nối tiếp vào độ trễ mô phỏng.

| Cơ chế | Mô hình | Kết luận | Điểm đạt | TB $|\epsilon_{\bar{R}}|$ (%) | Max $|\epsilon_{\bar{R}}|$ (%) | TB $|\Delta\bar{R}|$ (ms) | TB $|\epsilon_X|$ (%) | TB $|\epsilon_U|$ (%) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Cơ chế 1 ($c=1$) | Chưa hiệu chuẩn | **PARTIAL** | 4/6 | 13.0 | 23.2 | 6.88 | 0.25 | 3.8 |
| Cơ chế 1 ($c=1$) | Hiệu chuẩn A | **PARTIAL** | 4/6 | 12.3 | 22.0 | 7.03 | 0.24 | 3.2 |
| Cơ chế 1 ($c=1$) | Hiệu chuẩn A+B | **PARTIAL** | 4/6 | 10.0 | 18.2 | 6.43 | 0.24 | 3.2 |
| Cơ chế 2 ($c=4$) | Chưa hiệu chuẩn | **VALIDATED** | 11/12 | 6.3 | 18.0 | 1.53 | 0.04 | 4.6 |
| Cơ chế 2 ($c=4$) | Hiệu chuẩn A | **VALIDATED** | 11/12 | 5.5 | 16.8 | 1.14 | 0.04 | 3.6 |
| Cơ chế 2 ($c=4$) | Hiệu chuẩn A+B | **VALIDATED** | 11/12 | 5.3 | 17.5 | 1.00 | 0.04 | 3.6 |
| Cơ chế 3 ($c=4$) | Chưa hiệu chuẩn | **PARTIAL** | 7/12 | 10.4 | 34.2 | 4.53 | 0.06 | 8.0 |
| Cơ chế 3 ($c=4$) | Hiệu chuẩn A | **VALIDATED** | 9/12 | 6.0 | 24.7 | 2.88 | 0.05 | 5.8 |
| Cơ chế 3 ($c=4$) | Hiệu chuẩn A+B | **PARTIAL** | 7/12 | 7.6 | 23.1 | 3.09 | 0.05 | 5.8 |

- **Lưu ý về paired-$t$ ($0 \in \text{CI}$):** Cột $0 \in \text{CI}$ được bỏ khỏi bảng kết luận để tránh hiểu nhầm là chỉ số tốt. Với $n = 3$ ($t_{0.975,2} = 4.303$), lực thống kê rất yếu nên $0 \in \text{CI}$ **không phải bằng chứng khớp** (Cơ chế 3 ở $D = 40, \lambda = 320$ lệch $-23.5\text{ ms}$ / $-23.1\%$ vẫn phủ 0), còn Cơ chế 2 có phương sai rất hẹp nên lệch $0.7\text{–}1.2\text{ ms}$ ($1.3\text{–}2.0\%$) đã loại 0.
- **Tác động của CPU overhead thật (Thí nghiệm A):** Cập nhật overhead Cơ chế 3 lên $0.59\text{ ms/req}$ khắc phục hoàn toàn điểm trượt $D = 0, \lambda = 320$ (từ $-24.7\%$ xuống $-10.9\%$ ĐẠT), kéo sai số quá tải $D = 40, \lambda = 440$ còn $-4.8\%$ ($3500.8$ vs $3678.5\text{ ms}$), và đưa Cơ chế 3 lên **9/12 (`VALIDATED`, TB $6.0\%$ / $2.88\text{ ms}$)**.
- **Phát hiện hiệu ứng C-state/DVFS từ độ trễ cố định (Thí nghiệm B):** Cộng thêm $\delta_{\text{rtt}}$ đo ở $\lambda = 5$ triệt tiêu độ lệch âm ở tải thấp ($D = 0, \lambda = 20$ giảm từ $-16.8\%$ còn $-1.4\%$ ở Cơ chế 2 và từ $-15.1\%$ còn $-1.5\%$ ở Cơ chế 3) và đưa $D = 40$ của Cơ chế 2 khớp trong khoảng $-0.56$ đến $+1.07\text{ ms}$ (TB toàn dải $1.00\text{ ms}$). Tuy nhiên, hằng số đo ở trạng thái rảnh này lại **vượt nhẹ** $+1.2\text{ đến }+3.2\text{ ms}$ ở $D = 0$ tại $\lambda = 110\text{–}320$ (`Mech 2, λ = 320`: $+17.5\%$; `Mech 3, λ = 110, 200`: $+15.3\% / +17.2\%$). Kiểm tra trực tiếp các request cô lập ($W_q = 0$) trong bộ dữ liệu $D = 0$ chính thức cho thấy $R - T$ giảm đơn điệu theo tốc độ đến khi lõi P thoát trạng thái tiết kiệm điện C-state và nâng xung DVFS: từ $1.927 \to 0.492\text{ ms}$ trên Cơ chế 2 (**giảm 3.9 lần**) và $2.211 \to 0.414\text{ ms}$ trên Cơ chế 3 (**giảm 5.3 lần**) khi $\lambda$ tăng từ $5 \to 200\text{ req/s}$.
- **Đối chiếu Phần 6 (`origin/verification c58aeaf`):** Phần 6 đã verify động cơ Phần 5 (`a3342a4`/`122a01f`) qua 220 lượt chạy (127/129 kiểm định CI, 49/49 chính xác, gồm cả `tandem` và `feedback`), khẳng định các sai lệch trên là hiệu ứng phần cứng/runtime thực tế ngoài mô hình DES.

---

## 13 Kết quả và Phân tích (Bước 9)

Vì Cơ chế 1 và 3 không đạt `VALIDATED` trên mọi bộ tham số, toàn bộ so sánh dựa trực tiếp trên 126 lượt đo thực ($U_{\text{cpu}}$ theo lõi; bảng số đầy đủ từng mức $\lambda$ trong [part7-validation-analysis.md](part7-validation-analysis.md) và [part7-validation-analysis.tex](part7-validation-analysis.tex)):

- **Tải thấp và trung bình ($\lambda \le 200$):** Tại $\lambda = 20$, cả 3 cơ chế gần $S + D$ cộng ~1.5–2.5 ms overhead. Từ $\lambda = 20\text{–}200$, Cơ chế 2 và 3 tương đương nhau về $\bar{R}$ và $R_{p99}$ (Cơ chế 3 có $R_{p99}$ mẫu thấp hơn nhẹ tại 4 điểm: $D = 0$ ở $\lambda \in \{50, 110, 200\}$ và $D = 40$ ở $\lambda = 110$, các CI đều chồng lấn).
- **Giới hạn 1 lõi của Cơ chế 1:** Chạm trần $U_{\text{cpu}} = 1.00$ lõi ($X_{\max} = 94.1$ ở $D=0$, $84.2\text{ req/s}$ ở $D=40$), sụp đổ với $P_{\text{fail}} = 0.58\text{–}1.00$ từ $\lambda \ge 200$.
- **Mở rộng 4 lõi của Cơ chế 2 và 3:** Đều giữ $X \approx \lambda$, $P_{\text{fail}} = 0$ tới $\lambda = 320\text{ req/s}$ và đạt $U_{\text{cpu}} = 4.00$ lõi ở $\lambda = 440$. Cơ chế 3 tốn nhiều hơn $0.03\text{–}0.13$ lõi do overhead Spring Boot/Tomcat/JVM ($+0.59$ vs $+0.14\text{ ms/req}$).
- **Tác động của I/O ($D = 40\text{ ms}$ vs $D = 0\text{ ms}$):**
  - Cơ chế 2 tách event loop khỏi 4 worker CPU nên $\bar{R}_{D=40} - \bar{R}_{D=0}$ giữ đều $40.7\text{–}42.6\text{ ms}$ tới $\lambda = 320$ và giữ nguyên $X \approx 385\text{ req/s}$ ở $\lambda = 440$.
  - Cơ chế 1 cộng thêm $+23.5\text{ ms}$ ngoài $D$ ở $\lambda = 80$ do callback sau I/O xếp hàng sau CPU trên 1 luồng.
  - Cơ chế 3 phẳng tới $\lambda = 200$ ($51\text{–}53\text{ ms}$). Tại $D = 0, \lambda = 320$, Cơ chế 3 chậm hơn có ý nghĩa so với Cơ chế 2 ($24.7 \pm 4.3$ vs $18.2 \pm 3.1\text{ ms}$, hiệu ghép cặp $+6.50 \pm 1.18\text{ ms}$). Tại $D = 40, \lambda = 320$, trung bình mẫu Cơ chế 3 cao hơn ($101.8 \pm 58.5\text{ ms}$, $R_{p99} = 468.3\text{ ms}$ vs $60.8 \pm 4.2\text{ ms}$, $R_{p99} = 128.6\text{ ms}$) nhưng khoảng tin cậy 95% chồng lấn tại $n = 3$ ($[43.3, 160.3]\text{ ms}$, hiệu ghép cặp $+41.0 \pm 62.6\text{ ms}$, chưa khác biệt có ý nghĩa thống kê). Ở quá tải $D = 40, \lambda = 440$, chênh lệch rõ rệt về thống kê ($3678.5 \pm 244.8$ vs $1284.4 \pm 255.4\text{ ms}$, $X = 315.5$ vs $384.8\text{ req/s}$). Xu hướng suy giảm này phù hợp với giả thuyết kiến trúc rằng virtual thread phải remount lên 4 carrier đang bận sau `Thread.sleep(40)` (kết hợp CPU overhead framework cao hơn), dù việc lập lịch carrier không được đo trực tiếp.

---

## 14 Kết luận và Giới hạn (Bước 10)

- **Kết luận:** Cơ chế 1 bị giới hạn 1 lõi ($100\text{ req/s}$); Cơ chế 2 đạt độ trễ thấp hơn và thông lượng cao hơn ở tải cao ($\lambda \ge 320\text{ req/s}$, khác biệt rõ về thống kê ở $D = 0, \lambda = 320$ và $D = 40, \lambda = 440$, tương đương Cơ chế 3 ở $\lambda \le 200$) và là mô hình duy nhất giữ `VALIDATED` trên mọi bộ tham số (11/12 điểm, sai số TB $5.3\%$ / $1.00\text{ ms}$); Cơ chế 3 ngang Cơ chế 2 tới $\lambda = 200\text{ req/s}$ (tải danh nghĩa $\rho = 0.5$) nhưng suy giảm nhanh hơn ở $\lambda \ge 320, D = 40\text{ ms}$ phù hợp với giả thuyết remount carrier thread kết hợp CPU overhead Spring Boot/Tomcat ($+0.59\text{ ms/req}$).
- **Giới hạn:** Khác biệt runtime/HTTP stack (Python thuần vs Spring Boot + Tomcat/JVM) và chưa profile trực tiếp carrier remount; hiệu ứng C-state/DVFS làm độ trễ vòng lặp phụ thuộc tải (giảm 4–5 lần từ $\lambda = 5$ lên $200$); $n = 3$ và $\tau = 15\text{ s}$ tạo CI rộng ở tải danh nghĩa $\rho = 0.8$ (chồng lấn tại $D = 40, \lambda = 320$); đo trên một máy WSL2 với I/O giả lập bằng timer; bộ tạo tải hụt lịch ở quá tải sâu ($\lambda \ge 320$ của Cơ chế 1).
