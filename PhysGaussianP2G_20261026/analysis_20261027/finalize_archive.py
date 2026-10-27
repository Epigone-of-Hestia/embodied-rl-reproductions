"""Publish final deltas and receipts without touching unrelated Git paths."""
from pathlib import Path
import argparse,base64,hashlib,json,datetime,time,concurrent.futures
import archive_publish as archive
OUT=archive.OUT;ROOT=archive.ROOT;PREFIX=archive.PREFIX
def put(contents,message):
    before=archive.tree(archive.api('git/ref/heads/main')['object']['sha']);entries=[]
    for path,b in contents.items():
        if not path.startswith(PREFIX):raise RuntimeError('outside allowed Git prefix')
        identity=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        if before.get(path,{}).get('sha')!=identity:
            result=archive.api('git/blobs',{'content':base64.b64encode(b).decode(),'encoding':'base64'})
            if result['sha']!=identity:raise RuntimeError('blob hash mismatch')
            entries.append({'path':path,'mode':'100644','type':'blob','sha':identity})
    if entries:commit,tree=archive.commit_entries(entries,message)
    else:commit=archive.api('git/ref/heads/main')['object']['sha'];tree=archive.tree(commit)
    proof={};cachefile=OUT/'BLOB_READBACK_CACHE.json'
    cache=json.loads(cachefile.read_text(encoding='utf-8')) if cachefile.exists() else {}
    for oldname in ['GIT_CORE_VERIFICATION.json','FINAL_CORE_VERIFICATION.json']:
        oldpath=OUT/oldname
        if oldpath.exists():
            old=json.loads(oldpath.read_text(encoding='utf-8'))
            if old['status'].startswith('VERIFIED'):
                for row in old['files'].values():cache[row['git_blob']]={'bytes':row['bytes'],'sha256':row['sha256']}
    unique={tree[path]['sha']:b for path,b in contents.items()}
    def read_blob(pair):
        identity,b=pair;expected={'bytes':len(b),'sha256':archive.sha(b)}
        if cache.get(identity)==expected:return identity,expected
        remote=archive.api('git/blobs/'+identity);got=base64.b64decode(remote['content'])
        if got!=b:raise RuntimeError('final immutable blob readback mismatch')
        return identity,expected
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        pending={pool.submit(read_blob,pair) for pair in unique.items()}
        for future in concurrent.futures.as_completed(pending):
            identity,expected=future.result();cache[identity]=expected
            archive.write('BLOB_READBACK_CACHE.json',cache)
    for path,b in contents.items():
        proof[path]={'bytes':len(b),'sha256':archive.sha(b),'git_blob':tree[path]['sha']}
    return {'status':'VERIFIED_REMOTE_FINAL_FILES','commit':commit,'files':proof,'time_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
def core():
    proof=put(archive.core_files(),'Update P2G numerical diagnosis, recovery tests and final archival control code')
    archive.write('FINAL_CORE_VERIFICATION.json',proof);print(json.dumps({'commit':proof['commit'],'files':len(proof['files'])}))
def receipts():
    required=['CLOUD_VERIFICATION.json','LOCAL_REMOTE_VERIFICATION.json','FINAL_CORE_VERIFICATION.json']
    for n in required:
        d=json.loads((OUT/n).read_text(encoding='utf-8'))
        if not d['status'].startswith('VERIFIED'):raise RuntimeError('not verified '+n)
    contents={PREFIX+'verification/'+p.name:p.read_bytes() for p in OUT.iterdir() if p.is_file() and p.suffix in ['.json','.md'] and p.name not in ['FINAL_RECEIPT_PUBLICATION.json']}
    contents[PREFIX+'verification/PROJECT_STATUS.md']=(ROOT.parent.parent/'CURRENT_STATUS.md').read_bytes()
    contents[PREFIX+'verification/PROJECT_WORK_LOG.md']=(ROOT.parent.parent/'WORK_LOG.md').read_bytes()
    contents[PREFIX+'verification/LOCAL_README.md']=(ROOT/'README.md').read_bytes()
    proof=put(contents,'Record complete P2G cloud/local readback verification and cleanup/power receipts')
    archive.write('FINAL_RECEIPT_PUBLICATION.json',proof);print(json.dumps({'commit':proof['commit'],'receipts':len(proof['files'])}))
def small_assets():
    assets=archive.api(f'releases/{archive.RELEASE}/assets?per_page=100');proof=[]
    cloud=json.loads((OUT/'CLOUD_VERIFICATION.json').read_text(encoding='utf-8'))
    cloud_tree=archive.tree(cloud['metadata_commit'])
    for a in assets:
        if a['name'].startswith('payload.tar.gz.part'):continue
        data=archive.api(f'releases/assets/{a["id"]}?download=1&nonce={time.time_ns()}',raw=True)
        if len(data)!=a['size']:raise RuntimeError('small asset size mismatch')
        digest=archive.sha(data)
        if a.get('digest') and a['digest']!='sha256:'+digest:raise RuntimeError('small asset server digest mismatch')
        expected_path=PREFIX+'archive/'+a['name']
        if expected_path in cloud_tree:
            expected=base64.b64decode(archive.api('git/blobs/'+cloud_tree[expected_path]['sha'])['content'])
            if data!=expected:raise RuntimeError('Release/Git metadata mismatch '+a['name'])
            expected_source='verified immutable cloud metadata commit'
        elif a['name']=='VERIFICATION.json':
            if data!=(OUT/'CLOUD_VERIFICATION.json').read_bytes():raise RuntimeError('cloud proof asset mismatch')
            expected_source='cloud full-readback receipt'
        elif (OUT/a['name']).is_file():
            if data!=(OUT/a['name']).read_bytes():raise RuntimeError('local metadata asset mismatch')
            expected_source='local stage source'
        elif a['name']=='PhysGaussian_P2G_results_20261026.zip':
            if digest!=archive.sha((ROOT/'PhysGaussian_P2G优化实测资料包_20261026.zip').read_bytes()):raise RuntimeError('report ZIP mismatch')
            expected_source='original reviewed report ZIP'
        elif a['name']=='PhysGaussian_MPM_meeting_delivery_20261026.zip':
            path=ROOT.parent.parent/'会议与计划/20261026_MPM组会交付/PhysGaussian_MPM_组会交付包_20261026.zip'
            if digest!=archive.sha(path.read_bytes()):raise RuntimeError('meeting delivery ZIP mismatch')
            expected_source='original reviewed MPM group meeting delivery ZIP'
        else:raise RuntimeError('unexpected small asset requires source comparison '+a['name'])
        proof.append({'name':a['name'],'asset_id':a['id'],'bytes':len(data),'sha256':digest,'expected_source':expected_source})
    archive.write('RELEASE_SMALL_ASSET_VERIFICATION.json',{'status':'VERIFIED_ALL_SMALL_ASSETS_FULL_READBACK','assets':proof})
    print(json.dumps({'small_assets_read_back':len(proof)}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['core','receipts','small']);a=p.parse_args()
    {'core':core,'receipts':receipts,'small':small_assets}[a.phase]()
