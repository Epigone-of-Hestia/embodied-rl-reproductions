"""Scoped GitHub archive with full byte readback before any local cleanup."""
import argparse
import base64
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import zipfile

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
SOURCE = PROJECT / "复现与代码"
REPO = "Epigone-of-Hestia/embodied-rl-reproductions"
API = "repos/" + REPO
GH = "D:/Tools/GitHubCLI/bin/gh.exe"
PREFIX = "PhysGaussianPrep/results/final_summary_20261015"
TAG = "physgaussian-final-summary-20261015"
RELEASE_URL = "https://github.com/" + REPO + "/releases/tag/" + TAG
REPORT = "PhysGaussian_最终实验总结_20261015.md"
PACKAGE = "PhysGaussian_最终实验总结_汇报资料包_20261015.zip"
FIGURES = "PhysGaussian_最终实验总结_配图_20261015"
SNAPSHOT = "PhysGaussian_本机阶段资料存档_20261015.zip"
STATE = HERE / "state.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def api(method, path, data=None):
    cmd = [GH, "api", path, "--method", method]
    if data is not None:
        cmd += ["--input", "-"]
    result = subprocess.run(cmd, input=None if data is None else json.dumps(data).encode(),
                            capture_output=True, timeout=100)
    if result.returncode:
        raise RuntimeError(f"GitHub {method} {path}: {result.stderr.decode(errors='replace')[:800]}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def tree_items(sha):
    tree = api("GET", API + "/git/trees/" + sha + "?recursive=1")
    assert not tree["truncated"]
    return {x["path"]: {k: x[k] for k in ("mode", "type", "sha")}
            for x in tree["tree"] if x["type"] != "tree"}


def git_publish(mapping, message):
    """No working-tree staging, no force, and no deletions outside the prefix."""
    parent = api("GET", API + "/git/ref/heads/main")["object"]["sha"]
    before_commit = api("GET", API + "/git/commits/" + parent)
    before = tree_items(before_commit["tree"]["sha"])
    assert all(p.startswith(PREFIX + "/") for p in mapping)

    def put(item):
        path, data = item
        blob = api("POST", API + "/git/blobs", {"encoding": "base64", "content": base64.b64encode(data).decode()})
        expected_git = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert blob["sha"] == expected_git
        back = api("GET", API + "/git/blobs/" + blob["sha"])
        assert base64.b64decode(back["content"]) == data, path
        return {"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"],
                "bytes": len(data), "sha256": digest(data)}

    entries = []
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for item in pool.map(put, mapping.items()):
            entries.append(item)
            if len(entries) % 10 == 0:
                print(f"Git blob byte readback: {len(entries)}/{len(mapping)}", flush=True)
    new_tree = api("POST", API + "/git/trees", {
        "base_tree": before_commit["tree"]["sha"],
        "tree": [{k: e[k] for k in ("path", "mode", "type", "sha")} for e in entries]})
    after = tree_items(new_tree["sha"])
    assert all(after.get(p) == v for p, v in before.items() if p not in mapping)
    assert set(after) == set(before) | set(mapping)
    for e in entries:
        assert after[e["path"]] == {k: e[k] for k in ("mode", "type", "sha")}
    commit = api("POST", API + "/git/commits", {
        "message": message, "tree": new_tree["sha"], "parents": [parent]})
    assert api("GET", API + "/git/ref/heads/main")["object"]["sha"] == parent, "Remote changed concurrently"
    updated = api("PATCH", API + "/git/refs/heads/main", {"sha": commit["sha"], "force": False})
    assert updated["object"]["sha"] == commit["sha"]
    assert api("GET", API + "/git/commits/" + commit["sha"])["tree"]["sha"] == new_tree["sha"]
    assert api("GET", API + "/git/ref/heads/main")["object"]["sha"] == commit["sha"]
    return {"commit": commit["sha"], "tree": new_tree["sha"], "parent": parent,
            "files": entries, "all_blobs_fully_readback": True,
            "other_git_paths_unchanged": True, "force": False}


