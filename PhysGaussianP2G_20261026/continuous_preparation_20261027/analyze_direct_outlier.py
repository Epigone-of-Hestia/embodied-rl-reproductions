"""CPU-only full-particle concentration analysis; read frozen snapshots, write elsewhere."""
from pathlib import Path
import argparse,hashlib,json
import numpy as np

def load(folder,frame):
 p=folder/f'frame_{frame-1:04}.npz'
 with np.load(p,allow_pickle=False) as z:d={n:z[n].astype(np.float64) for n in ['particle_x','particle_C','particle_F_trial','particle_v']}
 return d,dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest())

def compare(candidate,baseline,reference):
 c,b,r=candidate,baseline,reference
 energy=np.square(c['particle_C']-r['particle_C']).sum(axis=(1,2));self_energy=np.square(b['particle_C']-r['particle_C']).sum(axis=(1,2));den=np.linalg.norm(r['particle_C'])
 ids=np.argsort(energy)[::-1];n=len(ids);total=float(energy.sum())
 def strain(f):return np.linalg.norm(np.swapaxes(f,-1,-2)@f-np.eye(3),axis=(1,2))
 deform=strain(r['particle_F_trial']);top=ids[:max(1,int(np.ceil(n*.01)))];position=np.linalg.norm(c['particle_x']-r['particle_x'],axis=1)
 row=dict(particles=n,C_relative_l2=float(np.sqrt(total)/den),baseline_relative_l2=float(np.sqrt(self_energy.sum())/den),
  top1_percent_energy_fraction=float(energy[top].sum()/total) if total else 0,top10_energy_fraction=float(energy[ids[:10]].sum()/total) if total else 0,
  nonzero_C_error_particles=int(np.count_nonzero(energy)),max_position_difference=float(position.max()),
  reference_deformation_proxy_top1_median=float(np.median(deform[top])),reference_deformation_proxy_all_median=float(np.median(deform)),
  top_particles=[dict(id=int(i),C_error_norm=float(np.sqrt(energy[i])),baseline_C_error_norm=float(np.sqrt(self_energy[i])),position_difference=float(position[i]),reference_FtF_minus_I_norm=float(deform[i]),reference_position=r['particle_x'][i].tolist()) for i in ids[:32]])
 row['paired_excess_relative_l2']=row['C_relative_l2']-row['baseline_relative_l2'];return row

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 folder=a.root/'numerical-repair-20261027/formal-v1';analysis=json.loads((folder/'analysis.json').read_text());gate=next(v for v in analysis['quality']['DIRECT']['stress_C_noninferiority'] if v['field']=='particle_C' and v['frame_one_based']==96)
 trial=int(np.argmax(gate['paired_excess_relative_l2']));rows=[];identities=[]
 for i,frame in [(j,96) for j in range(5)]+[(trial,f) for f in [1,6,32,65,125]]:
  loaded=[]
  for kind in ['quality_DIRECT','quality_B0','control_B0']:
   d,identity=load(folder/f'{kind}_{i:02}',frame);loaded.append(d);identities.append(identity)
  row=compare(*loaded);row.update(trial=i,frame_one_based=frame)
  if frame==96 and abs(row['paired_excess_relative_l2']-gate['paired_excess_relative_l2'][i])>1e-12:raise RuntimeError('CPU reconstruction disagrees with formal gate')
  rows.append(row)
 a.output.mkdir(parents=True,exist_ok=False)
 proof=dict(status='COMPLETED_CPU_FULL_PARTICLE_OUTLIER_ANALYSIS',selected_trial=trial,selection='Largest pre-existing DIRECT C paired excess at frame96; descriptive follow-up only',rows=rows,input_files=identities,
  limitations=['Not a causal attribution to a kernel or rounding order','FtF-I is a rotation-insensitive deformation proxy, not independent physical truth','No new GPU work; no changes to frozen inputs or acceptance thresholds'])
 (a.output/'DIRECT_C96_OUTLIER.json').write_text(json.dumps(proof,indent=2));print('CPU_OUTLIER_COMPLETE',trial,flush=True)

if __name__=='__main__':main()
