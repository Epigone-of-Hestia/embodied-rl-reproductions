"""Full original-algorithm attribution. Three denominators stay separate."""
import collections,hashlib,json,re,statistics
from pathlib import Path
N=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def role(name):
 if name.startswith('get_losses_ti_'):
  if name.endswith('_kernel_1_range_for'):return '场与空间导数J'
  if name.endswith('_kernel_3_range_for'):return '参数导数与原子累加'
  return '查询核控制'
 if name.startswith('advection_rk4_ti_'):return 'RK4参考/位置推进'
 if name.startswith('reinitialize_grid_ti_'):return '空间桶重建'
 if name.startswith('get_all_neighbors_ti_'):return '邻居标记'
 return '其它Taichi核'
def core(rows):
 out=collections.Counter()
 for x in rows:out[role(x['name'])]+=x['total_ms']/1000
 return out
def phase(path):
 if '.evaluation' in path or 'default_test_generator@' in path:return '验证'
 if 'write_vti' in path or 'show_field' in path:return '场导出/VTI'
 return '计算与维护'
def residual_group(last,path):
 if 'gradient_buffer_allocations' in last or last.startswith('GSR.zero_grad'):return '梯度/中间缓冲分配清零'
 if 'constraint_gradient_conflict' in last:return '梯度冲突处理（Torch）'
 if 'regularization_residuals_and_backward' in last:return '正则项与残差（Torch/Autograd）'
 if last=='Adam.step':return 'Adam参数更新'
 if last=='Adam_and_schedulers':return '优化器调度与其它'
 if last=='GSR.step':return '更新后参数约束/维护'
 if last.startswith('default_data_generator@'):return '查询点采样'
 if last.startswith('vorticity@'):return '参考场旋度/螺度后处理'
 if last.startswith('get_losses@'):return '物理误差组装与控制'
 if last.startswith('clone_velocity_field@'):return '克隆/增粒准备'
 if last.startswith('advect_covector_field@'):return '步首推进与装配'
 if last.startswith('project@'):return '投影循环控制/打印/绘图'
 return '其它有标签工作'
def partition(d):
 out=collections.Counter();by_phase=collections.Counter();warnings=[];by_context=collections.defaultdict(list)
 for x in d['kernel_records']:by_context[x['context']].append(x)
 for path,row in d['paths'].items():
  sec=row['exclusive_s'];assert sec>=-1e-6,(path,sec);last=path.split(' > ')[-1];ph=phase(path)
  if ph!='计算与维护':out[ph]+=sec;by_phase[ph]+=sec;continue
  recs=by_context.get(path,[])
  if recs:
   g=core(recs);gpu=sum(g.values());rest=sec-gpu
   assert rest>=-1e-3,(path,sec,gpu)
   if rest<0:warnings.append(dict(path=path,rounding_negative_s=rest));rest=0
   for k,v in g.items():out[k]+=v
   out['核调用封装/缓冲创建/发射等待（混合）']+=rest
  else:out[residual_group(last,path)]+=sec
  by_phase[ph]+=sec
 out['显式计时器读数/清表开销']+=d['profiler_bookkeeping_s']
 out['标签范围外初始化/收尾等']+=d['outside_scopes_s'];assert d['outside_scopes_s']>=-1e-3
 delta=sum(out.values())-d['wall_s'];assert abs(delta)<.005,(delta,d['wall_s'])
 return dict(rows=[dict(stage=k,seconds=v,percent_of_diagnostic_wall=100*v/d['wall_s']) for k,v in out.most_common()],sum_s=sum(out.values()),wall_s=d['wall_s'],sum_error_s=delta,phase_s=dict(by_phase),rounding_warnings=warnings)
assert read(N/'QUEUE_STATUS.json')['status']=='COMPLETE'
names=['baseline_rep0','kernel_rep0','attribution_rep0','baseline_rep1','attribution_rep1'];runs=[];data={}
for name in names:
 d=read(N/name/'RUN.json');assert d['status']=='COMPLETE';data[name]=d
 log=(N/'baseline_rep0/run.log' if name=='baseline_rep0' else N/(name+'.log')).read_text()
 epochs=[int(v) for v in re.findall(r'\[projection\] Total epoch:\s*(\d+)',log)];assert len(epochs)==1,(name,epochs)
 times=[float(v) for v in re.findall(r'\[projection\].*?time:\s*([0-9.]+)',log)]
 stable=times[2:] if len(times)>3 else times
 runs.append(dict(name=name,mode=d['mode'],wall_s=d['wall_s'],projection_epochs=epochs[0],complete_physical_steps=1,steady_100_epoch_median_s=statistics.median(stable),checkpoint0_sha256=hashlib.sha256((N/name/'gaussian_velocity_0.pt').read_bytes()).hexdigest(),receipt_sha256=hashlib.sha256((N/name/'RUN.json').read_bytes()).hexdigest()))
assert len({x['checkpoint0_sha256'] for x in runs})==1
light=data['kernel_rep0'];totals=core(light['kernel_records']);total_gpu=sum(totals.values());assert total_gpu<=light['wall_s']+1e-3
rank=[]
for k,sec in totals.most_common():
 f=sec/light['wall_s'];rank.append(dict(stage=k,gpu_seconds=sec,percent_of_Taichi_GPU=100*sec/total_gpu,percent_of_kernel_profile_wall=100*f,ideal_max_system_speedup=1/(1-f),ideal_stage_2x_system_speedup=1/(1-f+f/2),ideal_stage_4x_system_speedup=1/(1-f+f/4)))
