"""Remove only this task's verified cloud checkout; leave installed env/base alone."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

EXPECTED_ROOT = Path('/root/autodl-tmp/PhysGaussianPrep')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if root != EXPECTED_ROOT or root.resolve() != EXPECTED_ROOT or root.is_symlink():
        raise RuntimeError('Exact task root required')
    receipt = json.loads(args.receipt.read_text())
    if receipt['status'] != 'VERIFIED_REMOTE_COMMIT_TREE_AND_ALL_BLOBS' or receipt['commit'] != args.commit or not receipt['private']:
        raise RuntimeError('Verified private archive receipt required')
    if receipt['repository'] != 'Epigone-of-Hestia/embodied-rl-reproductions':
        raise RuntimeError('Unexpected repository')
    manifest = json.loads((root / 'manifest.json').read_text())
    for relative, entry in manifest['files'].items():
        path = (root / relative).resolve()
        if root not in path.parents or not path.is_file():
            raise RuntimeError('Unsafe or missing manifest path')
        archive = receipt['files']['PhysGaussianPrep/' + relative]
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if len(raw) != entry['bytes'] or digest != entry['sha256'] or digest != archive['sha256']:
            raise RuntimeError('Unarchived cloud bytes: ' + relative)
    for proc in Path('/proc').iterdir():
        if proc.name.isdigit() and int(proc.name) != os.getpid():
            try:
                command = (proc / 'cmdline').read_bytes()
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            if str(root).encode() in command and b'cleanup_cloud_stage.py' not in command:
                raise RuntimeError('Task process still running: ' + proc.name)
    files = []
    for path in root.rglob('*'):
        if path.is_symlink():
            raise RuntimeError('Symlink refused: ' + str(path))
        if path.is_file():
            files.append(path)
    result = {'commit': args.commit, 'deleted_root': str(root), 'files': len(files),
              'bytes': sum(path.stat().st_size for path in files),
              'preserved_environment': '/root/autodl-tmp/conda-envs/physgaussian',
              'recovery': 'Private Git archive for code/logs/metrics/images; official Drive for model. Float snapshots deliberately removed after checked comparisons; reruns may differ because atomics are nondeterministic.'}
    # Must run from the parent directory, not the directory being removed.
    if Path.cwd().resolve() == root or root in Path.cwd().resolve().parents:
        raise RuntimeError('Change cwd outside cleanup target first')
    shutil.rmtree(root)
    result['status'] = 'DELETED_VERIFIED_TASK_CHECKOUT' if not root.exists() else 'FAILED'
    print(json.dumps(result, indent=2), flush=True)
    return 0 if not root.exists() else 1


if __name__ == '__main__':
    sys.exit(main())
