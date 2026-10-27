"""Remove only temporary packets and PDF previews already read back from Git."""
from pathlib import Path
import hashlib,json

def main():
 here=Path(__file__).resolve().parent;data=here/'连续验收_20261027';qa=data/'pdf_qa'
 proof=json.loads((data/'CONTINUOUS_FINAL_GIT_VERIFICATION.json').read_text(encoding='utf-8'))
 if proof['status']!='VERIFIED_REMOTE_FINAL_FILES':raise RuntimeError('final Git readback required')
 prefix='PhysGaussianP2G_20261026/continuous_preparation_20261027/'
 targets=sorted(set(here.glob('*.tar.gz'))|set(data.glob('*.tar.gz'))|set(qa.glob('*.png')))
 if not targets:raise RuntimeError('no temporary targets; do not overwrite prior cleanup receipt')
 records=[]
 for path in targets:
  absolute=path.resolve()
  if path.is_symlink() or not absolute.is_relative_to(here.resolve()):raise RuntimeError('temporary path escapes project')
  if absolute.parent not in [here.resolve(),data.resolve(),qa.resolve()]:raise RuntimeError('unexpected temporary parent')
  b=path.read_bytes();name=prefix+path.relative_to(here).as_posix();archived=proof['files'][name]
  if len(b)!=archived['bytes'] or hashlib.sha256(b).hexdigest()!=archived['sha256']:raise RuntimeError('local temporary differs from verified immutable Git blob')
  records.append(dict(path=str(absolute),git_path=name,git_blob=archived['git_blob'],bytes=len(b),sha256=archived['sha256']))
 # All paths, bytes and identities are checked before deleting any file.
 for path in targets:path.unlink()
 if any(path.exists() for path in targets):raise RuntimeError('temporary removal incomplete')
 if qa.exists() and not any(qa.iterdir()):qa.rmdir()
 result=dict(status='VERIFIED_GIT_BACKED_TEMPORARY_CLEANUP',archive_commit=proof['commit'],files=records,deleted_files=len(records),freed_bytes=sum(v['bytes'] for v in records),scope='Explicit project temporary tar packets and PDF QA PNGs only; no recursion',reports_package_source_small_evidence_retained=True,cloud_data_deleted=False)
 (data/'CONTINUOUS_CLEANUP_RECEIPT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(deleted_files=result['deleted_files'],freed_bytes=result['freed_bytes'])))

if __name__=='__main__':main()
