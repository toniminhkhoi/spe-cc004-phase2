# Báo cáo Phase 2 (LaTeX)

**English:** [README.md](README.md)

Báo cáo Phase 2 viết bằng LaTeX trong thư mục này. Mỗi người sửa phần mình phụ trách, biên dịch trên máy, rồi push lên nhánh `report`. Dàn ý các mục và danh sách hình ở [../OUTLINE.vi.md](../OUTLINE.vi.md).

## Các file

Mỗi mục là **một file riêng trong `sections/`**. Mỗi người chỉ sửa file của mình, nên hai người không sửa trùng chỗ và gần như không bao giờ conflict. `main.tex` chỉ chứa trang bìa, bảng thành viên, tóm tắt và danh sách `\input{...}`; ai cũng biên dịch `main.tex` để xem cả báo cáo.

| File trong `sections/` | Mục | Người sửa |
|---|---|---|
| `01-goals` đến `06-technique` | 1 đến 6 (bước 1 đến 6) | cả nhóm; Ngọc, Tú soát |
| `07-workload` | 7 Workload | Khôi (Phần 4) |
| `08a-mech1` | 8.1 (kèm tiêu đề mục 8) | Quốc (Phần 1) |
| `08b-mech2` | 8.2 | Khoa (Phần 2) |
| `08c-mech3` | 8.3 (kèm Hình 8.1 của cả 3 cơ chế) | Tuấn (Phần 3) |
| `08d-loadgen` | 8.4 | Khôi (Phần 4) |
| `08e-simulation` | 8.5 | Phú (Phần 5) |
| `09-experiments` | 9 | Khôi (Phần 4) |
| `10-models` | 10 | Phú (Phần 5) |
| `11-verification`, `11-verification-table` | 11 | Kiệt (Phần 6) |
| `12-validation`, `13-results` | 12, 13 | Quân (Phần 7) |
| `14-conclusion` | 14 (kèm bảng ưu nhược điểm: mỗi người kiểm tra dòng cơ chế của mình) | Quân (Phần 7) |
| `15a-manual-services` | 15.1 (kèm tiêu đề mục 15) | Quốc, Khoa, Tuấn |
| `15b-manual-loadgen` | 15.2 | Khôi |
| `15c-manual-simulation` | 15.3 | Phú, Kiệt |
| `15d-manual-analysis` | 15.4 | Quân |
| `appendix-a-symbols` | Phụ lục A: ký hiệu | ai thêm ký hiệu mới thì thêm vào đây |
| `appendix-b-code-versions` | Phụ lục B: commit của từng phần | Khôi (cập nhật khi nhánh đổi) |
| `appendix-c-evidence` | Phụ lục C: bằng chứng phần cứng | Quân |

Các file khác: `main.tex` (trang bìa, thành viên, tóm tắt; ai sửa thì báo cả nhóm trước), `figures/` (toàn bộ ảnh PNG, hình mới để vào đây). Soát cuối toàn báo cáo (ký hiệu, nguồn số liệu, văn phong): Ngọc, Tú.

## Cài đặt (làm một lần)

1. Lấy nhánh:
   ```bash
   git fetch origin
   git switch report
   ```
2. Cài LaTeX:
   - **Windows:** [MiKTeX](https://miktex.org/download). Lúc cài chọn "install missing packages on the fly: Yes" để tự tải gói còn thiếu.
   - **Ubuntu / WSL:** `sudo apt install texlive-latex-extra texlive-pictures texlive-science texlive-lang-other latexmk` (nếu vẫn thiếu gói thì `sudo apt install texlive-full`).
3. Trình soạn thảo: VS Code với extension **LaTeX Workshop** (James Yu). Lưu file là tự biên dịch, PDF hiện ngay bên cạnh.

## Biên dịch

```bash
cd docs/report/latex
latexmk -pdf main.tex        # hoặc: pdflatex main.tex  (chạy 2 lần để số hình, số bảng hiện đúng)
```

Dùng **pdfLaTeX**, không dùng XeLaTeX: tên tiếng Việt cần bảng mã font `T5`. Kết quả là `main.pdf` (không commit file này).

## Mỗi lần sửa

```bash
git switch report
git pull --rebase            # lấy phần các bạn khác đã sửa trước
# sửa mục của mình, biên dịch, xem PDF
git add docs/report/latex
git commit -m "Write section 8.2 architecture of mechanism 2"
git pull --rebase            # lấy lại lần nữa, phòng khi có người vừa push
git push
```

- Commit message viết tiếng Anh, ngắn, nói rõ sửa gì.
- Chỉ sửa mục của mình. Muốn sửa chữ của người khác thì báo người đó.
- Nếu `git pull --rebase` báo conflict: mở file, giữ lại đoạn đúng giữa các dấu `<<<<<<<` và `>>>>>>>`, rồi `git add` file đó và `git rebase --continue`.

## Quy tắc viết (rút từ nhận xét Phase 1)

- Viết bằng lời của mình. Ký hiệu nào cũng phải có trong Phụ lục A (Symbols) trước khi dùng.
- Số nào cũng có nguồn: file dữ liệu, công thức, hoặc nhóm tự chọn kèm lý do. Không trích tài liệu mình chưa mở ra đọc.
- Không dùng dấu gạch dài ("—" hay `---`). Thay bằng dấu phẩy, dấu hai chấm, hoặc tách thành hai câu.
- Chỗ chưa xong thì đánh dấu `\todo{...}` (hiện chữ đỏ). Trước khi nộp không được còn `\todo` nào.
- Ảnh: để file trong `figures/`, đặt tên theo mục (ví dụ `H8.2a_mech2_architecture.png`), chú thích ghi rõ hình cho thấy gì và dữ liệu lấy từ đâu.

## LaTeX dùng nhanh

| Cần | Viết |
|---|---|
| Ký tự `_ % & # $` trong chữ | `\_ \% \& \# \$` |
| Code, tên file | `\texttt{check\_mechanism.py}` |
| Tham số dòng lệnh có hai gạch | `\texttt{-{}-spin-ms}` (viết `--` thì font này in ra một gạch) |
| Công thức | `$\lambda = 320$`, `$\bar R$`, `$R_{p99}$`, `$\rho = \lambda S / c$` |
| Số kèm đơn vị | `$S = 10$ ms` |
| Gạch đầu dòng | `\begin{itemize}[nosep] \item ... \end{itemize}` |
| Kết thúc một dòng bảng | `\\` (hai dấu gạch chéo) |
| Tham chiếu | `\label{fig:mech2-arch}` đặt trong hình, `Figure~\ref{fig:mech2-arch}` trong chữ |
| Chèn ảnh | xem dưới |

```latex
\begin{figure}[H]
\centering
\includegraphics[width=0.9\linewidth]{figures/H8.2a_mech2_architecture.png}
\caption{Architecture of mechanism 2: event loop plus a pool of $c = 4$ kernel threads.}
\label{fig:mech2-arch}
\end{figure}
```

Class diagram (mục 8): Python thì `pip install pylint` rồi `pyreverse -o png -p mech2 services/mech2-kernel/server.py` (cần cài Graphviz); Java thì dùng IntelliJ (chuột phải package, Diagrams, Show Diagram, Export to image) hoặc PlantUML.
