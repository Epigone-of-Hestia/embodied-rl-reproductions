"""Build a portable Markdown tutorial and ZIP; no network/cloud/installed-skill mutation."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
SOURCE = ROOT / 'cloud-gpu-reproduction'
OUT = ROOT / 'AutoDL_skill分享_20261102'
NAME = 'AutoDL管理skill_安装与使用教程_AI版.md'

def canonical(text):
    return text.replace('\r\n', '\n').replace('\r', '\n').rstrip() + '\n'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    files = {}
    for p in sorted(SOURCE.rglob('*')):
        if p.is_file():
            rel = p.relative_to(SOURCE).as_posix()
            body = canonical(p.read_text(encoding='utf-8'))
            if rel == 'references/project-evidence.md':
                body = canonical((BASE / '分享版案例_20261102.md').read_text(encoding='utf-8'))
            elif rel == 'references/public-skills.md':
                body = body.replace('本项目只补充', '本skill只补充')
            elif rel == 'SKILL.md':
                body = body.replace('继续PhysGaussian/MPM：[已验证案例]', '参考复现方法：[通用化历史案例]')
            files[rel] = body.encode('utf-8')
    assert len(files) == 8
    banned = ['Epigone-of-Hestia', 'embodied-rl-reproductions', 'C:\\Users\\Aroma', 'D:\\ChatGPT', 'connect.bjb2', 'seetacloud.com']
    for rel, data in files.items():
        text = data.decode('utf-8')
        assert '\ufffd' not in text
        assert not any(x in text for x in banned), rel
        assert not re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY', text), rel
        if rel.endswith('.md'):
            for target in re.findall(r'\]\(([^)]+)\)', text):
                if '://' not in target and not target.startswith('#'):
                    path = (Path(rel).parent / target).as_posix()
                    assert path in files, (rel, path)
    json.loads(files['assets/requirements.template.json'])
    manifest = {'name': 'cloud-gpu-reproduction', 'version': '2026-11-02-sharing-v1.0.2',
                'encoding': 'UTF-8 without BOM; LF; one final newline',
                'files': [{'path': rel, 'bytes': len(data), 'sha256': digest(data)} for rel, data in files.items()]}
    guide = canonical((BASE / '分享教程正文_20261102.md').read_text(encoding='utf-8'))
    blocks = []
    for rel, data in files.items():
        lang = {'md': 'markdown', 'json': 'json', 'yaml': 'yaml'}[rel.rsplit('.', 1)[-1]]
        blocks.append(f'### `{rel}`\n\n<!-- BEGIN_SKILL_FILE {rel} -->\n````{lang}\n{data.decode()}' + f'````\n<!-- END_SKILL_FILE {rel} -->\n')
    guide = guide.replace('<!-- EMBED_SKILL_FILES -->', '\n'.join(blocks))
    guide = guide.replace('<!-- EMBED_MANIFEST -->', '```json\n' + json.dumps(manifest, ensure_ascii=False, indent=2) + '\n```')
    assert not any(x in guide for x in banned)
    OUT.mkdir(exist_ok=True)
    (OUT / NAME).write_bytes(guide.encode('utf-8'))
    # Independent recovery from the sole tutorial, following its documented delimiters.
    recovered = {}
    pattern = r'<!-- BEGIN_SKILL_FILE ([^\n]+) -->\n````[^\n]*\n(.*?)````\n<!-- END_SKILL_FILE \1 -->'
    for rel, body in re.findall(pattern, guide, re.S):
        assert rel not in recovered
        assert '..' not in Path(rel).parts and not Path(rel).is_absolute()
        recovered[rel] = body.encode('utf-8')
    assert recovered == files, 'Tutorial-only reconstruction failed'
    for rel, data in files.items():
        p = OUT / 'cloud-gpu-reproduction' / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (OUT / 'MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    archive = OUT / 'AutoDL管理skill_教程与安装包_20261102.zip'
    members = {NAME: guide.encode('utf-8'), 'MANIFEST.json': (OUT / 'MANIFEST.json').read_bytes()}
    members.update({'cloud-gpu-reproduction/' + rel: data for rel, data in files.items()})
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, data in members.items():
            z.writestr(rel, data)
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist()) == len(members)
        assert len(set(z.namelist())) == len(members)
        assert z.testzip() is None
        assert {n: z.read(n) for n in z.namelist()} == members
    receipt = {'result': 'PASSED', 'checks': ['8 portable skill files', 'tutorial-only full reconstruction',
               'relative references resolved', 'UTF-8, JSON and named private identifiers checked',
               'ZIP 10 members fully read back'],
               'skill_files': manifest['files'],
               'tutorial': {'path': NAME, 'bytes': (OUT / NAME).stat().st_size, 'sha256': digest((OUT / NAME).read_bytes())},
               'zip': {'path': archive.name, 'bytes': archive.stat().st_size, 'sha256': digest(archive.read_bytes())},
               'limits': 'No cloud operations, third-party installation, new skill installation, GitHub publishing or live rental test.'}
    (OUT / 'SHARE_QA.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'result': receipt['result'], 'output': str(OUT), 'tutorial': receipt['tutorial'], 'zip': receipt['zip']}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
