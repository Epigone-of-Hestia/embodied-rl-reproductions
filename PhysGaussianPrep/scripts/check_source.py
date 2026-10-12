"""Verify gitlinks and reject modified upstream code. No network or GPU imports."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def check(source):
    lock = json.loads((ROOT / 'config/source_lock.json').read_text())
    for relative, expected in {'': lock['commit'], **lock['submodules']}.items():
        path = source / relative
        actual = subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()
        if actual != expected:
            raise RuntimeError(f'Commit mismatch: {relative}: {actual} != {expected}')
        dirty = subprocess.check_output(['git', '-C', str(path), 'status', '--porcelain', '--untracked-files=no'], text=True)
        if dirty.strip():
            raise RuntimeError(f'Tracked upstream modifications: {relative}: {dirty}')
    return lock


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.source.resolve()), indent=2))

