"""One authorized GitHub-hosted verification; no payload on control workstation."""
import hashlib
import json
import os
from pathlib import Path
import sys

import requests
from cloud_release_backup import GitHub, REPO, TAG, dump, stamp, verify_payload

RELEASE_ID = 413547883
METADATA_COMMIT = "d88ff99d4a2b604a65ec13906d2dd9682a606693"
METADATA_NAMES = ["MANIFEST.json", "PARTS.json", "SHA256SUMS", "RESTORE.py", "README.md", "cloud_release_backup.py"]


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPO:
        raise RuntimeError("Only run on the intended repository's GitHub runner")
    gh = GitHub(os.environ["GH_TOKEN"])
    repo = gh.api("GET", "/repos/" + REPO)
    if not repo["private"]:
        raise RuntimeError("Private destination required")
    release = gh.api("GET", "/repos/" + REPO + "/releases/" + str(RELEASE_ID))
    if not release["draft"] or release["tag_name"] != TAG:
        raise RuntimeError("Expected unpublished draft; refuse a repeated run against published backup")
    work = Path(os.environ["RUNNER_TEMP"]) / "physgaussian-verification"
    work.mkdir(exist_ok=False)
    assets = gh.assets(RELEASE_ID)
    by_name = {a["name"]: a for a in assets}
    small_proofs = []
    for name in METADATA_NAMES:
        a = by_name[name]
        with gh.download(a) as r:
            data = r.content
        h = hashlib.sha256(data).hexdigest()
        if a["size"] != len(data) or a["digest"] != "sha256:" + h:
            raise RuntimeError("Metadata asset digest mismatch: " + name)
        # Bind every metadata asset to the immutable, previously read-back Git snapshot.
        import base64
        path = "PhysGaussianPrep/results/release_backup_20261015/" + name
        record = gh.api("GET", "/repos/" + REPO + "/contents/" + path + "?ref=" + METADATA_COMMIT)
        if record.get("encoding") == "base64" and record.get("content"):
            git_data = base64.b64decode(record["content"])
        else:
            blob = gh.api("GET", "/repos/" + REPO + "/git/blobs/" + record["sha"])
            git_data = base64.b64decode(blob["content"])
        if data != git_data:
            raise RuntimeError("Metadata asset differs from frozen Git blob: " + name)
        (work / name).write_bytes(data)
        small_proofs.append({"name": name, "bytes": len(data), "sha256": h, "asset_id": a["id"]})
    for attempt in range(2):
        try:
            proof = verify_payload(gh, work, assets)
            break
        except requests.RequestException as exc:
            print(json.dumps({"event": "readback_network_retry", "attempt": attempt + 1,
                              "type": type(exc).__name__}), flush=True)
            if attempt:
                raise RuntimeError("Hosted full readback transport failed twice")
    run_id = os.environ["GITHUB_RUN_ID"]
    run_url = "https://github.com/" + REPO + "/actions/runs/" + run_id
    receipt = {"status": "VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST", "finished": stamp(), "repo": REPO,
               "release_tag": TAG, "release_id": RELEASE_ID, "metadata_commit": METADATA_COMMIT,
               "private": True, "verification": proof, "metadata_assets": small_proofs,
               "verification_location": "GitHub-hosted standard Linux runner; server CDN download was slow",
               "actions_run_id": run_id, "actions_run_url": run_url,
               "payload_on_control_workstation": False, "original_cloud_data_deleted": False,
               "instance_power_or_release_operation": False, "full_conda_directory_included": False,
               "timeout_minutes": 15, "actions_artifact_or_cache_payload_uploads": 0}
    raw = dump(work / "VERIFICATION.json", receipt)
    a = gh.upload(release, work / "VERIFICATION.json")
    with gh.download(a) as r:
        if r.content != raw:
            raise RuntimeError("Verification receipt asset readback mismatch")
    commit = gh.metadata_commit({"VERIFICATION.json": raw}, "Record hosted full readback verification of cloud preservation")
    body = ("Server-to-GitHub preservation VERIFIED. No payload was written to the control workstation.\n\n"
            "All 9 compressed-part SHA256 values and all %d archived files were checked by full download/decompression on an authorized GitHub-hosted standard Linux runner.\n\n" % proof["file_entries_verified"]
            + "Cloud-to-GitHub upload succeeded; server-side readback was stopped because the CDN route was approximately 40 KB/s. This is not a claim that the full archive was downloaded back to AutoDL.\n\n"
            + "Metadata commit: `" + METADATA_COMMIT + "`\n\nReceipt commit: `" + commit + "`\n\nVerification run: " + run_url + "\n\n"
            + "Download README.md, RESTORE.py, MANIFEST.json, PARTS.json and EVERY payload.tar.gz.partNNN. Git clone alone does not include release attachments. Full Conda directory and reproducible caches are excluded; precise environment exports and editable source are included.\n\n"
            + "No AutoDL shutdown, release, or original-data deletion was performed.")
    parts = json.loads((work / "PARTS.json").read_text())["parts"]
    final = {"status": "COMPLETE", "release_url": "https://github.com/" + REPO + "/releases/tag/" + TAG, "receipt_commit": commit,
             "receipt_sha256": hashlib.sha256(raw).hexdigest(), "files": proof["file_entries_verified"],
             "source_bytes": proof["source_bytes_verified"], "compressed_bytes": sum(x["bytes"] for x in parts),
             "parts": len(parts), "verification_location": receipt["verification_location"],
             "actions_run_url": run_url, "finished": stamp()}
    final_raw = dump(work / "COMPLETE.json", final)
    final_asset = gh.upload(release, work / "COMPLETE.json")
    with gh.download(final_asset) as r:
        if r.content != final_raw:
            raise RuntimeError("Completion metadata readback mismatch")
    published = gh.api("PATCH", "/repos/" + REPO + "/releases/" + str(RELEASE_ID), json={"draft": False, "body": body})
    if published["draft"] or published["html_url"] != final["release_url"]:
        raise RuntimeError("Publication not confirmed")
    print(json.dumps(final), flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as f:
        f.write("# Verified preservation\n\n" + published["html_url"] + "\n\n")
        f.write("All %d files and %d payload parts verified. No payload on the control workstation.\n" % (final["files"], final["parts"]))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "FAILED", "type": type(exc).__name__,
                          "detail": str(exc) if not isinstance(exc, requests.RequestException) else "network request failed; URL redacted"}), flush=True)
        sys.exit(1)
