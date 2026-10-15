import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).parent
spec = importlib.util.spec_from_file_location("backup", ROOT / "cloud_release_backup.py")
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class BackupTests(unittest.TestCase):
    def test_split(self):
        with tempfile.TemporaryDirectory() as d:
            writer = backup.SplitWriter(Path(d), limit=7)
            writer.write(b"0123456789ABCDEF")
            writer.finish_part()
            self.assertEqual([p["bytes"] for p in writer.parts], [7, 7, 2])
            self.assertEqual(b"".join((Path(d) / p["name"]).read_bytes() for p in writer.parts), b"0123456789ABCDEF")
            self.assertTrue(all(backup.digest_file(Path(d) / p["name"]) == p["sha256"] for p in writer.parts))

    def make_archive(self, d, member_name="PhysGaussianPrep/test.txt", contents=b"small synthetic unit-test fixture"):
        p = Path(d)
        with tarfile.open(p / "payload.tar.gz.part001", "w:gz") as tar:
            info = tarfile.TarInfo(member_name)
            info.size = len(contents)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(contents))
        manifest = {"source_bytes": len(contents), "entries": [{"path": member_name, "type": "file", "bytes": len(contents),
                                 "mode": 0o644, "sha256": hashlib.sha256(contents).hexdigest()}]}
        (p / "MANIFEST.json").write_text(json.dumps(manifest))
        part = p / "payload.tar.gz.part001"
        (p / "PARTS.json").write_text(json.dumps({"manifest_sha256": backup.digest_file(p / "MANIFEST.json"),
            "parts": [{"name": part.name, "bytes": part.stat().st_size, "sha256": backup.digest_file(part)}]}))

    def restore(self, p, dest):
        return subprocess.run([sys.executable, str(ROOT / "RESTORE.py"), "--assets", str(p), "--destination", str(dest)], capture_output=True)

    def test_restore_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            self.make_archive(p)
            self.assertEqual(self.restore(p, p / "recovered").returncode, 0)
            self.assertTrue((p / "recovered/PhysGaussianPrep/test.txt").exists())
            self.assertNotEqual(self.restore(p, p / "recovered").returncode, 0)

    def test_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            self.make_archive(p)
            with (p / "payload.tar.gz.part001").open("ab") as f:
                f.write(b"corrupt")
            self.assertNotEqual(self.restore(p, p / "recovered").returncode, 0)
            self.assertFalse((p / "recovered").exists())

    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            self.make_archive(p, "../escape.txt")
            self.assertNotEqual(self.restore(p, p / "recovered").returncode, 0)
            self.assertFalse((p / "escape.txt").exists())

    def test_full_streaming_readback(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            self.make_archive(p)
            class Response:
                def iter_content(self, size):
                    data = (p / "payload.tar.gz.part001").read_bytes()
                    for i in range(0, len(data), 19):
                        yield data[i:i + 19]
                def close(self):
                    pass
            class FakeGitHub:
                def download(self, asset):
                    return Response()
            asset = {"id": 1, "name": "payload.tar.gz.part001", "size": (p / "payload.tar.gz.part001").stat().st_size}
            proof = backup.verify_payload(FakeGitHub(), p, [asset])
            self.assertEqual(proof["file_entries_verified"], 1)
            self.assertEqual(len(proof["parts"]), 1)
            self.assertTrue(proof["parts"][0]["verified"])

    def test_streaming_wrong_source_hash_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            self.make_archive(p)
            manifest = json.loads((p / "MANIFEST.json").read_text())
            manifest["entries"][0]["sha256"] = "0" * 64
            (p / "MANIFEST.json").write_text(json.dumps(manifest))
            class Response:
                def iter_content(self, size):
                    yield (p / "payload.tar.gz.part001").read_bytes()
                def close(self):
                    pass
            class FakeGitHub:
                def download(self, asset):
                    return Response()
            asset = {"id": 1, "name": "payload.tar.gz.part001", "size": (p / "payload.tar.gz.part001").stat().st_size}
            with self.assertRaisesRegex(RuntimeError, "Tar content mismatch"):
                backup.verify_payload(FakeGitHub(), p, [asset])


if __name__ == "__main__":
    unittest.main(verbosity=2)
