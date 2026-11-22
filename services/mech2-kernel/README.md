# Mechanism 2: Multiple kernel threads (Part 2)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Measure the service by following [loadgen/MEASURING.md](../../loadgen/MEASURING.md).

Platform: Bun.js (Workers) or free-threaded Python ≥ 3.13 _(to be decided)_.

## Checking the mechanism

- Bun: by default JavaScript runs on one thread. **Workers** are required to get real multiple threads; document how requests are distributed to the workers.
- Python: use the `python3.13t` / `python3.14t` build. Print `sys._is_gil_enabled()` at startup; it must be `False`.

## Installation

_(runtime version, install commands)_

## Running

_(run command, parameters, number of threads)_

## Calibrating the CPU part

_(calibration command, measured results, measurement machine)_
