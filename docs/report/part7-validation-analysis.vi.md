# Mục 12, 13, 14 & 15.4: Validation, Kết quả, Kết luận và Hướng dẫn (Phần 7)

**English:** [part7-validation-analysis.md](part7-validation-analysis.md)  
**Bản LaTeX ghép thẳng vào `Spe-Ass-Phase2-DRAFT-CC-004.pdf`:** [part7-validation-analysis.tex](part7-validation-analysis.tex)

Đồng bộ hoàn toàn ký hiệu, đơn vị và số thứ tự mục theo bản nháp nhóm `Spe-Ass-Phase2-DRAFT-CC-004.pdf` ($\lambda, S, D, c, \rho, \bar{R}, R_{p99}, X, U_{\text{cpu}}$ tính theo **lõi**, $P_{\text{fail}}, \ell_{p99}, W, \tau, T_{\text{out}}$).

---

## Cập nhật các chỗ `[TODO]` ở các mục trước của bản nháp

- **Bảng 0.1:** `8 | Trần Anh Quân | 2353014 | Part 7: validation and analysis`
- **Tóm tắt (Abstract):** Trên 4 lõi vật lý với $S = 10\text{ ms}$ và $D = 40\text{ ms}$, cơ chế 1 bão hòa quanh $100\text{ req/s}$ ($X_{\max} = 84.2\text{ req/s}$), còn cơ chế 2 và 3 giữ 0% lỗi tới $320\text{ req/s}$; cận bão hòa ($\lambda = 320\text{ req/s}$), cơ chế 2 có độ trễ thấp hơn rõ rệt ($60.8 \pm 4.2\text{ ms}$, $R_{p99} = 128.6\text{ ms}$) so với cơ chế 3 ($101.8 \pm 58.5\text{ ms}$, $R_{p99} = 468.3\text{ ms}$) vì virtual thread phải gắn lại (remount) lên carrier thread đang bận sau khi chờ I/O.
- **Mục 5:** $3 \times 7 \times 2 = 42$ cấu hình, lặp $n = 3$ lần với seed khác nhau (**tổng 126 lượt đo**).
- **Mục 9.1 & 9.2 (Máy đo & Quy trình):** Intel Core i7-13620H (WSL2 Ubuntu 24.04.2 LTS, 16 CPU logic), chia lõi giữ nguyên Bảng 9.1 (`taskset -c 0,2,4,6` cho service, `--pin-cpus 8,9,10,11` cho loadgen); $n = 3$, $W = 3\text{ s}$, $\tau = 15\text{ s}$, $T_{\text{out}} = 10\text{ s}$, nghỉ $2\text{ s}$, `base_seed = 1000`, `shuffle = true`, `--spin-ms 2`, `--save-body`; khởi động lại service sạch sẽ sau mỗi lượt quá tải ($\rho \ge 1$). Trên 90 lượt ổn định: trung vị $\ell_{p99} = 0.356\text{ ms}$, $\max |\text{CV}_{\text{sent}} - \text{CV}_{\text{sched}}| = 0.0013$, **89/90 lượt (98.9%)** đạt mọi tiêu chí Mục 9.4.

---

## 12 Validation (Phần 7)

Đối chiếu mô hình BkiTevSim đã verify ở Mục 11 với 126 lượt đo thực bằng **Common Random Numbers** (mỗi lượt mô phỏng dùng đúng `seed_used` của lượt đo thực), tính khoảng tin cậy Student-$t$ 95% ($n = 3$, $t_{0.975,2} = 4.303$) và khoảng tin cậy hiệu ghép cặp paired-$t$ trên $d_i = Y_{\text{sim}, i} - Y_{\text{meas}, i}$. Tiêu chí đạt từng điểm ổn định ($\rho < 1$): $|\epsilon_{\bar{R}}| \le 15\%$, $|\epsilon_X| \le 10\%$, $|\epsilon_{U_{\text{cpu}}}| \le 15\%$.

