# SPE-CC-004, Phase 2 (CO3007)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Repository of group SPE-CC-004, course CO3007 System Performance Evaluation, semester HK261.

**Topic:** an asynchronous HTTP service built on an event loop, measured and modelled with
three mechanisms. Each request uses an exponential CPU demand with mean S, then waits a fixed
time D for simulated I/O, then returns a short JSON reply.

| Mechanism | Implementation | Folder |
|---|---|---|
| 1 Single thread | Python asyncio, one event loop | [services/mech1-single](services/mech1-single) |
| 2 Multiple kernel threads | Python 3.14t (GIL disabled), event loop + pool of 4 threads | [services/mech2-kernel](services/mech2-kernel) |
| 3 Multiple virtual threads | Java 25, Spring Boot, Project Loom, 4 carrier threads | [services/mech3-virtual](services/mech3-virtual) |

The services are measured with an open-loop Poisson load generator, modelled in BkiTevSim,
the simulator is verified against six queueing formulas, and the models are validated against
the measurements. The report is in [docs/report/latex](docs/report/latex).

> Keep this repository **Private**. The BkiTevSim license only allows personal use for studying CO3007.

## Members

| No. | Member | Student ID | Part |
|---|---|---|---|
| 1 | Nguyễn Tuấn Ngọc | 2352815 | Phase 1 design; Phase 2 final review |
| 2 | Nguyễn Lê Khải Tú | 2453384 | Phase 1 design; Phase 2 final review |
| 3 | Bế Nguyễn Đăng Khoa | 2352548 | Part 2: mechanism 2 |
| 4 | Huỳnh Vỹ Quốc | 2353025 | Part 1: mechanism 1 |
| 5 | Phạm Lê Minh Khôi | 2352622 | Part 4: load generator and measurement |
| 6 | Trịnh Võ Minh Tuấn | 2453370 | Part 3: mechanism 3 |
| 7 | Nguyễn Tuấn Kiệt | 2352652 | Part 6: verification |
| 8 | Trần Anh Quân | 2353014 | Part 7: validation and analysis |
| 9 | Trần Đức Phú | 2452971 | Part 5: simulation model |

## Structure

```
.
├── docs/
│   ├── design/service-spec.md   shared service contract and measurement machine
│   └── report/latex/            the Phase 2 report (LaTeX, one file per section)
├── services/      the 3 services, one folder per mechanism             (Parts 1, 2, 3)
├── loadgen/       open-loop load generator, sweep runner, summaries    (Part 4)
├── simulation/    queueing models on BkiTevSim                         (Part 5)
├── verification/  queueing formulas compared with the simulator        (Part 6)
├── analysis/      validation against measurements, statistics, charts  (Part 7)
└── data/
    ├── raw/        raw measurements (not committed, see data/README.md)
    └── processed/  summaries, calibration logs, validation outputs
```

## User manual

Each folder's README is the user manual for that part: how to install, run, and check it.
Start with [docs/design/service-spec.md](docs/design/service-spec.md) (what every service
must do), then [loadgen/MEASURING.md](loadgen/MEASURING.md) (how a service is measured).
Section 15 of the report collects the commands.

All official measurements ran on one machine, an Intel Core i7-13620H laptop with WSL2
Ubuntu 24.04 (service on CPUs 0, 2, 4, 6; load generator on CPUs 8 to 11). See the
spec and Section 9 of the report.

## Rules the group followed (lessons from Phase 1)

- Every symbol is defined before it is used (report, Appendix A).
- Every number has a source: measured (which file), calculated (which formula), or chosen by
  the group with a stated reason.
- Everything is a parameter: CPU time, I/O time, rate, thread count are arguments or
  environment variables, never hard-coded.
- Whoever does a part writes that part of the report and of the user manual.
- Commit messages are in English. All work branches were merged into `main` on 2/12/2026;
  `main` is the submitted version.
