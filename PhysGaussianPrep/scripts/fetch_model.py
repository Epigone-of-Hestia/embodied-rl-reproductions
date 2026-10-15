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


def asset_identity(report):
    # Delivery route is provenance, not model identity; never forge an old route.
    return {k: report.get(k) for k in ('archive_sha256', 'publisher_hash_verified', 'source_google_drive_id', 'files')}


def verify_existing_assets(base, canonical):
    manifest = base / 'asset_manifest.json'
    if not manifest.is_file():
        return False
    report = json.loads(manifest.read_text())
    if asset_identity(report) != asset_identity(canonical):
        raise ValueError('Existing asset identity differs from the frozen official model')
    for relative, digest in canonical['files'].items():
        path = (base / relative).resolve()
        if base.resolve() not in path.parents or not path.is_file() or sha256(path) != digest:
            raise ValueError('Existing asset bytes differ: ' + relative)
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--download', action='store_true', help='Explicitly permit a potentially large model download')
    parser.add_argument('--transport', choices=['cloud', 'cloud-ssh-relay'], default='cloud')
    args = parser.parse_args()
    if not args.download:
        parser.error('Use --download on the cloud server when ready')
    lock = json.loads((ROOT / 'config/source_lock.json').read_text())['model']
    base = ROOT / 'runtime/assets'
    base.mkdir(parents=True, exist_ok=True)
    archive = base / lock['archive_name']
    if archive.exists() or (base / lock['directory']).exists():
        canonical = json.loads((ROOT / 'results/cloud_20261014/assets/asset_manifest.json').read_text())
        if verify_existing_assets(base, canonical) and (not archive.exists() or sha256(archive) == canonical['archive_sha256']):
            print('Verified existing frozen assets; nothing downloaded or overwritten.')
            sys.exit(0)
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
              'transport': args.transport,
              'files': {p.relative_to(base).as_posix(): sha256(p) for p in sorted(model.rglob('*')) if p.is_file()}}
    (base / 'asset_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Downloaded and recorded observed hashes; publisher checksum was not provided.')

