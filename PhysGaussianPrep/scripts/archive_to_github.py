"""Publish a scoped local Git commit using gh's verified HTTPS transport.

Use only after reviewing and committing PhysGaussianPrep changes. Never force.
Credentials stay in the existing gh credential store, not in Python or JSON.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REPO = 'Epigone-of-Hestia/embodied-rl-reproductions'
PREFIX = 'PhysGaussianPrep/'


def git(*args):
    return subprocess.check_output(['git', '-c', 'core.quotepath=false', '-C', str(ROOT), *args], timeout=60)


def api(endpoint, body=None, method=None):
    command = ['gh', 'api', 'repos/' + REPO + ('/' + endpoint if endpoint else '')]
    data = None
    if body is not None:
        command += ['--method', method or 'POST', '--input', '-']
        data = json.dumps(body).encode()
    return json.loads(subprocess.check_output(command, input=data, timeout=60))


def main():
    head = git('rev-parse', 'HEAD').decode().strip()
    parent = git('rev-parse', 'HEAD^').decode().strip()
    branch = api('git/ref/heads/main')['object']['sha']
    if branch not in {head, parent}:
        raise RuntimeError('Remote main changed; no force or overwrite allowed')
    if not api('')['private']:
        raise RuntimeError('Expected existing private archive repository')
    changed = git('diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').decode().splitlines()
    if not changed or any(not p.startswith(PREFIX) for p in changed):
        raise RuntimeError('Commit must contain only PhysGaussianPrep changes')
    inventory = git('ls-tree', '-r', head, '--', PREFIX).decode().splitlines()
    contents, modes, hashes = {}, {}, {}
    for line in inventory:
        attributes, path = line.split('\t', 1)
        mode, kind, blob_sha = attributes.split()
        if kind != 'blob' or mode != '100644':
            raise RuntimeError('Only regular archive files supported')
        raw = git('show', head + ':' + path)
        suffix = Path(path).suffix.lower()
        if suffix in {'.pdf', '.zip', '.pth', '.pt', '.bin', '.pem', '.key', '.so', '.whl'}:
            raise RuntimeError('Prohibited archive asset: ' + path)
        if suffix == '.png':
            if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                raise RuntimeError('Invalid PNG')
        else:
            text = raw.decode('utf-8')
            if re.search(r'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)', text):
                raise RuntimeError('Potential secret in ' + path)
        contents[path], modes[path], hashes[path] = raw, mode, blob_sha
    manifest = json.loads(contents[PREFIX + 'manifest.json'])
    expected_paths = {PREFIX + p for p in manifest['files']} | {PREFIX + 'manifest.json'}
    if set(contents) != expected_paths:
        raise RuntimeError('Git inventory differs from manifest')
    for relative, expected in manifest['files'].items():
        raw = contents[PREFIX + relative]
        if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
            raise RuntimeError('Staged bytes differ from manifest')
    if branch != head:
        entries = []
        for path in changed:
            if path not in contents:
                raise RuntimeError('Archive deletion is not permitted')
            entry = {'path': path, 'mode': modes[path], 'type': 'blob'}
            raw = contents[path]
            if Path(path).suffix.lower() == '.png' or len(raw) > 1024 * 1024:
                result = api('git/blobs', {'content': base64.b64encode(raw).decode(), 'encoding': 'base64'})
                if result['sha'] != hashes[path]:
                    raise RuntimeError('Binary blob mismatch')
                entry['sha'] = result['sha']
            else:
                entry['content'] = raw.decode('utf-8')
            entries.append(entry)
        base_tree = api('git/commits/' + parent)['tree']['sha']
        tree = api('git/trees', {'base_tree': base_tree, 'tree': entries})
        if tree['sha'] != git('rev-parse', 'HEAD^{tree}').decode().strip():
            raise RuntimeError('Remote/local tree mismatch')
        def identity(prefix):
            values = git('show', '-s', '--format=%' + prefix + 'n%n%' + prefix + 'e%n%' + prefix + 'I', head).decode().rstrip('\n').split('\n')
            return dict(zip(['name', 'email', 'date'], values))
        message = git('cat-file', 'commit', head).split(b'\n\n', 1)[1].decode()
        commit = api('git/commits', {'message': message, 'tree': tree['sha'], 'parents': [parent],
                                    'author': identity('a'), 'committer': identity('c')})
        if commit['sha'] != head:
            raise RuntimeError('Commit mismatch; branch not updated')
        api('git/refs/heads/main', {'sha': head, 'force': False}, 'PATCH')
    if api('git/ref/heads/main')['object']['sha'] != head:
        raise RuntimeError('Remote ref verification failed')
    canonical_tree = api('git/commits/' + head)['tree']['sha']
    if canonical_tree != git('rev-parse', 'HEAD^{tree}').decode().strip():
        raise RuntimeError('Canonical remote/local tree mismatch')
    print('Published matching commit and canonical tree:', head, canonical_tree, flush=True)
    remote_tree = api('git/trees/' + head + '?recursive=1')
    if remote_tree.get('truncated'):
        raise RuntimeError('Truncated remote tree')
    files = {x['path']: x for x in remote_tree['tree'] if x['path'].startswith(PREFIX) and x['type'] == 'blob'}
    if set(files) != expected_paths:
        raise RuntimeError('Remote inventory mismatch')
    verified = {}
    destination = ROOT / 'PhysGaussianPrep/runtime/remote_receipt.json'
    prior = json.loads(destination.read_text()) if destination.exists() else {}
    if prior.get('repository') != REPO or prior.get('commit') != parent or prior.get('status') != 'VERIFIED_REMOTE_COMMIT_TREE_AND_ALL_BLOBS':
        prior = {}
    reused = 0
    missing = []
    for path, entry in files.items():
        previous = prior.get('files', {}).get(path, {})
        if previous.get('git_blob') == entry['sha'] and previous.get('sha256') == hashlib.sha256(contents[path]).hexdigest():
            raw = contents[path]
            reused += 1
        else:
            missing.append((path, entry))
            continue
        if raw != contents[path]:
            raise RuntimeError('Remote content mismatch: ' + path)
        verified[path] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'git_blob': entry['sha']}
    def read_verified(item):
        path, entry = item
        blob = api('git/blobs/' + entry['sha'])
        raw = base64.b64decode(blob['content'])
        if raw != contents[path]:
            raise RuntimeError('Remote content mismatch: ' + path)
        return path, {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'git_blob': entry['sha']}
    # Independent read-backs only; all files still receive identical byte checks.
    with ThreadPoolExecutor(max_workers=4) as pool:
        verified.update(pool.map(read_verified, missing))
    report = {'status': 'VERIFIED_REMOTE_COMMIT_TREE_AND_ALL_BLOBS', 'repository': REPO, 'private': True,
              'commit': head, 'tree': canonical_tree, 'transport': 'Git Data API via authenticated gh',
              'files': verified, 'reused_verified_immutable_blobs': reused,
              'newly_downloaded_verified_blobs': len(verified) - reused, 'local_cleanup': 'NOT_YET_DONE'}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'files'}, indent=2))
    print('Verified remote files:', len(verified))


if __name__ == '__main__':
    main()
