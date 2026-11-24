# Simulation model (Part 5)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Queueing models for the 3 mechanisms, using parameters measured on the real system.

> The simulation tool is BkiTevSim. Extract its source into `simulation/bkitevsim/` (private repository, group use only).

## Model hypotheses (must be argued and checked by the group)

- The CPU part is the "server": mechanism 1 has 1 server; mechanisms 2 and 3 need an effective CPU capacity justified by worker/carrier counts, allocated cores and measurements; virtual-thread count is not CPU-server count.
- I/O does not hold a CPU worker. The current service uses a deterministic delay station, not M/M/∞; M/D/∞ also requires Poisson arrivals at that station. See the [integration contract](../docs/design/service-spec.md).

## Planned structure

- Which event types and LPs exist, and how they send and receive events.
- Input parameters: λ, mean service time of the CPU part and of the I/O part, number of servers, simulation time, seed.
- Output: response time of each request, throughput, server utilization.

## Notes on BkiTevSim

- `wait_for(timeout)` in `logical_coProcess.py` measures the timeout in **wall-clock** time, and refers to an undeclared variable `EVENT_TIMEOUT_ERROR`. Do not use this timeout to measure time in the simulation.
- Keep simulation time separate from wall-clock time.

## Running

_(run command, parameters)_
