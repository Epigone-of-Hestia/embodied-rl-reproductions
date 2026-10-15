"""Server-only preservation. Payload never crosses the control workstation."""
import argparse
import datetime as dt
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import subprocess
import sys
import tarfile
import time
import urllib.parse

import requests

REPO = "Epigone-of-Hestia/embodied-rl-reproductions"
SOURCE = Path("/root/autodl-tmp/PhysGaussianPrep")
PREFIX = Path("/root/autodl-tmp/conda-envs/physgaussian")
TAG = "physgaussian-cloud-preservation-20261015"
EXCLUDED = {
    "runtime/wheel-cache", "runtime/torch-wheels", "runtime/wheel-tmp",
    "runtime/model-download-env",
}
META_PATH = "PhysGaussianPrep/results/release_backup_20261015"


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def dump(path, obj):
    data = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_bytes(data)
    temp.replace(path)
    return data


def digest_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 << 20), b""):
            h.update(block)
    return h.hexdigest()


def command(args):
    env = dict(os.environ)
    env["PATH"] = str(PREFIX / "bin") + ":" + env.get("PATH", "")
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, env=env, timeout=120)
    if p.returncode:
        raise RuntimeError("Environment export failed: " + args[0] + " rc=" + str(p.returncode))
    text = p.stdout
    # Refuse credential-bearing URLs rather than silently archiving secrets.
    import re
    if re.search(r"https?://[^\s/]+:[^\s/]+@|(?:gh[pousr]_[A-Za-z0-9]{20,})", text):
        raise RuntimeError("Possible credential in environment export; manual review required")
    return {"argv": args, "stdout": text, "stderr": p.stderr, "returncode": p.returncode}


def inventory(root, prefix):
    result = []
    for current, dirs, files in os.walk(root, followlinks=False):
        rel_dir = Path(current).relative_to(root).as_posix()
        dirs[:] = sorted(d for d in dirs if d not in {"__pycache__", ".pytest_cache"}
                         and ((rel_dir + "/" + d).lstrip("./") not in EXCLUDED))
        # os.walk puts directory symlinks in dirs; archive links without traversal.
        links = [d for d in dirs if (Path(current) / d).is_symlink()]
        dirs[:] = [d for d in dirs if d not in links]
        for name in sorted(files + links):
            p = Path(current) / name
            rel = p.relative_to(root).as_posix()
            arc = prefix + "/" + rel
            st = p.lstat()
            entry = {"path": arc, "mode": st.st_mode & 0o777, "mtime_ns": st.st_mtime_ns}
            if p.is_symlink():
                target = os.readlink(p)
                if os.path.isabs(target):
                    raise RuntimeError("Absolute symlink needs review: " + arc)
                entry.update(type="symlink", target=target, bytes=0)
            elif p.is_file():
                entry.update(type="file", bytes=st.st_size, sha256=digest_file(p))
            else:
                raise RuntimeError("Unsupported special file: " + arc)
            result.append(entry)
    return sorted(result, key=lambda e: e["path"])


class SplitWriter:
    def __init__(self, root, limit=1 << 30):
        self.root, self.limit = root, limit
        self.file = None
        self.size = 0
        self.parts = []

    def write(self, data):
        original = len(data)
        view = memoryview(data)
        while view:
            if self.file is None:
                self.file = (self.root / ("payload.tar.gz.part%03d" % (len(self.parts) + 1))).open("xb")
                self.hash = hashlib.sha256()
                self.size = 0
            n = min(len(view), self.limit - self.size)
            self.file.write(view[:n])
            self.hash.update(view[:n])
            self.size += n
            view = view[n:]
            if self.size == self.limit:
                self.finish_part()
        return original

    def flush(self):
        if self.file:
            self.file.flush()

    def finish_part(self):
        if self.file is not None:
            name = Path(self.file.name).name
            self.file.close()
            self.parts.append({"name": name, "bytes": self.size, "sha256": self.hash.hexdigest()})
            print(json.dumps({"event": "part_built", **self.parts[-1]}), flush=True)
            self.file = None


