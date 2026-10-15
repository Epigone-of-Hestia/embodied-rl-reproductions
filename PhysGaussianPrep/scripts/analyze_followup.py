"""Machine-readable, process-level overhead and all-pairs multitime quality."""
import argparse
from collections import defaultdict
import itertools
import json
import math
from pathlib import Path
import statistics


def stats(values):
    import numpy as np
    if not values:
        return {'n':0,'values':[],'mean':None,'median':None,'min':None,'max':None,'std_sample':None}
    return {'n':len(values),'values':values,'mean':float(np.mean(values)),
            'median':float(np.median(values)),'min':min(values),'max':max(values),
            'std_sample':float(np.std(values,ddof=1)) if len(values)>1 else None}


def errors(x,y,image=False):
    import numpy as np
    delta=x-y
    square=float(np.einsum('i,i->',delta.ravel(),delta.ravel()))
    denom=float(np.einsum('i,i->',x.ravel(),x.ravel()))
    row={'max':float(np.max(np.abs(delta))),'rmse':math.sqrt(square/delta.size),
         'relative_l2':math.sqrt(square/max(denom,1e-60))}
    if image:
        row.update({'mae':float(np.mean(np.abs(delta))),
                    'psnr_db':-10*math.log10(square/delta.size) if square else None,
                    'identical':square==0})
    return row


def overhead(path):
    import cv2
    import numpy as np
    queue=json.loads((path/'queue.json').read_text())
    if queue['status']!='COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN':raise RuntimeError('Overhead queue incomplete')
    external=[r for r in queue['runs'] if r['spec']['label'].startswith('external_')]
    slopes={};fits={}
    for mode in ['bare','full']:
        rows=[r for r in external if r['spec']['mode']==mode]
        x=np.array([r['spec']['frames'] for r in rows],dtype=float);y=np.array([r['external_s'] for r in rows])
        slope,intercept=np.polyfit(x,y,1);residual=y-(slope*x+intercept)
        per_repeat=[]
        for repeat in range(5):
            subset=[r for r in rows if int(r['spec']['label'].split('_')[-1])==repeat]
            per_repeat.append(float(np.polyfit([r['spec']['frames'] for r in subset],[r['external_s'] for r in subset],1)[0])*1000)
        slopes[mode]=per_repeat
        fits[mode]={'slope_ms_per_frame':float(slope)*1000,'intercept_s':float(intercept),
                    'residuals_s':residual.tolist(),'residual_rmse_s':float(np.sqrt(np.mean(residual**2))),
                    'per_repeat_slope_ms':stats(per_repeat),
                    'frame_count_external_s':{str(n):stats([r['external_s'] for r in rows if r['spec']['frames']==n]) for n in [25,65,125]}}
    paired=[f-b for f,b in zip(slopes['full'],slopes['bare'])]
    rng=np.random.default_rng(42)
    bootstrap=np.mean(rng.choice(paired,size=(10000,5),replace=True),axis=1)
    safe=[];png=[]
    for r in range(5):
        means={}
        initials=[]
        for mode in ['minimal','full']:
            data=json.loads((path/('safe_%s_%02d'%(mode,r))/'result.json').read_text())
            means[mode]=statistics.mean(f['host_frame_ms'] for f in data['frames'] if not f['warmup'])
            initials.append(data['snapshots']['initial']['arrays'])
        if initials[0]!=initials[1]:raise RuntimeError('Safe paired initial mismatch')
        safe.append({'repeat':r,'minimal_ms':means['minimal'],'full_ms':means['full'],
                     'full_over_minimal':means['full']/means['minimal'],'delta_ms':means['full']-means['minimal']})
        for n in [25,65,125]:
            paths=[path/('external_%s_%03d_%02d'%(mode,n,r))/'images'/('%04d.png'%(n-1)) for mode in ['bare','full']]
            data=[cv2.imread(str(p)).astype('float64')/255 for p in paths]
            png.append({'repeat':r,'frames':n,**errors(*data,image=True)})
    return {'external_process_fits':fits,'paired_slope_delta_ms':stats(paired),
            'paired_cluster_bootstrap_mean_delta_95pct_ms':np.percentile(bootstrap,[2.5,97.5]).tolist(),
            'safe_frame_pairs':safe,'safe_full_over_minimal':stats([r['full_over_minimal'] for r in safe]),
            'bare_full_last_png':png,
            'interpretation':'External slope includes all frame-count-dependent work. Bare official statements have no explicit added Warp/Torch dependencies, so external slope difference is descriptive, not a clean instrumentation-cost estimate. Minimum/full safe pairing isolates stage contexts with identical boundaries and snapshots. Five independent process repeats, not frame-level pseudo-replication. Common seed/Taichi4GiB adapter and 200ms GPU sampling in all groups; retained caches.'}


