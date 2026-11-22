# Load generator and measurement (Part 4)

**Tiếng Việt:** [README.vi.md](README.vi.md)

**Do this first**, because Parts 1–3 need it for measurement.

## Requirements

- **Open-loop**: send at a fixed rate λ, without waiting for a response before sending the next request. Do not use default `wrk` (closed-loop).
- The time between two requests is random with an **exponential distribution** (Poisson arrivals).
- Run several λ levels, repeat each level several times, and exclude the warm-up period.
- Record for each request: send time, receive time, status code.
- Record the CPU % of the service process during the run.
- The load generator must not compete for CPU with the service (document how cores or machines are separated).

Tool: k6 (`constant-arrival-rate`) or a custom script _(to be decided)_. Check whether the chosen tool can produce exponentially distributed gaps between requests, or only sends at even intervals.

## Parameters

| Parameter | Meaning |
|---|---|
| _(URL, λ, run duration, warm-up duration, repetitions, seed...)_ | |

## Result file format

_(describe the CSV columns; files are written to `data/raw/`)_

## Running

_(run command)_
