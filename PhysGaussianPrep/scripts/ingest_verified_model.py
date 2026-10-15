"""Restore the previously observed official model ZIP without installing gdown."""
import argparse
import json
from pathlib import Path
import zipfile
from fetch_model import safe_members, sha256

ROOT = Path(__file__).resolve().parents[1]
OBSERVED_ZIP = '18b46f94f03eb915b6839d9c9a7cc0d8695fcd2707240e452c82dcf1c958e557'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('zip', type=Path)
    args = p.parse_args()
    archive = args.zip.resolve()
    if archive.is_symlink() or sha256(archive) != OBSERVED_ZIP:
        raise RuntimeError('ZIP differs from previously observed official model. This hash is transfer provenance, not publisher verification.')
    base = ROOT / 'runtime/assets'
    directory = 'ficus_whitebg-trained'
    if (base / directory).exists() or (base / 'asset_manifest.json').exists():
        raise RuntimeError('Existing assets refused; inspect them instead of overwriting')
    base.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        if zf.testzip() is not None:
            raise RuntimeError('ZIP CRC failure')
        zf.extractall(base, members=safe_members(zf, base))
    model = base / directory
    expected = json.loads((ROOT / 'results/cloud_20261014/assets/asset_manifest.json').read_text())
    files = {path.relative_to(base).as_posix(): sha256(path) for path in sorted(model.rglob('*')) if path.is_file()}
    if files != expected['files']:
        raise RuntimeError('Extracted asset set differs from verified first-run model; do not run measurements')
    expected['transport'] = 'Verified official ZIP ingested on cloud; delivery route not asserted'
    (base / 'asset_manifest.json').write_text(json.dumps(expected, indent=2), encoding='utf-8')
    print('PASS: official ZIP identity, CRC, paths and all extracted asset hashes matched')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
