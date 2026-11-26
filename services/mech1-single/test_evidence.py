import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import unittest

import analyze_pilot


@unittest.skipUnless(importlib.util.find_spec('scipy'), 'Install optional analysis requirements')
class EvidenceAnalysis(unittest.TestCase):
    def fixture(self, directory):
        folder = Path(directory)
        raw = folder / 'raw'
        raw.mkdir()
        plan = {'rates': [10, 110], 'repetitions': 2, 'io_values_ms': [0], 'out_dir': str(raw),
                'quality': {'max_lag_p99_fraction_of_cpu_mean': .1, 'max_gap_cv_difference': .1}}
        (folder / 'plan.json').write_text(json.dumps(plan))
        rows = []
        for i, rate in enumerate([10, 10, 110, 110]):
            tag = f'arbitrary-name-{i}'
            (raw / f'{tag}_meta.json').write_text(json.dumps({'tag': tag, 'params': {
                'url': 'http://localhost/work?cpu_ms=10&io_ms=0', 'rate': rate}}))
            with (raw / f'{tag}_requests.csv').open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=['phase', 'status', 'body'])
                writer.writeheader()
                writer.writerow({'phase': 'measure', 'status': '200', 'body': '{"cpu_ms":10,"worker":1}'})
            rows.append({'run': tag, 'rate': rate, 'lag_p99': .0005, 'gap_sent_cv': 1.01,
                         'gap_sched_cv': 1, 'failed': 0, 'lat_mean': .01 + i * .001,
                         'lat_p99': .02 + i * .001, 'throughput_rps': rate})
        analyze_pilot.write_csv(folder / 'summary.csv', rows)
        manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in raw.iterdir()}
        (folder / 'raw-manifest.json').write_text(json.dumps(manifest))
        return folder, raw

    def test_metadata_grouping_and_overload_not_given_stationary_prediction(self):
        with tempfile.TemporaryDirectory() as directory:
            folder, _ = self.fixture(directory)
            aggregate, quality = analyze_pilot.analyze(folder, .95)
        self.assertEqual(len(aggregate), 2)
        self.assertEqual(aggregate[0]['replications'], 2)
        self.assertEqual(aggregate[1]['nominal_regime'], 'finite_transient')
        self.assertEqual(aggregate[1]['ideal_mm1_cpu_response_ms'], '')
        self.assertEqual(len(quality['overload_runs']), 2)
        self.assertFalse(quality['validation_ready'])

    def test_no_successful_requests_do_not_produce_a_false_latency_ci(self):
        with tempfile.TemporaryDirectory() as directory:
            folder, _ = self.fixture(directory)
            with (folder / 'summary.csv').open(encoding='utf-8') as handle:
                rows = list(csv.DictReader(handle))
            rows[0].update(failed=1, lat_mean='nan', lat_p99='nan')
            analyze_pilot.write_csv(folder / 'summary.csv', rows)
            aggregate, quality = analyze_pilot.analyze(folder, .95)
            if importlib.util.find_spec('matplotlib'):
                analyze_pilot.plot(folder, aggregate)
                self.assertTrue((folder / 'performance.png').exists())
        self.assertTrue(math.isnan(aggregate[0]['lat_mean_mean']))
        self.assertIsNone(aggregate[0]['lat_mean_ci_halfwidth'])
        self.assertEqual(aggregate[0]['lat_mean_complete_replications'], 1)
        self.assertEqual(quality['runs_without_successes'], ['arbitrary-name-0'])

    def test_tampered_raw_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            folder, raw = self.fixture(directory)
            next(raw.glob('*_meta.json')).write_text('{}')
            with self.assertRaisesRegex(ValueError, 'Raw evidence changed'):
                analyze_pilot.analyze(folder, .95)


if __name__ == '__main__':
    unittest.main()
