# Services

**Tiếng Việt:** [README.vi.md](README.vi.md)

The same service in three mechanisms. The full contract is in
[docs/design/service-spec.md](../docs/design/service-spec.md); each folder's README is the
user manual of that service.

| Item | Value |
|---|---|
| Work request | `GET /work?cpu_ms=<S>&io_ms=<D>`: CPU phase $T \sim$ Exp(mean S ms), busy-wait until the thread has used T of CPU time, then wait D ms without holding a CPU thread, then reply `{"cpu_ms": ..., "io_ms": ...}` |
| Health | `GET /health`: mechanism state (threads, GIL or virtual threads, CPU clock, `cpu_work_stats`) |
| Configuration | `PORT` and `THREADS` from the environment or `.env` (mechanism 1 accepts only `THREADS=1`) |
| Errors | 400 for missing or invalid parameters, 404 / 405 for other paths or methods |

| Mechanism | Folder | Check that the mechanism is on |
|---|---|---|
| 1 Single thread (Python asyncio) | [mech1-single](mech1-single) | `check_mechanism.py` |
| 2 Kernel threads (Python 3.14t, GIL off) | [mech2-kernel](mech2-kernel) | `check_mechanism.py` |
| 3 Virtual threads (Java 25, Loom) | [mech3-virtual](mech3-virtual) | `check_mechanism.py` |
