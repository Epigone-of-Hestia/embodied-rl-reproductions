"""Fetch only pinned MIT floating point RTL, verify all downloaded contents."""
from pathlib import Path
import subprocess, json, base64, hashlib
ROOT = Path(__file__).resolve().parents[1]
SHA = 'c45d5e0a9f1b7e945e2be6770dbc1203825a05c4'
names = ['adder/adder.v','multiplier/multiplier.v','float_to_int/float_to_int.v','int_to_float/int_to_float.v','COPYING.txt']
rows = []
for name in names:
    raw = subprocess.check_output(['D:/Tools/GitHubCLI/bin/gh.exe','api',f'repos/dawsonjon/fpu/contents/{name}?ref={SHA}'])
    obj = json.loads(raw)
    data = base64.b64decode(obj['content'])
    assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest() == obj['sha']
    (ROOT/'vendor'/Path(name).name).write_bytes(data)
    rows.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),git_blob=obj['sha']))
(ROOT/'vendor/SOURCE.json').write_text(json.dumps(dict(repo='https://github.com/dawsonjon/fpu',commit=SHA,license='MIT',files=rows),indent=2)+'\n')
print('VERIFIED_PINNED_VENDOR',len(rows))
