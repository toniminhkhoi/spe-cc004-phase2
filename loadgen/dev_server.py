"""Test server for checking the load generator. NOT one of the measured services.

GET /work does a CPU busy loop for --cpu-ms milliseconds (by wall time),
then an asynchronous sleep of --io-ms milliseconds, then returns a short JSON.
Runs on one asyncio event loop.

Usage:
  python dev_server.py --port PORT --cpu-ms X --io-ms Y
"""

from __future__ import annotations

import argparse
import asyncio
import os
import threading
import time

from aiohttp import web


def make_app(cpu_s: float, io_s: float) -> web.Application:
    async def work(_: web.Request) -> web.Response:
        end = time.perf_counter() + cpu_s
        while time.perf_counter() < end:
            pass
        if io_s > 0:
            await asyncio.sleep(io_s)
        return web.json_response({"pid": os.getpid(), "thread": threading.current_thread().name})

    app = web.Application()
    app.router.add_get("/work", work)
    return app


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--cpu-ms", type=float, required=True)
    ap.add_argument("--io-ms", type=float, required=True)
    args = ap.parse_args()
    print(f"dev_server pid={os.getpid()} on {args.host}:{args.port}", flush=True)
    web.run_app(make_app(args.cpu_ms / 1000, args.io_ms / 1000), host=args.host, port=args.port, print=None)


if __name__ == "__main__":
    main()
