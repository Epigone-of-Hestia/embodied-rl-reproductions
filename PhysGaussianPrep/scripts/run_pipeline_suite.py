"""Cloud launcher with pilot-first gate, input locks, fresh processes and no shutdown."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from check_source import check
from fetch_model import sha256, asset_identity
from run_cloud import build_config

ROOT = Path(__file__).resolve().parents[1]


def tasks_for(campaign, plan):
    if campaign == 'trace':
        spec = plan['trace']
        return [(v, spec['clock_mode'], spec['include_io'], 0) for v in spec['variants']]
    spec = plan['formal']
    modes = [(v, clock, io) for v in spec['variants'] for clock in spec['clock_modes'] for io in spec['include_io']]
    tasks = []
    for trial in range(1 if campaign == 'pilot' else spec['trials']):
        order = modes if trial % 2 == 0 else list(reversed(modes))
        tasks.extend((*mode, trial) for mode in order)
    return tasks


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-id', required=True)
    p.add_argument('--campaign', choices=['pilot', 'formal', 'trace'], required=True)
    p.add_argument('--accepted-pilot', type=Path)
    args = p.parse_args()
    if not args.run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.run_id):
        p.error('Invalid run-id')
    plan_file = ROOT / 'config/pipeline_plan.json'
    plan = json.loads(plan_file.read_text())
    code_identity = {path.relative_to(ROOT).as_posix(): sha256(path) for path in
                     [ROOT / 'scripts/pipeline_entry.py', ROOT / 'scripts/run_pipeline_suite.py',
                      ROOT / 'scripts/analyze_pipeline.py', ROOT / 'src/pipeline_transform.py',
                      ROOT / 'src/pipeline_accounting.py', ROOT / 'src/timing.py',
                      ROOT / 'src/cupti_session.py', ROOT / 'src/cupti_trace.cpp']}
    source = ROOT / 'runtime/PhysGaussian'
    lock = check(source)
    assets = ROOT / 'runtime/assets'
    asset_manifest = json.loads((assets / 'asset_manifest.json').read_text())
    canonical_assets = json.loads((ROOT / 'results/cloud_20261014/assets/asset_manifest.json').read_text())
    if asset_identity(asset_manifest) != asset_identity(canonical_assets):
        raise RuntimeError('Downloaded assets differ from the frozen official model identity; inspect before running')
    for relative, digest in asset_manifest['files'].items():
        path = (assets / relative).resolve()
        if assets.resolve() not in path.parents or not path.is_file() or sha256(path) != digest:
            raise RuntimeError('Asset integrity mismatch: ' + relative)
    if args.campaign != 'pilot':
        if args.accepted_pilot is None:
            p.error('Run/analyze a pilot first, then supply --accepted-pilot')
        accepted = json.loads(args.accepted_pilot.read_text())
        if accepted['status'] != 'PASS_PILOT_ACCOUNTING_AND_QUALITY' or accepted['code_identity'] != code_identity or accepted['source'] != lock or accepted['assets'] != asset_manifest or accepted['plan_sha256'] != sha256(plan_file):
            raise RuntimeError('Pilot is incomplete or stale; no formal GPU run permitted')
    spec = plan['trace'] if args.campaign == 'trace' else plan['formal']
    warmup = 1 if args.campaign == 'pilot' else spec['warmup_frames']
    frames = 3 if args.campaign == 'pilot' else spec.get('frames', warmup + spec.get('measured_frames', 0))
    out = ROOT / 'runtime/runs' / args.run_id
    out.mkdir(parents=True, exist_ok=False)
    config = build_config(json.loads((source / 'config/ficus_config.json').read_text()), frames)
    config_path = out / 'config.json'
    config_path.write_text(json.dumps(config, indent=2), encoding='utf-8')
    metadata = {'status': 'STARTED', 'campaign': args.campaign, 'plan': plan, 'plan_sha256': sha256(plan_file),
                'code_identity': code_identity, 'source': lock, 'assets': asset_manifest, 'seed': 42,
                'config_sha256': sha256(config_path), 'warmup_frames': warmup, 'frames': frames,
                'scope': plan['scope'], 'runs': [], 'automatic_shutdown': False}
    def save():
        (out / 'suite.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    save()
    for variant, mode, io, trial in tasks_for(args.campaign, plan):
        name = f'{variant}_{mode}_{"io" if io else "noio"}_{trial:02d}'
        destination = out / name
        destination.mkdir()
        cmd = [sys.executable, str(ROOT / 'scripts/pipeline_entry.py'), '--source', str(source),
               '--model', str(assets / lock['model']['directory']), '--config', str(config_path),
               '--output', str(destination), '--variant', variant, '--clock-mode', mode,
               '--warmup', str(warmup), '--compiled-cc', plan['compiled_cc']]
        if io:
            cmd.append('--include-io')
        if args.campaign == 'trace' or (args.campaign == 'pilot' and variant == 'diagnostics-off' and mode == 'async' and io):
            cmd += ['--trace-frames', ','.join(map(str, [1] if args.campaign == 'pilot' else spec['trace_frames'])), '--trace-startup']
        started = time.perf_counter()
        with (destination / 'console.log').open('w') as log:
            proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                                  env={**os.environ, 'PYTHONHASHSEED': '42'})
        metadata['runs'].append({'name': name, 'exit_code': proc.returncode, 'command': cmd,
                                'parent_process_lifetime_seconds': time.perf_counter() - started})
        save()
        print(name, 'exit', proc.returncode, flush=True)
        if proc.returncode:
            metadata['status'] = 'FAILED_NO_AUTOMATIC_SHUTDOWN'
            save()
            return proc.returncode
    metadata['source_recheck'] = check(source)
    metadata['status'] = 'COMPLETED_ANALYSIS_REQUIRED_NO_AUTOMATIC_SHUTDOWN'
    save()
    return 0


if __name__ == '__main__':
    sys.exit(main())
