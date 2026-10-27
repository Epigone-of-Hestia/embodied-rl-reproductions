"""Stream GitHub parts through workstation RAM only; raw bytes never saved."""
from pathlib import Path
import concurrent.futures,hashlib,json,time,subprocess,urllib.request,urllib.error,urllib.parse,threading
import archive_publish as archive
OUT=archive.OUT;proofdir=OUT/'remote_part_proofs';proofdir.mkdir(exist_ok=True)
metadata='2d9c642e43feb696c6d94e0c9b27e262e693a95f'
record=archive.api('contents/'+archive.PREFIX+'archive/PARTS.json?ref='+metadata)
import base64
parts=json.loads(base64.b64decode(archive.api('git/blobs/'+record['sha'])['content']))['parts']
assets={a['name']:a for a in archive.api(f'releases/{archive.RELEASE}/assets?per_page=100')}
secret=subprocess.check_output(['gh','auth','token'],stderr=subprocess.DEVNULL,timeout=15).decode().strip()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def download(asset):
    request=urllib.request.Request(f'https://api.github.com/repos/{archive.REPO}/releases/assets/{asset["id"]}?download=1&nonce={time.time_ns()}',headers={'Authorization':'Bearer '+secret,'Accept':'application/octet-stream','User-Agent':'PhysGaussian-readback'})
    try:return urllib.request.build_opener(NoRedirect).open(request,timeout=45)
    except urllib.error.HTTPError as redirect:
        if redirect.code not in [301,302,303,307,308]:raise
        location=redirect.headers.get('Location','');redirect.close();host=urllib.parse.urlparse(location).hostname or ''
        if not(host.endswith('.githubusercontent.com') or host.endswith('.github.com')):raise RuntimeError('unexpected redirect domain')
        return urllib.request.urlopen(location,timeout=60)
def verify(part):
    asset=assets[part['name']];dest=proofdir/(part['name']+'.json')
    if asset['size']!=part['bytes'] or asset['digest']!='sha256:'+part['sha256']:raise RuntimeError('metadata identity mismatch')
    if dest.exists():
        d=json.loads(dest.read_text())
        if d['sha256']==part['sha256'] and d['asset_id']==asset['id']:return d
        raise RuntimeError('conflicting existing proof')
    for attempt in range(3):
        count=0;h=hashlib.sha256();start=time.monotonic();next_mark=256*1024*1024
        try:
            proc=subprocess.Popen(['gh','api',f'repos/{archive.REPO}/releases/assets/{asset["id"]}?download=1&nonce={time.time_ns()}','-H','Accept: application/octet-stream'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            watchdog=threading.Timer(600,proc.kill);watchdog.start()
            print('RAM_STREAM_STARTED',part['name'],flush=True)
            try:
                for block in iter(lambda:proc.stdout.read(1024*1024),b''):
                    h.update(block);count+=len(block)
                    if count>=next_mark:
                        print('RAM_STREAM',part['name'],count,flush=True);next_mark+=256*1024*1024
                if proc.wait():raise RuntimeError('bounded gh asset stream failed')
            finally:
                watchdog.cancel()
                if proc.poll() is None:proc.kill()
                proc.stdout.close();proc.wait()
            if count!=part['bytes'] or h.hexdigest()!=part['sha256']:raise RuntimeError('readback content mismatch')
            proof={**part,'asset_id':asset['id'],'verified':True,'verification_location':'control workstation bounded RAM streaming; no raw payload file created',
                   'seconds':time.monotonic()-start,'finished_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
            dest.write_text(json.dumps(proof,indent=2),encoding='utf-8');print('REMOTE_PART_OK',part['name'],flush=True);return proof
        except Exception as error:
            print('RETRY',part['name'],attempt+1,type(error).__name__,flush=True)
            if attempt==2:raise RuntimeError('bounded remote part verification failed '+part['name']) from None
            time.sleep(2)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:proofs=list(pool.map(verify,parts))
archive.write('REMOTE_PARTS_VERIFICATION.json',{'status':'VERIFIED_EVERY_REMOTE_PART_FULL_READBACK','parts':proofs,'metadata_commit':metadata,'payload_written_to_workstation_disk':False,'compressed_bytes':sum(p['bytes'] for p in parts)})
print('ALL_REMOTE_PARTS_RAM_READBACK_VERIFIED',flush=True)