def quality(path):
    import numpy as np
    queue=json.loads((path/'queue.json').read_text())
    if queue['status']!='COMPLETED_REVIEW_REQUIRED_NO_SHUTDOWN':raise RuntimeError('Quality queue incomplete')
    labels=[r['spec']['label'] for r in queue['runs']]
    reports={label:json.loads((path/label/'result.json').read_text()) for label in labels}
    initials=[v['snapshots']['initial']['arrays'] for v in reports.values()]
    if not all(row==initials[0] for row in initials):raise RuntimeError('Long initial state mismatch')
    result={'initial_identical_11_arrays':True,'snapshots':[],'failures':[],
            'thresholds':{'particle_x':{'max':1e-3,'rmse':1e-4},'particle_v':{'max':1e-2,'rmse':1e-3},
                          'particle_F':{'max':1e-2,'rmse':1e-3},'image':{'psnr_db_min':40,'mae_max':.005}},
            'stress_C':'Natural variation measured, no physical-equivalence threshold or mechanism attribution invented.'}
    for frame in [0,5,31,64,95,124]:
        print('QUALITY_FRAME',frame,flush=True)
        data={label:{k:v.astype('float64') for k,v in np.load(path/label/('frame_%04d.npz'%frame)).items()} for label in labels}
        mass=[]
        for label in labels:
            snapshot=reports[label]['snapshots']['frame_%04d'%frame]
            initial_mass=reports[label]['snapshots']['initial']['mass_sum']
            if snapshot['mass_sum']!=initial_mass:result['failures'].append({'mass_drift':label,'frame':frame})
            mass.append({'label':label,'mass_sum':snapshot['mass_sum']})
        pairs=[]
        for left,right in itertools.combinations(labels,2):
            lvar=reports[left]['variant'];rvar=reports[right]['variant']
            category='cross' if lvar!=rvar else 'within_'+lvar
            metrics={k:errors(data[left][k],data[right][k],k=='image') for k in data[left]}
            for key,t in result['thresholds'].items():
                e=metrics[key]
                passed=(e['identical'] or (e['psnr_db']>=40 and e['mae']<=.005)) if key=='image' else e['max']<=t['max'] and e['rmse']<=t['rmse']
                if not passed:result['failures'].append({'left':left,'right':right,'frame':frame,'array':key,**e})
            pairs.append({'left':left,'right':right,'category':category,'metrics':metrics})
        aggregates={}
        for cat in ['within_original','within_diagnostics-off','cross']:
            subset=[p for p in pairs if p['category']==cat]
            aggregates[cat]={k:{metric:stats([p['metrics'][k][metric] for p in subset if p['metrics'][k][metric] is not None])
                for metric in ['max','rmse','relative_l2']+(['psnr_db','mae'] if k=='image' else [])} for k in data[labels[0]]}
        result['snapshots'].append({'frame':frame,'physical_time_s':(frame+1)*.04,'mass':mass,'pairs':pairs,'aggregate':aggregates})
        del data
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--overhead',type=Path,required=True)
    p.add_argument('--quality',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    report={'overhead':overhead(a.overhead),'quality':quality(a.quality)}
    report['status']='PASS_ENGINEERING_GATES_NOT_PHYSICAL_EQUIVALENCE' if not report['quality']['failures'] else 'FAIL_QUALITY'
    a.output.write_text(json.dumps(report,indent=2,allow_nan=False))
    print(report['status'],flush=True)
    return bool(report['quality']['failures'])


if __name__=='__main__':raise SystemExit(main())
