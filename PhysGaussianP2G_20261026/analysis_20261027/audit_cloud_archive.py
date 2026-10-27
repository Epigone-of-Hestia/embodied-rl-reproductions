"""Audit local cloud archive bytes independently of the transfer path."""
from pathlib import Path
import importlib.util,json
root=Path('/root/autodl-tmp/physgaussian-p2g-20261026');out=Path('/root/autodl-tmp/PhysGaussianReleaseBackup_20261027_P2G')
engine_path=root/'project/PhysGaussianPrep/results/release_backup_20261015/cloud_release_backup.py'
spec=importlib.util.spec_from_file_location('engine',engine_path);e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
class FileResponse:
    def __init__(self,path):self.f=path.open('rb')
    def iter_content(self,n):return iter(lambda:self.f.read(n),b'')
    def close(self):self.f.close()
class LocalReader:
    def download(self,asset):return FileResponse(out/asset['name'])
parts=json.loads((out/'PARTS.json').read_text())['parts'];assets=[{'name':p['name'],'size':p['bytes'],'id':None} for p in parts]
try:
    proof=e.verify_payload(LocalReader(),out,assets)
    e.dump(out/'LOCAL_ARCHIVE_AUDIT.json',{'status':'VERIFIED_LOCAL_ARCHIVE_ONLY','verification':proof,'not_GitHub_readback':True})
    print('LOCAL_ARCHIVE_ALL_FILES_OK',flush=True)
except RuntimeError as error:
    e.dump(out/'LOCAL_ARCHIVE_AUDIT.json',{'status':'FAILED_LOCAL_ARCHIVE','detail':str(error)})
    print('LOCAL_ARCHIVE_ERROR',str(error),flush=True);raise
