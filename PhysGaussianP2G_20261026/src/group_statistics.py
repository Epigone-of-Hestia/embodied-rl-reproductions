"""Perturbed diagnostic run only: actual current-key segment occupancy."""
from pathlib import Path
import json,sys
import numpy as np
import torch
index=sys.argv.index('--root');root=Path(sys.argv[index+1]).resolve();del sys.argv[index:index+2]
project=root/'project/PhysGaussianPrep';sys.path[:0]=[str(project/'scripts'),str(project/'src'),str(root/'optimization')]
import optimization_entry as entry
from p2g_optimization import Optimization
original=Optimization.sorted_order;records=[]
def sorted_order(self,*args,**kwargs):
    result=original(self,*args,**kwargs)
    if self.calls in [0,15,25600,25615]:
        with torch.cuda.stream(self.external):
            keys=self.keys_t.index_select(0,self.order).cpu().numpy()
            previous=self.sorted_keys.cpu().numpy()
        g=int(self.model.n_grid);valid=(keys>=0)&(keys<g**3);n=int(valid.sum())
        starts=(np.arange(len(keys))%self.group_size==0)|(keys!=np.roll(keys,1));starts[0]=True
        segment=np.cumsum(starts)-1
        lengths=np.bincount(segment,weights=valid.astype('int64'));lengths=lengths[lengths>0].astype('int64')
        cells=np.unique(keys[valid]);nodes=[]
        for i in range(3):
            for j in range(3):
                for k in range(3):nodes.append(cells+i*g*g+j*g+k)
        active_nodes=len(np.unique(np.concatenate(nodes)))
        grouped=n*27+3*27*len(lengths);baseline=n*27*4
        records.append({'variant':self.variant,'p2g_call':self.calls,'frame_one_based':self.calls//400+1,
          'substep_zero_based':self.calls%400,'active_particles':n,'current_base_cells':len(cells),
          'active_grid_nodes':active_nodes,'dense_grid_nodes':g**3,'active_grid_fraction':active_nodes/g**3,
          'groups':len(lengths),'group_size_limit':self.group_size,'group_mean':float(lengths.mean()),
          'group_histogram':{str(i):int((lengths==i).sum()) for i in range(1,self.group_size+1)},
          'fraction_keys_changed_since_sort':float(np.mean(keys!=previous)),
          'logical_scalar_atomics_B0':baseline,'logical_scalar_atomics_grouped':grouped,
          'logical_atomic_count_ratio_not_speedup':baseline/grouped,
          'scope':'direct mass plus grouped momentum; logical calls, not measured memory transactions'})
    return result
Optimization.sorted_order=sorted_order
output=Path(sys.argv[sys.argv.index('--output')+1]).resolve()
entry.main()
(output/'group-statistics.json').write_text(json.dumps({'records':records,'scope':'perturbed observation run; exclude from ordinary timing'},indent=2))
