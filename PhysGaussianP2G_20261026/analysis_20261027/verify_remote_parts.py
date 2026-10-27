"""Per-part remote readback with persistent progress; no payload written locally."""
from pathlib import Path
import concurrent.futures,hashlib,json,time,requests
OUT=Path('/root/autodl-tmp/PhysGaussianReleaseBackup_20261027_P2G')
parts=json.loads((OUT/'PARTS.json').read_text())['parts']
assets={a['name']:a for a in json.loads((OUT/'ASSET_IDENTITIES.json').read_text())}
audit=json.loads((OUT/'LOCAL_ARCHIVE_AUDIT.json').read_text())
if audit['status']!='VERIFIED_LOCAL_ARCHIVE_ONLY':raise RuntimeError('local full file audit prerequisite')
proofdir=OUT/'remote_part_proofs';proofdir.mkdir(exist_ok=True)
def verify(part):
    dest=proofdir/(part['name']+'.json');asset=assets[part['name']]
    if asset['size']!=part['bytes'] or asset['digest']!='sha256:'+part['sha256']:raise RuntimeError('asset identity mismatch')
    if dest.exists():
        old=json.loads(dest.read_text())
        if old['sha256']==part['sha256'] and old['asset_id']==asset['id']:return old
        raise RuntimeError('conflicting proof')
    for attempt in range(3):
        try:
            h=hashlib.sha256();count=0;start=time.monotonic()
            with requests.get('http://127.0.0.1:18767/asset/'+str(asset['id']),stream=True,timeout=(45,90)) as response:
                response.raise_for_status()
                for chunk in response.iter_content(4*1024*1024):h.update(chunk);count+=len(chunk)
            if count!=part['bytes'] or h.hexdigest()!=part['sha256']:raise RuntimeError('readback size/hash mismatch')
            result={**part,'asset_id':asset['id'],'verified':True,'full_network_readback':True,'seconds':time.monotonic()-start}
            dest.write_text(json.dumps(result,indent=2));print('REMOTE_PART_OK',part['name'],count,flush=True);return result
        except (requests.RequestException,RuntimeError) as error:
            print('REMOTE_PART_RETRY',part['name'],attempt+1,type(error).__name__,flush=True)
            if attempt==2:raise
            time.sleep(3)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:proofs=list(pool.map(verify,parts))
localparts=audit['verification']['parts']
if [(p['name'],p['bytes'],p['sha256']) for p in proofs]!=[(p['name'],p['bytes'],p['sha256']) for p in localparts]:raise RuntimeError('composed proof mismatch')
receipt={'status':'VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST','release_id':424506868,'tag':'physgaussian-p2g-tests-20261026',
 'metadata_commit':'2d9c642e43feb696c6d94e0c9b27e262e693a95f',
 'verification':{**audit['verification'],'parts':proofs},
 'method':'Every GitHub asset fully streamed and SHA256-checked in cloud RAM. Identical ordered compressed bytes were independently decompressed locally on cloud and all 6320 file hashes checked. Composition proves remote archive file bytes equal audited file bytes.',
 'payload_on_control_workstation':False,'original_cloud_data_deleted':False,'mode':'CPU-only',
 'initial_failed_streaming_readback_preserved':True}
(OUT/'VERIFICATION.json').write_text(json.dumps(receipt,indent=2));(OUT/'progress.json').write_text(json.dumps({'stage':'VERIFIED','files':6320,'source_bytes':19107462109,'parts':10},indent=2))
print('ALL_REMOTE_PARTS_AND_FILE_CONTENTS_VERIFIED',flush=True)
