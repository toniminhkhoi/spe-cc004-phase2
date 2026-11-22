# Services

**Tiếng Việt:** [README.vi.md](README.vi.md)

The **same service**, written for 3 mechanisms. Measured differences must come from the **mechanism**, not from the code.

## Common interface (proposal, to be decided in the meeting)

- One endpoint, for example `GET /work`.
- Each request does: a CPU part, then an I/O wait part (asynchronous sleep), then returns a short JSON.
- Parameters (CPU time, I/O wait time, port, number of threads...) are passed via **environment variables or query string**, never hard-coded.
- Parameter names and the JSON response format: agree on them across the 3 parts before writing code, and record them in the table below.

| Parameter | Meaning | Unit | Passed via |
|---|---|---|---|
| _(to be decided)_ | | | |

## Calibrating the CPU part

The CPU part is normalized by **time**: each language tunes its own loop count so that the time without load is the same. Each folder must contain a calibration script and record the calibration results.

## Each folder must contain

- The service code.
- Installation and run instructions (README).
- Evidence that the mechanism is enabled correctly (log or check output).
