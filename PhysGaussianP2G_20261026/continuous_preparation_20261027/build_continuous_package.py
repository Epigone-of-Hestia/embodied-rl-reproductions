"""Package reports, source and small evidence; never include raw arrays or credentials."""
from pathlib import Path
import hashlib,json,re,zipfile

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;DATA=HERE/'连续验收_20261027'

def main():
 report='P2G连续优化与正式验收总结_20261027'
 files={ROOT/(report+ext):(report+ext) for ext in ['.md','.pdf']}
 for p in HERE.rglob('*'):
  if not p.is_file() or '__pycache__' in p.parts or 'pdf_qa' in p.parts:continue
  if p.suffix not in ['.py','.cu','.json','.md','.log','.png','.svg']:continue
  if p.name in ['PACKAGE_RECEIPT.json','CONTINUOUS_FINAL_GIT_VERIFICATION.json','CONTINUOUS_RECEIPT_GIT_VERIFICATION.json']:continue
  files[p]=p.relative_to(ROOT).as_posix()
 manifest={}
 for path,name in files.items():
  b=path.read_bytes()
  if path.suffix in ['.py','.cu','.json','.md','.log'] and re.search(rb'gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',b):raise RuntimeError('credential-like text refused')
  manifest[name]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
 intro='''# 先读这里

先看《P2G连续优化与正式验收总结_20261027.pdf》。第一页就是结论，正文解释输入输出、改动、检验方法和局限；真实输出图在第四页。Markdown版本保留了可编辑正文和相对图片链接。

这轮三个候选都没有通过全部长期内部状态门槛，所以没有合格的新加速结果。单步调用更短不能当作完整帧加速；画面接近也不能替代应力和局部速度变化的验收。

数值修复准备_20261027/连续验收_20261027/ 保存小型统计、实际帧拼图、作图数据与备份回执；数值修复准备_20261027/ 保存实现、检查、分析和报告生成代码。原始输入数组和模型不在本包。

原始记录在私有GitHub Release：
https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-numerical-repair-20261027

恢复原件需下载全部payload分卷及元数据，按PARTS.json顺序校验，再用RESTORE.py恢复到一个不存在的新目录。只运行git clone不会下载Release附件。依赖的官方模型/源码和原驱动分别在20261015和20261026归档中，详见Release README。

本包的PACKAGE_MANIFEST.json列出每个交付文件的SHA256。代码含历史失败试验的记录，按status/protocol/code_identity核对版本，不要用无效的global-precision-v1推导结论。复跑GPU需要对应环境并重新编译本机架构扩展；不要在本机安装大模型环境来浏览本资料包。
'''
 dest=ROOT/'P2G连续优化汇报资料包_20261027.zip'
 with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  z.writestr('00_先读我.md',intro);z.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
  for p,name in sorted(files.items(),key=lambda v:v[1]):
   b=p.read_bytes()
   if hashlib.sha256(b).hexdigest()!=manifest[name]['sha256']:raise RuntimeError('package source changed')
   z.writestr(name,b)
 with zipfile.ZipFile(dest) as z:
  if z.testzip():raise RuntimeError('ZIP CRC mismatch')
  for name,row in manifest.items():
   b=z.read(name)
   if len(b)!=row['bytes'] or hashlib.sha256(b).hexdigest()!=row['sha256']:raise RuntimeError('ZIP member differs')
 proof=dict(status='VERIFIED_LOCAL_REPORT_PACKAGE',file=dest.name,files=len(manifest)+2,bytes=dest.stat().st_size,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),raw_arrays_included=False)
 (DATA/'PACKAGE_RECEIPT.json').write_text(json.dumps(proof,indent=2));print(json.dumps(proof))

if __name__=='__main__':main()
