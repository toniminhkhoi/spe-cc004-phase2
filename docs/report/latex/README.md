# Phase 2 report (LaTeX)

**Tiếng Việt:** [README.vi.md](README.vi.md)

The Phase 2 report is written in LaTeX in this folder. Everyone edits the part they own, compiles locally, and pushes to the branch `report`. The section outline and the figure list are in [../OUTLINE.md](../OUTLINE.md).

## Files

Each section is **its own file in `sections/`**. Everyone edits only their own file, so two people never edit the same lines and conflicts are almost impossible. `main.tex` only holds the title page, member table, abstract and the list of `\input{...}`; everyone compiles `main.tex` to see the whole report.

| File in `sections/` | Section | Owner |
|---|---|---|
| `01-goals` to `06-technique` | 1 to 6 (steps 1 to 6) | whole group; reviewed by Ngọc, Tú |
| `07-workload` | 7 Workload | Khôi (Part 4) |
| `08a-mech1` | 8.1 (also the Section 8 heading) | Quốc (Part 1) |
| `08b-mech2` | 8.2 | Khoa (Part 2) |
| `08c-mech3` | 8.3 (also Figure 8.1 for all three mechanisms) | Tuấn (Part 3) |
| `08d-loadgen` | 8.4 | Khôi (Part 4) |
| `08e-simulation` | 8.5 | Phú (Part 5) |
| `09-experiments` | 9 | Khôi (Part 4) |
| `10-models` | 10 | Phú (Part 5) |
| `11-verification`, `11-verification-table` | 11 | Kiệt (Part 6) |
| `12-validation`, `13-results` | 12, 13 | Quân (Part 7) |
| `14-conclusion` | 14 (with the strengths and weaknesses table: each owner checks the row of their mechanism) | Quân (Part 7) |
| `15a-manual-services` | 15.1 (also the Section 15 heading) | Quốc, Khoa, Tuấn |
| `15b-manual-loadgen` | 15.2 | Khôi |
| `15c-manual-simulation` | 15.3 | Phú, Kiệt |
| `15d-manual-analysis` | 15.4 | Quân |
| `appendix-a-symbols` | Appendix A: symbols | whoever adds a symbol adds it here |
| `appendix-b-code-versions` | Appendix B: commit of each part | Khôi (update when a branch changes) |
| `appendix-c-evidence` | Appendix C: hardware evidence | Quân |

Other files: `main.tex` (title page, members, abstract; tell the group before changing it), `figures/` (all PNG images; new figures go here). Final review of the whole report (symbols, sources, style): Ngọc, Tú.

## One-time setup

1. Get the branch:
   ```bash
   git fetch origin
   git switch report
   ```
2. Install LaTeX:
   - **Windows:** [MiKTeX](https://miktex.org/download). During setup choose "install missing packages on the fly: Yes".
   - **Ubuntu / WSL:** `sudo apt install texlive-latex-extra texlive-pictures texlive-science texlive-lang-other latexmk` (if a package is still missing, `sudo apt install texlive-full`).
3. Editor: VS Code with the extension **LaTeX Workshop** (James Yu). It compiles on save and shows the PDF next to the source.

## Compile

```bash
cd docs/report/latex
latexmk -pdf main.tex        # or: pdflatex main.tex  (run it twice so references are filled)
```

Use **pdfLaTeX**, not XeLaTeX: Vietnamese names need the `T5` font encoding. The output is `main.pdf` (not committed).

## Every time you edit

```bash
git switch report
git pull --rebase            # get the others' changes first
# edit your section, compile, check the PDF
git add docs/report/latex
git commit -m "Write section 8.2 architecture of mechanism 2"
git pull --rebase            # again, in case someone pushed meanwhile
git push
```

- Commit messages in English, short, saying what changed.
- Edit only your own section. To change someone else's text, tell them.
- If `git pull --rebase` reports a conflict, open the file, keep the right text between the `<<<<<<<` and `>>>>>>>` markers, then `git add` the file and `git rebase --continue`.

## Writing rules (from the Phase 1 feedback)

- Write in your own words. Every symbol must be in Appendix A (Symbols) before it is used.
- Every number has a source: a data file, a formula, or a group choice with its reason. Do not cite a reference you have not opened.
- No long dashes ("—" or `---`). Use a comma, a colon or two sentences.
- Mark anything unfinished with `\todo{...}` (shown in red). Before submission there must be no `\todo` left.
- Images: put the file in `figures/`, name it after the section (e.g. `H8.2a_mech2_architecture.png`), and write a caption that says what it shows and where the data comes from.

## LaTeX quick reference

| Need | Write |
|---|---|
| Characters `_ % & # $` in text | `\_ \% \& \# \$` |
| Code, file names | `\texttt{check\_mechanism.py}` |
| Command-line flag with two dashes | `\texttt{-{}-spin-ms}` (plain `--` prints one dash in this font) |
| Math | `$\lambda = 320$`, `$\bar R$`, `$R_{p99}$`, `$\rho = \lambda S / c$` |
| Units with a number | `$S = 10$ ms` |
| Bullet list | `\begin{itemize}[nosep] \item ... \end{itemize}` |
| Table row end | `\\` (two backslashes) |
| Reference | `\label{fig:mech2-arch}` on the figure, `Figure~\ref{fig:mech2-arch}` in the text |
| Image | see below |

```latex
\begin{figure}[H]
\centering
\includegraphics[width=0.9\linewidth]{figures/H8.2a_mech2_architecture.png}
\caption{Architecture of mechanism 2: event loop plus a pool of $c = 4$ kernel threads.}
\label{fig:mech2-arch}
\end{figure}
```

Class diagrams (Section 8): Python `pip install pylint` then `pyreverse -o png -p mech2 services/mech2-kernel/server.py` (needs Graphviz); Java: IntelliJ, right-click the package, Diagrams, Show Diagram, Export to image, or PlantUML.
