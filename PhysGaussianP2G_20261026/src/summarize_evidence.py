"""Descriptive summaries from exported evidence. Does not replace frozen gates."""
from pathlib import Path
from collections import defaultdict
import json,statistics,sys

root=Path(sys.argv[1]);tag='campaign-v4b-20261026'
primary=json.loads((root/tag/'analysis.json').read_text())
micro=json.loads((root/(tag+'-followup')/'H15_formal/result.json').read_text())
if micro['status']!='PASS':raise RuntimeError('formal H15 incomplete')
groups=defaultdict(list)
for row in micro['rows']:
    if not row['warmup']:groups[(row['input'],row['variant'])].append(row)
per_input=[]
for (file,v),rows in groups.items():
    if len(rows)!=100:raise RuntimeError('100 measured repetitions expected')
    per_input.append({'input':file,'variant':v,'median_gpu_interval_ms':statistics.median(x['gpu_interval_ms'] for x in rows),
      'mean_keys_sort_ms':statistics.mean(x['keys_sort_ms'] for x in rows),'mean_scatter_ms':statistics.mean(x['scatter_ms'] for x in rows),
      'sort_calls':sum(x['sort_performed'] for x in rows),'samples':len(rows)})
micro_summary={}
for v in ['B0','S1','C0','G1','G2']:
    rows=[r for r in per_input if r['variant']==v]
    micro_summary[v]={'median_of_15_input_medians_ms':statistics.median(r['median_gpu_interval_ms'] for r in rows),
      'range_of_15_input_medians_ms':[min(r['median_gpu_interval_ms'] for r in rows),max(r['median_gpu_interval_ms'] for r in rows)],
      'mean_of_input_mean_keys_sort_ms':statistics.mean(r['mean_keys_sort_ms'] for r in rows),
      'mean_of_input_mean_scatter_ms':statistics.mean(r['mean_scatter_ms'] for r in rows),
      'scope':'hot-cache frozen-state diagnostic; not full trajectory speed; 15 inputs from 5 trajectories are not 15 independent trials'}
profiles={}
for v in ['B0','S1','C0','G1','G2']:
    data=json.loads((root/(tag+'-followup')/('profile_'+v)/'profile-summary.json').read_text())
    if data['status']!='PASS':raise RuntimeError('profile attribution incomplete '+v)
    profiles[v]=[]
    for trace in data['traces']:
        a=trace['analysis'];stages=[]
        for name,r in a['stage_gpu_activities'].items():
            stages.append({'stage':name.split('|phase=',1)[-1], 'ms':r['duration_sum_us']/1000,'pct_gpu_activity':r['pct_of_gpu_activity_sum'],'count':r['count']})
        profiles[v].append({'frame':trace['frame_one_based'],'gpu_activity_sum_ms':a['gpu_activity_sum_ms'],
           'gpu_busy_union_ms':a['gpu_busy_union_ms'],'frame_wall_profiled_ms':a['annotated_frame_wall_ms'],
           'attributed_duration_pct':a['attributed_duration_pct'],'collector_valid':a['collector_valid'],
           'top_stages':sorted(stages,key=lambda x:-x['ms']),
           'top_kernels':sorted(a['kernel_duration_sum_us'].items(),key=lambda x:-x[1])[:12]})
group_stats={v:json.loads((root/(tag+'-extra')/v/'group-statistics.json').read_text())['records'] for v in ['G1','G2']}
clock_file=root/'logs'/('campaign-v4b-20261026-clocks.jsonl');clocks=defaultdict(list)
for line in clock_file.read_text().splitlines():
    try:r=json.loads(line)
    except ValueError:continue
    stage=r.get('states',{}).get(tag,{}).get('active') or ''
    if stage.startswith('timing_'):
        values=[s.strip() for s in r['sample'].split(',')]
        if len(values)!=7 or r['returncode']:continue
        clocks[stage.split('_')[1]].append(dict(zip(['pstate','sm_mhz','memory_mhz','gpu_util_pct','memory_mib','board_power_w','temperature_c'],values)))
clock_summary={}
for v,rows in clocks.items():
    busy=[r for r in rows if float(r['gpu_util_pct'])>=50]
    clock_summary[v]={'samples':len(rows),'samples_util_at_least_50pct':len(busy),
      'busy_median_sm_mhz':statistics.median(float(r['sm_mhz']) for r in busy) if busy else None,
      'busy_sm_mhz_range':[min(float(r['sm_mhz']) for r in busy),max(float(r['sm_mhz']) for r in busy)] if busy else None,
      'temperature_c_range':[min(float(r['temperature_c']) for r in rows),max(float(r['temperature_c']) for r in rows)],
      'scope':'1-second observational samples include process startup; not fixed clocks, per-frame energy or accelerator PPA'}
summary={'primary':primary,'micro':micro_summary,'micro_per_input':per_input,'profiles':profiles,'groups':group_stats,
         'clock_schema_example':json.loads(clock_file.read_text().splitlines()[0]),'clock_summary':clock_summary}
(root/'SUMMARY.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
print(json.dumps({'micro':micro_summary,'profile_counts':{v:len(r) for v,r in profiles.items()},'group_counts':{v:len(r) for v,r in group_stats.items()}},indent=2))
