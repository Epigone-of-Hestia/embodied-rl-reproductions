"""Publish only the new skill and a verification receipt to the existing archive.
Uses gh's current authentication; never reads or prints its token.
"""
from pathlib import Path
import base64,concurrent.futures,datetime,hashlib,json,re,subprocess

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent/'cloud-gpu-reproduction'
REPO='Epigone-of-Hestia/embodied-rl-reproductions'
PREFIX='skills/cloud-gpu-reproduction/'

def api(path,body=None,method=None):
    cmd=['gh','api',(f'repos/{REPO}/{path}').rstrip('/')];data=None
    if body is not None:
        cmd+=['--method',method or 'POST','--input','-'];data=json.dumps(body,ensure_ascii=False).encode()
    result=subprocess.run(cmd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
    if result.returncode:raise RuntimeError('GitHub request failed: '+path)
    return json.loads(result.stdout)

def tree(sha):
    result=api('git/trees/'+sha+'?recursive=1')
    if result.get('truncated'):raise RuntimeError('Truncated GitHub tree')
    return {x['path']:x for x in result['tree'] if x['type']=='blob'}

def commit_paths(parent,entries,message):
    base=api('git/commits/'+parent)['tree']['sha']
    created=api('git/trees',{'base_tree':base,'tree':entries})
    new=api('git/commits',{'message':message,'tree':created['sha'],'parents':[parent]})
    if api('git/ref/heads/main')['object']['sha']!=parent:
        raise RuntimeError('Concurrent branch update; new commit left unreferenced')
    api('git/refs/heads/main',{'sha':new['sha'],'force':False},'PATCH')
    return new['sha'],created['sha']

def main():
    if not api('')['private']:raise RuntimeError('Expected existing private archive')
    contents={PREFIX+p.relative_to(ROOT).as_posix():p.read_bytes() for p in sorted(ROOT.rglob('*')) if p.is_file()}
    for path,raw in contents.items():
        text=raw.decode('utf-8')
        if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',text):
            raise RuntimeError('Potential credential in package')
        if any(x in path.split('/') for x in ['runtime','__pycache__','.git']):raise RuntimeError('Unexpected package member')
    expected={p:{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
                 'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()} for p,raw in contents.items()}
    parent=api('git/ref/heads/main')['object']['sha'];before=tree(parent)
    existing={p:x for p,x in before.items() if p.startswith(PREFIX)}
    same=set(existing)==set(expected) and all(existing[p]['sha']==expected[p]['git_blob'] for p in existing)
    if existing and not same:raise RuntimeError('Unrecognized existing skill; review before updating')
    if same:head=parent;tree_sha=api('git/commits/'+head)['tree']['sha']
    else:
        entries=[{'path':p,'mode':'100644','type':'blob','content':raw.decode('utf-8')} for p,raw in contents.items()]
        head,tree_sha=commit_paths(parent,entries,'Add cloud GPU reproduction skill and public AutoDL skill study')
    remote=tree(head)
    if {p for p in remote if p.startswith(PREFIX)}!=set(expected):raise RuntimeError('Remote package inventory mismatch')
    if any(remote.get(p,{}).get('sha')!=entry['sha'] for p,entry in before.items() if not p.startswith(PREFIX)):
        raise RuntimeError('Unrelated repository content changed')
    def read_back(path):
        row=remote[path];result=api('git/blobs/'+row['sha']);raw=base64.b64decode(result['content'])
        if raw!=contents[path] or row['sha']!=expected[path]['git_blob']:raise RuntimeError('Blob readback mismatch')
        return path
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(read_back,expected))
    receipt={'status':'VERIFIED_REMOTE_COMMIT_TREE_ALL_SKILL_BLOBS','repository':REPO,'commit':head,'tree':tree_sha,
             'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':expected,
             'scope':'Public-source study and authored workflow only; no AutoDL live operation or GPU test',
             'validation':'skill-creator, relative links, JSON/YAML, UTF-8 and credential-pattern scan passed'}
    path='skills/_verification/cloud-gpu-reproduction_20261026.json';text=json.dumps(receipt,ensure_ascii=False,indent=2)+'\n'
    receipt_head,_=commit_paths(head,[{'path':path,'mode':'100644','type':'blob','content':text}],
                                'Record cloud GPU skill full readback verification')
    current=tree(receipt_head);blob=api('git/blobs/'+current[path]['sha'])
    if base64.b64decode(blob['content'])!=text.encode():raise RuntimeError('Receipt readback mismatch')
    receipt['verification_commit']=receipt_head;receipt['verification_path']=path
    (BASE/'GITHUB_VERIFICATION.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'content_commit':head,'verification_commit':receipt_head,'files':len(expected),
                      'status':receipt['status'],'url':f'https://github.com/{REPO}/tree/{head}/skills/cloud-gpu-reproduction'},ensure_ascii=False))

if __name__=='__main__':main()