def build(out):
    meta = out / "environment"
    meta.mkdir(exist_ok=True)
    exports = {
        "conda-explicit.json": ["/root/miniconda3/bin/conda", "list", "-p", str(PREFIX), "--explicit"],
        "conda-environment.json": ["/root/miniconda3/bin/conda", "env", "export", "-p", str(PREFIX)],
        "pip-freeze.json": [str(PREFIX / "bin/python"), "-m", "pip", "freeze", "--all"],
        "pip-list.json": [str(PREFIX / "bin/python"), "-m", "pip", "list", "--format=json"],
        "toolchain.json": ["bash", "-lc", "uname -a; cat /etc/os-release; /usr/local/cuda/bin/nvcc --version; gcc --version; nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv"],
        "source-status.json": ["git", "-C", str(SOURCE / "runtime/PhysGaussian"), "status", "--porcelain=v1"],
        "source-submodules.json": ["git", "-C", str(SOURCE / "runtime/PhysGaussian"), "submodule", "status", "--recursive"],
    }
    for name, args in exports.items():
        dump(meta / name, command(args))
    dump(meta / "policy.json", {
        "created": stamp(), "full_conda_directory_included": False,
        "recovery": "Rebuild isolated environment from exact package exports; rebuild CUDA extensions for target GPU. Original editable source and existing compiled extensions are included in project payload.",
        "excluded_cache_roots": sorted(EXCLUDED),
        "excluded_other": ["__pycache__", ".pytest_cache"],
        "power_or_cleanup_actions": "none", "control_workstation_payload_writes": "none",
    })
    print(json.dumps({"event": "inventory_started"}), flush=True)
    entries = inventory(SOURCE, "PhysGaussianPrep") + inventory(meta, "backup_environment")
    manifest = {"schema": 1, "created": stamp(), "source_root": str(SOURCE),
                "entries": entries, "regular_files": sum(e["type"] == "file" for e in entries),
                "source_bytes": sum(e["bytes"] for e in entries), "excluded_cache_roots": sorted(EXCLUDED)}
    dump(out / "MANIFEST.json", manifest)
    print(json.dumps({"event": "inventory_done", "files": manifest["regular_files"], "bytes": manifest["source_bytes"]}), flush=True)
    writer = SplitWriter(out)
    with gzip.GzipFile(fileobj=writer, mode="wb", compresslevel=1, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w|") as tar:
            for i, e in enumerate(entries):
                base = SOURCE if e["path"].startswith("PhysGaussianPrep/") else meta
                rel = e["path"].split("/", 1)[1]
                p = base / rel
                st = p.lstat()
                if st.st_size != e.get("bytes", 0) and e["type"] == "file":
                    raise RuntimeError("Source size changed before archive: " + e["path"])
                if st.st_mtime_ns != e["mtime_ns"]:
                    raise RuntimeError("Source mtime changed before archive: " + e["path"])
                tar.add(str(p), arcname=e["path"], recursive=False)
                if i % 500 == 0:
                    print(json.dumps({"event": "packing", "done": i, "total": len(entries)}), flush=True)
    writer.finish_part()
    dump(out / "PARTS.json", {"schema": 1, "format": "concatenated gzip tar stream", "parts": writer.parts,
                               "manifest_sha256": digest_file(out / "MANIFEST.json")})
    (out / "SHA256SUMS").write_text("".join(p["sha256"] + "  " + p["name"] + "\n" for p in writer.parts), encoding="utf8")


class GitHub:
    def __init__(self, token):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "PhysGaussian-preservation"})

    def api(self, method, path, **kwargs):
        url = "https://api.github.com" + path
        for attempt in range(5):
            try:
                r = self.s.request(method, url, timeout=(20, 120), **kwargs)
                if method == "GET" and r.status_code in (429, 500, 502, 503, 504):
                    r.close()
                    time.sleep(min(2 ** attempt, 16))
                    continue
                r.raise_for_status()
                return r.json() if r.content else None
            except requests.RequestException:
                if method != "GET" or attempt == 4:
                    raise RuntimeError("GitHub API request failed: " + method + " " + path)
                time.sleep(min(2 ** attempt, 16))
        raise RuntimeError("GitHub API retries exhausted")

    def metadata_commit(self, files, message):
        ref = self.api("GET", "/repos/" + REPO + "/git/ref/heads/main")
        parent = ref["object"]["sha"]
        tree = self.api("GET", "/repos/" + REPO + "/git/commits/" + parent)["tree"]["sha"]
        entries = []
        for name, data in sorted(files.items()):
            import base64
            blob = self.api("POST", "/repos/" + REPO + "/git/blobs", json={"content": base64.b64encode(data).decode(), "encoding": "base64"})
            # Verify immutable blob bytes, not only a successful write status.
            check = self.api("GET", "/repos/" + REPO + "/git/blobs/" + blob["sha"])
            if base64.b64decode(check["content"]) != data:
                raise RuntimeError("Metadata blob readback mismatch: " + name)
            entries.append({"path": META_PATH + "/" + name, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        tree_result = self.api("POST", "/repos/" + REPO + "/git/trees", json={"base_tree": tree, "tree": entries})
        commit = self.api("POST", "/repos/" + REPO + "/git/commits", json={"message": message, "tree": tree_result["sha"], "parents": [parent]})
        result = self.api("PATCH", "/repos/" + REPO + "/git/refs/heads/main", json={"sha": commit["sha"], "force": False})
        if result["object"]["sha"] != commit["sha"]:
            raise RuntimeError("Branch update mismatch")
        print(json.dumps({"event": "git_metadata_verified", "commit": commit["sha"]}), flush=True)
        return commit["sha"]

    def assets(self, release_id):
        result = []
        for page in range(1, 20):
            chunk = self.api("GET", "/repos/" + REPO + "/releases/%s/assets?per_page=100&page=%s" % (release_id, page))
            result.extend(chunk)
            if len(chunk) < 100:
                return result
        raise RuntimeError("Unexpected asset count")

    def upload(self, release, path):
        expected_size, expected_hash = path.stat().st_size, digest_file(path)
        url = release["upload_url"].split("{", 1)[0] + "?name=" + urllib.parse.quote(path.name)
        for attempt in range(5):
            matches = [a for a in self.assets(release["id"]) if a["name"] == path.name]
            if matches:
                asset = matches[0]
                if asset["state"] == "uploaded" and asset["size"] == expected_size:
                    if asset.get("digest") not in (None, "sha256:" + expected_hash):
                        raise RuntimeError("Existing asset digest mismatch")
                    return asset
                if asset["state"] == "starter" and asset["size"] == 0:
                    self.api("DELETE", "/repos/" + REPO + "/releases/assets/" + str(asset["id"]))
                else:
                    raise RuntimeError("Existing conflicting asset; refusing overwrite")
            print(json.dumps({"event": "upload_started", "name": path.name, "bytes": expected_size, "attempt": attempt + 1}), flush=True)
            try:
                with path.open("rb") as f:
                    r = self.s.post(url, data=f, headers={"Content-Type": "application/octet-stream", "Content-Length": str(expected_size)}, timeout=(30, 1800))
                r.raise_for_status()
                asset = r.json()
                if asset["size"] != expected_size or asset["state"] != "uploaded":
                    raise RuntimeError("Upload response mismatch")
                print(json.dumps({"event": "upload_done", "name": path.name, "bytes": expected_size}), flush=True)
                return asset
            except requests.RequestException:
                print(json.dumps({"event": "upload_transport_retry", "name": path.name, "attempt": attempt + 1}), flush=True)
                if attempt == 4:
                    raise RuntimeError("Upload transport exhausted")
                time.sleep(4)
        raise RuntimeError("Upload retries exhausted")

    def download(self, asset):
        url = asset["url"] + "?download=1&nonce=" + str(time.time_ns())
        r = self.s.get(url, headers={"Accept": "application/octet-stream"}, stream=True, timeout=(30, 180))
        r.raise_for_status()
        if r.headers.get("Content-Type", "").startswith("application/json"):
            raise RuntimeError("Expected asset bytes, received metadata")
        return r


class RemoteParts(io.RawIOBase):
    def __init__(self, gh, parts, assets):
        self.gh, self.parts = gh, parts
        self.assets = {a["name"]: a for a in assets}
        self.index, self.response, self.iterator = 0, None, None
        self.buffer = b""
        self.proofs = []

    def readable(self):
        return True

    def read(self, n=-1):
        if n < 0:
            raise RuntimeError("Unbounded read prohibited")
        while len(self.buffer) < n:
            if self.response is None:
                if self.index >= len(self.parts):
                    break
                p = self.parts[self.index]
                a = self.assets[p["name"]]
                if a["size"] != p["bytes"]:
                    raise RuntimeError("Remote size mismatch")
                self.response = self.gh.download(a)
                self.iterator = self.response.iter_content(4 << 20)
                self.hasher = hashlib.sha256()
                self.count = 0
                print(json.dumps({"event": "readback_started", "name": p["name"]}), flush=True)
            try:
                b = next(self.iterator)
                self.count += len(b)
                self.hasher.update(b)
                self.buffer += b
            except StopIteration:
                p = self.parts[self.index]
                if self.count != p["bytes"] or self.hasher.hexdigest() != p["sha256"]:
                    raise RuntimeError("Remote asset bytewise SHA256 mismatch")
                self.proofs.append({**p, "asset_id": self.assets[p["name"]]["id"], "verified": True})
                print(json.dumps({"event": "readback_verified", "name": p["name"]}), flush=True)
                self.response.close()
                self.response = None
                self.index += 1
        b, self.buffer = self.buffer[:n], self.buffer[n:]
        return b


def verify_payload(gh, out, assets):
    manifest = json.loads((out / "MANIFEST.json").read_text())
    expected = {e["path"]: e for e in manifest["entries"]}
    parts = json.loads((out / "PARTS.json").read_text())["parts"]
    stream = RemoteParts(gh, parts, assets)
    seen = set()
    with tarfile.open(fileobj=stream, mode="r|gz") as tar:
        for member in tar:
            if member.name not in expected or member.name in seen:
                raise RuntimeError("Unexpected/duplicate tar member: " + member.name)
            e = expected[member.name]
            if e["type"] == "file":
                if not member.isfile() or member.size != e["bytes"]:
                    raise RuntimeError("Tar type/size mismatch")
                h = hashlib.sha256()
                f = tar.extractfile(member)
                for block in iter(lambda: f.read(8 << 20), b""):
                    h.update(block)
                if h.hexdigest() != e["sha256"]:
                    raise RuntimeError("Tar content mismatch: " + member.name)
            elif not member.issym() or member.linkname != e["target"]:
                raise RuntimeError("Tar symlink mismatch")
            seen.add(member.name)
            if len(seen) % 500 == 0:
                print(json.dumps({"event": "files_verified", "count": len(seen), "total": len(expected)}), flush=True)
    # Consume gzip/tar padding and finalize the final compressed-part digest.
    while stream.read(8 << 20):
        pass
    if seen != set(expected) or len(stream.proofs) != len(parts):
        raise RuntimeError("Incomplete remote verification")
    return {"file_entries_verified": len(seen), "source_bytes_verified": manifest["source_bytes"], "parts": stream.proofs}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--credential-url", required=True)
    args = p.parse_args()
    out = Path(args.out)
    if not str(out).startswith("/root/autodl-tmp/PhysGaussianReleaseBackup_"):
        raise RuntimeError("Unexpected output scope")
    out.mkdir(exist_ok=True)
    token_response = requests.get(args.credential_url, timeout=20)
    token_response.raise_for_status()
    token = token_response.text.strip()
    if not token.startswith(("gho_", "ghp_", "github_pat_")):
        raise RuntimeError("Invalid credential handoff")
    gh = GitHub(token)
    del token
    repo = gh.api("GET", "/repos/" + REPO)
    if repo["full_name"] != REPO or not repo["private"]:
        raise RuntimeError("Destination is not intended private repository")
    dump(out / "progress.json", {"stage": "building", "started": stamp(), "private_repository_confirmed": True})
    if not (out / "PARTS.json").exists():
        build(out)
    metadata_names = ["MANIFEST.json", "PARTS.json", "SHA256SUMS", "RESTORE.py", "README.md", "cloud_release_backup.py"]
    files = {name: (out / name).read_bytes() for name in metadata_names}
    for path in sorted((out / "environment").glob("*")):
        files["environment/" + path.name] = path.read_bytes()
    commit = gh.metadata_commit(files, "Archive server-preservation manifests and recovery procedure (no payload in Git)")
    existing = gh.s.get("https://api.github.com/repos/" + REPO + "/releases/tags/" + TAG, timeout=60)
    if existing.status_code == 404:
        release = gh.api("POST", "/repos/" + REPO + "/releases", json={
            "tag_name": TAG, "target_commitish": commit, "name": "PhysGaussian server preservation 2026-10-15",
            "draft": True, "prerelease": False, "body": "Upload and full bytewise readback verification in progress. Do not release the cloud instance until verification receipt is present."})
    else:
        existing.raise_for_status()
        release = existing.json()
        if not release["draft"]:
            raise RuntimeError("Existing published release requires manual review")
    dump(out / "release.json", {"id": release["id"], "tag": TAG, "metadata_commit": commit, "private": True})
    parts = json.loads((out / "PARTS.json").read_text())["parts"]
    for item in parts:
        gh.upload(release, out / item["name"])
    for name in metadata_names:
        gh.upload(release, out / name)
    assets = gh.assets(release["id"])
    dump(out / "progress.json", {"stage": "full_readback", "time": stamp(), "release_id": release["id"]})
    proof = verify_payload(gh, out, assets)
    small_proofs = []
    for name in metadata_names:
        asset = next(a for a in assets if a["name"] == name)
        with gh.download(asset) as response:
            data = response.content
        if data != (out / name).read_bytes():
            raise RuntimeError("Small asset readback mismatch: " + name)
        small_proofs.append({"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "asset_id": asset["id"]})
    receipt = {"status": "VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST", "finished": stamp(), "repo": REPO,
               "release_tag": TAG, "release_id": release["id"], "metadata_commit": commit,
               "private": True, "verification": proof, "metadata_assets": small_proofs,
               "payload_on_control_workstation": False, "original_cloud_data_deleted": False,
               "power_or_release_operation": False, "full_conda_directory_included": False}
    receipt_bytes = dump(out / "VERIFICATION.json", receipt)
    receipt_asset = gh.upload(release, out / "VERIFICATION.json")
    with gh.download(receipt_asset) as response:
        if response.content != receipt_bytes:
            raise RuntimeError("Verification receipt readback mismatch")
    final_commit = gh.metadata_commit({"VERIFICATION.json": receipt_bytes}, "Record verified cloud-to-GitHub payload preservation")
    body = ("Complete server-to-GitHub backup; no payload was written to the control workstation.\n\n"
            "All split archive SHA256 values and all %d archived entries were verified by downloading from GitHub directly to a server-side streaming reader.\n\n" % proof["file_entries_verified"]
            + "Metadata commit: `" + commit + "`\n\nVerification receipt commit: `" + final_commit + "`\n\n"
            + "Download README.md, RESTORE.py, MANIFEST.json, PARTS.json and every payload.tar.gz.partNNN. `git clone` alone does not download release attachments.\n\n"
            + "Full conda directory and reproducible caches are excluded; exact package exports and original editable source are included. No server shutdown, release or original-data deletion was performed.")
    published = gh.api("PATCH", "/repos/" + REPO + "/releases/" + str(release["id"]), json={"draft": False, "body": body})
    if published["draft"]:
        raise RuntimeError("Release publication not confirmed")
    final = {"status": "COMPLETE", "release_url": published["html_url"], "receipt_commit": final_commit,
             "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(), "files": proof["file_entries_verified"],
             "source_bytes": proof["source_bytes_verified"], "compressed_bytes": sum(x["bytes"] for x in parts),
             "parts": len(parts), "finished": stamp()}
    dump(out / "COMPLETE.json", final)
    print(json.dumps(final), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Credentials and signed download URLs must never be included in logs.
        print(json.dumps({"status": "FAILED", "exception_type": type(exc).__name__,
                          "detail": str(exc) if not isinstance(exc, requests.RequestException) else "network request failed (URL redacted)", "time": stamp()}), flush=True)
        raise SystemExit(1)
