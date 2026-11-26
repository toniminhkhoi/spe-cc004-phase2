import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from check_mechanism import get_json


def cpu_ids(text):
    values = {int(value.strip()) for value in text.split(',')}
    if not values or min(values) < 0:
        raise ValueError('CPU IDs must be nonnegative comma-separated integers')
    return values


def validate(cfg, available_cpus=None):
    required = ['name', 'port', 'threads', 'host', 'backlog', 'extra_fields', 'service_seed',
                'service_cpus', 'pin_cpus', 'cpu_ms', 'io_values_ms', 'rates',
                'repetitions', 'duration', 'warmup', 'timeout', 'pause', 'base_seed',
                'shuffle', 'arrivals', 'cpu_interval', 'spin_ms', 'save_body',
                'out_dir', 'quality', 'calibration', 'check']
    missing = [key for key in required if key not in cfg]
    if missing:
        raise ValueError(f'Missing config fields: {missing}')
    def number(value, name, minimum=0, strict=False):
        if (isinstance(value, bool) or not isinstance(value, (int, float)) or
                not math.isfinite(value) or value < minimum or (strict and value == minimum)):
            raise ValueError(f'{name} must be a finite number {">" if strict else ">="} {minimum}')
    def integer(value, name, minimum=None):
        if type(value) is not int or (minimum is not None and value < minimum):
            raise ValueError(f'{name} must be an integer' + (f' >= {minimum}' if minimum is not None else ''))
    for key in ['cpu_ms', 'duration', 'timeout', 'cpu_interval']:
        number(cfg[key], key, strict=True)
    for key in ['warmup', 'pause', 'spin_ms']:
        number(cfg[key], key)
    for key, minimum in [('port', 1), ('backlog', 1), ('threads', 1), ('repetitions', 2)]:
        integer(cfg[key], key, minimum)
    for key in ['service_seed', 'base_seed']:
        integer(cfg[key], key)
    if cfg['port'] > 65535 or cfg['threads'] != 1:
        raise ValueError('Port must be 1..65535 and mechanism 1 requires threads=1')
    for key in ['extra_fields', 'shuffle', 'save_body']:
        if type(cfg[key]) is not bool:
            raise ValueError(f'{key} must be a JSON boolean')
    if cfg['extra_fields']:
        raise ValueError('The group measurement contract requires extra_fields=false')
    for key in ['rates', 'io_values_ms']:
        values = cfg[key]
        if not isinstance(values, list) or not values:
            raise ValueError(f'{key} must be a nonempty array')
        for value in values:
            number(value, key, strict=(key == 'rates'))
        if len(set(values)) != len(values):
            raise ValueError(f'Duplicate {key} would overwrite run names')
    for key in ['host', 'out_dir', 'name']:
        if not isinstance(cfg[key], str) or not cfg[key].strip():
            raise ValueError(f'{key} must be a nonempty string')
    if not all(char.isalnum() or char in '-_' for char in cfg['name']):
        raise ValueError('name may contain only letters, digits, dash and underscore')
    service, client = cpu_ids(cfg['service_cpus']), cpu_ids(cfg['pin_cpus'])
    if service & client:
        raise ValueError('Service and client CPU masks must not overlap')
    available = os.sched_getaffinity(0) if available_cpus is None else set(available_cpus)
    if not (service | client) <= available:
        raise ValueError(f'CPU masks must be subsets of {sorted(available)}')
    if cfg['arrivals'] not in ['poisson', 'deterministic']:
        raise ValueError('Unsupported arrivals')
    integer(cfg['calibration']['samples'], 'calibration.samples', 2)
    integer(cfg['calibration']['io_samples'], 'calibration.io_samples', 1)
    integer(cfg['check']['concurrency'], 'check.concurrency', 1)
    number(cfg['check']['duration'], 'check.duration', strict=True)
    for key in ['max_lag_p99_fraction_of_cpu_mean', 'max_gap_cv_difference']:
        number(cfg['quality'][key], f'quality.{key}')


