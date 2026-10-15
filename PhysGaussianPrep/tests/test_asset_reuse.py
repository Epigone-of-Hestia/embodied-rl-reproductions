import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from fetch_model import verify_existing_assets


class AssetReuseTests(unittest.TestCase):
    def test_only_verified_matching_bytes_are_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            data = base / 'model.ply'
            data.write_bytes(b'fixed bytes')
            expected = {'files': {'model.ply': hashlib.sha256(b'fixed bytes').hexdigest()}}
            self.assertFalse(verify_existing_assets(base, expected))
            (base / 'asset_manifest.json').write_text(json.dumps(expected))
            self.assertTrue(verify_existing_assets(base, expected))
            report = {**expected, 'transport': 'cloud-ssh-relay'}
            (base / 'asset_manifest.json').write_text(json.dumps(report))
            self.assertTrue(verify_existing_assets(base, {**expected, 'transport': 'old local SCP'}))
            data.write_bytes(b'wrong bytes')
            with self.assertRaises(ValueError):
                verify_existing_assets(base, expected)

    def test_escape_path_is_never_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            expected = {'files': {'../external.ply': 'untrusted'}}
            (base / 'asset_manifest.json').write_text(json.dumps(expected))
            with self.assertRaises(ValueError):
                verify_existing_assets(base, expected)
