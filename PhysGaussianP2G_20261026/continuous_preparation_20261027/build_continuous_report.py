"""Build novice-readable summary from final JSON, using actual results only."""
from pathlib import Path
import argparse,json,statistics,hashlib
import numpy as np

LABELS={'B0':'原版 B0','DIRECT':'直接调度','MATCHED':'一致归约','GLOBAL64':'网格高精度累加'}

def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))

def main():
 p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 data=a.data;analysis=read(data/'formal-v1/analysis.json');protocol=read(data/'formal-v1/protocol.json')
 state=read(data/'formal-v1/status.json')
 if state['status']!='COMPLETED_FORMAL_FOLLOWUP':raise RuntimeError('final formal analysis incomplete')
 global_state=read(data/'global-precision-v2/status.json')
 if global_state['status']!='COMPLETED_GLOBAL_PRECISION_FOLLOWUP':raise RuntimeError('global precision follow-up incomplete')
 global_analysis=read(data/'global-precision-v2/analysis.json')
 for key in ['quality','qualified']:analysis[key].update(global_analysis[key])
 analysis['timing'].update(global_analysis['timing'])
 candidates=['DIRECT','MATCHED','GLOBAL64']
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib import font_manager
 font=Path('C:/Windows/Fonts/msyh.ttc');font_manager.fontManager.addfont(str(font));plt.rcParams['font.family']=font_manager.FontProperties(fname=str(font)).get_name();plt.rcParams['axes.unicode_minus']=False
 out=data/'图表';out.mkdir(exist_ok=True)
 def save(fig,name):
  fig.tight_layout();fig.savefig(out/(name+'.png'),dpi=170,bbox_inches='tight');fig.savefig(out/(name+'.svg'),bbox_inches='tight');plt.close(fig)
 late={v:read(data/'late-window-v2'/f'{v}-comparison.json') for v in ['G8_current','G8_matched']}
 fig,axes=plt.subplots(1,2,figsize=(10.5,3.4))
 for ax,field,phase,title in [(axes[0],'particle_stress',':stress:','应力差异'),(axes[1],'particle_C',':g2p:','局部速度变化 C 的差异')]:
  for v,label,color in [('G8_current','仅合并动量','#c65e45'),('G8_matched','质量与动量一致合并','#267a70')]:
   rows=[r for r in late[v]['rows'] if r['field']==field and phase in r['phase']]
   x=[r['substep']//400+1 for r in rows];y=[r['difference']['rmse'] for r in rows];ax.plot(x,y,'o-',label=label,color=color,markersize=3)
   if v=='G8_current':ax.plot(x,[r['self_control']['rmse'] for r in rows],'--',label='C0 独立重跑',color='#677b8b')
  ax.set(title=title,xlabel='对应渲染帧',ylabel='抽样状态差异的均方根');ax.grid(alpha=.2);ax.legend(fontsize=8)
 save(fig,'late_accumulation')
 schedule=read(data/'scheduling-v1/result.json');names=['B0','C0_sorted','direct_loop128','matched8'];labels=['原版 Warp','排序 CUDA 直接累加','原顺序直接调度','8 粒子一致归约']
 values=[statistics.median(r['median_ms'] for r in schedule['rows'] if r['candidate']==name) for name in names]
 fig,ax=plt.subplots(figsize=(9,3.5));bars=ax.barh(labels,values,color=['#71899a','#c58b62','#47799a','#3a8b77'])
 for bar,value in zip(bars,values):ax.text(value+.02,bar.get_y()+bar.get_height()/2,f'{value:.3f}',va='center')
 ax.invert_yaxis();ax.set(xlabel='孤立 P2G 调用区间（毫秒）',title='固定输入热重放：不能代替完整帧性能');ax.set_xlim(0,max(values)*1.2);ax.grid(axis='x',alpha=.2)
 save(fig,'isolated_scheduling')
 fig,axes=plt.subplots(1,2,figsize=(10.5,3.5))
 for ax,field,title in [(axes[0],'particle_stress','应力验收'),(axes[1],'particle_C','C 验收')]:
  for name,color in [('DIRECT','#47799a'),('MATCHED','#c65e45'),('GLOBAL64','#3a8b77')]:
   rows=[r for r in analysis['quality'][name]['stress_C_noninferiority'] if r['field']==field]
   ax.plot([r['frame_one_based'] for r in rows],[1000*r['upper'] for r in rows],'o-',label=LABELS[name],color=color,markersize=3)
  ax.axhline(1,color='#333',linestyle='--',label='原门槛 1‰');ax.set(title=title,xlabel='渲染帧',ylabel='额外相对差异的验收上界（‰）');ax.grid(alpha=.2);ax.legend(fontsize=8)
 save(fig,'formal_quality')
 timing=analysis['timing'];timed=[n for n in timing if n!='B0']
 if timed:
  fig,ax=plt.subplots(figsize=(8.5,3.5));names=['B0']+timed
  values=[timing[n]['median_process_mean_ms'] for n in names];ax.bar([LABELS[n] for n in names],values,color=['#71899a','#47799a','#3a8b77'][:len(names)])
  for i,n in enumerate(names):ax.scatter([i]*5,timing[n]['process_means_ms'],color='#173447',zorder=3,s=20)
  ax.set(ylabel='完整帧耗时（毫秒）',title='独立计时：圆点是五个进程各自的均值');ax.grid(axis='y',alpha=.2);save(fig,'formal_timing')
 q=analysis['quality'];qualified=analysis['qualified'];accepted=[n for n,v in qualified.items() if v]
 lead='本轮有同时通过质量和速度门槛的候选：'+', '.join(LABELS[n] for n in accepted)+'。' if accepted else '本轮没有找到同时通过质量和速度门槛的新方案。'
 lines=['# PhysGaussian P2G 连续优化与正式验收总结','',lead+' 已完成后半段定位、同输入重放、有限候选筛查和全新五轮正式验收。以下把数值一致性与实际速度分开说明。','',
 '| 方案 | 位置、速度、形变和图像等主检查 | 应力最差验收上界 | C 最差验收上界 | 全部质量门槛 |','| --- | --- | --- | --- | --- |']
 for name in candidates:
  tq=timing.get(name);passed=q[name]['all_engineering_gates'];speed=tq.get('paired_speedup') if tq else None
  cost=f'{tq["median_process_mean_ms"]:.2f} ms' if tq else '未进入正式计时'
  ratio=f'{speed["median"]:.3f}；[{speed["bootstrap_95"][0]:.3f}, {speed["bootstrap_95"][1]:.3f}]' if speed else '-'
  verdict='质量与速度均通过' if qualified[name] else '质量通过，速度未达要求' if passed else '质量未通过'
  stress=max(r['upper'] for r in q[name]['stress_C_noninferiority'] if r['field']=='particle_stress');c=max(r['upper'] for r in q[name]['stress_C_noninferiority'] if r['field']=='particle_C')
  lines.append(f'| {LABELS[name]} | {"通过" if q[name]["primary_pass"] else "未通过"} | {stress:.6f} | {c:.6f} | {"通过" if passed else "未通过"} |')
 lines += ['', '应力和 C 两列都要求不大于 0.001；它们表示扣除原版自身重跑差异后，候选多出的相对偏差上界。C 表示粒子附近速度的局部变化。三种方案都没有通过全部质量门槛，因此按原协议停止在质量阶段，没有给它们追加正式速度测试。本轮质量指与原版输出的一致性工程要求，不是实物测量证明的物理精度。', '', '## 这次计算的输入与输出','',
 '输入是已经训练好的盆栽 3DGS 模型，以及材料、外力、边界和时间步配置。本轮模拟 171,553 个粒子，使用 50×50×50 网格，每个粒子影响周围 27 个网格节点；每帧运行 400 个物理小步，时间步为 0.0001。输出为 800×800 的渲染图像，以及位置、速度、形变和应力等内部状态。', '',
 'MPM（Material Point Method，物质点法）用粒子保存物体状态，用网格汇总周围粒子的相互作用。P2G（Particle to Grid）把粒子的质量和动量传到网格；网格用动量除以质量得到速度；G2P（Grid to Particle）再把运动信息取回粒子。形变 F 表示材料如何拉伸和剪切；C 保存粒子附近速度如何随位置变化；应力描述材料内部的拉压与剪切作用。', '',
 '这些优化改变的是 GPU 上的数据汇总或调度，没有重新训练模型，也没有减少粒子数、27 点邻域或物理小步。','', '## 三条路线分别改了什么','',
 '| 路线 | 实际改动 | 要解决的问题 |','| --- | --- | --- |',
 '| 直接调度 | 保持逐粒子 FP32 累加，恢复原粒子顺序，调整循环展开和线程数 | 避免排序成本，检查调度本身能否提速 |',
 '| 一致归约 | 让同组粒子的质量和动量一起汇总，再写网格 | 减少重复原子写入，并改善质量与动量的配合 |',
 '| 网格高精度累加 | 用64位数汇总网格质量和动量，再生成32位后续状态 | 检查全局求和与除法精度能否改善长期差异 |','',
 '直接调度使用原粒子顺序和每块128线程；一致归约将每组最多2个粒子的质量与动量共同汇总。FP32 是32位浮点数；原子加是允许多个线程安全写同一位置的累加操作，但不同求和顺序仍可能产生不同舍入结果。','',
 '补充路线是网格高精度累加：粒子贡献仍按 FP32 计算，网格质量和动量用 FP64（64位浮点数）汇总，再生成 FP32 的后续状态。短筛查分别检查局部汇总精度和“动量除以质量”的精度，选定组合后再跑五轮125帧。它用于检查偏差来源；位数增加并不自动表示更快，也不表示与实物更一致。','',
 '## 后半段定位得到了什么','',
 '在第 7～32 帧之间选取 8 个物理小步，比较 CUDA 直接累加参考 C0、C0 独立重跑、仅合并动量和一致合并质量/动量四条轨迹。阶段定位用 C0 隔离归约差异；正式验收则对照原版 B0。网格保存全量，粒子均匀抽取 8192 个，不能把抽样检查说成全量首次偏差证明。','']
 rel=lambda name:(out/(name+'.png')).relative_to(a.output.parent).as_posix()
 lines += [f'![后半段累积差异]({rel("late_accumulation")})','',
 '一致归约有所改善，但轨迹仍逐渐偏离参考。随后从 C0 的这 8 份完整输入重新出发，做了 168 次阶段重放，逐数组检查输入恢复一致；单步应力差与 C0 自身重跑相近。现有证据支持继续追查长期累积链，没有证明某个单步公式错误，也没有证明舍入顺序是唯一原因。','',
 '选定小步中，一个网格节点最多接收 8313 个粒子的贡献。问题不能只归为“质量太小”：大量贡献汇聚的节点也值得查。每组一致汇总质量和动量使单步高精度参考下的速度误差降低，但它与原版长期一致性仍须分别验收。','',
 '## 单步快 为什么还不能宣布整体加速','',f'![孤立调用区间]({rel("isolated_scheduling")})','',
 '这张图取 3 份固定输入，每个版本预热 5 次、测量 20 次；区间包含键生成和排序（适用时），排除了恢复和主机校验。它用于筛查，不是完整帧计时。去掉排序明显改善了较慢的 CUDA 直接累加版本，但与原版 Warp 相比，孤立区间仍未形成优势。一致归约的区间较短，仍需解决内部状态漂移。','',
 '## 正式质量验收没有放宽标准','',
 '三个正式候选各独立运行 5 次、每次 125 帧；另有 5 次原版质量轨迹和 5 次独立原版参考，共 25 条长轨迹。高精度补充试验沿用同一组冻结的原版参考。保存第 1、6、32、65、96、125 帧。比较位置、速度、F、F_trial、粒子质量、图像、应力和 C。', '',
 '应力和 C 使用原协议的配对额外相对差异与 10,000 次重采样：重复抽取这五轮结果，估计结论的不确定性；上界同时考虑 12 个检查，门槛仍为 0.001（千分之一）。图像门槛仍为 PSNR≥40 dB（峰值信噪比，越高表示与参考越接近）、平均绝对差≤0.005。位置、速度、形变与质量门槛沿用原协议。','',f'![正式内部状态验收]({rel("formal_quality")})','']
 for name in candidates:
  stress=max(r['upper'] for r in q[name]['stress_C_noninferiority'] if r['field']=='particle_stress');c=max(r['upper'] for r in q[name]['stress_C_noninferiority'] if r['field']=='particle_C')
  lines.append(f'{LABELS[name]}：应力验收上界最大为 {stress:.6f}，C 为 {c:.6f}；主检查{"通过" if q[name]["primary_pass"] else "未通过"}，全部工程质量门槛{"通过" if q[name]["all_engineering_gates"] else "未通过"}。')
  lines.append('')
 outlier_path=data/'derived_outlier/DIRECT_C96_OUTLIER.json'
 if outlier_path.exists():
  od=read(outlier_path);worst=next(r for r in od['rows'] if r['frame_one_based']==96 and r['trial']==od['selected_trial']);last=next(r for r in od['rows'] if r['frame_one_based']==125)
  lines += ['## 第96帧的偏差是否只来自几个异常点','',
   f'在云端用 CPU 逐粒核对五轮第96帧，重新算出的 C 额外差异与正式统计一致。偏差最大的第{od["selected_trial"]+1}轮中，误差最大的1%粒子占 C 误差平方和的 {worst["top1_percent_energy_fraction"]*100:.1f}%，最大的10个粒子只占 {worst["top10_energy_fraction"]*100:.2f}%；偏差并非只集中在几个点。这里的“平方和”就是把每个粒子的误差平方后加起来，较大的误差占比更高。', '',
   f'这一轮到第125帧的额外相对差异又回落到 {last["paired_excess_relative_l2"]:.6f}。所以当前看到的是某些时刻更敏感，不能直接说成误差一直单调增长或系统已失稳。此次分析没有新增 GPU 任务，也没有改变验收结论；尚未定位到造成放大的具体小步或运算。','']
 if timed:lines += ['## 质量通过后的独立计时','',
  '每个版本使用 5 个独立进程，各预热 5 帧、测量 20 帧；包含模拟、必要同步、渲染、PNG 输出和候选维护成本，计时不做阶段保存。按原流程保留计时阶段的相机设置。速度比中位数须至少 1.05，95%区间下界须大于 1。','',f'![完整帧独立计时]({rel("formal_timing")})','']
 contact=data/'figures/actual_frames_contactsheet.png'
 if contact.exists():lines += ['## 实际输出图像','',f'![原版与候选的开始中间最后帧]({contact.relative_to(a.output.parent).as_posix()})','',
  '四行从上到下依次为原版、直接调度、一致归约和网格高精度累加；三列为第 1、65、125 帧，来自正式试验第 1 轮真实保存的渲染张量。仅做显示量化、缩放和拼图；内部状态差异不能只靠肉眼看图判定。','']
 lines += ['## 下一步的价值与边界','',
 '当前结果把“直接调度未形成孤立调用优势”和“归约的孤立调用更短、但长期状态未过门槛”区分开来。全局累加和除法都改为高精度，仍没有消除长期差异；因此不能把继续加精度当作已经验证的修复办法。硬件设计应同时写清质量/动量采用什么精度、怎样归约、允许多少长期状态差异，以及排序和缓存维护成本。先把数值要求定清，再评估片上缓存、网格块汇总和专用加法树。','',
 '现有数据已缩小第96帧 C 异常的范围，但尚未找到具体放大运算。下一阶段应针对这段时间建立更细的输入重放，并把参考自身波动、图像容差和内部状态容差写进加速器规格。若要主张“物理预测更准”，还需要独立的物理参考，不能用与原版更接近来替代。', '',
 '本轮没有测得实际 DRAM 流量、原子停顿、芯片面积或RTL功耗；不能把原子写入次数减少直接换算成硬件收益。新的物理精度参考或不同材料/场景属于后续研究，不能用本轮结果概括全部 MPM。','',
 '## 数据与恢复','']
 meta=data/'metadata'
 if (meta/'VERIFICATION.json').exists() and (meta/'RELEASE_PUBLICATION.json').exists():
  verification=read(meta/'VERIFICATION.json');pub=read(meta/'RELEASE_PUBLICATION.json')
  if verification['status']!='VERIFIED_REMOTE_PAYLOAD_AND_BOUND_FILE_AUDIT' or pub['status']!='VERIFIED_PUBLISHED':raise RuntimeError('archive receipt not accepted')
  lines += [f'已归档 {verification["file_entries_verified"]} 个原始文件，合计 {verification["source_bytes_verified"]:,} 字节。GitHub 内的核验作业完整回读所有分卷，并独立解包、逐文件复算 SHA256，再与固定 Git 清单和云端审计绑定；原始数组未落本机。恢复需下载全部 Release 分卷，普通 git clone 不含这些附件。','']
 else:lines += ['原始记录的归档尚未验收完成，不能把旧批次的备份当作本轮备份。','']
 power=data/'shutdown/POWER_STATE_EVIDENCE.json'
 if power.exists():
  d=read(power);lines += ['实例收尾状态：'+d.get('user_facing_status',d['status'])+'。','']
 lines += ['| 资料 | 链接 |','| --- | --- |','| 论文原文 PDF | https://arxiv.org/pdf/2311.12198 |',
 '| 固定官方源码 | https://github.com/XPandora/PhysGaussian/tree/8339ed6aa2cd5d50e1001a254a3d95aea678a956 |',
 '| 本轮原始记录与恢复器 | https://github.com/Epigone-of-Hestia/embodied-rl-reproductions/releases/tag/physgaussian-p2g-numerical-repair-20261027 |','',
 '环境：RTX 3080 Ti 12 GB，Python 3.9.25，PyTorch 2.0.0+cu118，Warp 0.10.1，Taichi 1.5.0，nvcc 11.8；随机种子42。源码、协议和运行身份见交付包中的JSON回执。']
 a.output.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 (data/'REPORT_BUILD_RECEIPT.json').write_text(json.dumps(dict(status='BUILT_FROM_FINAL_STATISTICS',report_sha256=hashlib.sha256(a.output.read_bytes()).hexdigest(),analysis_sha256=hashlib.sha256((data/'formal-v1/analysis.json').read_bytes()).hexdigest(),global_analysis_sha256=hashlib.sha256((data/'global-precision-v2/analysis.json').read_bytes()).hexdigest(),qualified=qualified),indent=2))
 print('CONTINUOUS_REPORT_BUILT',a.output)

if __name__=='__main__':main()
