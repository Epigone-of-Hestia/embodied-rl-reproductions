"""Archive proof first; explicit PowerShell scoped cleanup only after verified readback."""
from pathlib import Path
import hashlib,json,subprocess,sys,time
from archive import ROOT,PROJECT,DISPLAY,PREFIX,REPO,publish,sha

if sys.argv[-1]=='proof':
 receipt=json.loads((ROOT/'results/ARCHIVE_READBACK.json').read_text('utf-8'))
 assert receipt['status']=='VERIFIED_FULL_BYTES_AND_COMMITTED_TREE' and receipt['zip_every_file_verified']
 manifest=json.loads((ROOT/'results/BUNDLE_MANIFEST.json').read_text('utf-8'))
 for e in manifest['files']:
  p=(ROOT/e['path'][7:]) if e['path'].startswith('source/') else DISPLAY/e['path'][8:]
  assert p.stat().st_size==e['bytes'] and sha(p.read_bytes())==e['sha256'],str(p)
 assert sha((ROOT/'results/MPM_ASIC_20261106_reproducible.zip').read_bytes())==receipt['zip_sha256']
 files=[]
 for p in ROOT.rglob('*'):
  if p.is_file():files.append(dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p.read_bytes())))
 retained=[dict(name=p.name,bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in DISPLAY.iterdir() if p.is_file()]
 plan=dict(target=str(ROOT.resolve()),expected_target=str(PROJECT/'复现与代码/MPM_ASIC架构比较_20261106'),source_files=files,retained=retained,content_commit=receipt['commit'],scope='only this new temporary engineering directory; keep final display and root logs',regenerable_files='executables,git clone metadata,render-input duplicate are excluded from source archive and may be regenerated',self_excluded_files=['results/CLEANUP_PLAN.json','results/PROOF_READBACK.json'])
 planbytes=json.dumps(plan,ensure_ascii=False,indent=2).encode();(ROOT/'results/CLEANUP_PLAN.json').write_bytes(planbytes)
 log=(PROJECT/'WORK_LOG.md').read_text('utf-8');start=log.index('## 2026-11-06 17:29 - MPM ASIC两架构真实数据本机模型与报告');part=log[start:].split('\n## ',1)[0]
 proof=publish({'verification/ARCHIVE_READBACK.json':(ROOT/'results/ARCHIVE_READBACK.json').read_bytes(),'verification/CLEANUP_PLAN.json':planbytes,'verification/closeout.py':Path(__file__).read_bytes(),'verification/TASK_LOG.txt':part.encode()},'Verify MPM ASIC archive and record exact cleanup plan')
 (ROOT/'results/PROOF_READBACK.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(dict(proof_commit=proof['commit'],status=proof['status'],planned_files=len(files),planned_bytes=sum(f['bytes'] for f in files),retained=len(retained)),ensure_ascii=False),flush=True)
elif sys.argv[-1]=='cleanup':
 plan=json.loads((ROOT/'results/CLEANUP_PLAN.json').read_text('utf-8'));proof=json.loads((ROOT/'results/PROOF_READBACK.json').read_text('utf-8'))
 assert proof['status']=='VERIFIED_FULL_BYTES_AND_COMMITTED_TREE'
 assert ROOT.resolve()==Path(plan['target']).resolve()==Path(plan['expected_target']).resolve()
 for e in plan['source_files']:
  p=ROOT/e['path'];assert p.stat().st_size==e['bytes'] and sha(p.read_bytes())==e['sha256'],str(p)
 current={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file()}
 assert current=={e['path'] for e in plan['source_files']}|set(plan['self_excluded_files']),current
 for e in plan['retained']:
  p=DISPLAY/e['name'];assert p.stat().st_size==e['bytes'] and sha(p.read_bytes())==e['sha256']
 restore=f"MPM ASIC架构比较 - 归档与恢复\n\n内容固定提交：{plan['content_commit']}\n核验固定提交：{proof['commit']}\n仓库：https://github.com/{REPO}/tree/{plan['content_commit']}/{PREFIX}\n资料包：MPM_ASIC_20261106_reproducible.zip\nZIP全部199成员已逐SHA回读，代码、派生访问数据、全部结果、工具源码/配置和参考笔记均保留。\n恢复到新的D盘项目/会话目录，核对BUNDLE_MANIFEST，按source/README.md复跑。\n本机保留13页报告和13张渲染；原始NPZ没有本机副本。\n本轮是本机模型与SRAM分析，不是ASIC RTL/PPA或完整物理验收。\n"
 (DISPLAY/'归档与恢复_20261106.txt').write_text(restore,encoding='utf-8')
 # One shell, static exact target, resolve and containment/reparse checks BEFORE recursive delete.
 ps=r"""
$target = (Resolve-Path -LiteralPath 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\MPM_ASIC架构比较_20261106').Path
$expected = 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\MPM_ASIC架构比较_20261106'
if ($target -ne $expected) { throw 'Unexpected cleanup target' }
if (-not $target.StartsWith('D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Outside project' }
$links = Get-ChildItem -LiteralPath $target -Force -Recurse | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }
if ($links) { throw 'Reparse point encountered; cleanup stopped' }
Remove-Item -LiteralPath $target -Recurse -Force
if (Test-Path -LiteralPath $target) { throw 'Cleanup incomplete' }
"""
 p=subprocess.run(['powershell.exe','-NoProfile','-Command',ps],capture_output=True)
 if p.returncode:raise RuntimeError(p.stderr.decode('utf-8','replace'))
 assert not ROOT.exists()
 for e in plan['retained']:assert sha((DISPLAY/e['name']).read_bytes())==e['sha256']
 record=dict(status='CLEANED_ONLY_VERIFIED_CURRENT_TASK',target=str(ROOT),source_absent=True,files_in_preflight=len(current),bytes_in_plan=sum(e['bytes'] for e in plan['source_files']),display_files=len(list(DISPLAY.iterdir())),original_display_hashes_unchanged=True,content_commit=plan['content_commit'],proof_commit=proof['commit'],cloud_instances_modified=False,other_project_directories_modified=False)
 # Loaded publish helper remains in this process after source files are removed.
 result=publish({'verification/CLEANUP_RECEIPT.json':json.dumps(record,ensure_ascii=False,indent=2).encode(),'README_RESTORE.txt':restore.encode()},'Record verified scoped cleanup of MPM ASIC local model workspace')
 print(json.dumps(dict(**record,cleanup_commit=result['commit'],cleanup_git_readback=result['status']),ensure_ascii=False),flush=True)
else:raise SystemExit('proof or cleanup required')