def diagnostic_commands(source, cfg, processed):
    pin = ['taskset', '-c', cfg['pin_cpus'], sys.executable]
    connection = ['--port', str(cfg['port']), '--host', cfg['host']]
    return {
        'calibration': pin + [str(source / 'calibrate.py')] + connection + [
            '--cpu-ms', str(cfg['cpu_ms']), '--io-ms', str(max(cfg['io_values_ms'])),
            '--samples', str(cfg['calibration']['samples']),
            '--io-samples', str(cfg['calibration']['io_samples']),
            '--out', str(processed / 'calibration.json')],
        'mechanism': pin + [str(source / 'check_mechanism.py')] + connection + [
            '--cpu_ms', str(cfg['cpu_ms']), '--duration', str(cfg['check']['duration']),
            '--concurrency', str(cfg['check']['concurrency']),
            '--out', str(processed / 'mechanism.json')]
    }


def run_logged(command, path, cwd=None):
    with path.open('w', encoding='utf-8') as log:
        result = subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Command exited {result.returncode}; inspect {path}')


@contextmanager
def service_process(source, cfg, log_path):
    env = dict(os.environ)
    for key in ['PORT', 'THREADS', 'HOST', 'BACKLOG', 'EXTRA_FIELDS', 'SEED']:
        env.pop(key, None)
    args = ['taskset', '-c', cfg['service_cpus'], sys.executable, str(source),
            '--port', str(cfg['port']), '--threads', str(cfg['threads']), '--host', cfg['host'],
            '--backlog', str(cfg['backlog']), '--seed', str(cfg['service_seed']),
            '--extra-fields' if cfg['extra_fields'] else '--no-extra-fields']
    with socket.socket() as check:
        check.bind((cfg['host'], cfg['port']))
    with log_path.open('w', encoding='utf-8') as log:
        proc = subprocess.Popen(args, stdout=log, stderr=log, env=env)
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f'Service stopped; inspect {log_path}')
                try:
                    health = get_json(cfg['host'], cfg['port'], '/health', timeout=.25)
                    if health['pid'] != proc.pid or health['mechanism'] != 'mech1_python':
                        raise RuntimeError('Unexpected service on target port')
                    if health.get('cpu_clock') != 'thread_time' or health['threads'] != 1:
                        raise RuntimeError('Unexpected CPU clock or worker configuration')
                    break
                except OSError:
                    time.sleep(0.05)
            else:
                raise RuntimeError('Service readiness timed out')
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def main():
    parser = argparse.ArgumentParser(description='Run mechanism 1 through the unmodified shared load generator')
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--loadgen-ref', default='origin/loadgen')
    parser.add_argument('--loadgen-dir', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'linux':
        parser.error('Use Linux or WSL for this measurement runner')
    import resource
    root = Path(__file__).resolve().parents[2]
    cfg = json.loads(args.config.read_text(encoding='utf-8'))
    validate(cfg)
    raw = (root / cfg['out_dir']).resolve()
    processed = root / 'data/processed' / cfg['name']
    if not raw.is_relative_to(root / 'data/raw') or processed.parent != root / 'data/processed':
        parser.error('Output must stay in data/raw and data/processed')
    if args.dry_run:
        print(json.dumps({'config': cfg, 'raw': str(raw), 'processed': str(processed),
                          'total_runs': len(cfg['io_values_ms']) * len(cfg['rates']) * cfg['repetitions'],
                          'diagnostic_commands': diagnostic_commands(Path(__file__).parent, cfg, processed)}, indent=2))
        return
    if raw.exists() or processed.exists():
        parser.error('Output exists; choose a new name/out_dir to preserve previous evidence')
    raw.mkdir(parents=True)
    processed.mkdir(parents=True)
    (processed / 'plan.json').write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')
    status = {'state': 'running', 'purpose': cfg.get('status'), 'validation_ready': False}
    try:
        hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
        with tempfile.TemporaryDirectory(prefix='spe-mech1-') as temporary:
            work = Path(temporary)
            source = work / 'service'
            shutil.copytree(Path(__file__).parent, source, ignore=shutil.ignore_patterns('__pycache__', '.env', '.env.*'))
            shutil.copytree(source, raw / 'source')
            tools_dir = work / 'loadgen'
            tools_dir.mkdir()
            commit = None
            if args.loadgen_dir is None:
                commit = subprocess.check_output(['git', 'rev-parse', args.loadgen_ref], cwd=root, text=True).strip()
            for name in ['loadgen.py', 'sweep.py', 'summarize.py', 'check_timer.py']:
                content = ((args.loadgen_dir / name).read_bytes() if args.loadgen_dir else
                           subprocess.check_output(['git', 'show', f'{commit}:loadgen/{name}'], cwd=root))
                (tools_dir / name).write_bytes(content)
            shutil.copytree(tools_dir, raw / 'loadgen-source')
            hashes = {str(path.relative_to(raw)): hashlib.sha256(path.read_bytes()).hexdigest()
                      for subdir in ['source', 'loadgen-source'] for path in (raw / subdir).rglob('*') if path.is_file()}
            topology = subprocess.check_output(['lscpu', '-e=CPU,CORE,SOCKET'], text=True)
            provenance = {'platform': platform.platform(), 'python': sys.version,
                          'cpuinfo': Path('/proc/cpuinfo').read_text(),
                          'memory': Path('/proc/meminfo').read_text().splitlines()[0],
                          'cpu_topology_reported_by_guest': topology,
                          'physical_core_isolation_verified': False,
                          'loadgen_commit': commit, 'source_sha256': hashes,
                          'file_descriptor_limit': resource.getrlimit(resource.RLIMIT_NOFILE),
                          'started_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
            (processed / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')
            print('Calibration and single-thread diagnostics', flush=True)
            with service_process(source / 'server.py', cfg, raw / 'diagnostic-service.log'):
                for name, command in diagnostic_commands(source, cfg, processed).items():
                    run_logged(command, raw / f'{name}.log')
            timer_ms = sorted({1.0, cfg['cpu_ms'], *[value for value in cfg['io_values_ms'] if value > 0]})
            run_logged([sys.executable, str(tools_dir / 'check_timer.py'), '--sleep-ms',
                        *[str(value) for value in timer_ms],
                        '--samples', str(cfg['calibration']['io_samples'])], raw / 'timer.log')
            for io_ms in cfg['io_values_ms']:
                label = f"io{io_ms:g}"
                print(f'Running shared sweep: {label}', flush=True)
                with service_process(source / 'server.py', cfg, raw / f'{label}-service.log') as proc:
                    sweep = {key: cfg[key] for key in ['rates', 'repetitions', 'duration', 'warmup', 'timeout',
                                                     'pause', 'base_seed', 'shuffle', 'arrivals', 'cpu_interval',
                                                     'pin_cpus', 'spin_ms', 'save_body']}
                    sweep.update(name=f"{cfg['name']}_{label}",
                                 url=f"http://{cfg['host']}:{cfg['port']}/work?cpu_ms={cfg['cpu_ms']}&io_ms={io_ms}",
                                 out_dir=str(raw / label), service_pid=[proc.pid])
                    sweep_path = processed / f'{label}-sweep.json'
                    sweep_path.write_text(json.dumps(sweep, indent=2) + '\n', encoding='utf-8')
                    run_logged([sys.executable, str(tools_dir / 'sweep.py'), str(sweep_path)], raw / f'{label}-sweep.log')
            run_logged([sys.executable, str(tools_dir / 'summarize.py'),
                        *[str(raw / f'io{io:g}') for io in cfg['io_values_ms']],
                        '--csv', str(processed / 'summary.csv')], raw / 'summary.log')
        status['state'] = 'complete'
    except BaseException as exc:
        status.update(state='failed', error=repr(exc))
        raise
    finally:
        status['validation_ready'] = False
        (processed / 'status.json').write_text(json.dumps(status, indent=2) + '\n', encoding='utf-8')
        manifest = {str(p.relative_to(raw)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in raw.rglob('*') if p.is_file()}
        (processed / 'raw-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Completed; analyze with analyze_pilot.py {processed}', flush=True)


if __name__ == '__main__':
    main()
