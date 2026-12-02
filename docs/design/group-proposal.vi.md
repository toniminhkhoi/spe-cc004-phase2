# Đề xuất phần 1 để nhóm thống nhất

Cập nhật: chủ phần đã cung cấp thông báo nhóm thống nhất hợp đồng service. Nội dung dưới đây chỉ còn là đề xuất các giá trị số và điều kiện đo; không cần chốt lại endpoint/phân phối đã được thông báo.

> Mình đã làm phần 1 bằng Python asyncio một event loop, giữ giao thức/workload từ cơ chế 2. Đề xuất cả ba service dùng `GET /work?cpu_ms=10&io_ms=40`, CPU lấy mẫu mũ trung bình 10 ms bằng busy-wait theo đồng hồ đơn điệu, rồi chờ I/O cố định 40 ms. Có thêm ca `io_ms=0` để tách phần CPU. Response mặc định cùng hai trường `cpu_ms`, `io_ms`; `cpu_ms` là elapsed pha CPU, `io_ms` là thời gian yêu cầu. Theo thông báo nhóm mới, worker và cpu_wait_ms tắt trong phép đo chung.
>
> Phần 4 dùng nguyên loadgen/sweep chung, cùng seed và lịch tải, URL có đủ query. Cả ba cơ chế cùng máy và cùng ngân sách lõi; loadgen dùng lõi vật lý khác. Phần 1 đang thử λ=20/50/80/110 req/s; 110 là quá tải hữu hạn của baseline một worker, không phải kết quả dừng. Khi chốt c lõi cho cơ chế 2/3, cần thêm các mức λ chung tới vùng c/S để so công bằng.
>
> Phần 5 lưu ý I/O đang cố định nên là delay station xác định, không mặc định M/M/∞. CPU của phần 1 chặn event loop nên cả callback sau I/O có thể bị chờ; TCP backlog không phải K job. Sáu mô hình chuẩn của đề cần verification riêng. Phần 7 chỉ dùng dữ liệu sau khi kiểm tra lag/CV, hội tụ và điều kiện máy; số đo pilot chưa thay kết quả validation cuối.

## Các điểm cần nhóm chốt

- Đồng ý phân phối CPU mũ và I/O cố định; nếu đổi I/O sang mũ thì đổi đồng thời cả ba service, không chỉ sửa simulator.
- Máy đo, c lõi vật lý cấp chung, THREADS cơ chế 2 và carrier/lõi của cơ chế 3.
- Tập λ chung, warmup, thời lượng đủ ổn định, số lặp, timeout và tiêu chí sai lệch.
- Chẩn đoán bật/tắt chung, phiên bản loadgen, actual arrivals và nguồn raw data dùng cho validation.

Pilot mới của phần 1 chọn S=10 ms để giảm tác động tương đối của jitter từng thấy với 5 ms; D=40 ms tạo tỷ lệ chờ I/O/CPU=4. Warmup 3 s, đo 15 s và ba lặp chỉ là lựa chọn phát triển. Chúng có thể thay bằng cấu hình nhóm thống nhất qua JSON mà không đổi source service.

Máy thử chỉ báo hai lõi vật lý trong topology WSL. Nếu dành một lõi cho loadgen thì service chỉ còn một lõi, chưa phù hợp để chứng minh CPU parallelism với c>1. Phép so sánh cuối nên dùng máy có ít nhất c+1 lõi vật lý, hoặc loadgen trên máy riêng với điều kiện mạng chung cho mọi cơ chế.

Phần 1 đã bổ sung PORT/THREADS bắt buộc; THREADS=1 để giữ single thread. worker và cpu_wait_ms tắt trong cấu hình benchmark. Với Java, cần ghi rõ THREADS điều khiển tài nguyên thực thi nào, tránh đồng nhất virtual-thread count với năng lực CPU.

Cập nhật 26/11/2026: nhóm đã chốt CPU busy-wait dừng theo CPU time của luồng; phần 1 dùng thread_time, còn cpu_ms response vẫn đo elapsed CPU-phase bằng perf_counter. Xem đặc tả song ngữ hiện tại; không dùng số đo clock cũ để validation clock mới.
