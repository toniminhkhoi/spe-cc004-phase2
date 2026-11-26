import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
import uuid

import run_pilot

ROOT = Path(__file__).resolve().parents[2]
SERVICE = Path(__file__).parent


class RunnerValidation(unittest.TestCase):
    def config(self):
        return json.loads((SERVICE / 'configs/smoke.example.json').read_text(encoding='utf-8'))

    def test_valid_configuration(self):
        run_pilot.validate(self.config(), available_cpus={0, 2})

    def test_invalid_config_fails_before_starting_service(self):
        for key, value in [('repetitions', 2.0), ('threads', True), ('port', 8081.5),
                           ('save_body', 'false'), ('rates', [10, 10]),
                           ('rates', [float('nan')]), ('name', '../outside')]:
            with self.subTest(key=key, value=value):
                cfg = self.config()
                cfg[key] = value
                with self.assertRaises(ValueError):
                    run_pilot.validate(cfg, available_cpus={0, 2})

    def test_invalid_nested_settings_are_rejected(self):
        for section, key, value in [('calibration', 'samples', 1),
                                    ('check', 'duration', 0),
                                    ('check', 'concurrency', 2.0),
                                    ('quality', 'max_gap_cv_difference', -1)]:
            with self.subTest(section=section, key=key):
                cfg = self.config()
                cfg[section][key] = value
                with self.assertRaises(ValueError):
                    run_pilot.validate(cfg, available_cpus={0, 2})


@unittest.skipUnless(sys.platform == 'linux' and os.environ.get('MECH1_RUN_INTEGRATION') == '1',
                     'Opt-in Linux integration test: MECH1_RUN_INTEGRATION=1')
class FullPipeline(unittest.TestCase):
    def test_real_runner_diagnostics_sweep_and_analysis(self):
        for module in ['aiohttp', 'psutil', 'scipy']:
            if importlib.util.find_spec(module) is None:
                self.skipTest(f'Integration requires {module}')
        available = sorted(os.sched_getaffinity(0))
        if len(available) < 2:
            self.skipTest('Integration requires two available logical CPUs')
        cfg = json.loads((SERVICE / 'configs/smoke.example.json').read_text(encoding='utf-8'))
        service_cpu = available[0]
        service_core = Path(f'/sys/devices/system/cpu/cpu{service_cpu}/topology/core_id').read_text().strip()
        client_cpu = next((cpu for cpu in available[1:] if
                           Path(f'/sys/devices/system/cpu/cpu{cpu}/topology/core_id').read_text().strip() != service_core), available[-1])
        name = os.environ.get('MECH1_E2E_NAME', f'mech1-integration-{uuid.uuid4().hex[:8]}')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        cfg.update(name=name, port=port, service_cpus=str(service_cpu), pin_cpus=str(client_cpu),
                   out_dir=f'data/raw/{name}')
        processed, raw = ROOT / 'data/processed' / name, ROOT / cfg['out_dir']
        with tempfile.TemporaryDirectory(prefix='mech1-e2e-') as directory:
            config_path = Path(directory) / 'smoke.json'
            config_path.write_text(json.dumps(cfg), encoding='utf-8')
            command = [sys.executable, str(SERVICE / 'run_pilot.py'), '--config', str(config_path)]
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            status = json.loads((processed / 'status.json').read_text(encoding='utf-8'))
            self.assertEqual(status['state'], 'complete')
            self.assertFalse(status['validation_ready'])
            calibration = json.loads((processed / 'calibration.json').read_text(encoding='utf-8'))
            self.assertEqual(calibration['health']['cpu_clock'], 'thread_time')
            self.assertEqual(calibration['cpu_service_ms']['count'], cfg['calibration']['samples'])
            mechanism = json.loads((processed / 'mechanism.json').read_text(encoding='utf-8'))
            self.assertTrue(mechanism['single_worker_observed'])
            self.assertEqual(mechanism['errors'], [])
            with (processed / 'summary.csv').open(encoding='utf-8') as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 8)
            self.assertEqual(sum(int(row['failed']) for row in rows), 0)
            samples = 0
            for path in raw.rglob('*_requests.csv'):
                with path.open(encoding='utf-8') as handle:
                    for row in csv.DictReader(handle):
                        if row['status'] == '200' and row['body']:
                            self.assertEqual(set(json.loads(row['body'])), {'cpu_ms', 'io_ms'})
                            samples += 1
            self.assertGreater(samples, 0)
            manifest_path = processed / 'raw-manifest.json'
            manifest_text = manifest_path.read_text(encoding='utf-8')
            for relative, digest in json.loads(manifest_text).items():
                self.assertEqual(hashlib.sha256((raw / relative).read_bytes()).hexdigest(), digest)
            retry = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=20)
            self.assertNotEqual(retry.returncode, 0)
            self.assertIn('Output exists', retry.stderr)
            self.assertEqual(manifest_path.read_text(encoding='utf-8'), manifest_text)
        analysis_command = [sys.executable, str(SERVICE / 'analyze_pilot.py'), str(processed)]
        plots = importlib.util.find_spec('matplotlib') is not None
        if plots:
            analysis_command.append('--plot')
        result = subprocess.run(analysis_command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with (processed / 'aggregate.csv').open(encoding='utf-8') as handle:
            aggregates = list(csv.DictReader(handle))
        self.assertEqual(len(aggregates), 4)
        self.assertTrue(all(int(row['replications']) == 2 for row in aggregates))
        model = json.loads((processed / 'model-inputs.json').read_text(encoding='utf-8'))
        self.assertEqual(model['clock'], 'thread_time')
        self.assertGreater(model['cpu_calibration']['mean'], 0)
        if plots:
            self.assertTrue((processed / 'performance.png').exists())
        evidence = {'purpose': 'functional integration only; not final measurement data',
                    'checks': ['server_startup', 'cpu_calibration', 'single_worker', 'shared_sweep',
                               'two_field_schema', 'raw_hashes', 'overwrite_refusal', 'analysis'],
                    'runs': len(rows), 'successful_response_samples': samples, 'plots_generated': plots,
                    'source_sha256': {name: hashlib.sha256((SERVICE / name).read_bytes()).hexdigest()
                                      for name in ['server.py', 'run_pilot.py', 'calibrate.py',
                                                   'check_mechanism.py', 'analyze_pilot.py']},
                    'validation_ready': False}
        (processed / 'integration-check.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
        print(f'Integration evidence: {processed}', flush=True)


if __name__ == '__main__':
    unittest.main()
