"""Verify locked inputs once; alternate fresh processes to reduce order bias."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from check_source import check
from fetch_model import sha256
from run_cloud import build_config

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-id', required=True)
    p.add_argument('--trials', type=int, default=5)
    p.add_argument('--warmup', type=int, default=5)
    p.add_argument('--measured', type=int, default=20)
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--profile', action='store_true')
    p.add_argument('--long-validation', action='store_true')
    p.add_argument('--combined-only', action='store_true')
    args = p.parse_args()
    if not args.run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.run_id):
        p.error('Invalid run-id')
    if min(args.trials, args.measured) < 1 or args.warmup < 1:
        p.error('Positive trials/measured and at least one warmup frame required')
    source = ROOT / 'runtime/PhysGaussian'
    lock = check(source)
    assets = ROOT / 'runtime/assets'
    manifest = json.loads((assets / 'asset_manifest.json').read_text())
    for relative, digest in manifest['files'].items():
        file = (assets / relative).resolve()
        if assets.resolve() not in file.parents or not file.is_file() or sha256(file) != digest:
            raise RuntimeError('Asset integrity mismatch: ' + relative)
    model = assets / lock['model']['directory']
    output = ROOT / 'runtime/runs' / args.run_id
    output.mkdir(parents=True, exist_ok=False)
    config = build_config(json.loads((source / 'config/ficus_config.json').read_text()), args.warmup + args.measured)
    config_path = output / 'config.json'
    config_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    metadata = {'status': 'STARTED', 'source': lock, 'asset_manifest': manifest, 'args': vars(args),
                'config_sha256': sha256(config_path), 'runs': [],
                'quality_gates_declared_before_runs': {'x_max_abs': 1e-3, 'x_rmse': 1e-4, 'v_max_abs': 1e-2, 'v_rmse': 1e-3,
                                                       'F_max_abs': 1e-2, 'F_rmse': 1e-3, 'image_psnr_db_min': 40,
                                                       'image_mae_max': 0.005,
                                                       'scope': 'Engineering gates for diagnostic removal; not paper-level physics accuracy. Compare with original-run nondeterminism envelope.'}}
    if args.profile:
        tasks = [('combined', 'diagnostics-off', 0)]
    elif args.long_validation:
        tasks = [('combined', v, 0) for v in ['original', 'diagnostics-off']]
    elif args.pilot:
        tasks = [('combined', v, 0) for v in ['original', 'timers-off', 'diagnostics-off']]
    else:
        tasks = []
        modes = [('mpm', 'original'), ('mpm', 'diagnostics-off'), ('combined', 'original'),
                 ('combined', 'diagnostics-off'), ('with-io', 'original'), ('fixed-render', 'original')]
        if args.combined_only:
            modes = [pair for pair in modes if pair[0] in {'combined', 'with-io'}]
        for trial in range(args.trials):
            order = modes if trial % 2 == 0 else list(reversed(modes))
            tasks.extend((mode, variant, trial) for mode, variant in order)
    def save():
        (output / 'suite.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    save()
    for mode, variant, trial in tasks:
        name = f'{mode}_{variant}_{trial:02d}'
        run_dir = output / name
        run_dir.mkdir()
        command = [sys.executable, str(ROOT / 'scripts/benchmark_entry.py'), '--source', str(source),
                   '--model', str(model), '--config', str(config_path), '--output', str(run_dir),
                   '--mode', mode, '--variant', variant, '--warmup', str(args.warmup)]
        if args.profile:
            command.append('--profile')
        if mode == 'fixed-render':
            command += ['--fixed-input', str(output / 'shared_fixed_render.pt')]
        start = time.perf_counter()
        with (run_dir / 'console.log').open('w') as log:
            proc = subprocess.run(command, cwd=source, stdout=log, stderr=subprocess.STDOUT,
                                  env={**os.environ, 'PYTHONHASHSEED': '42'})
        item = {'name': name, 'command': command, 'exit_code': proc.returncode,
                'cold_process_seconds_excluded': time.perf_counter() - start}
        metadata['runs'].append(item)
        save()
        print(name, 'exit', proc.returncode, flush=True)
        if proc.returncode:
            metadata['status'] = 'FAILED'
            save()
            return proc.returncode
    metadata['status'] = 'ALL_PROCESSES_EXITED_ZERO_QUALITY_REVIEW_REQUIRED'
    metadata['source_recheck'] = check(source)
    save()
    return 0


if __name__ == '__main__':
    sys.exit(main())
