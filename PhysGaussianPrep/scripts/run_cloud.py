"""Cloud-only functional smoke + diagnostic hooks; upstream files stay unchanged."""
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

ROOT = Path(__file__).resolve().parents[1]


def build_config(original, frames):
    if frames < 1:
        raise ValueError('frames must be positive')
    config = dict(original)
    config['frame_num'] = frames
    return config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['smoke', 'diagnostic', 'fixed-render'], default='smoke')
    parser.add_argument('--frames', type=int, default=3)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--taichi-gb', type=float, default=None, help='Explicit memory override; default preserves official 8 GB setting')
    args = parser.parse_args()
    if not args.run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.run_id):
        parser.error('run-id must be letters, digits, hyphen or underscore')
    if args.taichi_gb is not None and not 0 < args.taichi_gb <= 8:
        parser.error('taichi-gb must be >0 and <=8; this changes allocation, not evidence of sufficient capacity')
    source = ROOT / 'runtime/PhysGaussian'
    lock = check(source)
    model = ROOT / 'runtime/assets' / lock['model']['directory']
    if not (ROOT / 'runtime/assets/asset_manifest.json').is_file():
        parser.error('Run fetch_model.py first; asset manifest required')
    asset_manifest = json.loads((ROOT / 'runtime/assets/asset_manifest.json').read_text())
    asset_root = (ROOT / 'runtime/assets').resolve()
    for relative, digest in asset_manifest['files'].items():
        path = (asset_root / relative).resolve()
        if asset_root not in path.parents or not path.is_file() or sha256(path) != digest:
            parser.error(f'Asset integrity mismatch: {relative}')
    output = ROOT / 'runtime/runs' / args.run_id
    output.mkdir(parents=True, exist_ok=False)
    config = build_config(json.loads((source / 'config/ficus_config.json').read_text()), args.frames)
    config_path = output / 'config.json'
    config_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    command = [sys.executable, str(ROOT / 'scripts/gpu_entry.py'), '--mode', args.mode,
               '--source', str(source), '--model', str(model), '--config', str(config_path), '--output', str(output)]
    if args.taichi_gb is not None:
        command += ['--taichi-gb', str(args.taichi_gb)]
    metadata = {'status': 'STARTED', 'mode': args.mode, 'source': lock, 'seed': 42, 'command': command,
                'config_sha256': hashlib.sha256(config_path.read_bytes()).hexdigest(),
                'asset_manifest': asset_manifest,
                'taichi_memory_gb_override': args.taichi_gb,
                'scope': 'Functional smoke or synchronized diagnostic; no end-to-end benchmark claim'}
    (output / 'run.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    started = time.perf_counter()
    with (output / 'console.log').open('w', encoding='utf-8') as log:
        proc = subprocess.run(command, cwd=source, stdout=log, stderr=subprocess.STDOUT,
                              env={**os.environ, 'PYTHONHASHSEED': '42', 'CUDA_VISIBLE_DEVICES': os.environ.get('CUDA_VISIBLE_DEVICES', '0')})
    metadata['cold_process_wall_seconds'] = time.perf_counter() - started
    metadata['exit_code'] = proc.returncode
    metadata['status'] = 'PROCESS_EXITED_ZERO_REVIEW_OUTPUTS' if proc.returncode == 0 else 'FAILED'
    (output / 'run.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print(f"{metadata['status']}: {output}")
    return proc.returncode


if __name__ == '__main__':
    sys.exit(main())