def preflight():
    repository = api("GET", API)
    assert repository["private"] and repository["full_name"] == REPO
    assert repository["default_branch"] == "main" and repository["permissions"]["push"]
    assert SOURCE.resolve() == Path("D:/ChatGPT工作区/论文下载与阅读/3DGS+VLA/复现与代码")
    paths = sorted(SOURCE.rglob("*"))
    assert not any(p.is_symlink() or (p.stat().st_file_attributes & 1024) for p in paths)
    inventory = []
    suspicious = []
    token = re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{25,255}|github_pat_[A-Za-z0-9_]{35,255}|AKIA[A-Z0-9]{16})")
    for p in paths:
        if not p.is_file():
            continue
        data = p.read_bytes()
        rel = p.relative_to(SOURCE).as_posix()
        disposable = "__pycache__" in p.parts or p.suffix == ".pyc"
        inventory.append({"path": rel, "bytes": len(data), "sha256": digest(data),
                          "action": "discard_rebuildable_cache" if disposable else "archive_before_cleanup"})
        if token.search(data):
            suspicious.append(rel)
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                assert z.testzip() is None, rel
                for n in z.namelist():
                    assert not n.startswith(("/", "\\")) and ".." not in Path(n).parts
                    assert not n.lower().endswith((".npz", ".pth", ".pt", ".pdf")), (rel, n)
                    if token.search(z.read(n)):
                        suspicious.append(rel + ":" + n)
    assert not suspicious, "Potential credential paths (values intentionally not printed): " + repr(suspicious)
    assert digest((SOURCE / REPORT).read_bytes()) == "8f5a0464b315241b5eb5ed3cbd048001242ad861b7f6e5ead4922f95f52ad874"
    assert digest((SOURCE / PACKAGE).read_bytes()) == "15f0aaddc6ac1ad3897092b906e300e7bcb1f7b91e590d926ee73e59e1b8c5ac"
    manifest = {"schema": 1, "scope": "Only 3DGS+VLA/复现与代码; papers, reading notes, algorithm reports, other projects and project logs are excluded from cleanup.",
                "time_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "files": inventory,
                "cache_discard_policy": "One rebuildable __pycache__ bytecode file is inventoried, but not archived.",
                "credentials_scan": {"high_confidence_tokens": 0, "nested_zip_files_checked": True}}
    save(HERE / "LOCAL_MANIFEST.json", manifest)
    archived = [x for x in inventory if x["action"] == "archive_before_cleanup"]
    with zipfile.ZipFile(HERE / SNAPSHOT, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for item in archived:
            assert digest((SOURCE / item["path"]).read_bytes()) == item["sha256"]
            z.write(SOURCE / item["path"], item["path"])
    with zipfile.ZipFile(HERE / SNAPSHOT) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {x["path"] for x in archived}
        for item in archived:
            assert digest(z.read(item["path"])) == item["sha256"]
    mapping = {}
    for item in archived:
        path = item["path"]
        if path.endswith(".zip"):
            continue
        dest = path if path == REPORT or path.startswith(FIGURES + "/") else "local_stage_archive/" + path
        mapping[PREFIX + "/" + dest] = (SOURCE / path).read_bytes()
    mapping[PREFIX + "/LOCAL_MANIFEST.json"] = (HERE / "LOCAL_MANIFEST.json").read_bytes()
    state = {"repo": REPO, "prefix": PREFIX, "tag": TAG, "initial_files": len(inventory),
             "archived_files": len(archived), "initial_bytes": sum(x["bytes"] for x in inventory),
             "snapshot_bytes": (HERE / SNAPSHOT).stat().st_size,
             "snapshot_sha256": digest((HERE / SNAPSHOT).read_bytes()),
             "source_report_original_sha256": digest((SOURCE / REPORT).read_bytes()),
             "offline_package_sha256": digest((SOURCE / PACKAGE).read_bytes())}
    save(STATE, state)
    print(f"Preflight PASS; inventory={len(inventory)}, snapshot={len(archived)} files/{state['snapshot_bytes']} bytes; Git source files={len(mapping)}", flush=True)
    state["assets_git"] = git_publish(mapping, "Archive final PhysGaussian summary sources and local stage evidence before cleanup")
    save(STATE, state)
    print(json.dumps({"phase": "assets_complete", "assets_commit": state["assets_git"]["commit"],
                      "snapshot_files": len(archived), "snapshot_bytes": state["snapshot_bytes"]}), flush=True)


def upload_asset(release_id, path):
    remote_name = {
        REPORT: "PhysGaussian_final_experiment_summary_20261015.md",
        PACKAGE: "PhysGaussian_final_briefing_package_20261015.zip",
        SNAPSHOT: "PhysGaussian_local_stage_archive_20261015.zip",
    }.get(path.name, path.name)
    assets = api("GET", API + f"/releases/{release_id}/assets?per_page=100")
    found = next((x for x in assets if x["name"] == remote_name), None)
    expected = digest(path.read_bytes())
    if found:
        assert found["size"] == path.stat().st_size and found["digest"] == "sha256:" + expected
    else:
        command = [GH, "api", "https://uploads.github.com/" + API + f"/releases/{release_id}/assets?name=" + remote_name,
                   "--method", "POST", "-H", "Content-Type: application/octet-stream", "--input", str(path)]
        result = subprocess.run(command, capture_output=True, timeout=300)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace")[:800])
        assets = api("GET", API + f"/releases/{release_id}/assets?per_page=100")
        found = next(x for x in assets if x["name"] == remote_name)
    assert found["state"] == "uploaded" and found["digest"] == "sha256:" + expected
    if path.name == SNAPSHOT:
        back = parallel_readback(found)
    else:
        back = serial_readback(found, remote_name)
    assert len(back) == path.stat().st_size and digest(back) == expected
    if path.name == SNAPSHOT:
        manifest = json.loads((HERE / "LOCAL_MANIFEST.json").read_text(encoding="utf8"))
        entries = [x for x in manifest["files"] if x["action"] == "archive_before_cleanup"]
        with zipfile.ZipFile(io.BytesIO(back)) as z:
            assert z.testzip() is None
            assert set(z.namelist()) == {x["path"] for x in entries}
            for x in entries:
                data = z.read(x["path"])
                assert len(data) == x["bytes"] and digest(data) == x["sha256"]
    elif path.name == PACKAGE:
        local = zipfile.ZipFile(path)
        with local, zipfile.ZipFile(io.BytesIO(back)) as remote:
            assert remote.testzip() is None
            assert remote.namelist() == local.namelist()
            assert len(remote.namelist()) == 7
            for n in local.namelist():
                assert remote.read(n) == local.read(n)
    else:
        assert back == path.read_bytes()
    print(f"Release full readback PASS: {path.name}, {len(back)} bytes", flush=True)
    return {"name": remote_name, "local_name": path.name, "asset_id": found["id"], "bytes": len(back), "sha256": expected,
            "url": found["browser_download_url"], "full_readback": True,
            "zip_members_verified": len(entries) if path.name == SNAPSHOT else (7 if path.name == PACKAGE else None)}


def parallel_readback(found):
    total = found["size"]
    chunk_size = 4 * 1024 * 1024
    ranges = [(start, min(start + chunk_size, total) - 1) for start in range(0, total, chunk_size)]

    def read_range(bounds):
        start, end = bounds
        child = subprocess.Popen([GH, "api", API + f"/releases/assets/{found['id']}", "--include",
                                  "-H", "Accept: application/octet-stream", "-H", f"Range: bytes={start}-{end}"],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        timer = threading.Timer(600, child.kill)
        timer.start()
        try:
            header = bytearray()
            while not header.endswith(b"\r\n\r\n"):
                value = child.stdout.read(1)
                assert value, "No HTTP response header"
                header.extend(value)
                assert len(header) < 32768
            lines = bytes(header).decode().splitlines()
            assert " 206 " in lines[0], "Range response must be HTTP 206"
            fields = {k.lower(): v.strip() for k, v in (x.split(":", 1) for x in lines[1:] if ":" in x)}
            assert fields["content-range"] == f"bytes {start}-{end}/{total}"
            assert int(fields["content-length"]) == end - start + 1
            blocks = bytearray()
            while len(blocks) < end - start + 1:
                part = child.stdout.read(min(65536, end - start + 1 - len(blocks)))
                assert part, "Truncated range body"
                blocks.extend(part)
            assert not child.stdout.read(1), "Unexpected extra range bytes"
            child.wait(timeout=10)
            assert child.returncode == 0, child.stderr.read().decode(errors="replace")[:300]
            return start, bytes(blocks)
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()
                child.wait()

    pieces = {}
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(read_range, r) for r in ranges]
        for future in cf.as_completed(futures):
            start, data = future.result()
            pieces[start] = data
            print(f"Release range readback verified: {len(pieces)}/{len(ranges)} segments, {sum(map(len, pieces.values()))}/{total} bytes", flush=True)
    return b"".join(pieces[start] for start, end in ranges)


def serial_readback(found, remote_name):
    child = subprocess.Popen([GH, "api", API + f"/releases/assets/{found['id']}",
                              "-H", "Accept: application/octet-stream"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    timer = threading.Timer(1800, child.kill)
    buffer = bytearray()
    last_count = 0
    last_print = time.monotonic()
    timer.start()
    try:
        while True:
            block = child.stdout.read(65536)
            if not block:
                break
            buffer.extend(block)
            if len(buffer) - last_count >= 1048576 or time.monotonic() - last_print >= 20:
                print(f"Release readback {remote_name}: {len(buffer)}/{found['size']} bytes", flush=True)
                last_count, last_print = len(buffer), time.monotonic()
        child.wait(timeout=10)
        error = child.stderr.read()
        assert child.returncode == 0, error.decode(errors="replace")[:600]
    finally:
        timer.cancel()
        if child.poll() is None:
            child.kill()
            child.wait()
    back = bytes(buffer)
    return back


def finalize():
    state = json.loads(STATE.read_text(encoding="utf8"))
    assert "assets_git" in state
    report_bytes = (SOURCE / REPORT).read_bytes()
    assert digest(report_bytes) != state["source_report_original_sha256"], "Replace standalone relative links with pinned URLs before finalizing"
    assert digest((SOURCE / PACKAGE).read_bytes()) == state["offline_package_sha256"]
    report_text = report_bytes.decode("utf8")
    links = re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", report_text)
    assert all(x.startswith(("https://", "#")) for x in links)
    assert state["assets_git"]["commit"] in report_text
    with zipfile.ZipFile(SOURCE / PACKAGE) as z:
        offline_text = z.read(REPORT).decode("utf8")
    normalized = report_text
    note = "归档说明：本独立版的配图与核验资料指向私有 GitHub 固定版本，访问需要仓库权限；离线阅读请完整解压同名汇报资料包，包内文稿保留相对配图路径。两版实验正文相同。\n\n"
    assert normalized.count(note) == 1
    normalized = normalized.replace(note, "")
    fixed_base = "https://github.com/" + REPO
    for kind in ("raw", "blob"):
        normalized = normalized.replace(fixed_base + "/" + kind + "/" + state["assets_git"]["commit"] + "/" + PREFIX + "/", "")
    assert normalized == offline_text, "Scientific content changed beyond the announced reference-only edits"
    readme = (HERE / "ARCHIVE_README.md").read_bytes()
    mapping = {PREFIX + "/" + REPORT: report_bytes,
               PREFIX + "/" + PACKAGE: (SOURCE / PACKAGE).read_bytes(),
               PREFIX + "/README.md": readme,
               PREFIX + "/archive_control/archive_final.py": Path(__file__).read_bytes(),
               PREFIX + "/archive_control/cleanup_local.ps1": (HERE / "cleanup_local.ps1").read_bytes()}
    state["final_git"] = git_publish(mapping, "Publish final PhysGaussian experiment summary and offline briefing package")
    save(STATE, state)
    existing_releases = api("GET", API + "/releases?per_page=100")
    matches = [x for x in existing_releases if x["tag_name"] == TAG]
    known_release = next((x for x in existing_releases if x["id"] == state.get("release_id")), None)
    if known_release is None and matches:
        assert len(matches) == 1, "Ambiguous duplicate draft releases; inspect exact IDs before proceeding"
        known_release = matches[0]
    if known_release is not None:
        release = known_release
        assert release["draft"], "Existing published release requires deliberate resume"
        release = api("PATCH", API + f"/releases/{release['id']}", {"tag_name": TAG, "target_commitish": state["final_git"]["commit"], "body": readme.decode("utf8")})
        assert release["tag_name"] == TAG
    else:
        release = api("POST", API + "/releases", {
            "tag_name": TAG, "target_commitish": state["final_git"]["commit"],
            "name": "PhysGaussian 最终实验总结与汇报资料（2026-10-15）",
            "body": readme.decode("utf8"), "draft": True, "make_latest": "false"})
    state["release_id"] = release["id"]
    state["release_url"] = RELEASE_URL
    save(STATE, state)
    for old in api("GET", API + f"/releases/{release['id']}/assets?per_page=100"):
        if old["name"] == "PhysGaussian_._20261015.md":
            assert old["digest"] == "sha256:" + digest(report_bytes) and old["size"] == len(report_bytes)
            api("DELETE", API + f"/releases/assets/{old['id']}")
    items = [SOURCE / REPORT, SOURCE / PACKAGE, HERE / SNAPSHOT, HERE / "LOCAL_MANIFEST.json"]
    verified = []
    for path in items:
        verified.append(upload_asset(release["id"], path))
        state["assets"] = verified
        save(STATE, state)
    receipt = {"status": "VERIFIED_GIT_AND_FULL_RELEASE_READBACK_BEFORE_CLEANUP",
               "time_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "private": True,
               "repo": REPO, "release_id": release["id"], "release_url": RELEASE_URL,
               "tag": TAG, "assets_commit": state["assets_git"]["commit"],
               "final_commit": state["final_git"]["commit"],
               "git_files_fully_readback": len(state["assets_git"]["files"]) + len(state["final_git"]["files"]),
               "git_other_paths_unchanged": True, "force_push": False,
               "assets": verified, "initial_files": state["initial_files"],
               "archived_snapshot_files": state["archived_files"],
               "discarded_cache_files": state["initial_files"] - state["archived_files"],
               "offline_package_unchanged": True,
               "standalone_change": "Only title note and relative asset references changed to the fixed assets commit; scientific content unchanged.",
               "actions_used": False, "old_server_contacted": False,
               "cleanup_status": "NOT_YET_DONE", "verification_location": "Control workstation memory; no readback payload file written."}
    save(HERE / "VERIFICATION.json", receipt)
    publish_verified_archive()


def publish_verified_archive():
    state = json.loads(STATE.read_text(encoding="utf8"))
    receipt = json.loads((HERE / "VERIFICATION.json").read_text(encoding="utf8"))
    assert receipt["status"] == "VERIFIED_GIT_AND_FULL_RELEASE_READBACK_BEFORE_CLEANUP"
    assert len(receipt["assets"]) == 4 and all(x["full_readback"] for x in receipt["assets"])
    assert receipt["release_id"] == state["release_id"] and receipt["final_commit"] == state["final_git"]["commit"]
    release = api("GET", API + f"/releases/{state['release_id']}")
    report_bytes = (SOURCE / REPORT).read_bytes()
    current_assets = {x["id"]: x for x in api("GET", API + f"/releases/{state['release_id']}/assets?per_page=100")}
    for item in receipt["assets"]:
        current = current_assets[item["asset_id"]]
        assert current["digest"] == "sha256:" + item["sha256"] and current["size"] == item["bytes"]
    state["verification_git"] = git_publish({PREFIX + "/VERIFICATION.json": (HERE / "VERIFICATION.json").read_bytes()},
                                            "Record full archive readback verification before local cleanup")
    save(STATE, state)
    state["verification_asset"] = upload_asset(release["id"], HERE / "VERIFICATION.json")
    release = api("PATCH", API + f"/releases/{release['id']}", {"tag_name": TAG, "target_commitish": state["final_git"]["commit"], "draft": False, "make_latest": "false"})
    assert not release["draft"] and release["html_url"] == RELEASE_URL and release["tag_name"] == TAG
    tag = api("GET", API + "/git/ref/tags/" + TAG)
    assert tag["object"]["sha"] == state["final_git"]["commit"]
    assert api("GET", API)["private"]
    state["status"] = "VERIFIED_PUBLISHED_READY_FOR_SCOPED_CLEANUP"
    state["report_sha256"] = digest(report_bytes)
    state["report_bytes"] = len(report_bytes)
    save(STATE, state)
    print(json.dumps({"status": state["status"], "release_url": state["release_url"],
                      "final_commit": state["final_git"]["commit"],
                      "receipt_commit": state["verification_git"]["commit"],
                      "report_sha256": state["report_sha256"], "report_bytes": len(report_bytes),
                      "snapshot_files": state["archived_files"], "release_assets": len(receipt["assets"]) + 1}), flush=True)


def receipt():
    state = json.loads(STATE.read_text(encoding="utf8"))
    assert state["status"] == "VERIFIED_PUBLISHED_READY_FOR_SCOPED_CLEANUP"
    cleanup = json.loads((HERE / "CLEANUP.json").read_text(encoding="utf8"))
    assert cleanup["status"] == "CLEANED_SCOPED_FILES_AND_RETAINED_DELIVERABLES_VERIFIED"
    for item in cleanup["retained"]:
        current = SOURCE / item["name"]
        if item["name"] == "README.md":
            item["sha256"] = digest(current.read_bytes())
            item["bytes"] = current.stat().st_size
            cleanup["retained_index_rewritten_after_cleanup"] = True
        else:
            assert digest(current.read_bytes()) == item["sha256"]
    save(HERE / "CLEANUP.json", cleanup)
    state["cleanup_git"] = git_publish({PREFIX + "/CLEANUP.json": (HERE / "CLEANUP.json").read_bytes(),
                                       PREFIX + "/archive_control/archive_final.py": Path(__file__).read_bytes(),
                                       PREFIX + "/archive_control/cleanup_local.ps1": (HERE / "cleanup_local.ps1").read_bytes(),
                                       PREFIX + "/LOCAL_INDEX.md": (SOURCE / "README.md").read_bytes()},
                                      "Record verified local PhysGaussian archive cleanup")
    state["cleanup_asset"] = upload_asset(state["release_id"], HERE / "CLEANUP.json")
    state["status"] = "ARCHIVED_VERIFIED_AND_LOCAL_CLEANUP_COMPLETE"
    save(STATE, state)
    print(json.dumps({"status": state["status"], "cleanup_commit": state["cleanup_git"]["commit"],
                      "release_url": state["release_url"], "cleanup": cleanup}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("phase", choices=["preflight", "finalize", "publish", "receipt"])
    phase = args.parse_args().phase
    {"preflight": preflight, "finalize": finalize, "publish": publish_verified_archive, "receipt": receipt}[phase]()
