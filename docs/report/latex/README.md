# Phase 2 report (LaTeX)

**Tiếng Việt:** [README.vi.md](README.vi.md)

The Phase 2 report is written in LaTeX in this folder. Everyone edits the part they own, compiles locally, and pushes to the branch `report`. The section outline and the figure list are in [../OUTLINE.md](../OUTLINE.md).

## Files

| File | Content | Owner |
|---|---|---|
| `main.tex` | Title page, members, abstract, Sections 1 to 11, Section 15 (user manual), appendices | see the table below |
| `part7.tex` | Sections 12 to 14: validation, results, conclusion, strengths and weaknesses, limitations | Part 7 |
| `verification_table.tex` | Tables 11.1, 11.2 and Figure 11.1 (verification results) | Part 6 |
| `figures/` | All images (PNG). New figures go here | everyone |

| Section | Owner |
|---|---|
| 1 to 7 (steps 1 to 7) | whole group; 7 Workload: Part 4 |
| 8.1, 8.2, 8.3 | Parts 1, 2, 3 (mechanisms 1, 2, 3) |
| 8.4, 9 | Part 4 |
| 8.5, 10 | Part 5 |
| 11 | Part 6 |
| 12, 13, 14 | Part 7 |
| 15 | each part writes its own subsection |
| Final review (symbols, sources, style) | Ngọc, Tú |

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
