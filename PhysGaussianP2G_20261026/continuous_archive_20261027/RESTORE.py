"""Download all parts/metadata first, then restore to a new empty directory."""
import argparse,hashlib,json,tarfile,gzip,io,os
from pathlib import Path,PurePosixPath
class Parts(io.RawIOBase):
    def __init__(self,folder,parts):self.folder=folder;self.parts=iter(parts);self.f=None
    def readable(self):return True
    def read(self,n=-1):
        if n<0:raise RuntimeError('unbounded read refused')
        chunks=[];left=n
        while left:
            if self.f is None:
                try:self.f=(self.folder/next(self.parts)['name']).open('rb')
                except StopIteration:break
            chunk=self.f.read(left)
            if chunk:chunks.append(chunk);left-=len(chunk)
            else:self.f.close();self.f=None
        return b''.join(chunks)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--archive',type=Path,required=True);ap.add_argument('--target',type=Path,required=True);a=ap.parse_args()
    folder=a.archive.resolve();target=a.target.resolve()
    if target.exists():raise RuntimeError('target must not already exist')
    info=json.loads((folder/'PARTS.json').read_text());manifest_raw=(folder/'MANIFEST.json').read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest()!=info['manifest_sha256']:raise RuntimeError('manifest hash mismatch')
    for part in info['parts']:
        if Path(part['name']).name!=part['name']:raise RuntimeError('unsafe part name')
        p=folder/part['name'];h=hashlib.sha256();size=0
        with p.open('rb') as f:
            for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b);size+=len(b)
        if size!=part['bytes'] or h.hexdigest()!=part['sha256']:raise RuntimeError('part hash mismatch')
    expected={e['path']:e for e in json.loads(manifest_raw)['entries']};seen=set();target.mkdir(parents=True)
    stream=Parts(folder,info['parts'])
    with gzip.GzipFile(fileobj=stream,mode='rb') as gz:
        with tarfile.open(fileobj=gz,mode='r|') as tar:
            for m in tar:
                pure=PurePosixPath(m.name)
                if pure.is_absolute() or '..' in pure.parts or '\\' in m.name or ':' in m.name:raise RuntimeError('unsafe member path')
                if m.name not in expected or m.name in seen:raise RuntimeError('unexpected or duplicate member')
                e=expected[m.name]
                if not m.isfile() or e['type']!='file' or m.size!=e['bytes']:raise RuntimeError('only declared regular files allowed')
                dest=target/Path(*pure.parts)
                if target not in dest.resolve().parents:raise RuntimeError('path escaped destination')
                dest.parent.mkdir(parents=True,exist_ok=True);h=hashlib.sha256();size=0
                with tar.extractfile(m) as src,dest.open('xb') as dst:
                    for b in iter(lambda:src.read(4*1024*1024),b''):dst.write(b);h.update(b);size+=len(b)
                if size!=e['bytes'] or h.hexdigest()!=e['sha256']:raise RuntimeError('file checksum mismatch')
                os.chmod(dest,e['mode']&0o777);seen.add(m.name)
        while gz.read(4*1024*1024):pass
    if seen!=set(expected):raise RuntimeError('missing files')
    print(json.dumps({'status':'VERIFIED_RESTORED','files':len(seen),'target':str(target)}))
if __name__=='__main__':main()
