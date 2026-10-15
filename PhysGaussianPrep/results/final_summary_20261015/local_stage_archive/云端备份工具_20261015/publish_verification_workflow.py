"""Publish only the manually dispatched verifier; preserve all existing Git paths."""
import base64
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).parent
REPO = "Epigone-of-Hestia/embodied-rl-reproductions"
GH = "D:/Tools/GitHubCLI/bin/gh.exe"
PREFIX = "repos/" + REPO


def api(method, path, body=None):
    args = [GH, "api", path, "--method", method]
    data = None
    if body is not None:
        args.extend(["--input", "-"])
        data = json.dumps(body).encode()
    p = subprocess.run(args, input=data, capture_output=True, check=True)
    return json.loads(p.stdout) if p.stdout.strip() else None


parent = api("GET", PREFIX + "/git/ref/heads/main")["object"]["sha"]
base_tree = api("GET", PREFIX + "/git/commits/" + parent)["tree"]["sha"]
mapping = {
    ".github/workflows/verify-physgaussian-preservation.yml": "verify-physgaussian-preservation.yml",
    "PhysGaussianPrep/results/release_backup_20261015/verify_on_github.py": "verify_on_github.py",
    "PhysGaussianPrep/results/release_backup_20261015/test_backup_tools.py": "test_backup_tools.py",
}
entries = []
for target, name in mapping.items():
    data = (ROOT / name).read_bytes()
    blob = api("POST", PREFIX + "/git/blobs", {"encoding": "base64", "content": base64.b64encode(data).decode()})
    readback = api("GET", PREFIX + "/git/blobs/" + blob["sha"])
    assert base64.b64decode(readback["content"]) == data
    entries.append({"path": target, "mode": "100644", "type": "blob", "sha": blob["sha"]})
tree = api("POST", PREFIX + "/git/trees", {"base_tree": base_tree, "tree": entries})
commit = api("POST", PREFIX + "/git/commits", {"message": "Add authorized one-shot hosted preservation verification (15 minute cap)", "tree": tree["sha"], "parents": [parent]})
updated = api("PATCH", PREFIX + "/git/refs/heads/main", {"sha": commit["sha"], "force": False})
assert updated["object"]["sha"] == commit["sha"]
print(json.dumps({"workflow_commit": commit["sha"], "parent": parent, "verified_control_files": len(entries),
                  "manual_only": True, "timeout_minutes": 15, "payload_downloads": 0}))