parts={name:partition(data[name]) for name in ['attribution_rep0','attribution_rep1']}
allkeys={x['stage'] for v in parts.values() for x in v['rows']};meanrows=[]
for k in allkeys:
 xs=[next((x for x in v['rows'] if x['stage']==k),dict(seconds=0,percent_of_diagnostic_wall=0)) for v in parts.values()]
 meanrows.append(dict(stage=k,mean_seconds=statistics.mean(x['seconds'] for x in xs),mean_percent=statistics.mean(x['percent_of_diagnostic_wall'] for x in xs),min_percent=min(x['percent_of_diagnostic_wall'] for x in xs),max_percent=max(x['percent_of_diagnostic_wall'] for x in xs)))
meanrows.sort(key=lambda x:x['mean_percent'],reverse=True)
base_med=statistics.mean(x['steady_100_epoch_median_s'] for x in runs if x['mode']=='wall')
for row in runs:row['steady_100_epoch_time_ratio_to_baseline_mean']=row['steady_100_epoch_median_s']/base_med
concordance=[]
for name in parts:
 g=core(data[name]['kernel_records']);den=sum(g.values());concordance.append(dict(name=name,Taichi_GPU_seconds=den,role_percent={k:100*v/den for k,v in g.items()},difference_from_low_overhead_pp={k:100*g[k]/den-100*totals[k]/total_gpu for k in set(g)|set(totals)}))
import torch
initial=torch.load(N/'baseline_rep0/gaussian_velocity_0.pt',map_location='cpu');point_N=int(initial['positions'].shape[0]);parameter_bytes=sum(initial[k].numel()*initial[k].element_size() for k in ['positions','scalings','rotations','values']);batch_rows=[]
for name in parts:
 final=torch.load(N/name/'gaussian_velocity_1.pt',map_location='cpu');assert final['positions'].shape[0]==point_N
 group=collections.defaultdict(lambda:dict(calls=0,gpu_ms=0.))
 for x in data[name]['kernel_records']:
  ctx=x['context'];rn=role(x['name'])
  if 'project@' not in ctx or '.evaluation' in ctx:continue
  if rn=='RK4参考/位置推进' and x['name'].endswith('_kernel_1_range_for'):key='训练RK4主核'
  elif 'physics_gradient' in ctx and rn=='参数导数与原子累加':key='训练参数导数主核'
  elif 'physics_gradient' in ctx and rn=='场与空间导数J':key='训练场/J主核'
  else:continue
  group[key]['calls']+=x['calls'];group[key]['gpu_ms']+=x['total_ms']
 for key,v in group.items():
  assert v['calls']==next(x['projection_epochs'] for x in runs if x['name']==name),(name,key,v)
  batch_rows.append(dict(run=name,stage=key,Q_per_batch=point_N,calls=v['calls'],mean_GPU_ms_per_batch=v['gpu_ms']/v['calls'],queries_per_second=point_N/(v['gpu_ms']/v['calls']/1000)))
report=dict(status='COMPLETE_ORIGINAL_ALGORITHM_TIMING',scope='Five complete original physical steps: two uninstrumented baselines, one kernel-event run, two synchronized attribution diagnostics. Original math/stopping/validation/output retained; initialization fitting reused checkpoint0.',runs=runs,low_overhead_GPU=dict(wall_s=light['wall_s'],Taichi_GPU_seconds=total_gpu,other_wall_time_not_pure_CPU=light['wall_s']-total_gpu,ranking=rank),diagnostic_wall_partitions=parts,diagnostic_mean_ranking=meanrows,concordance=concordance,training_batches=batch_rows,interface_budget=dict(N=point_N,FP32_Gaussian_parameter_bytes=parameter_bytes,RK4_query_payload_bytes=point_N*3*4,RK4_full_return_payload_bytes=point_N*(3+9+3+9)*4,scope='Source-derived logical interface payload, NOT measured PCIe/DDR bytes. Full pos_only=False return is preserved; GPU-host transit/cache misses/launch overhead additional.'),limitations=['Taichi GPU total excludes Torch CUDA kernels; its denominator is NOT all GPU time','GPU seconds are native event measurements, not Gaussian evaluation counts','Synchronized scope timings perturb CPU/GPU overlap; diagnostics are not the uninstrumented baseline','Explicit timer bookkeeping is only measured query/clear overhead, not total instrumentation perturbation','Parameter derivatives and atomic updates remain one native GPU kernel; no separate atomic time is claimed','Native GPU counter privilege is unavailable; no occupancy/stall/bandwidth diagnosis is invented','Ideal Amdahl bounds remove/accelerate a whole measured kernel group with zero extra costs; not FPGA achievable performance','Only one scenario/physical-step configuration is timed; no cross-scene generalization or long-trajectory acceptance'],not_implemented=['No new A/B accelerator design or RTL expansion','No global FP32 order acceptance or B novelty claim'])
(N/'TIME_ATTRIBUTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(dict(status=report['status'],low_overhead_rank=rank,diagnostic_mean_ranking=meanrows),ensure_ascii=False))
