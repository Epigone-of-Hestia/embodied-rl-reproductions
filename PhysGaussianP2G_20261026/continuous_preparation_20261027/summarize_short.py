"""Cloud-only end-state short-screen summary; no formal noninferiority claim."""
from pathlib import Path
import argparse
import json
import numpy as np
from diagnostic_metrics import distance
from gpu_common import write_json


def snapshot(folder):
    result=json.loads((folder/'result.json').read_text())
    if not result['status'].startswith('COMPLETED'):raise ValueError('trajectory incomplete')
    paths=sorted(folder.glob('frame_*.npz'))
    if not paths:raise ValueError('missing final snapshot')
    with np.load(paths[-1],allow_pickle=False) as z:return {k:z[k].copy() for k in z.files},result


def compare(candidate,reference):
    out={}
    for name in ['particle_x','particle_v','particle_F','particle_F_trial','particle_C','particle_stress','particle_mass','image']:
        out[name]=distance(candidate[name],reference[name])
    if out['particle_mass']['differing_elements']:out['mass_identical']=False
    else:out['mass_identical']=True
    mse=float(np.mean((candidate['image'].astype(np.float64)-reference['image'].astype(np.float64))**2))
    out['image_psnr_db']=float(-10*np.log10(mse)) if mse else None
    return out


def verify_initial(candidate_folder,reference_folder):
    with np.load(candidate_folder/'initial.npz',allow_pickle=False) as c, np.load(reference_folder/'initial.npz',allow_pickle=False) as r:
        if set(c.files)!=set(r.files):raise ValueError('initial field mismatch')
        for name in r.files:
            if not np.array_equal(c[name],r[name]):raise ValueError('initial state differs: '+name)


def main():
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);a=p.parse_args()
    status=json.loads((a.folder/'status.json').read_text())
    if status['status']!='COMPLETED_SHORT_DIAGNOSIS_NOT_FORMAL_PASS':raise ValueError('short campaign incomplete')
    ref,meta=snapshot(a.folder/'C0_ref');control,_=snapshot(a.folder/'C0_control')
    verify_initial(a.folder/'C0_control',a.folder/'C0_ref')
    baseline=compare(control,ref);rows=[]
    for label in ['G8_current','G2_group','G8_fp64']:
        verify_initial(a.folder/label,a.folder/'C0_ref')
        candidate,_=snapshot(a.folder/label);metrics=compare(candidate,ref)
        row=dict(candidate=label,metrics=metrics,self_control=baseline)
        for name in ['particle_stress','particle_C']:
            r,c=metrics[name]['relative_l2'],baseline[name]['relative_l2']
            row[name+'_descriptive_excess']=None if r is None or c is None else r-c
        rows.append(row)
    write_json(a.folder/'SHORT_SUMMARY.json',dict(status='COMPLETED_DESCRIPTIVE_SHORT_SCREEN',frames=len(meta['frames']),
        formal_acceptance=False,all_saved_initial_fields_identical=True,rows=rows,scope='one trajectory per candidate, C0 reference/control; no bootstrap, not B0 formal gate'))


if __name__=='__main__':main()
