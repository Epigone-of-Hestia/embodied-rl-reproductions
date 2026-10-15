"""CPU-only derived ratios/normalizations, preserving original exported JSON."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import statistics


def stats(values):
    return {'values':values,'mean':statistics.mean(values),'median':statistics.median(values),
            'min':min(values),'max':max(values),'sample_std':statistics.stdev(values) if len(values)>1 else None}


def main():
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);a=p.parse_args()
    file=a.evidence/'summary.json';raw=file.read_bytes();data=json.loads(raw)
    baseline={int(r['run'].rsplit('_',1)[1]):r for r in data['scaling']['baseline']}
    result={'source_summary_sha256':hashlib.sha256(raw).hexdigest(),'scaling':{},
            'normalization_scope':'Ratios of complete host windows, not individual operator complexity or hardware memory traffic. Load changes are not equal-quality algorithm speedups.'}
    for factor,rows in data['scaling'].items():
        actual=rows[0]['actual'];groups=defaultdict(list);paired=[];peaks=[]
        for row in rows:
            s=row['stages_ms'];mpm=sum(s.get(k,0) for k in ['mpm','mpm_dependency_wait'])
            render=sum(s.get(k,0) for k in ['derived_state_export','derived_dependency_wait','geometry_transform','sh_colors','rasterizer'])
            io=sum(s.get(k,0) for k in ['image_d2h','image_cpu_format','png_write'])
            for key,value in [('mpm_with_wait_ms',mpm),('derived_geometry_render_host_ms',render),('image_output_host_ms',io),('other_host_ms',row['frame_ms']-mpm-render-io)]:groups[key].append(value)
            repeat=int(row['run'].rsplit('_',1)[1]);paired.append(baseline[repeat]['frame_ms']/row['frame_ms'])
            peaks.append(data['memory'][row['run'].split('/')[-1]]['sampled_max_MiB'])
        total=data['scaling_frame_ms'][factor]['mean'];mpm=statistics.mean(groups['mpm_with_wait_ms']);render=statistics.mean(groups['derived_geometry_render_host_ms']);io=statistics.mean(groups['image_output_host_ms'])
        result['scaling'][factor]={'actual':actual,'frame_ms':data['scaling_frame_ms'][factor],
            'host_groups':{k:stats(v) for k,v in groups.items()},'mpm_pct_of_same_frame_wall':mpm/total*100,
            'image_output_pct_of_same_frame_wall':io/total*100,
            'baseline_to_load_paired_ratio':stats(paired),'sampled_gpu_peak_MiB':stats(peaks),
            'frames_per_wall_second':1000/total,'wall_over_simulated_time':total/40,
            'normalizations':{'whole_frame_us_per_particle':total*1000/actual['particles'],
                'whole_frame_ns_per_grid_node':total*1e6/actual['grid']**3,
                'render_and_output_host_ns_per_pixel':(render+io)*1e6/(actual['resolution'][1]*actual['resolution'][2])}}
    clocks=defaultdict(list)
    for line in (a.evidence/'dvfs_observations.jsonl').read_text().splitlines():
        row=json.loads(line);phase=row['states']['remaining-1304-v2'].get('phase')
        try:
            pieces=[p.strip() for p in row['observation'].split(',')]
            clocks[phase].append({'sm_MHz':float(pieces[2]),'util_pct':float(pieces[4])})
        except (ValueError,IndexError):pass
    result['coarse_clock_observations']={str(k):{'samples':len(v),'sm_MHz':stats([r['sm_MHz'] for r in v]),'util_pct':stats([r['util_pct'] for r in v])} for k,v in clocks.items()}
    result['clock_scope']='Sampled whole-process phases including startup/CPU verification/exit, beginning during micro_00; not per-kernel clocks or locked-frequency evidence.'
    output=a.evidence/'derived.json';output.write_text(json.dumps(result,indent=2,allow_nan=False))
    for factor,row in result['scaling'].items():
        print(factor,'frame',row['frame_ms']['mean'],'mpm_pct',row['mpm_pct_of_same_frame_wall'],'io_ms',row['host_groups']['image_output_host_ms']['mean'],'peak',row['sampled_gpu_peak_MiB']['min'],row['sampled_gpu_peak_MiB']['max'],'normalized',row['normalizations'])


if __name__=='__main__':main()
