# Mechanism 3: Multiple virtual threads (Part 3)

**Tiếng Việt:** [README.vi.md](README.vi.md)

Measure the service by following [loadgen/MEASURING.md](../../loadgen/MEASURING.md).

Platform: Java Spring Boot + Project Loom. Java 21 or later, preferably 24 or later.

## Checking the mechanism

- Enable `spring.threads.virtual.enabled=true`.
- Print thread information in the request (`Thread.currentThread()`) to confirm it runs on a virtual thread.
- Avoid `synchronized` blocks in the request path (they can cause *pinning*).

## Installation

_(JDK version, Spring Boot version, build tool)_

## Running

_(run command, parameters)_

## Warm-up

The JIT needs time to optimize the code. Document how the warm-up period is excluded from measurements.

## Calibrating the CPU part

_(calibration command, measured results, measurement machine)_
