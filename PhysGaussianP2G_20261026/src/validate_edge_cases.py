"""GPU correctness checks for partial warps, masks, current keys and boundaries."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import warp as wp

root=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(exist_ok=False)
source=root/'project/PhysGaussianPrep/runtime/PhysGaussian'
sys.path[:0]=[str(source/'mpm_solver_warp'),str(root/'optimization')]
import mpm_utils as mu
from p2g_optimization import Optimization,load_cuda
wp.init();wp.config.verify_cuda=False;wp.ScopedTimer.enabled=False
dataset=root/'historical-H15';manifest=json.loads((dataset/'INPUT_MANIFEST.json').read_text())
file=dataset/manifest['inputs'][0]['path'];meta=json.loads((file.parent/'micro.json').read_text())
with np.load(file,allow_pickle=False) as z:original={k:z[k].copy() for k in z.files}
ext=load_cuda();rng=np.random.default_rng(20261026);rows=[]
cases=[('n1',1,0.),('n7',7,0.),('n31',31,0.),('n32',32,0.),('n33',33,0.),
       ('n65',65,0.),('mixed_mask',33,0.),('all_masked',33,0.),
       ('damping_half',33,.5),('damping_negative',33,-1.),
       ('truncation_near_zero',33,0.),('high_valid_boundary',33,0.),
       ('cached_A_B_A',33,0.),('masked_out_of_bounds',33,0.),('out_of_bounds_rejected',33,0.)]
for name,n,damping in cases:
    initial={k:(v[:n].copy() if v.shape[0]==meta['dim'] else v[:6*n].copy() if k in ['state.particle_cov','state.particle_init_cov'] else v.copy()) for k,v in original.items()}
    initial['state.particle_x'][:]=np.array([.41,.41,.41],np.float32)
    initial['state.particle_v'][:]=rng.normal(0,.3,(n,3))
    initial['state.particle_C'][:]=rng.normal(0,.05,(n,3,3))
    initial['state.particle_stress'][:]=rng.normal(0,.1,(n,3,3))
    initial['state.particle_mass'][:]=rng.uniform(.001,.01,n)
    initial['state.particle_vol'][:]=.001
    initial['state.particle_selection'][:]=0
    initial['state.grid_m'][:]=0;initial['state.grid_v_in'][:]=0
    if name=='mixed_mask':initial['state.particle_selection'][::3]=1
    if name=='all_masked':initial['state.particle_selection'][:]=1
    if name=='truncation_near_zero':initial['state.particle_x'][:]=.008
    if name=='high_valid_boundary':initial['state.particle_x'][:]=(meta['scalars']['model.n_grid']-1.75)*meta['scalars']['model.dx']
    if 'out_of_bounds' in name:
        initial['state.particle_x'][0]=20.
        if name.startswith('masked'):initial['state.particle_selection'][0]=1
    if name=='cached_A_B_A':
        initial['state.particle_x'][:,0]=np.where(np.arange(n)%3==1,.53,.41)
    def construct(values):
        objs={'state':mu.MPMStateStruct(),'model':mu.MPMModelStruct()};arrays={}
        for group,obj in objs.items():
            for field,var in obj._cls.vars.items():
                key=group+'.'+field
                if key in values:
                    arr=wp.array(values[key],dtype=var.type.dtype,device='cuda:0');setattr(obj,field,arr);arrays[key]=arr
                else:
                    val=damping if key=='model.rpic_damping' else meta['scalars'][key]
                    setattr(obj,field,var.type(*val) if isinstance(val,list) else val)
        return objs['state'],objs['model'],arrays
    expected=None
    if name!='out_of_bounds_rejected':
        state,model,arrays=construct(initial)
        wp.launch(mu.p2g_apic_with_stress,dim=n,inputs=[state,model,meta['dt']],device='cuda:0');wp.synchronize()
        expected={k:v.numpy().copy() for k,v in arrays.items()}
    for variant in ['S1','C0','G1','G2']:
        state,model,arrays=construct(initial);op=Optimization(source,variant,extension=ext,group_size=8)
        if name=='cached_A_B_A' and variant=='G2':
            saved=initial['state.particle_x'].copy()
            arrays['state.particle_x'].assign(np.full((n,3),.41,dtype=np.float32))
            op.sorted_order(state,model);op.calls=1
            arrays['state.particle_x'].assign(saved)
        op.execute(state,model,meta['dt']);wp.synchronize()
        if name=='out_of_bounds_rejected':
            try:op.check()
            except RuntimeError as e:
                if 'out of grid bounds' not in str(e):raise
                rows.append({'case':name,'variant':variant,'expected_rejection':True,'pass':True});continue
            raise RuntimeError('missing boundary rejection')
        op.check();comparison={}
        for key,value in arrays.items():
            got=value.numpy()
            if key in ['state.grid_m','state.grid_v_in']:
                d=got.astype('float64')-expected[key]
                comparison[key]={'max_abs':float(abs(d).max()),'allclose':bool(np.allclose(got,expected[key],atol=1e-6,rtol=1e-4))}
                if not comparison[key]['allclose']:raise RuntimeError('grid mismatch '+name+' '+variant)
            elif not np.array_equal(got,initial[key]):raise RuntimeError('unexpected write '+name+' '+key)
            if not np.isfinite(got).all():raise RuntimeError('nonfinite '+name)
        rows.append({'case':name,'variant':variant,'comparisons':comparison,'pass':True})
    print('PASS',name,flush=True)
(out/'result.json').write_text(json.dumps({'status':'PASS','cases':len(cases),'rows':rows,'scope':'synthetic branch correctness, not performance or physical validation'},indent=2))
