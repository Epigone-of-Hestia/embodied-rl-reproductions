"""Process-pair statistics and six-checkpoint quality; no GPU imports."""
from pathlib import Path
import argparse,json,math
import numpy as np

def metric(a,b):
    a=a.astype('float64');b=b.astype('float64');d=a-b
    return {'max_abs':float(abs(d).max()),'rmse':float(np.sqrt(np.mean(d*d))),
            'relative_l2':float(np.linalg.norm(d.ravel())/max(np.linalg.norm(b.ravel()),1e-12*np.sqrt(b.size)))}

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--campaign',required=True)
    a=p.parse_args();root=a.root;folder=root/a.campaign
    state=json.loads((folder/'status.json').read_text());protocol=json.loads((folder/'protocol.json').read_text())
    if state['status']!='COMPLETED_ANALYSIS_REQUIRED':raise RuntimeError('campaign not complete: '+state['status'])
    variants=protocol['variants'];quality={};timing={}
    for v in variants:
        per=[]
        for i in range(5):
            data=json.loads((folder/f'timing_{v}_{i:02}'/'result.json').read_text())
            rows=[r['host_frame_ms'] for r in data['frames'] if not r['warmup']]
            if len(rows)!=20:raise RuntimeError('expected 20 measured frames')
            per.append(float(np.mean(rows)))
        timing[v]={'process_means_ms':per,'median_process_mean_ms':float(np.median(per))}
    bootstrap=np.random.default_rng(20261026).integers(0,5,size=(10000,5))
    for v in variants:
        if v=='B0':continue
        ratios=np.array(timing['B0']['process_means_ms'])/timing[v]['process_means_ms']
        boot=np.median(ratios[bootstrap],axis=1);lo,hi=np.quantile(boot,[.025,.975])
        timing[v]['paired_speedup']={'ratios':ratios.tolist(),'median':float(np.median(ratios)),
          'bootstrap_95':[float(lo),float(hi)],'speed_gate':bool(np.median(ratios)>=1.05 and lo>1)}
    frames=protocol['quality']['checkpoints'];fields={'particle_x':'x','particle_v':'v','particle_F':'F','particle_F_trial':'F'}
    stress={v:{(f,n):[] for f in frames for n in ['particle_stress','particle_C']} for v in variants if v!='B0'}
    for v in variants:
        if v=='B0':continue
        rows=[];passed=True
        for i in range(5):
            for frame in frames:
                stem=f'frame_{frame:04}.npz'
                with np.load(folder/f'quality_B0_{i:02}'/stem,allow_pickle=False) as b, np.load(folder/f'quality_{v}_{i:02}'/stem,allow_pickle=False) as c:
                    row={'trial':i,'frame_one_based':frame+1,'state':{},'finite':True}
                    for name in c.files:
                        row['finite'] &= bool(np.isfinite(c[name]).all())
                    row['mass_identical']=bool(np.array_equal(b['particle_mass'],c['particle_mass']))
                    for name,gate in fields.items():
                        m=metric(c[name],b[name]);rule=protocol['quality'][gate]
                        m['pass']=m['max_abs']<=rule['max'] and m['rmse']<=rule['rmse'];row['state'][name]=m
                    image=metric(c['image'],b['image']);mae=float(np.mean(abs(c['image'].astype('float64')-b['image'])))
                    psnr=1000.0 if image['rmse']==0 else float(-20*np.log10(image['rmse']))
                    row['image']={'psnr_db':psnr,'mae':mae,'pass':psnr>=40 and mae<=0.005}
                    row['primary_pass']=row['finite'] and row['mass_identical'] and row['image']['pass'] and all(m['pass'] for m in row['state'].values())
                    passed &= row['primary_pass']
                    with np.load(root/'calibration-3080ti-20261026'/f'b0_{i:02}'/stem,allow_pickle=False) as ref:
                        for name in ['particle_stress','particle_C']:
                            control=metric(b[name],ref[name]);candidate=metric(c[name],ref[name])
                            direct=metric(c[name],b[name]);row['state'][name]=direct
                            stress[v][(frame,name)].append(candidate['relative_l2']-control['relative_l2'])
                    rows.append(row)
        extra=[]
        for (frame,name),values in stress[v].items():
            x=np.array(values);boot=np.mean(x[bootstrap],axis=1)
            upper=float(np.quantile(boot,protocol['quality']['stress_C']['upper_quantile']))
            extra.append({'frame_one_based':frame+1,'field':name,'paired_excess_relative_l2':values,
                          'mean':float(x.mean()),'upper':upper,'margin':0.001,'pass':upper<=0.001})
        noninferiority=all(r['pass'] for r in extra)
        quality[v]={'primary_pass':bool(passed),'stress_C_noninferiority_pass':bool(noninferiority),
                    'all_engineering_gates':bool(passed and noninferiority),'checkpoint_comparisons':rows,
                    'stress_C_noninferiority':extra,'not_ground_truth_physical_accuracy':True}
    result={'timing':timing,'quality':quality,'trials':5,'timing_frames_per_process':20,
            'gate_scope':'proposed engineering criteria, not real-world physical accuracy',
            'qualified':{v:bool(timing[v]['paired_speedup']['speed_gate'] and quality[v]['all_engineering_gates']) for v in variants if v!='B0'}}
    (folder/'analysis.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for v in variants:
        print(v,'median_ms',timing[v]['median_process_mean_ms'],'paired',timing[v].get('paired_speedup'),
              'quality',None if v=='B0' else (quality[v]['primary_pass'],quality[v]['stress_C_noninferiority_pass']),flush=True)

if __name__=='__main__':main()
