"""CPU-only tensor/constitutive diagnostics. No Torch/Warp/GPU import."""
from pathlib import Path
import os,json,sys,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np
root=Path(sys.argv[1]);out=root/'diagnosis_cpu_20261027';out.mkdir(exist_ok=False)
dataset=root/'baseline-fixtures-3080ti-v2';manifest=json.loads((dataset/'INPUT_MANIFEST.json').read_text())
file=dataset/manifest['inputs'][0]['path'];meta=json.loads((file.parent/'micro.json').read_text())
if meta['scalars']['model.material']!=0:raise RuntimeError('FCR diagnosis valid only for elastic material 0')
with np.load(file,allow_pickle=False) as z:mu=z['model.mu'].astype('float64');lam=z['model.lam'].astype('float64')
ids=np.linspace(0,len(mu)-1,min(8192,len(mu)),dtype='int64')
rows=[];pairwise=[];tag=root/'campaign-v4b-20261026'
def metric(a,b):
    x=a.astype('float64');y=b.astype('float64');d=x-y
    return {'max_abs':float(abs(d).max()),'rmse':float(np.sqrt(np.mean(d*d))),
      'relative_l2':float(np.linalg.norm(d.ravel())/max(np.linalg.norm(y.ravel()),1e-12*np.sqrt(y.size)))}
for frame in [5,64,124]:
    for variant in ['B0','C0','G1','G2']:
        path=tag/f'quality_{variant}_00'/f'frame_{frame:04}.npz'
        with np.load(path,allow_pickle=False) as z:F=z['particle_F'][ids].astype('float64');tau=z['particle_stress'][ids].astype('float64')
        U,s,Vh=np.linalg.svd(F);R=U@Vh;J=np.linalg.det(F)
        reference=2*mu[ids,None,None]*((F-R)@np.swapaxes(F,1,2))
        reference+=np.eye(3)[None,:,:]*(lam[ids]*J*(J-1))[:,None,None]
        reference=(reference+np.swapaxes(reference,1,2))/2
        rows.append({'variant':variant,'trial':0,'frame_one_based':frame+1,'sampled_particles':len(ids),
          'stored_stress_vs_f64_FCR_at_own_stored_F':metric(tau,reference),
          'stored_stress_l2':float(np.linalg.norm(tau.ravel())),'reference_stress_l2':float(np.linalg.norm(reference.ravel())),
          'det_F_range':[float(J.min()),float(J.max())],
          'scope':'diagnostic FP64 NumPy constitutive evaluation at saved F; not real-world truth, not original GPU gate'})
        print('CONSTITUTIVE',variant,frame+1,rows[-1]['stored_stress_vs_f64_FCR_at_own_stored_F'],flush=True)
    for left,right in [('C0','B0'),('G1','C0'),('G2','G1'),('G2','B0')]:
        lp=tag/f'quality_{left}_00'/f'frame_{frame:04}.npz';rp=tag/f'quality_{right}_00'/f'frame_{frame:04}.npz'
        with np.load(lp,allow_pickle=False) as l,np.load(rp,allow_pickle=False) as r:
            m={name:metric(l[name],r[name]) for name in ['particle_x','particle_v','particle_F','particle_C','particle_stress']}
        pairwise.append({'left':left,'right':right,'trial':0,'frame_one_based':frame+1,'metrics':m})
result={'status':'PASS_DIAGNOSTIC_COMPLETE','cpu_only':True,'material':0,'constitutive':rows,'pairwise':pairwise,
  'sample_index_sha256':hashlib.sha256(ids.tobytes()).hexdigest(),'sample_strategy':'8192 evenly spaced particle indices; pairwise distances use all particles',
  'does_not_replace_formal_gates':True,'source':'PhysGaussian 8339ed6aa2cd5d50e1001a254a3d95aea678a956/mpm_solver_warp/mpm_utils.py'}
(out/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False))
print('CPU_DIAGNOSIS_COMPLETE',flush=True)
