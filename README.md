# SPE-CC-004 – Phase 2 (CO3007)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Repository of group SPE-CC-004, course CO3007 – System Performance Evaluation, semester HK261.

**Phase 2 topic:** design, implement, measure and simulate an asynchronous system based on an event loop, comparing 3 mechanisms:

| Mechanism | Description | Folder |
|---|---|---|
| 1 | Single thread (Node.js or Python asyncio) | [services/mech1-single](services/mech1-single) |
| 2 | Multiple kernel threads (Bun.js Workers or free-threaded Python) | [services/mech2-kernel](services/mech2-kernel) |
| 3 | Multiple virtual threads (Java Spring + Project Loom) | [services/mech3-virtual](services/mech3-virtual) |

The simulation tool must be **verified** (against theoretical formulas) and **validated** (against real measurements) before it is used for comparison.

**Phase 2 deadline:** end of 3 December 2026.

> Keep this repository **Private**. The BkiTevSim license only allows personal use for studying CO3007.

## Structure

```
.
├── docs/
│   ├── meetings/      meeting minutes
│   ├── design/        design steps 1–8 (goals, metrics, workload, experiment design...)
│   └── report/        final report, architecture diagram, user manual
├── services/          3 services with the same logic, one folder per mechanism   (Parts 1, 2, 3)
├── loadgen/           open-loop load generator + measurement collection           (Part 4)
├── simulation/        queueing model on the simulator                             (Part 5)
├── verification/      theoretical formulas, compared with simulation              (Part 6)
├── analysis/          validation, confidence intervals, charts                    (Part 7)
└── data/
    ├── raw/           raw measurements (NOT committed, see data/README.md)
    └── processed/     aggregated data, small files
```

## Assignment

| Part | Content | Owner | Branch |
|---|---|---|---|
| 1 | Mechanism 1: service + measurement | _(fill in after the vote)_ | `mech1` |
| 2 | Mechanism 2: service + measurement | | `mech2` |
| 3 | Mechanism 3: service + measurement | | `mech3` |
| 4 | Load generator + measurement | | `loadgen` |
| 5 | Simulation model | | `simulation` |
| 6 | Verification | | `verification` |
| 7 | Validation + analysis | | `analysis` |
| – | Final review (symbols, data sources) | | – |
| – | Assembling and submitting | | – |

## Git workflow

1. Each part is developed on its **own branch** (names as in the table above), created from `main`:
   ```bash
   git checkout main
   git pull
   git checkout -b <branch-name>
   ```
2. Make small commits. **Commit messages are written in English** and say clearly what changed.
3. Push the branch and open a **Pull Request** into `main`. At least **1 other member must approve** before merging.
4. Each part is an **Issue** on GitHub; the PR says `Closes #<issue number>`.
5. Do not commit large data files, build output or virtual environments (`.gitignore` already covers them).

## General rules (lessons from Phase 1)

- Every symbol and term must be **defined before it is used**.
- Every number must have a **source**: measured, calculated, or chosen by the group with a stated reason.
- **Everything is a parameter**: CPU time, I/O wait time, λ, number of threads... are passed in as arguments or environment variables, never hard-coded.
- Whoever does a part **writes that part** of the report and the user manual, in their own words.
- Do not add concepts outside the assignment unless they are really needed.

## Questions waiting for the lecturer's answer

- [ ] Do we use BkiTevSim, or may we use another simulation tool?
- [ ] Do we need to implement all 6 queueing models (Section 2.1 of the original assignment)?
- [ ] Does the Phase 2 submission keep the contents of Section 6.2 of the original assignment?
