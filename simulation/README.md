# Simulation model (Part 5)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Queueing models for the 3 mechanisms, using parameters measured on the real system.

> Waiting for the lecturer: BkiTevSim or another tool. If BkiTevSim is used, extract its source into `simulation/bkitevsim/` (private repository, group use only).

## Model hypotheses (must be argued and checked by the group)

- The CPU part is the "server": mechanism 1 has 1 server; mechanisms 2 and 3 have c servers (c equals the number of real threads or cores).
- The I/O wait part does not hold a thread, similar to M/M/∞.

## Planned structure

- Which event types and LPs exist, and how they send and receive events.
- Input parameters: λ, mean service time of the CPU part and of the I/O part, number of servers, simulation time, seed.
- Output: response time of each request, throughput, server utilization.

## Notes on BkiTevSim

- `wait_for(timeout)` in `logical_coProcess.py` measures the timeout in **wall-clock** time, and refers to an undeclared variable `EVENT_TIMEOUT_ERROR`. Do not use this timeout to measure time in the simulation.
- Keep simulation time separate from wall-clock time.

## Running

_(run command, parameters)_
