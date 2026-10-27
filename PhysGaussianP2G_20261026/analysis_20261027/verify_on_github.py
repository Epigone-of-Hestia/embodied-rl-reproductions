"""Manual authorized GitHub-hosted full archive verification, bounded 15 min."""
import base64,hashlib,json,os
from pathlib import Path
import preservation_engine_20261015 as e
RELEASE_ID=424506868;TAG='physgaussian-p2g-tests-20261026';COMMIT='2d9c642e43feb696c6d94e0c9b27e262e693a95f'
e.META_PATH='PhysGaussianP2G_20261026/archive';e.TAG=TAG
def main():
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('GITHUB_REPOSITORY')!=e.REPO:raise RuntimeError('intended GitHub runner only')
    gh=e.GitHub(os.environ['GH_TOKEN'])
    if not gh.api('GET','/repos/'+e.REPO)['private']:raise RuntimeError('private repository required')
    release=gh.api('GET','/repos/'+e.REPO+'/releases/'+str(RELEASE_ID))
    if not release['draft'] or release['tag_name']!=TAG:raise RuntimeError('expected unpublished current draft')
    work=Path(os.environ['RUNNER_TEMP'])/'p2g-verification';work.mkdir(exist_ok=False)
    assets=gh.assets(RELEASE_ID);by_name={x['name']:x for x in assets};metadata=[]
    for name in ['MANIFEST.json','PARTS.json','SHA256SUMS','RESTORE.py','README.md','backup_new_round.py','preservation_engine_20261015.py']:
        with gh.download(by_name[name]) as response:data=response.content
        record=gh.api('GET','/repos/'+e.REPO+'/contents/'+e.META_PATH+'/'+name+'?ref='+COMMIT)
        blob=gh.api('GET','/repos/'+e.REPO+'/git/blobs/'+record['sha'])
        if data!=base64.b64decode(blob['content']):raise RuntimeError('immutable metadata mismatch '+name)
        (work/name).write_bytes(data);metadata.append({'name':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'asset_id':by_name[name]['id']})
    proof=e.verify_payload(gh,work,assets)
    receipt={'status':'VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST','release_id':RELEASE_ID,'tag':TAG,'metadata_commit':COMMIT,
      'verification':proof,'metadata_assets':metadata,'verification_location':'GitHub-hosted standard ubuntu-24.04 runner',
      'actions_run_url':'https://github.com/'+e.REPO+'/actions/runs/'+os.environ['GITHUB_RUN_ID'],
      'timeout_minutes':15,'payload_on_control_workstation':False,'original_cloud_data_deleted':False,'new_GPU_runs':0}
    raw=e.dump(work/'VERIFICATION.json',receipt);asset=gh.upload(release,work/'VERIFICATION.json')
    with gh.download(asset) as response:
        if response.content!=raw:raise RuntimeError('receipt readback mismatch')
    commit=gh.metadata_commit({'VERIFICATION.json':raw},'Record authorized hosted full verification of P2G raw archive')
    print(json.dumps({'status':'VERIFIED','receipt_commit':commit,'files':proof['file_entries_verified']}),flush=True)
if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'status':'FAILED','type':type(error).__name__}),flush=True);raise SystemExit(1)
