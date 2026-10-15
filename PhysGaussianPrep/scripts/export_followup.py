"""Export lightweight evidence only; leave models and all NPZ on the server."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import shutil
import statistics

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def summary(values):
    return {'n':len(values),'values':values,'mean':statistics.mean(values),
            'median':statistics.median(values),'min':min(values),'max':max(values),
            'sample_std':statistics.stdev(values) if len(values)>1 else None}


def main():
    import numpy as np
    p=argparse.ArgumentParser()
    p.add_argument('--overhead',required=True)
    p.add_argument('--quality',required=True)
    p.add_argument('--remaining',required=True)
    p.add_argument('--traces',required=True)
    p.add_argument('--pilot',required=True)
    p.add_argument('--diagnostic',default='grid64-diagnostic-v1')
    p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args()
    dest=a.destination.resolve();dest.mkdir(exist_ok=False,parents=True)
    source=ROOT/'runtime/followup_20261015'
    tags=[a.pilot,a.overhead,a.quality,a.remaining,a.traces]+([a.diagnostic] if a.diagnostic else [])
    inventory={};copied={};runs={}
    for tag in tags:
        folder=source/tag
        marker=folder/('controller.json' if tag==a.remaining else 'queue.json')
        state=json.loads(marker.read_text())
        if not state['status'].startswith('COMPLETED'):raise RuntimeError('Incomplete '+tag)
        for f in sorted(folder.rglob('*')):
            if not f.is_file():continue
            rel=f.relative_to(source)
            item={'bytes':f.stat().st_size,'sha256':sha(f),'cloud_path':str(f)}
            inventory[str(rel)]=item
            keep=f.suffix in {'.json','.log'}
            if f.suffix=='.png':
                run=f.parent.parent.name
                # Keep selected representative images, not every trajectory PNG.
                is_long=tag==a.quality and run in {'original_00','diagnostics-off_00'}
                is_scale=tag==a.remaining and (run.endswith('_00') or run.startswith('pilot_'))
                is_pilot_or_trace=tag in {a.pilot,a.traces}
                frame=int(f.stem)
                keep=(is_long and frame in {0,5,31,64,95,124}) or ((is_scale or is_pilot_or_trace) and f==sorted(f.parent.glob('*.png'))[-1])
            if keep:
                target=dest/'raw'/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,target)
                copied[str(target.relative_to(dest))]=item
        if tag!=a.diagnostic:
            for f in folder.glob('*/result.json'):
                runs[tag+'/'+f.parent.name]=json.loads(f.read_text())
    (dest/'cloud_inventory.json').write_text(json.dumps({'files':inventory,'policy':'NPZ/models remain cloud-only; JSON/logs and selected PNGs copied','copied':copied},indent=2))
    # Process-level summaries; do not treat correlated frames/calls as processes.
    controller=json.loads((source/a.remaining/'controller.json').read_text())
    failed_branches=controller.get('failed_scaling_branches',{})
    micro={};scaling=defaultdict(list);trace={};gates=[];closure=[];long_timing=defaultdict(list);expected_failed=[]
    for label,run in runs.items():
        if not run['status'].startswith('COMPLETED'):
            failed_name=label.split('/')[-1].removeprefix('pilot_')
            if label.startswith(a.remaining+'/pilot_') and failed_name in failed_branches:
                expected_failed.append({'run':label,'status':run['status'],'error':run.get('error')})
            else:gates.append({'failed_result':label})
        for snap,info in run.get('snapshots',{}).items():
            raw_entry=inventory.get(label+'/'+snap+'.npz',{})
            if raw_entry.get('sha256')!=info['file_sha256'] or raw_entry.get('bytes')!=info['bytes']:
                gates.append({'snapshot_bytes_changed':label,'snapshot':snap})
        if run['mode']=='full':
            for frame in run['frames']:
                if frame.get('profiled') or frame.get('micro_frame'):continue
                fraction=frame['outside_stage_ms']/frame['host_frame_ms']
                closure.append({'run':label,'frame':frame['frame'],'outside_fraction':fraction,'overlap_ms':abs(frame['stage_overlap_ms'])})
                if abs(frame['stage_overlap_ms'])>1e-5 or fraction>.01:gates.append({'host_closure':label,'frame':frame['frame'], 'outside_fraction':fraction})
        if label.startswith(a.quality+'/'):
            eligible=[f['host_frame_ms'] for f in run['frames'] if not any(f.get(k) for k in ['warmup','snapshot_frame','after_snapshot','profiled','micro_frame'])]
            long_timing[run['variant']].append({'run':label,'eligible_frame_count':len(eligible),'mean_ms':statistics.mean(eligible),
                'excluded_snapshot_total_ms':sum(r['excluded_ms'] for r in run['snapshots'].values())})
        if label.startswith(a.remaining+'/micro_') and not label.endswith('micro_pilot'):
            for entry in run['micro']:
                info=json.loads((Path(entry['path'])/'micro.json').read_text())
                rows=[r for r in info['rows'] if not r['warmup']]
                if len(rows)!=100 or info['warmup']!=20:gates.append({'micro_count':label})
                replay_pass=all(r['all_input_hashes_match'] and all(v['allclose'] for v in r['output'].values()) for r in info['rows'])
                if not replay_pass or info['stream']!=info['event_stream'] or info['replay_tolerance']!={'atol':1e-6,'rtol':1e-4}:
                    gates.append({'micro_replay_stream_or_tolerance':label,'frame':entry['frame']})
                key=str(entry['frame'])
                micro.setdefault(key,[]).append({'run':label,'device_ms':summary([r['device_ms'] for r in rows]),
                    'synchronized_host_ms':summary([r['synchronized_host_ms'] for r in rows]),
                    'restore_ms':summary([r['restore_ms'] for r in rows]),
                    'hash_and_host_copy_ms':summary([r['hash_and_host_copy_ms'] for r in rows]),
                    'input_hash_identity':hashlib.sha256(json.dumps(info['array_inventory'],sort_keys=True).encode()).hexdigest(),
                    'all_replay_checks_pass':replay_pass})
        suffix=label.split('/')[-1]
        if label.startswith(a.remaining+'/') and not suffix.startswith(('micro','pilot')):
            factor=suffix.rsplit('_',1)[0]
            expected_particles={'particles25':42888,'particles50':85776}.get(factor,171553)
            expected_grid={'grid32':32,'grid64':64}.get(factor,50)
            expected_edge={'image400':400,'image1200':1200}.get(factor,800)
            actual=run['actual']
            if actual['particles']!=expected_particles or actual['grid']!=expected_grid or actual['grid_shape']!=[expected_grid]*3 or actual['resolution']!=[3,expected_edge,expected_edge] or abs(actual['dx']-2/expected_grid)>1e-10 or actual['dt']!=.0001 or actual['substeps']!=400:
                gates.append({'scaling_actual_parameter_mismatch':label,'actual':actual})
            frames=[r for r in run['frames'] if not r['warmup'] and not r.get('profiled') and not r.get('snapshot_frame') and not r.get('after_snapshot')]
            if len(frames)!=20:gates.append({'scale_frame_count':label,'actual':len(frames)})
            stages=defaultdict(list)
            measured={r['frame'] for r in frames}
            for row in run['stages']:
                if row['frame'] in measured and row['parent'] is None:stages[row['phase']].append(row['host_elapsed_ms'])
            last=max(run['snapshots'],key=lambda s:-1 if s=='initial' else int(s.split('_')[-1]))
            with np.load(source/label/(last+'.npz')) as state:
                pos=state['particle_x'].astype('float64');v=state['particle_v'].astype('float64');grid=run['actual']['grid'];dx=run['actual']['dx']
                base=np.trunc(pos/dx-.5).astype('int64')
                bounds={'position_min':pos.min(axis=0).tolist(),'position_max':pos.max(axis=0).tolist(),
                    'p2g_base_min':base.min(axis=0).tolist(),'p2g_base_max':base.max(axis=0).tolist(),
                    'stencil_in_grid':bool((base>=0).all() and (base+2<grid).all()),
                    'max_speed':float(np.linalg.norm(v,axis=1).max()),'dt':run['actual']['dt']}
                if not bounds['stencil_in_grid']:gates.append({'stencil_out_of_bounds':label})
            scaling[factor].append({'run':label,'actual':run['actual'],'frame_ms':statistics.mean(r['host_frame_ms'] for r in frames),
                'stages_ms':{k:statistics.mean(values) for k,values in stages.items()},'bounds':bounds,
                'initial_identity':run['snapshots']['initial']['arrays'],
                'initial_mass_sum':run['snapshots']['initial']['mass_sum'],
                'particle_selection':run.get('particle_selection'),'camera_scaling':run.get('camera_scaling')})
        if label.startswith(a.traces+'/'):
            trace[label]=run.get('trace',{})
            if trace[label].get('analysis',{}).get('status')!='ATTRIBUTION_READY':gates.append({'trace_attribution':label})
    for factor,rows in scaling.items():
        if len(rows)!=5:gates.append({'scaling_process_count':factor,'n':len(rows)})
    for frame,rows in micro.items():
        if len(rows)!=5:gates.append({'micro_process_count':frame,'n':len(rows)})
    baseline=scaling.get('baseline',[])
    base_initial=baseline[0]['initial_identity'] if baseline else None
    for factor in ['image400','image1200']:
        for row in scaling.get(factor,[]):
            if row['initial_identity']!=base_initial:gates.append({'resolution_changes_initial_state':row['run']})
    memory={}
    for row in controller['runs']:
        vals=[]
        for sample in row.get('memory_samples',[]):
            try:vals.append(float(sample['sample'].split(',')[0]))
            except (ValueError,KeyError):pass
        if vals:memory[row['label']]={'sampled_max_MiB':max(vals),'samples':len(vals),'cadence':'200ms sleep + query latency, whole GPU, may miss peaks'}
    overhead_queue=json.loads((source/a.overhead/'queue.json').read_text())
    external={r['spec']['label']:r['external_s'] for r in overhead_queue['runs']}
    safe_external=[];safe_quality=[]
    from analyze_followup import errors
    for r in range(5):
        times={mode:external['safe_%s_%02d'%(mode,r)] for mode in ['minimal','full']}
        safe_external.append({'repeat':r,'minimal_s':times['minimal'],'full_s':times['full'],
                              'delta_s':times['full']-times['minimal'],'full_over_minimal':times['full']/times['minimal']})
        data=[]
        for mode in ['minimal','full']:
            with np.load(source/a.overhead/('safe_%s_%02d'%(mode,r))/'frame_0024.npz') as state:
                data.append({k:state[k].astype('float64') for k in ['particle_x','particle_v','particle_F','image']})
        metrics={k:errors(data[0][k],data[1][k],k=='image') for k in data[0]}
        for k,m in metrics.items():
            passed=(m['identical'] or (m['psnr_db']>=40 and m['mae']<=.005)) if k=='image' else m['max']<=(1e-3 if k=='particle_x' else 1e-2) and m['rmse']<=(1e-4 if k=='particle_x' else 1e-3)
            if not passed:gates.append({'safe_pair_quality':r,'array':k,**m})
        safe_quality.append({'repeat':r,'metrics':metrics})
    payload={'status':('COMPLETED_WITH_FAILED_SCALING_BRANCHES' if failed_branches else 'PASS_ALL_IMPLEMENTED_GATES') if not gates else 'REVIEW_FAILURES',
             'failures':gates,'source_tags':tags,'run_count':len(runs),
             'successful_runs':sum(run['status'].startswith('COMPLETED') for run in runs.values()),
             'expected_failed_runs':expected_failed,
             'trajectory_frames_nominal':sum(run['config']['frame_num'] for run in runs.values()),
             'trajectory_frames_completed':sum(len(run['frames']) if run['mode']!='bare' else run.get('output_check',{}).get('png_count',0) for run in runs.values()),'micro':micro,
             'micro_across_process_medians':{k:summary([r['device_ms']['median'] for r in rows]) for k,rows in micro.items()},
             'micro_inputs':'Each process independently captures the same trajectory indices; input is byte-identical across invocations inside a process. Cross-process late states may differ from atomic reductions; hashes retained, not claimed globally identical.',
             'scaling':dict(scaling),'scaling_frame_ms':{k:summary([r['frame_ms'] for r in rows]) for k,rows in scaling.items()},
             'long_timing':dict(long_timing),'safe_external_process_pairs':safe_external,'safe_pair_quality':safe_quality,
             'host_closure':{'n_frames':len(closure),'max_outside_fraction':max(r['outside_fraction'] for r in closure),
                             'max_overlap_ms':max(r['overlap_ms'] for r in closure)},
             'timing_boundary':'Frame windows exclude per-frame budget reduction, final JSON serialization and state snapshots; external process measurements include them. Safe external pairs still include startup/exit variance and are not exact steady-state cost.',
             'resolution_scope':'Actual raster/output dimensions and effective focal pixels change; FOV/pose/projection remain fixed. Unused camera placeholder image allocation remains original 800x800, so sampled memory is not a fully resized ground-truth-camera buffer experiment.',
             'representative_traces':trace,'memory':memory,'failed_scaling_branches':controller.get('failed_scaling_branches',{}),
             'grid64_diagnostic':json.loads((source/a.diagnostic/'guarded/guard_diagnostic.json').read_text()) if a.diagnostic else None,
             'raw_file_count':len(inventory),'exported_file_count':len(copied),'power_operations':'NONE'}
    (dest/'summary.json').write_text(json.dumps(payload,indent=2,allow_nan=False))
    # Keep selected current provenance (no credentials, environment dump or model).
    shutil.copyfile(ROOT/'runtime/assets/asset_manifest.json',dest/'asset_manifest.json')
    shutil.copyfile(source/'CPU_tests_50.log',dest/'CPU_tests_50.log')
    shutil.copyfile(source/'provenance.json',dest/'provenance.json')
    if (source/'dvfs_observations.jsonl').exists():
        shutil.copyfile(source/'dvfs_observations.jsonl',dest/'dvfs_observations.jsonl')
    print(json.dumps({k:v for k,v in payload.items() if k in {'status','failures','run_count','raw_file_count','exported_file_count'}},indent=2))
    return bool(gates)


if __name__=='__main__':raise SystemExit(main())
