"""Scope-limited archive update/readback. Never deletes local files or operates AutoDL."""
from pathlib import Path
import base64
import concurrent.futures
import datetime
import hashlib
import json
import re
import subprocess
import zipfile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
GH = 'D:/Tools/GitHubCLI/bin/gh.exe'
REPO = 'Epigone-of-Hestia/embodied-rl-reproductions'
SOURCE_PREFIX = 'skills/cloud-gpu-reproduction/'
SHARE_PREFIX = 'skills/_sharing/cloud-gpu-reproduction/20261102/'
AUTHOR_PREFIX = 'skills/_authoring/cloud-gpu-reproduction/20261102/'
VERIFY_PATH = 'skills/_verification/cloud-gpu-reproduction_20261102.json'
OUTPUT = ROOT / 'ARCHIVE_AND_CLEANUP_20261102.json'

def api(path, data=None, method=None):
    args = [GH, 'api', f'repos/{REPO}/{path}'.rstrip('/')]
    raw = None
    if data is not None:
        args += ['--method', method or 'POST', '--input', '-']
        raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
    proc = subprocess.run(args, input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    if proc.returncode:
        raise RuntimeError(f'GitHub request failed: {path}; no automatic mutation retry')
    return json.loads(proc.stdout)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def blob_sha(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def tree(commit):
    result = api(f'git/trees/{commit}?recursive=1')
    assert not result.get('truncated')
    return {x['path']: x for x in result['tree'] if x['type'] == 'blob'}

def publish(parent, entries, message):
    base = api('git/commits/' + parent)['tree']['sha']
    new_tree = api('git/trees', {'base_tree': base, 'tree': entries})['sha']
    commit = api('git/commits', {'message': message, 'tree': new_tree, 'parents': [parent]})['sha']
    if api('git/ref/heads/main')['object']['sha'] != parent:
        raise RuntimeError('Concurrent branch update: stop; commit not attached, no force')
    api('git/refs/heads/main', {'sha': commit, 'force': False}, 'PATCH')
    return commit

def read_all(commit, contents, before):
    remote = tree(commit)
    for path, entry in before.items():
        if path not in contents:
            assert remote[path]['sha'] == entry['sha'], f'Unrelated change: {path}'
    assert set(remote) - set(before) == set(contents) - set(before)
    def read(path):
        row = remote[path]
        assert row['sha'] == blob_sha(contents[path])
        data = base64.b64decode(api('git/blobs/' + row['sha'])['content'])
        assert data == contents[path], f'Readback differs: {path}'
        return path
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        checked = list(pool.map(read, contents))
    return checked

def main():
    assert api('')['private'] is True
    installed = Path('C:/Users/Aroma/.codex/skills/cloud-gpu-reproduction')
    source = ROOT / 'cloud-gpu-reproduction'
    share = ROOT / 'AutoDL_skill分享_20261102'
    packages = [(source, SOURCE_PREFIX, 8), (share, SHARE_PREFIX, 12), (BASE, AUTHOR_PREFIX, 7)]
    contents = {}
    rows = []
    for folder, prefix, count in packages:
        paths = sorted(p for p in folder.rglob('*') if p.is_file())
        assert len(paths) == count, (str(folder), len(paths))
        for p in paths:
            rel = p.relative_to(folder).as_posix()
            assert not p.is_symlink()
            data = p.read_bytes()
            if folder == source:
                assert data == (installed / rel).read_bytes(), 'Installed source mismatch'
            if p.suffix != '.zip':
                text = data.decode('utf-8')
                assert not re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', text), str(p)
            remote = prefix + rel
            contents[remote] = data
            rows.append({'local_path': p.relative_to(ROOT).as_posix(), 'remote_path': remote,
                         'bytes': len(data), 'sha256': sha(data), 'git_blob': blob_sha(data)})
    manifest = json.loads((share / 'MANIFEST.json').read_text(encoding='utf-8'))
    assert manifest['version'] == '2026-11-02-sharing-v1.0.2'
    with zipfile.ZipFile(share / 'AutoDL管理skill_教程与安装包_20261102.zip') as z:
        assert z.testzip() is None and len(z.namelist()) == 10
        for item in manifest['files']:
            data = (share / 'cloud-gpu-reproduction' / item['path']).read_bytes()
            assert sha(data) == item['sha256']
            assert z.read('cloud-gpu-reproduction/' + item['path']) == data
        for name in ['AutoDL管理skill_安装与使用教程_AI版.md', 'MANIFEST.json']:
            assert z.read(name) == (share / name).read_bytes()
    original = json.loads((BASE / 'GITHUB_VERIFICATION.json').read_text(encoding='utf-8'))['files']
    parent = api('git/ref/heads/main')['object']['sha']
    before = tree(parent)
    assert {p for p in before if p.startswith(SOURCE_PREFIX)} == set(original)
    for path, prior in original.items():
        assert before[path]['sha'] in [prior['git_blob'], blob_sha(contents[path])], 'Unexpected remote skill edits'
    for path, data in contents.items():
        if path in before and not path.startswith(SOURCE_PREFIX):
            assert before[path]['sha'] == blob_sha(data), 'Archive path already differs'
    entries = []
    for path, data in contents.items():
        if before.get(path, {}).get('sha') == blob_sha(data):
            continue
        row = {'path': path, 'mode': '100644', 'type': 'blob'}
        if path.endswith('.zip'):
            row['sha'] = api('git/blobs', {'content': base64.b64encode(data).decode(), 'encoding': 'base64'})['sha']
            assert row['sha'] == blob_sha(data)
        else:
            row['content'] = data.decode('utf-8')
        entries.append(row)
    print(f'Prepared {len(contents)} files; {len(entries)} additions/updates; no deletions', flush=True)
    commit = publish(parent, entries, 'Update AutoDL skill conversation ownership and archive portable v1.0.2') if entries else parent
    print('Content commit ' + commit + '; reading all archived files back', flush=True)
    checked = read_all(commit, contents, before)
    receipt = {'status': 'ALL_ARCHIVE_FILES_VERIFIED', 'repository': REPO, 'parent_commit': parent,
               'content_commit': commit, 'verified_files': len(checked), 'files': rows,
               'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'scope': 'Skill, portable tutorial/install ZIP and authoring sources only. No AutoDL instance operations.',
               'cleanup': {'status': 'not_started'}}
    evidence = (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    now = tree(commit)
    assert VERIFY_PATH not in now, 'Do not overwrite prior verification'
    verify_commit = publish(commit, [{'path': VERIFY_PATH, 'mode': '100644', 'type': 'blob', 'content': evidence.decode()}],
                            'Record full readback verification of AutoDL skill v1.0.2 archive')
    read_all(verify_commit, {VERIFY_PATH: evidence}, now)
    receipt.update({'verification_commit': verify_commit, 'verification_path': VERIFY_PATH})
    OUTPUT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': receipt['status'], 'files': len(checked), 'content_commit': commit,
                      'verification_commit': verify_commit, 'local_receipt': str(OUTPUT)}, ensure_ascii=False), flush=True)

if __name__ == '__main__':
    main()
