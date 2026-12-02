# Design (steps 1–8)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Records the design decisions agreed in meetings. Each item records its reason or source.

**Shared service contract:** [service-spec.md](service-spec.md) (endpoint, CPU/I/O, JSON, c, λ levels, measurement machine).

| Step | Content | File | Status |
|---|---|---|---|
| 1 | Goals & boundaries | | not decided |
| 2 | Services & outcomes | | not decided |
| 3 | Metrics | | not decided |
| 4 | Parameters | | not decided |
| 5 | Factors | | not decided |
| 6 | Evaluation technique | | not decided |
| 7 | Workload | | not decided |
| 8 | Experiment design | | not decided |

## Points to decide in the meeting

1. Service type (A/B/C/D) and the CPU/I/O ratios to test.
2. What the CPU part does, and whether it is sized by time or by loop count.
3. Measurement machine (cores, RAM, operating system) and how to limit the cores available to the service.
4. The metrics to measure.
5. The λ levels, duration of each run, and number of repetitions.

## Symbol table

Every symbol used in the report must be listed here first.

| Symbol | Meaning | Unit |
|---|---|---|
| | | |

## Integration proposal

[Service contract and handoff](service-spec.md) records the implemented protocol and proposed workload; group agreement is still pending.
