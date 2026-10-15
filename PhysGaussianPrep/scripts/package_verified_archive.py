"""Create and independently read back a manifest-exact recovery ZIP.

Requires the existing verified GitHub receipt. Never deletes local/cloud files.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--kit',type=Path,required=True)
    p.add_argument('--remote-receipt',type=Path,required=True)
    p.add_argument('--destination',type=Path,required=True)
    p.add_argument('--receipt',type=Path,required=True)
    a=p.parse_args()
    kit=a.kit.resolve();dest=a.destination.resolve()
    if dest.exists() or kit==dest or kit in dest.parents:raise RuntimeError('Unsafe/existing ZIP destination')
    remote=json.loads(a.remote_receipt.read_text(encoding='utf-8'))
    if remote.get('status')!='VERIFIED_REMOTE_COMMIT_TREE_AND_ALL_BLOBS' or not remote.get('private'):
        raise RuntimeError('Verified private remote receipt required')
    manifest=json.loads((kit/'manifest.json').read_text(encoding='utf-8'))
    inventory=dict(manifest['files'])
    raw=(kit/'manifest.json').read_bytes();inventory['manifest.json']={'bytes':len(raw),'sha256':sha(raw)}
    expected={'PhysGaussianPrep/'+rel for rel in inventory}
    if set(remote['files'])!=expected:raise RuntimeError('Remote/manifest inventory mismatch')
    payload={}
    for rel,item in inventory.items():
        original=kit/rel
        file=original.resolve()
        if kit not in file.parents or original.is_symlink():raise RuntimeError('Archive path escape')
        raw=file.read_bytes()
        if len(raw)!=item['bytes'] or sha(raw)!=item['sha256']:raise RuntimeError('Local manifest mismatch '+rel)
        verified=remote['files']['PhysGaussianPrep/'+rel]
        if item['bytes']!=verified['bytes'] or item['sha256']!=verified['sha256']:raise RuntimeError('Remote byte identity mismatch '+rel)
        payload['PhysGaussianPrep/'+rel]=raw
    dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for rel,raw in sorted(payload.items()):z.writestr(rel,raw)
    with zipfile.ZipFile(dest) as z:
        if len(z.namelist())!=len(set(z.namelist())) or set(z.namelist())!=expected:raise RuntimeError('ZIP inventory mismatch')
        for name in sorted(expected):
            if z.read(name)!=payload[name]:raise RuntimeError('ZIP independent read-back mismatch '+name)
    receipt={'status':'VERIFIED_ZIP_ALL_FILES_MATCH_REMOTE_AND_MANIFEST','zip':str(dest),
             'bytes':dest.stat().st_size,'sha256':sha(dest.read_bytes()),'entries':len(expected),
             'remote_repository':remote['repository'],'remote_commit':remote['commit'],'remote_tree':remote['tree'],
             'model_environment_raw_npz_included':False,'local_cleanup':'NOT_YET_DONE','cloud_power_or_cleanup':'NONE'}
    a.receipt.write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
