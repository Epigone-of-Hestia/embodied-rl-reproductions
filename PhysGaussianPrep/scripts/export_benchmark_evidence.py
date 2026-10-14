"""Export reviewed small evidence only; no models or float snapshots in Git."""
import argparse
import hashlib
import inspect
from importlib.metadata import version
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as file:
        for data in iter(lambda: file.read(1024 * 1024), b''):
            sha.update(data)
    return sha.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--destination', type=Path, required=True)
    p.add_argument('--suites', nargs='+', required=True)
    p.add_argument('--resume', action='store_true', help='Resume a known partial export; refuse differing existing evidence')
    args = p.parse_args()
    destination = args.destination.resolve()
    if ROOT / 'results' not in destination.parents:
        raise ValueError('Export must be a fresh child of kit results')
    if destination.is_symlink() or (destination.exists() and any(path.is_symlink() for path in destination.rglob('*'))):
        raise ValueError('Export symlinks refused')
    destination.mkdir(parents=True, exist_ok=args.resume)
    def copy(source, target):
        if target.exists() and digest(source) != digest(target):
            raise ValueError('Existing export differs: ' + str(target))
        shutil.copy2(source, target)
    omitted = {}
    for name in args.suites:
        if not name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in name):
            raise ValueError('Invalid suite name')
        source = ROOT / 'runtime/runs' / name
        manifest = json.loads((source / 'suite.json').read_text())
        if manifest['status'] != 'ALL_PROCESSES_EXITED_ZERO_QUALITY_REVIEW_REQUIRED':
            raise ValueError('Suite not completed')
        out = destination / name
        out.mkdir(exist_ok=args.resume)
        for filename in ['suite.json', 'config.json', 'analysis.json']:
            copy(source / filename, out / filename)
        for run in manifest['runs']:
            run_source = source / run['name']
            run_out = out / run['name']
            run_out.mkdir(exist_ok=args.resume)
            for filename in ['benchmark.json', 'console.log']:
                copy(run_source / filename, run_out / filename)
            # Representative final images: one original, one candidate per suite.
            if run['name'].endswith('_00') and run['name'].startswith('combined_'):
                if (run_source / 'final.png').is_file():
                    copy(run_source / 'final.png', run_out / 'final.png')
            trace = run_source / 'trace.json'
            if trace.exists():
                if trace.stat().st_size > 32 * 1024 * 1024:
                    raise ValueError('Profiler trace too large for reviewed small export')
                copy(trace, run_out / 'trace.json')
        for file in source.rglob('*'):
            if file.is_file() and file.suffix in {'.npz', '.pt'}:
                omitted[name + '/' + file.relative_to(source).as_posix()] = {'bytes': file.stat().st_size, 'sha256': digest(file)}
    (destination / 'float_snapshot_identity.json').write_text(json.dumps({'scope': 'Raw cloud-generated float snapshots/frozen inputs used for error analysis. Intentionally not in Git; reproducible from pinned official model/config, though atomics need not repeat bitwise.', 'files': omitted}, indent=2), encoding='utf-8')
    for src, dst in [('runtime/baseline_gpu_samples.csv', 'gpu_samples.csv'),
                     ('runtime/benchmark_cpu_tests.log', 'cpu_tests_cloud.log')]:
        copy(ROOT / src, destination / dst)
    import warp as wp
    import warp.context as context
    native = Path(wp.__file__).parent / 'native/warp.cu'
    native_text = native.read_text()
    start = native_text.index('uint64_t cuda_context_check(void* context)')
    end = native_text.index('\n\nint cuda_context_get_device_ordinal', start)
    diagnostic_evidence = {'warp_version': version('warp-lang'),
                           'source': 'Installed pinned warp-lang 0.10.1 wheel, source unchanged',
                           'scoped_timer': inspect.getsource(wp.ScopedTimer),
                           'verify_cuda_device': inspect.getsource(context.Runtime.verify_cuda_device),
                           'native_cuda_context_check': native_text[start:end],
                           'native_warp_cu_sha256': digest(native)}
    (destination / 'diagnostic_source_evidence.json').write_text(json.dumps(diagnostic_evidence, indent=2), encoding='utf-8')
    print('Exported reviewed evidence:', destination, flush=True)


if __name__ == '__main__':
    main()
