import asyncio
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import server


class MechanismCompatibility(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Compare against the mechanism 2 server that sits in the same checkout,
        # so the test also runs without git (e.g. from the submitted zip).
        root = Path(__file__).resolve().parents[2]
        path = root / 'services' / 'mech2-kernel' / 'server.py'
        if not path.is_file():
            raise unittest.SkipTest(f'mechanism 2 source not found at {path}')
        spec = importlib.util.spec_from_file_location('mech2_reference', path)
        cls.reference = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.reference
        spec.loader.exec_module(cls.reference)

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop('mech2_reference', None)

    async def test_core_contract_matches_mechanism_two(self):
        ours = server.Config('127.0.0.1', 8081, 511, False)
        with ThreadPoolExecutor(max_workers=1) as executor:
            theirs = self.reference.Config('127.0.0.1', 8082, 1, 511, False, executor)
            cases = [('GET', '/work?cpu_ms=1&io_ms=0', 200),
                     ('GET', '/work?cpu_ms=0&io_ms=1', 200),
                     ('GET', '/work?cpu_ms=nan&io_ms=0', 400),
                     ('GET', '/work?cpu_ms=1', 400),
                     ('GET', '/missing', 404), ('POST', '/work', 405)]
            for method, path, expected in cases:
                with self.subTest(path=path):
                    status, body = await server.route(method, path, ours)
                    ref_status, ref_body = await self.reference.route(method, path, theirs)
                    self.assertEqual((status, ref_status), (expected, expected))
                    self.assertEqual(set(body), set(ref_body))
                    if expected == 200:
                        self.assertEqual(body['io_ms'], ref_body['io_ms'])
                        self.assertGreaterEqual(body['cpu_ms'], 0)


class Configuration(unittest.TestCase):
    def parse(self, argv, env):
        with patch.object(sys, 'argv', ['server.py', '--env_file', os.devnull] + argv), patch.dict(os.environ, {'THREADS': '1', **env}, clear=True):
            return server.parse_args()

    def test_cli_overrides_environment_including_disabled_diagnostics(self):
        cfg = self.parse(['--port', '8081', '--no-extra-fields', '--seed', '2'],
                         {'PORT': '8082', 'EXTRA_FIELDS': '1', 'SEED': '1'})
        self.assertEqual(cfg.port, 8081)
        self.assertFalse(cfg.extra_fields)
        self.assertEqual(cfg.seed, 2)

    def test_invalid_environment_is_a_configuration_error(self):
        for key, value in [('BACKLOG', '0'), ('BACKLOG', 'bad'), ('PORT', '99999')]:
            with self.subTest(key=key, value=value), self.assertRaises(SystemExit) as error:
                self.parse([], {'PORT': '8081', key: value})
            self.assertEqual(error.exception.code, 2)

    def test_missing_threads_is_rejected(self):
        with patch.object(sys, 'argv', ['server.py', '--env_file', os.devnull]), patch.dict(os.environ, {'PORT': '8081'}, clear=True):
            with self.assertRaises(SystemExit) as error:
                server.parse_args()
        self.assertEqual(error.exception.code, 2)

    def test_other_thread_counts_are_rejected(self):
        for value in ['0', '2', '-1', 'invalid']:
            with self.subTest(threads=value), self.assertRaises(SystemExit) as error:
                self.parse([], {'PORT': '8081', 'THREADS': value})
            self.assertEqual(error.exception.code, 2)

    def test_environment_only_configuration(self):
        cfg = self.parse([], {'PORT': '8081', 'THREADS': '1', 'EXTRA_FIELDS': '0'})
        self.assertEqual((cfg.port, cfg.threads, cfg.extra_fields), (8081, 1, False))

    def test_env_file_then_shell_then_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.env'
            path.write_text('PORT=8082\nBACKLOG=99\nTHREADS=1\nEXTRA_FIELDS=1\n', encoding='utf-8')
            with patch.object(sys, 'argv', ['server.py', '--env_file', str(path), '--port', '8084']), patch.dict(os.environ, {'PORT': '8083'}, clear=True):
                cfg = server.parse_args()
            self.assertEqual((cfg.port, cfg.backlog, cfg.extra_fields), (8084, 99, True))


@unittest.skipUnless(sys.platform == 'linux', 'Linux experiment runner')
class RunnerConfiguration(unittest.TestCase):
    def test_cpu_masks_must_not_overlap(self):
        import run_pilot
        path = Path(__file__).parent / 'configs' / 'pilot.example.json'
        cfg = json.loads(path.read_text())
        cfg['service_cpus'] = cfg['pin_cpus'] = '0'
        with self.assertRaisesRegex(ValueError, 'overlap'):
            run_pilot.validate(cfg)


if __name__ == '__main__':
    unittest.main()
