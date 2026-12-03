# Rà soát báo cáo, 03/12/2026

Bản đối chiếu: nhánh `report`, commit `7cf46a1`. Source và bảng số liệu được tra tại `main` (`bf814bf`), source mech1 dùng khi đo là `2ec5439`, model engine là `a3342a4`. Đây là ghi chú phối hợp giữa các phần, không phải một mục trong bài nộp.

Phần mech1 đã có class/module diagram, sequence diagram và hướng dẫn chạy. Kết quả mô hình vẫn là **PARTIAL, 4/6 điểm ổn định**. Source service và số đo được giữ theo các commit đã dùng khi đo.

## Những việc cần chốt với người phụ trách

| Người phụ trách | Điểm cần xử lý | Căn cứ và bản sửa |
|---|---|---|
| Khoa, 8.2 | Mục mech2 còn một đoạn mô tả, chưa có class diagram. | Đối chiếu `sections/08b-mech2.tex`. Cần vẽ theo `Config`, các hàm module và `ThreadPoolExecutor` thực có trong source. |
| Phú, 8.5 | Tên lớp gốc sai ở cả đoạn văn và ảnh `8e-2.png`. | Source dùng `BkSysCoLogicalProcess`, không phải `BkCoLogicalProcess`. Patch thay ảnh này bằng sơ đồ TikZ, phân biệt kế thừa với tham chiếu `state`; tên lớp và trường đã đối chiếu bằng AST. |
| Kiệt, 11.3 | Đoạn suy luận dùng 129 khoảng tin cậy độc lập cần bỏ hoặc giới hạn giả thiết. | Nhiều chỉ số xuất phát từ cùng lượt mô phỏng. Patch giữ 127/129 kiểm tra và sai số đã báo cáo, bỏ việc dùng xác suất nhị thức làm bằng chứng chắc chắn rằng simulator đúng. Đồng thời đổi khẳng định tuyệt đối “không tồn tại công thức đóng” thành mô tả đúng phạm vi suite hiện tại. |
| Quân, bảng 13.1–13.2 | Giải thích timeout và cách gọi mean latency bị kiểm duyệt chưa đúng. | `loadgen.py` đặt `ClientTimeout(total=args.timeout)`. Patch nêu latency chỉ tính trên request thành công, timeout có làm tròn lịch hết hạn theo tài liệu thư viện. Không quy kết nguyên nhân từng request khi thiếu trace. |
| Phú và Quân, ca D=0 | Cần ghi nhận khác biệt giữa service và mô hình. | Mech1 vẫn `await asyncio.sleep(0)`, còn `CpuServerCoLP` bỏ qua trạm I/O khi D=0. Đây là khác biệt cần khảo sát; chưa đo được phần đóng góp của nó vào sai số validation. |

## Dùng bản sửa đề xuất

`factual-corrections.patch` chỉ tác động ba mục của Phú, Kiệt, Quân và thêm một file TikZ cho sơ đồ simulation. Patch giữ nguyên các dòng số liệu của hai bảng kết quả. Các thay đổi này chưa áp dụng vào ba mục đang dùng chung; chủ mục cần đọc trước khi ghép theo quy tắc phân công trong README LaTeX.

Từ repository root, kiểm tra trên bản report mới nhất:

```bash
git pull --rebase origin report
git apply --check docs/report/review-20261203/factual-corrections.patch
```

Sau khi các chủ mục thống nhất:

```bash
git apply docs/report/review-20261203/factual-corrections.patch
cd docs/report/latex
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
```

Không dùng `--reject` hoặc ép áp dụng nếu patch báo conflict. Khi đó phải đối chiếu với nội dung mới của chủ mục. Không thêm `main.pdf` hoặc file build vào commit.

Bản đề xuất đã biên dịch thành PDF 38 trang, không có tham chiếu chưa xác định hoặc nhãn trùng. Bốn cảnh báo tràn lề có sẵn vẫn còn ở các mục khác; patch không thêm cảnh báo tràn lề. PDF đang dùng chung vẫn được xuất từ source trên nhánh `report`; bản đề xuất được build riêng để chủ mục xem trước.

## Giới hạn kiểm tra

- Lượt trước đã tính lại 208 thống kê/CI từ 126 dòng summary và đối chiếu 166 ô số trong hai bảng LaTeX. Đây là kiểm tra phép tính và việc chép số, không chứng minh lại quá trình thu thập dữ liệu.
- Raw chính thức theo từng request chưa có trên máy này. Chưa tái phân tích raw, chưa chạy lại 126 lượt đo và chưa trực tiếp profile carrier hoặc event loop của máy đo.
- Patch không thay đổi bảng số, verdict validation, workload hoặc thuật toán simulator. Phần sửa CI là sửa cách diễn giải tính độc lập.
- Các điều kiện workload, runtime, CPU affinity và giới hạn WSL phải giữ trong bài. Không suy rộng kết quả thành so sánh thuần túy chỉ riêng cơ chế khi Python và Java dùng HTTP stack khác nhau.

## Ghi chú kỹ thuật về mech1

1. `cpu_ms=10` là trung bình của phân phối mũ, không phải mỗi request đều dùng đúng 10 ms.
2. `thread_time()` quyết định lượng CPU phải thực hiện; `perf_counter()` đo elapsed CPU phase trả về JSON.
3. Nhiều coroutine có thể cùng tồn tại, nhưng CPU chạy trực tiếp trên một event-loop thread nên c=1.
4. Hết thời gian I/O chưa bảo đảm gửi được reply ngay: coroutine còn chờ event loop chạy tiếp.
5. Với S=10 ms, 100 req/s là năng lực CPU danh định. Một mẫu hữu hạn có thể lệch vì demand ngẫu nhiên và overhead.
6. `sleep(0)` vẫn nhường lượt. Ca D=0 vẫn có scheduling và HTTP, không phải một phép đo CPU thuần tuyệt đối.
7. Unit test kiểm tra hành vi code. Validation so mô hình với số đo; kết quả PARTIAL không được trình bày thành validated toàn bộ.
8. Khi timeout cao, mean latency của các request thành công không đại diện cho mọi request đã gửi. Phải đọc cùng failure ratio và throughput trong cửa sổ đo.

## Nguồn đã mở để đối chiếu

- [aiohttp: timeout và ceil_threshold](https://docs.aiohttp.org/en/stable/client_quickstart.html#timeouts).
- [Python 3.12: asyncio.sleep](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.sleep).
- `main:loadgen/loadgen.py`, `main:simulation/co_engine.py`, `main:verification/run_verify.py` và các file LaTeX được nêu ở trên. Có thể đọc chính xác phiên bản bằng `git show <commit>:<path>`.
- `evidence.json` ghi commit đối chiếu, hash patch và danh sách lớp/trường đã kiểm tra. Sơ đồ đề xuất chỉ ghi các quan hệ có căn cứ trong source.
