"""Restore complete N15 state and compare B0/S1/C0/G1. No random inputs."""
from pathlib import Path
import argparse,ctypes,hashlib,json,sys,time
import numpy as np
import torch
import warp as wp

def atomic(path,data):
    t=path.with_suffix('.tmp');t.write_text(json.dumps(data,indent=2,allow_nan=False));t.replace(path)

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--warmup',type=int,default=0);p.add_argument('--repeats',type=int,default=1)
    p.add_argument('--variants',default='B0,S1,C0,G1');p.add_argument('--limit',type=int,default=15)
    p.add_argument('--group-size',type=int,default=32)
    p.add_argument('--dataset',type=Path)
    p.add_argument('--fast-checks',action='store_true',help='GPU byte equality every restore; CPU SHA still checked at dataset load')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    source=a.root/'project/PhysGaussianPrep/runtime/PhysGaussian'
    sys.path.insert(0,str(source/'mpm_solver_warp'))
    import mpm_utils as mu
    from p2g_optimization import Optimization,load_cuda
    wp.init();wp.config.verify_cuda=False;wp.ScopedTimer.enabled=False
    variants=a.variants.split(',');ext=load_cuda() if any(v in ['C0','G1','G2'] for v in variants) else None
    dataset=a.dataset or a.root/'baseline-fixtures-3080ti-v2'
    manifest=json.loads((dataset/'INPUT_MANIFEST.json').read_text())
    report={'status':'RUNNING','dataset':manifest['dataset'],'args':vars(a)|{'root':str(a.root),'output':str(a.output),'dataset':str(dataset)},'rows':[],
            'scope':'complete frozen-state replay; event interval includes key/sort/launch overhead; host checks excluded'}
    atomic(a.output/'result.json',report)
    try:
        for entry in manifest['inputs'][:a.limit]:
            file=dataset/entry['path'];meta=json.loads((file.parent/'micro.json').read_text())
            if hashlib.sha256(file.read_bytes()).hexdigest()!=entry['sha256']:raise RuntimeError('input file hash mismatch')
            structs={'state':mu.MPMStateStruct(),'model':mu.MPMModelStruct()};arrays={}
            with np.load(file,allow_pickle=False) as z:
                initial={k:z[k].copy() for k in z.files}
            for group,obj in structs.items():
                for field,var in obj._cls.vars.items():
                    key=group+'.'+field
                    if key in initial:
                        value=wp.array(initial[key],dtype=var.type.dtype,device='cuda:0');setattr(obj,field,value);arrays[key]=value
                    elif key in meta['scalars']:
                        value=meta['scalars'][key]
                        setattr(obj,field,var.type(*value) if isinstance(value,list) else value)
                    else:raise RuntimeError('incomplete struct field '+key)
            state,model=structs['state'],structs['model'];dt=meta['dt']
            before={k:wp.clone(v) for k,v in arrays.items()};wp.synchronize()
            with np.load(file.parent/'sequential_output.npz',allow_pickle=False) as z:reference={k:z[k].copy() for k in z.files}
            stream=wp.get_stream('cuda:0');external=torch.cuda.ExternalStream(stream.cuda_stream,device=0)
            gpu={k:wp.to_torch(v) for k,v in arrays.items()}
            saved_gpu={k:wp.to_torch(v) for k,v in before.items()}
            with torch.cuda.stream(external):
                reference_gpu={k:torch.as_tensor(reference[k],device='cuda').double() for k in ['state.grid_m','state.grid_v_in']}
            torch.cuda.synchronize()
            expected={k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in initial.items()}
            def host():return {k:v.numpy().copy() for k,v in arrays.items()}
            def restore():
                for k,v in arrays.items():wp.copy(v,before[k],stream=stream)
                for group,obj in structs.items():
                    for field,var in obj._cls.vars.items():
                        key=group+'.'+field
                        if key in meta['scalars']:
                            v=meta['scalars'][key];setattr(obj,field,var.type(*v) if isinstance(v,list) else v)
                wp.synchronize()
            for variant in variants:
                op=None if variant=='B0' else Optimization(source,variant,extension=ext,group_size=a.group_size)
                def run():
                    if op:return op.execute(state,model,dt)
                    return wp.launch(mu.p2g_apic_with_stress,dim=meta['dim'],inputs=[state,model,dt],device='cuda:0')
                # Compile/allocate before timed repetitions, using a restored input.
                restore();run();wp.synchronize()
                if op:op.check()
                samples=[]
                for i in range(a.warmup+a.repeats):
                    restore()
                    if a.fast_checks:
                        with torch.cuda.stream(external):ok=torch.stack([torch.all(v.view(torch.uint8)==saved_gpu[k].view(torch.uint8)) for k,v in gpu.items()]).all()
                        if not bool(ok.item()):raise RuntimeError('GPU bitwise restoration drift')
                    else:
                        restored=host()
                        if any(hashlib.sha256(v.tobytes()).hexdigest()!=expected[k] for k,v in restored.items()):raise RuntimeError('restoration drift')
                    begin=torch.cuda.Event(enable_timing=True);middle=torch.cuda.Event(enable_timing=True);end=torch.cuda.Event(enable_timing=True)
                    begin.record(external)
                    sorted_now=False
                    if op:
                        sorted_now=variant!='G2' or op.calls%16==0
                        op.sorted_order(state,model);middle.record(external);op.calls+=1;op.run_sorted(state,model,dt)
                    else:middle.record(external);run()
                    end.record(external);end.synchronize()
                    if op:op.check()
                    actual=gpu if a.fast_checks else host();comparison={}
                    for k,v in actual.items():
                        if a.fast_checks:
                            with torch.cuda.stream(external):
                                if not bool(torch.isfinite(v).all().item()):raise RuntimeError('nonfinite output '+k)
                                if k in reference_gpu:
                                    diff=v.double()-reference_gpu[k]
                                    comparison[k]={'max_abs':float(diff.abs().max().item()),'rmse':float((diff.square().mean().sqrt()).item()),'allclose':bool((diff.abs()<=1e-6+1e-4*reference_gpu[k].abs()).all().item())}
                                elif not torch.equal(v.view(torch.uint8),saved_gpu[k].view(torch.uint8)):raise RuntimeError('unexpected byte-level write '+k)
                            continue
                        if not np.isfinite(v).all():raise RuntimeError('nonfinite output '+k)
                        if k in ['state.grid_m','state.grid_v_in']:
                            diff=v.astype('float64')-reference[k]
                            comparison[k]={'max_abs':float(abs(diff).max()),'rmse':float(np.sqrt(np.mean(diff*diff))),
                                           'allclose':bool(np.allclose(v,reference[k],atol=1e-6,rtol=1e-4))}
                        elif hashlib.sha256(v.tobytes()).hexdigest()!=expected[k]:raise RuntimeError('unexpected write '+k)
                    row={'input':entry['path'],'variant':variant,'iteration':i,'warmup':i<a.warmup,'gpu_interval_ms':begin.elapsed_time(end),
                         'keys_sort_ms':begin.elapsed_time(middle),'scatter_ms':middle.elapsed_time(end),'sort_performed':sorted_now,'comparisons':comparison}
                    report['rows'].append(row)
                    with (a.output/'samples.jsonl').open('a') as raw:raw.write(json.dumps(row)+'\n')
                    if (i+1)%20==0 or i+1==a.warmup+a.repeats:atomic(a.output/'result.json',report)
                    if not all(x['allclose'] for x in comparison.values()):raise RuntimeError('frozen output tolerance failed '+variant)
                    if i>=a.warmup:samples.append(row['gpu_interval_ms'])
                print('VALIDATED',entry['path'],variant,'median_ms',float(np.median(samples)),flush=True)
        report['status']='PASS';atomic(a.output/'result.json',report)
    except Exception as e:
        report['status']='FAILED';report['error']=str(e);atomic(a.output/'result.json',report);raise

if __name__=='__main__':main()
