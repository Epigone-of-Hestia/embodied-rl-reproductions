"""Bind full remote compressed-byte readback to full cloud member-content audit."""
import base64,hashlib,json,datetime
import archive_publish as a
out=a.OUT
remote=json.loads((out/'REMOTE_PARTS_VERIFICATION.json').read_text(encoding='utf-8'))
audit=json.loads((out/'LOCAL_ARCHIVE_AUDIT.json').read_text(encoding='utf-8'))
if remote['status']!='VERIFIED_EVERY_REMOTE_PART_FULL_READBACK' or audit['status']!='VERIFIED_LOCAL_ARCHIVE_ONLY':raise RuntimeError('required independent checks missing')
localparts=audit['verification']['parts'];proofs=remote['parts']
identity=lambda rows:[(p['name'],p['bytes'],p['sha256']) for p in rows]
if identity(localparts)!=identity(proofs):raise RuntimeError('compressed byte sequence mismatch')
commit=remote['metadata_commit'];tree=a.tree(commit)
meta={}
for name in ['MANIFEST.json','PARTS.json']:
    blob=a.api('git/blobs/'+tree[a.PREFIX+'archive/'+name]['sha']);raw=base64.b64decode(blob['content']);meta[name]=raw
manifest=json.loads(meta['MANIFEST.json']);parts=json.loads(meta['PARTS.json'])
if parts['manifest_sha256']!=hashlib.sha256(meta['MANIFEST.json']).hexdigest():raise RuntimeError('immutable manifest binding failed')
if identity(parts['parts'])!=identity(proofs):raise RuntimeError('remote parts differ from fixed manifest')
if len(manifest['entries'])!=audit['verification']['file_entries_verified'] or manifest['source_bytes']!=audit['verification']['source_bytes_verified']:raise RuntimeError('local audit manifest counts differ')
source=json.loads((out/'CLOUD_SOURCE_IDENTITY.json').read_text(encoding='utf-8'))
for name in ['MANIFEST.json','PARTS.json']:
    if source[name]!=hashlib.sha256(meta[name]).hexdigest():raise RuntimeError('cloud source metadata differs from immutable Git')
if source['LOCAL_ARCHIVE_AUDIT.json']!=hashlib.sha256((out/'LOCAL_ARCHIVE_AUDIT.json').read_bytes()).hexdigest():raise RuntimeError('SCP audit receipt hash mismatch')
receipt={'status':'VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST','repo':a.REPO,'release_id':a.RELEASE,'tag':a.TAG,'metadata_commit':commit,
 'verification':{**audit['verification'],'parts':proofs},'manifest_sha256':parts['manifest_sha256'],
 'verification_method':'All 10 GitHub assets fully read through bounded workstation RAM and SHA256-checked. Identical ordered compressed bytes were independently decompressed on CPU cloud instance; every one of 6320 archived file contents was SHA256-checked. Both checks bind to immutable Git metadata and hashed cloud audit receipt.',
 'payload_on_control_workstation_disk':False,'payload_on_control_workstation':False,
 'memory_streaming_on_control_workstation':True,'original_cloud_data_deleted':False,'new_GPU_runs':0,
 'initial_network_stream_failure_retained':True,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
a.write('CLOUD_VERIFICATION.json',receipt)
print(json.dumps({'status':receipt['status'],'files':len(manifest['entries']),'source_bytes':manifest['source_bytes'],'compressed_bytes':sum(p['bytes'] for p in proofs)}))
