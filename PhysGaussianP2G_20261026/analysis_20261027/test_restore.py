"""Recovery tests use synthetic bytes only, never real experiment payload."""
from pathlib import Path
import tempfile,tarfile,gzip,io,json,hashlib,subprocess,sys,unittest
HERE=Path(__file__).resolve().parent
class RestoreTest(unittest.TestCase):
    def fixture(self,folder,name='PhysGaussianP2GRuntime/data.bin',duplicate=False):
        payload=b'known synthetic recovery payload\x00\xff';stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode='w') as tar:
            for _ in range(2 if duplicate else 1):
                entry=tarfile.TarInfo(name);entry.size=len(payload);entry.mode=0o644;tar.addfile(entry,io.BytesIO(payload))
        packed=gzip.compress(stream.getvalue(),mtime=0)
        manifest=json.dumps({'entries':[{'path':name,'bytes':len(payload),'type':'file','mode':0o644,'sha256':hashlib.sha256(payload).hexdigest()}]}).encode()
        folder.mkdir();(folder/'MANIFEST.json').write_bytes(manifest);parts=[]
        for i in range(0,len(packed),13):
            b=packed[i:i+13];n=f'payload.tar.gz.part{i//13+1:03}';(folder/n).write_bytes(b);parts.append({'name':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
        (folder/'PARTS.json').write_text(json.dumps({'parts':parts,'manifest_sha256':hashlib.sha256(manifest).hexdigest()}))
        return payload
    def run_restore(self,folder,target):
        return subprocess.run([sys.executable,str(HERE/'RESTORE.py'),'--archive',str(folder),'--target',str(target)],capture_output=True)
    def test_valid_split_stream(self):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            base=Path(name);self.assertIn(HERE,base.resolve().parents);src=base/'archive';expected=self.fixture(src);dest=base/'restored'
            result=self.run_restore(src,dest);self.assertEqual(result.returncode,0,result.stderr);self.assertEqual((dest/'PhysGaussianP2GRuntime/data.bin').read_bytes(),expected)
    def test_bad_part_rejected_before_target_creation(self):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            base=Path(name);src=base/'archive';self.fixture(src);(src/'payload.tar.gz.part001').write_bytes(b'corrupt');dest=base/'restored'
            self.assertNotEqual(self.run_restore(src,dest).returncode,0);self.assertFalse(dest.exists())
    def test_parent_escape_rejected(self):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            base=Path(name);src=base/'archive';self.fixture(src,'../escape.bin');dest=base/'restored'
            self.assertNotEqual(self.run_restore(src,dest).returncode,0);self.assertFalse((base/'escape.bin').exists())
    def test_duplicate_member_rejected(self):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            base=Path(name);src=base/'archive';self.fixture(src,duplicate=True)
            self.assertNotEqual(self.run_restore(src,base/'restored').returncode,0)
    def test_existing_target_never_overwritten(self):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            base=Path(name);src=base/'archive';self.fixture(src);dest=base/'restored';dest.mkdir();(dest/'keep.txt').write_text('keep')
            self.assertNotEqual(self.run_restore(src,dest).returncode,0);self.assertEqual((dest/'keep.txt').read_text(),'keep')
if __name__=='__main__':unittest.main(verbosity=2)
