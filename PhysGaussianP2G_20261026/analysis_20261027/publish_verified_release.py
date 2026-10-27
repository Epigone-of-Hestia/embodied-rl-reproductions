"""Publish only after complete data, file, metadata and code verification."""
import json,subprocess,time
import archive_publish as a
out=a.OUT
cloud=json.loads((out/'CLOUD_VERIFICATION.json').read_text(encoding='utf-8'))
if cloud['status']!='VERIFIED_REMOTE_PAYLOAD_AND_MANIFEST':raise RuntimeError('full cloud proof missing')
raw=(out/'CLOUD_VERIFICATION.json').read_bytes();file=out/'VERIFICATION.json';file.write_bytes(raw)
assets=a.api(f'releases/{a.RELEASE}/assets?per_page=100');asset=next((r for r in assets if r['name']=='VERIFICATION.json'),None)
if asset is None:
    subprocess.run(['gh','release','upload',a.TAG,str(file),'--repo',a.REPO],check=True)
    asset=next(r for r in a.api(f'releases/{a.RELEASE}/assets?per_page=100') if r['name']=='VERIFICATION.json')
got=a.api(f'releases/assets/{asset["id"]}?download=1&nonce={time.time_ns()}',raw=True)
if got!=raw:raise RuntimeError('verification asset full readback mismatch')
print('VERIFICATION_ASSET_READBACK_PASS',flush=True)
# Independently compare every small asset with its immutable Git or local source.
import finalize_archive
finalize_archive.small_assets()
core=json.loads((out/'FINAL_CORE_VERIFICATION.json').read_text(encoding='utf-8'))
local=json.loads((out/'LOCAL_REMOTE_VERIFICATION.json').read_text(encoding='utf-8'))
if not core['status'].startswith('VERIFIED') or not local['status'].startswith('VERIFIED'):raise RuntimeError('core/local stage not verified')
notes=f'''本轮 PhysGaussian P2G 复现、优化对照及 CPU 数值诊断已存档。

- 原始云端载荷：6,320 文件，19,107,462,109 字节；十卷共 9,835,793,400 字节。
- 每个 GitHub 分卷已完整网络回读并复算 SHA256；相同有序分卷在云端独立解压，全部文件内容 SHA256 通过。证明绑定固定 Git 清单，不以服务器报告的附件 digest 代替回读。
- 本机阶段快照 374 文件也已逐文件回读；原始模型/NPZ/时序分卷没有写入本机磁盘。回读过程中只使用有界 RAM 缓冲。
- 包含失败试验、完整轨迹、输入、CUPTI 时序及环境导出；官方源码和模型依赖沿用已核验的 20261015 Release。
- G2 完整流程约 1.134 倍速度，但应力/C 门槛未全部通过，没有质量与速度双通过的新版本。10/27 CPU 诊断没有改动原门槛或新跑 GPU。

代码和文稿固定核验提交：{core['commit']}

下载 MANIFEST.json、PARTS.json、RESTORE.py 和全部 payload.tar.gz.partNNN，按说明恢复到新空目录。git clone 不包含 Release 附件。

本轮没有启动 GitHub Actions。实例关机与本机清理以 verification/ 下最终回执为准，原始云端数据未删除。
'''
(out/'RELEASE_NOTES.md').write_text(notes,encoding='utf-8')
result=a.api(f'releases/{a.RELEASE}',{'draft':False,'body':notes,'make_latest':'false'},'PATCH')
if result['draft'] or result['tag_name']!=a.TAG:raise RuntimeError('publication not confirmed')
check=a.api(f'releases/{a.RELEASE}')
if check['draft']:raise RuntimeError('published state readback failed')
a.write('RELEASE_PUBLICATION.json',{'status':'VERIFIED_PUBLISHED','release_id':a.RELEASE,'url':check['html_url'],'core_commit':core['commit'],
  'verification_asset_id':asset['id'],'verification_asset_sha256':a.sha(raw),'raw_files':6320,'compressed_bytes':9835793400,'private':a.api('')['private']})
print(json.dumps({'status':'PUBLISHED_VERIFIED','url':check['html_url']}),flush=True)
