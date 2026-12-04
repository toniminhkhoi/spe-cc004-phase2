import argparse
import json
import math
from pathlib import Path
import statistics
import time

from check_mechanism import get_json, cpu_service_summary


def calibrate(host, port, cpu_ms, io_ms, samples, io_samples):
    before = get_json(host, port, '/health')
    cpu = [get_json(host, port, f'/work?cpu_ms={cpu_ms}&io_ms=0')['cpu_ms']
           for _ in range(samples)]
    after = get_json(host, port, '/health')
    service = cpu_service_summary(before, after)
    if service['count'] != samples:
        raise ValueError('Other CPU work overlapped the calibration; repeat on an idle service')
    roundtrips = []
    for _ in range(io_samples):
        start = time.perf_counter()
        get_json(host, port, f'/work?cpu_ms=0&io_ms={io_ms}')
        roundtrips.append((time.perf_counter() - start) * 1000)
    return {
        'purpose': 'low-load calibration; run before the load experiment',
        'health': get_json(host, port, '/health'),
        'parameters': {'cpu_mean_ms': cpu_ms, 'io_requested_ms': io_ms,
                       'cpu_samples': samples, 'io_samples': io_samples},
        'cpu_service_ms': service,
        'cpu_phase_ms': {'mean': statistics.mean(cpu),
                         'cv': statistics.stdev(cpu) / statistics.mean(cpu),
                         'samples': cpu},
        'zero_cpu_io_http_roundtrip_ms': {'mean': statistics.mean(roundtrips),
                                          'samples': roundtrips},
        'interpretation': 'cpu_service_ms is consumed thread CPU time from health deltas; cpu_phase_ms is elapsed wall time. I/O HTTP roundtrip includes transport and scheduling, not pure timer delay.'
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--cpu-ms', type=float, required=True)
    parser.add_argument('--io-ms', type=float, required=True)
    parser.add_argument('--samples', type=int, required=True)
    parser.add_argument('--io-samples', type=int, required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    if (not math.isfinite(args.cpu_ms) or args.cpu_ms <= 0 or
            not math.isfinite(args.io_ms) or args.io_ms < 0 or
            args.samples < 2 or args.io_samples < 1):
        parser.error('positive finite CPU mean, nonnegative finite I/O, samples >= 2 and io-samples >= 1 required')
    result = calibrate(args.host, args.port, args.cpu_ms, args.io_ms, args.samples, args.io_samples)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in result['cpu_service_ms'].items() if key != 'samples'}))


if __name__ == '__main__':
    main()
