"""Lightweight archive manifest. Runtime assets and caches are excluded."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {'runtime', '__pycache__', '.git'}


def entries(root):
    result = {}
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or EXCLUDED.intersection(relative.parts) or path.suffix == '.pyc' or relative.as_posix() == 'manifest.json':
            continue
        data = path.read_bytes()
        result[relative.as_posix()] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'manifest.json'
    actual = entries(ROOT)
    if args.verify:
        expected = json.loads(path.read_text())['files']
        if actual != expected:
            raise SystemExit('Manifest mismatch')
        print(f'PASS: {len(actual)} files match SHA256 manifest')
    else:
        path.write_text(json.dumps({'schema': 1, 'scope': 'Preparation kit only; manifest excludes itself and runtime assets',
                                    'files': actual}, indent=2), encoding='utf-8')
        print(f'Created manifest for {len(actual)} files')

