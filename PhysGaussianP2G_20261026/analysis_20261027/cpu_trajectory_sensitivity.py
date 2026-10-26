"""CPU-only: does the saved deformation difference explain stress difference?"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json,sys,numpy as np
root=Path(sys.argv[1]);data=root/'baseline-fixtures-3080ti-v2';m=json.loads((data/'INPUT_MANIFEST.json').read_text())
with np.load(data/m['inputs'][0]['path'],allow_pickle=False) as z:mu=z['model.mu'].astype('float64');lam=z['model.lam'].astype('float64')
ids=np.linspace(0,len(mu)-1,8192,dtype='int64');values={}
for v in ['B0','C0','G1','G2']:
    with np.load(root/'campaign-v4b-20261026'/f'quality_{v}_00/frame_0124.npz',allow_pickle=False) as z:F=z['particle_F'][ids].astype('float64');tau=z['particle_stress'][ids].astype('float64')
    U,s,Vh=np.linalg.svd(F);R=U@Vh;J=np.linalg.det(F)
    ref=2*mu[ids,None,None]*((F-R)@np.swapaxes(F,1,2))+np.eye(3)[None,:,:]*(lam[ids]*J*(J-1))[:,None,None]
    values[v]={'F':F,'strain':F-R,'stress':tau,'reference':(ref+np.swapaxes(ref,1,2))/2}
def norm(x):return float(np.linalg.norm(x.ravel()))
rows=[]
for left,right in [('G1','C0'),('G2','B0'),('C0','B0')]:
    l,r=values[left],values[right];actual=l['stress']-r['stress'];pred=l['reference']-r['reference']
    rows.append({'left':left,'right':right,'sampled_F_relative_difference':norm(l['F']-r['F'])/norm(r['F']),
      'sampled_strain_relative_difference':norm(l['strain']-r['strain'])/norm(r['strain']),
      'stored_stress_relative_difference':norm(actual)/norm(r['stress']),
      'F64_constitutive_stress_relative_difference':norm(pred)/norm(r['reference']),
      'stress_difference_direction_cosine':float(np.sum(actual*pred)/(norm(actual)*norm(pred))),
      'unexplained_difference_norm_over_stored_difference':norm(actual-pred)/norm(actual)})
result={'status':'COMPLETE_CPU_DIAGNOSTIC','trial':0,'frame_one_based':125,'sampled_particles':8192,
 'scope':'constitutive response at the two saved F states; does not explain why trajectories diverged and does not replace formal acceptance',
 'rows':rows}
(root/'diagnosis_cpu_20261027/trajectory_sensitivity.json').write_text(json.dumps(result,indent=2,allow_nan=False));print(json.dumps(result,indent=2),flush=True)
