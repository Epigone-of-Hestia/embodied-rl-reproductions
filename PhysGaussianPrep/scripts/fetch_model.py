"""Download only the official ficus asset, safely extract, record observed hashes."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def safe_members(archive, destination, max_bytes=10 * 1024**3):
    members = archive.infolist()
    if sum(m.file_size for m in members) > max_bytes:
        raise ValueError('Archive exceeds uncompressed size budget')
    base = destination.resolve()
    for member in members:
        name = member.filename.replace('\\', '/')
        if ':' in name or stat.S_ISLNK(member.external_attr >> 16):
            raise ValueError('Unsafe archive entry')
        target = (base / name).resolve()
        if target != base and base not in target.parents:
            raise ValueError('Archive path traversal')
    return members


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--download', action='store_true', help='Explicitly permit a potentially large model download')
    args = parser.parse_args()
    if not args.download:
        parser.error('Use --download on the cloud server when ready')
    lock = json.loads((ROOT / 'config/source_lock.json').read_text())['model']
    base = ROOT / 'runtime/assets'
    base.mkdir(parents=True, exist_ok=True)
    archive = base / lock['archive_name']
    if archive.exists() or (base / lock['directory']).exists():
        raise SystemExit('Assets already exist; inspect before retrying. Nothing overwritten.')
    subprocess.run([sys.executable, '-m', 'gdown', lock['google_drive_id'], '-O', str(archive)], check=True)
    digest = sha256(archive)
    if lock['expected_sha256'] and digest != lock['expected_sha256']:
        raise SystemExit('Publisher checksum mismatch')
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(base, members=safe_members(zf, base))
    model = base / lock['directory']
    if not list(model.glob('point_cloud/iteration_*/point_cloud.ply')):
        raise SystemExit('Expected model point cloud absent; do not run simulation')
    report = {'archive_sha256': digest, 'publisher_hash_verified': bool(lock['expected_sha256']),
              'source_google_drive_id': lock['google_drive_id'],
              'files': {p.relative_to(base).as_posix(): sha256(p) for p in sorted(model.rglob('*')) if p.is_file()}}
    (base / 'asset_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Downloaded and recorded observed hashes; publisher checksum was not provided.')

