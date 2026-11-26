import asyncio
from contextlib import contextmanager, closing
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import server

@contextmanager
def running(extra=False):
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    env = {k:v for k,v in os.environ.items() if k not in {'PORT','THREADS','HOST','EXTRA_FIELDS','BACKLOG','SEED'}}
    args = [sys.executable, str(Path(__file__).with_name('server.py')), '--port', str(port), '--threads', '1']
    if extra:
        args.append('--extra_fields')
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    try:
        for _ in range(100):
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=0.1):
                    break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError(proc.communicate())
                time.sleep(0.02)
        else:
            raise RuntimeError('server did not start')
        yield port
    finally:
        proc.terminate()
        proc.communicate(timeout=10)

class Behavior(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg = server.Config('127.0.0.1', 8081, 511, False)

    async def test_validation(self):
        for query in ['cpu_ms=1', 'cpu_ms=-1&io_ms=0', 'cpu_ms=nan&io_ms=0',
                      'cpu_ms=inf&io_ms=0', 'cpu_ms=x&io_ms=0', 'cpu_ms=1&io_ms=-1',
                      'cpu_ms=1&cpu_ms=2&io_ms=0', 'cpu_ms=&io_ms=0']:
            with self.subTest(query=query):
                code, _ = await server.route('GET', '/work?' + query, self.cfg)
                self.assertEqual(code, 400)

    async def test_cpu_sample_and_order(self):
        events = []
        def sample(rate):
            self.assertEqual(rate, 0.2)
            events.append('cpu')
            return 1.5
        async def sleep(delay):
            self.assertEqual(delay, 0.02)
            events.append('io')
        with patch.object(server.RNG, 'expovariate', side_effect=sample), patch.object(server.asyncio, 'sleep', side_effect=sleep):
            code, body = await server.route('GET', '/work?cpu_ms=5&io_ms=20', self.cfg)
        self.assertEqual(code, 200)
        self.assertEqual(events, ['cpu','io'])
        self.assertGreaterEqual(body['cpu_ms'], 1.5)
        self.assertEqual(set(body), {'cpu_ms','io_ms'})

    async def test_cpu_budget_ignores_wall_clock_pause(self):
        cpu_clock = [0.0, .004, .004, .010, .010]
        async def sleep(delay):
            self.assertEqual(delay, 0)
        with patch.object(server.RNG, 'expovariate', return_value=10), \
                patch.object(server.time, 'thread_time', side_effect=cpu_clock) as cpu_timer, \
                patch.object(server.time, 'perf_counter', side_effect=[0.0, .016]), \
                patch.object(server.asyncio, 'sleep', side_effect=sleep), \
                patch.dict(server.CPU_WORK_STATS, {key: 0 for key in server.CPU_WORK_STATS}):
            code, body = await server.route('GET', '/work?cpu_ms=10&io_ms=0', self.cfg)
            self.assertEqual(server.CPU_WORK_STATS['cpu_ms_sum'], 10)
            self.assertEqual(cpu_timer.call_count, 5)
        self.assertEqual(code, 200)
        self.assertEqual(body, {'cpu_ms': 16, 'io_ms': 0})

    async def test_io_yields_and_cpu_serializes(self):
        async def invoke():
            return await server.route('GET', '/work?cpu_ms=10&io_ms=200', self.cfg)
        with patch.object(server.RNG, 'expovariate', return_value=10):
            tasks = [asyncio.create_task(invoke()) for _ in range(4)]
            await asyncio.sleep(0.08)
            self.assertTrue(all(not t.done() for t in tasks))
            results = await asyncio.gather(*tasks)
        self.assertTrue(all(code == 200 for code, _ in results))

class Wire(unittest.TestCase):
    def test_keepalive_routes_and_default_schema(self):
        with running() as port:
            c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
            for path, method, status in [('/health','GET',200),('/work?cpu_ms=0&io_ms=0','GET',200),('/missing','GET',404),('/work','POST',405)]:
                c.request(method, path)
                r = c.getresponse()
                body = json.loads(r.read())
                self.assertEqual(r.status, status)
                self.assertEqual(r.getheader('Connection'), 'keep-alive')
                if path.startswith('/work?'):
                    self.assertEqual(set(body), {'cpu_ms','io_ms'})
            c.close()

    def test_worker_identity(self):
        with running(True) as port:
            workers = set()
            with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=5)) as c:
                for _ in range(4):
                    c.request('GET','/work?cpu_ms=1&io_ms=1')
                    workers.add(json.loads(c.getresponse().read())['worker'])
                c.request('GET', '/health')
                h = json.loads(c.getresponse().read())
            self.assertEqual(len(workers),1)
            self.assertEqual(h['active_python_threads'],1)

    def test_invalid_framing_closes_connection(self):
        with running() as port, socket.create_connection(('127.0.0.1', port), timeout=5) as s:
            s.sendall(b'GET /health HTTP/1.1\r\nHost: localhost\r\nContent-Length: -1\r\n\r\n')
            data = s.recv(4096)
            self.assertIn(b'400 Bad Request', data)
            self.assertIn(b'Connection: close', data)

if __name__ == '__main__':
    unittest.main()
