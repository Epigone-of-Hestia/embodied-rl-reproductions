"""Control-side metadata-only audit. Never downloads a payload asset."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import datetime as dt

REPO = "Epigone-of-Hestia/embodied-rl-reproductions"
GH = "D:/Tools/GitHubCLI/bin/gh.exe"


def api(path):
    p = subprocess.run([GH, "api", path], capture_output=True, check=True)
    return json.loads(p.stdout)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--complete", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    raw = args.receipt.read_bytes()
    receipt = json.loads(raw)
    complete = json.loads(args.complete.read_bytes())
    assert receipt["status"] == "VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST"
    assert complete["status"] == "COMPLETE"
    assert hashlib.sha256(raw).hexdigest() == complete["receipt_sha256"]
    repo = api("repos/" + REPO)
    assert repo["private"] and repo["full_name"] == REPO
    release = api("repos/" + REPO + "/releases/" + str(receipt["release_id"]))
    assert not release["draft"] and release["tag_name"] == receipt["release_tag"]
    assert release["html_url"] == complete["release_url"]
    assets = {a["name"]: a for a in api("repos/" + REPO + "/releases/%s/assets?per_page=100" % receipt["release_id"])}
    for item in receipt["verification"]["parts"] + receipt["metadata_assets"]:
        name = item["name"]
        a = assets[name]
        assert a["id"] == item["asset_id"] and a["size"] == item["bytes"] and a["state"] == "uploaded"
        assert a["digest"] == "sha256:" + item["sha256"]
    assert assets["VERIFICATION.json"]["digest"] == "sha256:" + complete["receipt_sha256"]
    assert assets["VERIFICATION.json"]["size"] == len(raw)
    commit = api("repos/" + REPO + "/git/commits/" + complete["receipt_commit"])
    tree = api("repos/" + REPO + "/git/trees/" + commit["tree"]["sha"] + "?recursive=1")
    assert not tree["truncated"]
    path = "PhysGaussianPrep/results/release_backup_20261015/VERIFICATION.json"
    blob_id = next(x["sha"] for x in tree["tree"] if x["path"] == path)
    blob = api("repos/" + REPO + "/git/blobs/" + blob_id)
    assert base64.b64decode(blob["content"]) == raw
    tag = api("repos/" + REPO + "/git/ref/tags/" + receipt["release_tag"])
    assert tag["object"]["sha"] == receipt["metadata_commit"]
    run = api("repos/" + REPO + "/actions/runs/" + str(receipt["actions_run_id"]))
    assert run["status"] == "completed" and run["conclusion"] == "success"
    result = {
        "status": "VERIFIED_PUBLISHED_PRIVATE_RELEASE_METADATA_AND_GIT_RECEIPT",
        "time": dt.datetime.now(dt.timezone.utc).isoformat(),
        "release_url": release["html_url"], "receipt_commit": complete["receipt_commit"],
        "receipt_sha256": complete["receipt_sha256"], "archive_files": complete["files"],
        "archive_source_bytes": complete["source_bytes"], "payload_parts": complete["parts"],
        "payload_compressed_bytes": complete["compressed_bytes"], "release_assets": len(assets),
        "verification_location": receipt["verification_location"],
        "actions_run_url": receipt["actions_run_url"], "actions_conclusion": run["conclusion"],
        "scope": "Metadata-only independent audit; payload full readback was performed on the explicitly authorized GitHub-hosted standard Linux runner, not back to AutoDL or the control workstation.",
        "local_payload_downloads": 0,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
