import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
from urllib.parse import parse_qs, urlsplit


def mean_ci(values, confidence):
    from scipy.stats import t
    if not values or not all(math.isfinite(value) for value in values):
        return math.nan, None
    mean = statistics.mean(values)
    halfwidth = (float(t.ppf((1 + confidence) / 2, len(values) - 1)) *
                 statistics.stdev(values) / math.sqrt(len(values))) if len(values) > 1 else None
    return mean, halfwidth


def write_csv(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def analyze(folder, confidence):
    root = Path(__file__).resolve().parents[2]
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf-8'))
    raw = (root / plan['out_dir']).resolve()
    manifest = json.loads((folder / 'raw-manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest.items():
        if hashlib.sha256((raw / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Raw evidence changed: {name}')
    metas = {}
    for path in raw.rglob('*_meta.json'):
        meta = json.loads(path.read_text(encoding='utf-8'))
        if meta['tag'] in metas:
            raise ValueError(f'Duplicate run tag: {meta["tag"]}')
        metas[meta['tag']] = (meta, path)
    with (folder / 'summary.csv').open(encoding='utf-8') as handle:
        rows = list(csv.DictReader(handle))
    expected = len(plan['rates']) * plan['repetitions'] * len(plan['io_values_ms'])
    if len(rows) != expected or len(metas) != expected:
        raise ValueError(f'Incomplete experiment: expected {expected} runs')
    groups = defaultdict(list)
    for row in rows:
        meta, path = metas[row['run']]
        query = parse_qs(urlsplit(meta['params']['url']).query)
        cpu_ms = float(query['cpu_ms'][0])
        io_ms = float(query['io_ms'][0])
        rate = float(row['rate'])
        if rate != float(meta['params']['rate']):
            raise ValueError('Summary and request metadata disagree on arrival rate')
        rho = rate * cpu_ms / 1000
        lag_fraction = float(row['lag_p99']) / (cpu_ms / 1000)
        cv_difference = abs(float(row['gap_sent_cv']) - float(row['gap_sched_cv']))
        flags = []
        if not all(math.isfinite(value) for value in [lag_fraction, cv_difference]):
            flags.append('insufficient_arrival_observations')
        if not math.isfinite(float(row['lat_mean'])):
            flags.append('no_successful_requests')
        if lag_fraction > plan['quality']['max_lag_p99_fraction_of_cpu_mean']:
            flags.append('send_lag')
        if cv_difference > plan['quality']['max_gap_cv_difference']:
            flags.append('arrival_cv')
        if int(row['failed']):
            flags.append('request_failures')
        if rho >= 1:
            flags.append('transient_overload')
        observations = []
        workers = set()
        request_path = path.with_name(path.name.replace('_meta.json', '_requests.csv'))
        with request_path.open(encoding='utf-8') as handle:
            for request in csv.DictReader(handle):
                if request['phase'] != 'measure' or not request['status'].startswith('2') or not request['body']:
                    continue
                try:
                    body = json.loads(request['body'])
                except json.JSONDecodeError:
                    continue
                observations.append(float(body['cpu_ms']))
                if 'worker' in body:
                    workers.add(body['worker'])
        if len(workers) > 1:
            flags.append('multiple_cpu_workers')
        row.update(cpu_mean_requested_ms=cpu_ms, io_requested_ms=io_ms, nominal_rho=rho,
                   nominal_regime='stable_candidate' if rho < 1 else 'finite_transient',
                   lag_p99_fraction_of_cpu_mean=lag_fraction,
                   gap_cv_difference=cv_difference, quality_flags=';'.join(flags),
                   cpu_observations=len(observations), native_workers_observed=len(workers),
                   cpu_phase_observed_mean_ms=statistics.mean(observations) if observations else '',
                   cpu_phase_observed_cv=statistics.stdev(observations) / statistics.mean(observations)
                   if len(observations) > 1 and statistics.mean(observations) else '')
        groups[(cpu_ms, io_ms, rate)].append(row)
    aggregate = []
    for (cpu_ms, io_ms, rate), group in sorted(groups.items()):
        if len(group) != plan['repetitions']:
            raise ValueError('Replication count differs from plan')
        rho = rate * cpu_ms / 1000
        entry = {'cpu_mean_requested_ms': cpu_ms, 'io_requested_ms': io_ms,
                 'rate_rps': rate, 'replications': len(group), 'nominal_rho': rho,
                 'nominal_regime': 'stable_candidate' if rho < 1 else 'finite_transient',
                 'failed_total': sum(int(r['failed']) for r in group),
                 'runs_flagged': sum(bool(r['quality_flags']) for r in group),
                 'confidence': confidence,
                 'ideal_mm1_cpu_response_ms': cpu_ms / (1 - rho) if rho < 1 else ''}
        for metric in ['lat_mean', 'lat_p99', 'throughput_rps', 'lag_p99']:
            mean, halfwidth = mean_ci([float(r[metric]) for r in group], confidence)
            entry[metric + '_complete_replications'] = sum(math.isfinite(float(r[metric])) for r in group)
            entry[metric + '_mean'] = mean
            entry[metric + '_ci_halfwidth'] = halfwidth
        aggregate.append(entry)
    write_csv(folder / 'run-quality.csv', rows)
    write_csv(folder / 'aggregate.csv', aggregate)
    def finite_max(values):
        finite = [value for value in values if math.isfinite(value)]
        return max(finite) if finite else None
    quality = {
        'runs': len(rows), 'failed_total': sum(int(r['failed']) for r in rows),
        'timing_flagged_runs': [r['run'] for r in rows if any(x in r['quality_flags'] for x in ['send_lag', 'arrival_cv', 'insufficient_arrival_observations'])],
        'runs_without_successes': [r['run'] for r in rows if 'no_successful_requests' in r['quality_flags']],
        'overload_runs': [r['run'] for r in rows if r['nominal_regime'] == 'finite_transient'],
        'lag_p99_ms_max': finite_max(float(r['lag_p99']) * 1000 for r in rows),
        'gap_cv_difference_max': finite_max(r['gap_cv_difference'] for r in rows),
        'thresholds': plan['quality'], 'all_runs_retained_in_aggregate': True,
        'validation_ready': False,
        'reason': 'Group specification and cross-mechanism conditions still require agreement; overload is not a stationary sample.'
    }
    (folder / 'quality.json').write_text(json.dumps(quality, indent=2) + '\n', encoding='utf-8')
    import scipy
    analysis_meta = {'python': sys.version, 'scipy': scipy.__version__,
                     'analyzer_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                     'confidence': confidence, 'replication_unit': 'one complete load-generator run',
                     'latency_population': 'successful measurement-phase requests',
                     'overload_interpretation': 'finite-horizon descriptive interval, not a stationary mean'}
    (folder / 'analysis-provenance.json').write_text(json.dumps(analysis_meta, indent=2) + '\n', encoding='utf-8')
    calibration_path = folder / 'calibration.json'
    calibration = json.loads(calibration_path.read_text(encoding='utf-8')) if calibration_path.exists() else {}
    model_inputs = {'status': 'development evidence, not an approved fitted model',
                    'cpu_workers': 1, 'cpu_distribution_requested': 'exponential',
                    'cpu_requested_mean_ms': plan.get('cpu_ms'),
                    'cpu_calibration': calibration.get('cpu_service_ms', {}),
                    'cpu_phase_elapsed_calibration': {key: value for key, value in calibration.get('cpu_phase_ms', {}).items() if key != 'samples'},
                    'clock': calibration.get('health', {}).get('cpu_clock', 'unknown'),
                    'cpu_ms_response_clock': 'perf_counter',
                    'io_distribution_requested': 'deterministic', 'io_requested_ms': plan['io_values_ms'],
                    'io_warning': 'Event-loop callback after timer expiration can wait for CPU work.',
                    'validation_ready': False, 'sources': ['calibration.json', 'plan.json', 'run-quality.csv'],
                    'units': {'CPU': 'ms', 'I/O': 'ms', 'client_latency_csv': 's', 'arrival_rate': 'request/s'}}
    (folder / 'model-inputs.json').write_text(json.dumps(model_inputs, indent=2) + '\n', encoding='utf-8')
    return aggregate, quality


def plot(folder, aggregate):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for index, io_ms in enumerate(sorted({r['io_requested_ms'] for r in aggregate})):
        group = sorted([r for r in aggregate if r['io_requested_ms'] == io_ms], key=lambda r: r['rate_rps'])
        label = f'I/O {io_ms:g} ms'
        stable = [r for r in group if r['nominal_rho'] < 1]
        axes[0].errorbar([r['rate_rps'] for r in stable], [r['lat_mean_mean']*1000 for r in stable],
                         yerr=[r['lat_mean_ci_halfwidth']*1000 if r['lat_mean_ci_halfwidth'] is not None else math.nan for r in stable],
                         marker='o', capsize=4, label=label, color=f'C{index}')
        for row in [r for r in group if r['nominal_rho'] >= 1]:
            axes[1].errorbar([io_ms], [row['lat_mean_mean']*1000],
                            yerr=[row['lat_mean_ci_halfwidth']*1000 if row['lat_mean_ci_halfwidth'] is not None else math.nan], fmt='o', capsize=4,
                            label=f"{row['rate_rps']:g} req/s; {label}", color=f'C{index}')
        axes[2].errorbar([r['rate_rps'] for r in group], [r['throughput_rps_mean'] for r in group],
                         yerr=[r['throughput_rps_ci_halfwidth'] if r['throughput_rps_ci_halfwidth'] is not None else math.nan for r in group],
                         marker='o', capsize=4, label=label, color=f'C{index}')
    cpu_ms = aggregate[0]['cpu_mean_requested_ms']
    for ax in axes:
        ax.grid(alpha=.25)
        if ax.get_legend_handles_labels()[1]:
            ax.legend(fontsize=8)
    axes[2].axvline(1000 / cpu_ms, color='grey', linestyle=':')
    axes[0].set(title='Below nominal capacity', xlabel='Offered rate (requests/s)', ylabel='Successful-request mean response (ms)')
    axes[1].set(title='Finite overload episodes', xlabel='Requested I/O delay (ms)', ylabel='Successful-request mean response (ms)')
    axes[2].set(title='Window completions; dotted line = nominal capacity', xlabel='Offered rate (requests/s)', ylabel='Throughput (requests/s)')
    fig.suptitle('Mechanism 1 development evidence; run-level confidence intervals\nTiming-flagged runs retained; overload estimates are not steady-state means', fontsize=10)
    fig.tight_layout()
    for suffix in ['png', 'pdf']:
        fig.savefig(folder / f'performance.{suffix}', dpi=180)
    plt.close(fig)
    path = folder / 'analysis-provenance.json'
    meta = json.loads(path.read_text(encoding='utf-8'))
    meta['matplotlib'] = matplotlib.__version__
    path.write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description='Prepare mechanism 1 evidence for the simulation and analysis owners')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--confidence', type=float, default=.95)
    parser.add_argument('--plot', action='store_true')
    args = parser.parse_args()
    if not 0 < args.confidence < 1:
        parser.error('confidence must be between 0 and 1')
    aggregate, quality = analyze(args.folder, args.confidence)
    if args.plot:
        plot(args.folder, aggregate)
    print(json.dumps(quality, indent=2))


if __name__ == '__main__':
    main()
