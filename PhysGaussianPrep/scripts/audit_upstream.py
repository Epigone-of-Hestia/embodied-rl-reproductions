"""Download small pinned reference files through authenticated gh; no tokens saved."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def api(endpoint):
    return json.loads(subprocess.check_output(['gh', 'api', endpoint], text=True, encoding='utf-8'))


def main():
    lock = json.loads((ROOT / 'config/source_lock.json').read_text())
    sha = lock['commit']
    paths = ['README.md', 'requirements.txt', 'gs_simulation.py', 'download_sample_model.sh',
             'config/ficus_config.json', 'mpm_solver_warp/mpm_solver_warp.py']
    target = ROOT / 'runtime/upstream-reference'
    target.mkdir(parents=True, exist_ok=True)
    report = {'commit': sha, 'files': {}, 'scope': 'Pinned small-file source audit; no full clone, no model download, no GPU run'}
    for relative in paths:
        item = api(f'repos/XPandora/PhysGaussian/contents/{relative}?ref={sha}')
        data = base64.b64decode(item['content'])
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
        if blob != item['sha']:
            raise RuntimeError('Git blob verification failed')
        report['files'][relative] = {'git_blob': blob, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    download = (target / 'download_sample_model.sh').read_text()
    if ('gdown ' + lock['model']['google_drive_id'] + ' ') not in download:
        raise RuntimeError('Model ID disagrees with pinned official download script')
    gs = (target / 'gs_simulation.py').read_text()
    mpm = (target / 'mpm_solver_warp/mpm_solver_warp.py').read_text()
    if 'mpm_solver.p2g2p(' not in gs or 'def p2g2p(' not in mpm or 'device_memory_GB=8.0' not in gs:
        raise RuntimeError('Pinned entry points changed')
    # Check every required gitlink against its actual parent, not a guessed commit.
    parents = [
        ('XPandora/PhysGaussian', sha, 'gaussian-splatting', 'gaussian-splatting'),
        ('graphdeco-inria/gaussian-splatting', lock['submodules']['gaussian-splatting'], 'submodules/diff-gaussian-rasterization', 'gaussian-splatting/submodules/diff-gaussian-rasterization'),
        ('graphdeco-inria/gaussian-splatting', lock['submodules']['gaussian-splatting'], 'submodules/simple-knn', 'gaussian-splatting/submodules/simple-knn'),
        ('graphdeco-inria/diff-gaussian-rasterization', lock['submodules']['gaussian-splatting/submodules/diff-gaussian-rasterization'], 'third_party/glm', 'gaussian-splatting/submodules/diff-gaussian-rasterization/third_party/glm')]
    for repo, revision, child, lock_key in parents:
        tree = api(f'repos/{repo}/git/trees/{revision}?recursive=1')
        if tree.get('truncated'):
            raise RuntimeError('Truncated API tree')
        entry = next(x for x in tree['tree'] if x['path'] == child)
        if entry['type'] != 'commit' or entry['sha'] != lock['submodules'][lock_key]:
            raise RuntimeError(f'Wrong gitlink: {lock_key}')
    report['gitlinks_verified'] = True
    report['model_id_verified'] = True
    report['status'] = 'PASS_SOURCE_AUDIT_ONLY'
    (ROOT / 'results').mkdir(exist_ok=True)
    (ROOT / 'results/upstream_audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