Đánh giá hai bộ tham số: **chưa hiệu chuẩn** (overhead $= 0$, timer bias $= 0$) và **hiệu chuẩn độc lập** từ phép đo trước sweep (`check_timer.py`: $\delta_{\text{timer}} = 0.53\text{ ms}$; `check_mechanism.py`: CPU overhead phía server $0.10\text{ ms}$ cho Cơ chế 1, $0.14\text{ ms}$ cho Cơ chế 2, $0.30 + 0.12 = 0.42\text{ ms}$ cho Cơ chế 3):

| Cơ chế | Mô hình | Kết luận | Điểm ổn định đạt | TB $|\epsilon_{\bar{R}}|$ (%) | Max $|\epsilon_{\bar{R}}|$ (%) | TB $|\epsilon_X|$ (%) | TB $|\epsilon_U|$ (%) | Paired-$t$ $0 \in \text{CI}(\Delta\bar{R})$ |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Cơ chế 1 ($c=1$) | Chưa hiệu chuẩn | **PARTIAL** | 4/6 | 13.0 | 23.2 | 0.3 | 3.8 | 6/6 |
| Cơ chế 1 ($c=1$) | Hiệu chuẩn độc lập | **PARTIAL** | 4/6 | 12.3 | 22.0 | 0.2 | 3.2 | 6/6 |
| Cơ chế 2 ($c=4$) | Chưa hiệu chuẩn | **VALIDATED** | 11/12 | 6.3 | 18.0 | 0.0 | 4.6 | 4/12 |
| Cơ chế 2 ($c=4$) | Hiệu chuẩn độc lập | **VALIDATED** | 11/12 | 5.5 | 16.8 | 0.0 | 3.6 | 6/12 |
| Cơ chế 3 ($c=4$) | Chưa hiệu chuẩn | **PARTIAL** | 7/12 | 10.4 | 34.2 | 0.1 | 8.0 | 10/12 |
| Cơ chế 3 ($c=4$) | Hiệu chuẩn độc lập | **PARTIAL** | 8/12 | 6.9 | 27.9 | 0.1 | 6.0 | 12/12 |

- **Cơ chế 2 (`VALIDATED`, 11/12 điểm ổn định):** Ở $D = 40\text{ ms}$, sai số $\bar{R}$ chỉ $-4.5\%$ đến $-1.2\%$ trên cả 6 mức tải ổn định và $+0.3\%$ ở quá tải $\lambda = 440$ ($1288.9$ vs $1284.4\text{ ms}$). Điểm trượt duy nhất ($D = 0, \lambda = 20$: $-16.8\%$) do ~1.5 ms độ trễ HTTP/TCP loopback trên nền 10 ms.
- **Cơ chế 1 (`PARTIAL`, 4/6):** Cả 6/6 điểm ổn định phủ paired-$t$ CI và 3/3 điểm $D = 40\text{ ms}$ đều đạt ($\le 9.8\%$); 2 điểm trượt ở $D = 0$ ($\lambda = 50, 80$) do độ trễ HTTP loopback và phương sai lớn của 1 server trên 3 lượt 15 s.
- **Cơ chế 3 (`PARTIAL`, 8/12):** Hiệu chuẩn độc lập giảm sai số trung bình từ $10.4\%$ xuống $6.9\%$ và đạt 12/12 phủ paired-$t$ CI; 4 điểm vượt ngưỡng $\pm 15\%$ do CPU nền ~0.04 lõi của JVM/Tomcat tại $\lambda = 20$, và biến động GC + remount carrier thread cận bão hòa ($\lambda = 320, D = 40$: $101.8 \pm 58.5\text{ ms}$ thực đo vs $73.4 \pm 7.5\text{ ms}$ mô phỏng).
- **Đối chiếu với Phần 6 (`origin/verification` `c58aeaf`):** Phần 6 đã verify chính xác commit động cơ Phần 5 (`origin/simulation` `a3342a4`/`0b41344`) qua 220 lượt chạy (127/129 kiểm định CI, 49/49 kiểm định chính xác, gồm cả cấu trúc `tandem` của Cơ chế 2 và `feedback` của Cơ chế 1 & 3 ở $D = 40\text{ ms}$), qua đó loại trừ lỗi cài đặt mô phỏng và khẳng định các sai lệch ở trên là hiệu ứng runtime/HTTP thực tế ngoài phạm vi mô hình DES.

