"""Ingest the official archive uploaded after the cloud Drive connection timed out."""
import argparse
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path('/root/autodl-tmp/PhysGaussianPrep')
sys.path.insert(0, str(ROOT / 'scripts'))
from fetch_model import safe_members, sha256

parser = argparse.ArgumentParser()
parser.add_argument('--expected-transfer-sha256', required=True)
args = parser.parse_args()
base = ROOT / 'runtime/assets'
archive = base / 'ficus_whitebg-trained.zip'
model = base / 'ficus_whitebg-trained'
actual = sha256(archive)
if actual != args.expected_transfer_sha256:
    raise SystemExit('Local-to-cloud transfer hash mismatch')
if model.exists():
    raise SystemExit('Model directory exists; do not overwrite')
with zipfile.ZipFile(archive) as zf:
    members = safe_members(zf, base)
    damaged = zf.testzip()
    if damaged:
        raise SystemExit('Damaged ZIP entry: ' + damaged)
    zf.extractall(base, members=members)
if not list(model.glob('point_cloud/iteration_*/point_cloud.ply')):
    raise SystemExit('Expected point cloud absent')
report = {'archive_sha256': actual, 'publisher_hash_verified': False,
          'source_google_drive_id': '1zic8PNxUsYESyrVZ8Ywy-FxpmQ01PGpe',
          'transport': 'Official Google Drive -> local temporary download -> SCP; transfer SHA256 verified',
          'files': {p.relative_to(base).as_posix(): sha256(p) for p in sorted(model.rglob('*')) if p.is_file()}}
(base / 'asset_manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps({'archive_sha256': actual, 'files': len(report['files']), 'status': 'PASS_TRANSFER_AND_ZIP_ONLY'}))
