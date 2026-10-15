"""Verify release part hashes and extract only into a new empty destination."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile


class Parts(io.RawIOBase):
    def __init__(self, paths):
        self.paths = iter(paths)
        self.file = None

    def readable(self):
        return True

    def read(self, n=-1):
        if n < 0:
            raise RuntimeError("unbounded read prohibited")
        out = bytearray()
        while len(out) < n:
            if self.file is None:
                try:
                    self.file = next(self.paths).open("rb")
                except StopIteration:
                    break
            b = self.file.read(n - len(out))
            if not b:
                self.file.close()
                self.file = None
            out.extend(b)
        return bytes(out)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    root = args.destination.resolve()
    if root.exists() and any(root.iterdir()):
        raise RuntimeError("Destination must be empty; existing files are never overwritten")
    parts = json.loads((args.assets / "PARTS.json").read_text())
    if sha(args.assets / "MANIFEST.json") != parts["manifest_sha256"]:
        raise RuntimeError("Manifest SHA256 mismatch")
    paths = []
    for p in parts["parts"]:
        if Path(p["name"]).name != p["name"]:
            raise RuntimeError("Invalid part path")
        path = args.assets / p["name"]
        if path.stat().st_size != p["bytes"] or sha(path) != p["sha256"]:
            raise RuntimeError("Part mismatch: " + p["name"])
        paths.append(path)
    expected = {e["path"]: e for e in json.loads((args.assets / "MANIFEST.json").read_text())["entries"]}
    root.mkdir(parents=True, exist_ok=True)
    seen = set()
    with tarfile.open(fileobj=Parts(paths), mode="r|gz") as tar:
        for member in tar:
            rel = PurePosixPath(member.name)
            if rel.is_absolute() or ".." in rel.parts or member.name not in expected or member.name in seen:
                raise RuntimeError("Unsafe, unexpected or duplicate archive member")
            target = root.joinpath(*rel.parts)
            if not target.resolve().is_relative_to(root):
                raise RuntimeError("Escaping archive member")
            e = expected[member.name]
            target.parent.mkdir(parents=True, exist_ok=True)
            if e["type"] == "file" and member.isfile() and member.size == e["bytes"]:
                h = hashlib.sha256()
                stream = tar.extractfile(member)
                with target.open("xb") as f:
                    for b in iter(lambda: stream.read(8 << 20), b""):
                        f.write(b)
                        h.update(b)
                if h.hexdigest() != e["sha256"]:
                    raise RuntimeError("Extracted content SHA256 mismatch: " + member.name)
                target.chmod(e["mode"])
            elif e["type"] == "symlink" and member.issym() and member.linkname == e["target"]:
                link = PurePosixPath(member.linkname)
                if link.is_absolute() or not (target.parent / member.linkname).resolve().is_relative_to(root):
                    raise RuntimeError("Unsafe symlink")
                target.symlink_to(member.linkname)
            else:
                raise RuntimeError("Member type/size mismatch")
            seen.add(member.name)
    if seen != set(expected):
        raise RuntimeError("Missing archive members")
    print("VERIFIED_AND_RESTORED", len(seen))


if __name__ == "__main__":
    main()
