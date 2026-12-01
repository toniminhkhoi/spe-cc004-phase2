# Báo cáo Phase 2 (LaTeX)

**English:** [README.md](README.md)

Báo cáo Phase 2 viết bằng LaTeX trong thư mục này. Mỗi người sửa phần mình phụ trách, biên dịch trên máy, rồi push lên nhánh `report`. Dàn ý các mục và danh sách hình ở [../OUTLINE.vi.md](../OUTLINE.vi.md).

## Các file

| File | Nội dung | Người phụ trách |
|---|---|---|
| `main.tex` | Trang bìa, thành viên, tóm tắt, mục 1 đến 11, mục 15 (user manual), phụ lục | xem bảng dưới |
| `part7.tex` | Mục 12 đến 14: validation, kết quả, kết luận, ưu nhược điểm, hạn chế | Phần 7 |
| `verification_table.tex` | Bảng 11.1, 11.2 và Hình 11.1 (kết quả verification) | Phần 6 |
| `figures/` | Toàn bộ ảnh (PNG). Hình mới để vào đây | mọi người |

| Mục | Người viết |
|---|---|
| 1 đến 7 (bước 1 đến 7) | cả nhóm; mục 7 Workload: Phần 4 |
| 8.1, 8.2, 8.3 | Phần 1, 2, 3 (cơ chế 1, 2, 3) |
| 8.4, 9 | Phần 4 |
| 8.5, 10 | Phần 5 |
| 11 | Phần 6 |
| 12, 13, 14 | Phần 7 |
| 15 | mỗi phần viết mục con của mình |
| Soát cuối (ký hiệu, nguồn số liệu, văn phong) | Ngọc, Tú |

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