---

## 13 Kết quả và Phân tích (Bước 9)

Vì Cơ chế 1 và 3 đạt mức `PARTIAL`, mọi so sánh dưới đây dựa trực tiếp trên 126 lượt đo thực ($U_{\text{cpu}}$ tính theo lõi; bảng số đầy đủ từng mức $\lambda$ nằm trong [part7-validation-analysis.md](part7-validation-analysis.md) và [part7-validation-analysis.tex](part7-validation-analysis.tex)):

- **Tải thấp ($\lambda = 20$):** Cả 3 cơ chế gần $S + D$ cộng ~1.5–2.5 ms overhead ($11.6\text{–}13.5\text{ ms}$ ở $D = 0$; $52.4\text{–}57.0\text{ ms}$ ở $D = 40$).
- **Giới hạn 1 lõi của Cơ chế 1:** Chạm trần $U_{\text{cpu}} = 1.00$ lõi ($X_{\max} = 94.1$ ở $D=0$, $84.2\text{ req/s}$ ở $D=40$), sụp đổ với $P_{\text{fail}} = 0.58\text{–}1.00$ từ $\lambda \ge 200$.
- **Mở rộng 4 lõi của Cơ chế 2 và 3:** Đều giữ $X \approx \lambda$, $P_{\text{fail}} = 0$ tới $\lambda = 320\text{ req/s}$ và đạt $U_{\text{cpu}} = 4.00$ lõi ở $\lambda = 440$. Cơ chế 3 tốn nhiều hơn $0.03\text{–}0.13$ lõi do Spring Boot, Tomcat và JVM.
- **Tác động của I/O ($D = 40\text{ ms}$ vs $D = 0\text{ ms}$):**
  - Cơ chế 2 tách event loop khỏi 4 worker CPU nên $\bar{R}_{D=40} - \bar{R}_{D=0}$ giữ đều $40.7\text{–}42.6\text{ ms}$ tới $\lambda = 320$ và giữ nguyên $X \approx 385\text{ req/s}$ ở $\lambda = 440$.
  - Cơ chế 1 cộng thêm $+23.5\text{ ms}$ ngoài $D$ ở $\lambda = 80$ do callback sau I/O xếp hàng sau CPU trên 1 luồng.
  - Cơ chế 3 phẳng tới $\lambda = 200$ ($51\text{–}53\text{ ms}$), nhưng tại $\lambda = 320$ vọt lên $101.8 \pm 58.5\text{ ms}$ ($R_{p99} = 468.3\text{ ms}$ so với $128.6\text{ ms}$ của Cơ chế 2) và ở $\lambda = 440$ tăng tới $3678.5\text{ ms}$ ($X = 315.5\text{ req/s}$) vì virtual thread phải remount lên 4 carrier đang bận.

---

## 14 Kết luận và Giới hạn (Bước 10)

- **Kết luận:** Cơ chế 1 bị giới hạn 1 lõi ($100\text{ req/s}$); Cơ chế 2 đạt hiệu năng tốt nhất ở cả hai workload ($380\text{–}385\text{ req/s}$, không tranh chấp sau I/O) và là cơ chế duy nhất đạt `VALIDATED` toàn dải (11/12 điểm, sai số trung bình $5.5\%$); Cơ chế 3 ngang Cơ chế 2 tới $\lambda = 200\text{ req/s}$ nhưng suy giảm nhanh hơn cận/quá bão hòa ở $D = 40\text{ ms}$ do remount carrier thread kết hợp overhead Spring Boot/Tomcat ($+0.42\text{ ms/req}$).
- **Giới hạn:** Khác biệt runtime/HTTP stack (Python thuần vs Spring Boot + Tomcat/JVM); Cơ chế 1 & 3 chỉ đạt `PARTIAL`; $n = 3$ và $\tau = 15\text{ s}$ tạo CI khá rộng ở $\rho = 0.8$; đo trên một máy WSL2 với I/O giả lập bằng timer; bộ tạo tải hụt lịch ở quá tải sâu ($\lambda \ge 320$ của Cơ chế 1).
