# Mechanism 1: Single thread (Part 1)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Measure the service by following [loadgen/MEASURING.md](../../loadgen/MEASURING.md).

Platform: Node.js or Python asyncio _(to be decided)_.

## Checking the mechanism

- Node.js: run normally, **without** `cluster` or `worker_threads`.
- Python asyncio: one event loop, do not offload the CPU part to a thread pool.

## Installation

_(runtime version, install commands)_

## Running

_(run command, parameters)_

## Calibrating the CPU part

_(calibration command, measured results, measurement machine)_
