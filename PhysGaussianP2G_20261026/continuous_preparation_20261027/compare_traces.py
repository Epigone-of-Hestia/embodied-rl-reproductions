"""Compare actual trajectory phase samples with an independent same-version run."""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
from diagnostic_metrics import distance,first_observed_phase
from gpu_common import write_json

ORDER={'stress':0,'p2g_input':1,'p2g':2,'normalize':3,'g2p':4}


def load(folder):
    d=json.loads((folder/'index.json').read_text());out={}
    for row in d['records']:
        p=folder/row['file']
        if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('trace identity mismatch')
        with np.load(p,allow_pickle=False) as z:arrays={k:z[k].copy() for k in z.files}
        key=(row['substep'],row['phase'])
        if key in out:raise ValueError('duplicate phase key')
        out[key]=arrays
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument('--reference',type=Path,required=True);p.add_argument('--control',type=Path,required=True)
    p.add_argument('--candidate',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    ref,ctl,cand=map(load,[a.reference,a.control,a.candidate]);rows=[]
    if set(ref)!=set(ctl) or set(ref)!=set(cand):raise ValueError('missing/extra phase snapshots')
    for key in sorted(ref,key=lambda k:(k[0],ORDER[k[1]])):
        r,c,v=ref[key],ctl[key],cand[key]
        if set(r)!=set(c) or set(r)!=set(v):raise ValueError('trace field mismatch')
        if not np.array_equal(r['particle_ids'],c['particle_ids']) or not np.array_equal(r['particle_ids'],v['particle_ids']):
            raise ValueError('particle index mismatch')
        for name in r:
            if name=='particle_ids':continue
            rows.append(dict(phase=f'step{key[0]}:{key[1]}:{name}',substep=key[0],field=name,
                difference=distance(v[name],r[name]),self_control=distance(c[name],r[name])))
    write_json(a.output,dict(status='COMPLETED_SAMPLED_PHASE_COMPARISON',formal_acceptance=False,
        first_observed=first_observed_phase(rows),rows=rows,
        scope='selected substeps and 8192 sampled particles; above one independent control is descriptive, not a hypothesis test'))


if __name__=='__main__':main()
