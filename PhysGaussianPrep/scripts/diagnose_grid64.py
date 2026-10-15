"""Guard P2G inputs before launch, without changing dt/material/grid/precision.

Diagnostic synchronization changes scheduling. This is NOT a performance run.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys

import followup_entry as entry
from pipeline_accounting import Recorder


class GuardViolation(RuntimeError):pass


def main():
    import numpy as np
    output=Path(sys.argv[sys.argv.index('--output')+1]).resolve()
    report={'status':'STARTED','rows':[],'interpretation':'Extra per-P2G synchronization/input inspection, not performance; dt/grid/material/precision unchanged.'}
    count=0
    installed=False
    original=None
    class GuardRecorder(Recorder):
        @contextmanager
        def scope(self,phase):
            nonlocal installed,original,count
            if phase=='mpm' and not installed:
                installed=True
                import warp as wp
                original=wp.launch
                def launch(*args,**kw):
                    nonlocal count
                    kernel=kw.get('kernel',args[0] if args else None)
                    if getattr(kernel,'key','').endswith('p2g_apic_with_stress'):
                        wp.synchronize()
                        state,model,dt=kw['inputs']
                        names=['particle_x','particle_v','particle_F_trial','particle_C','particle_stress','particle_mass','particle_vol','particle_selection']
                        arrays={name:getattr(state,name).numpy().copy() for name in names}
                        finite={name:bool(np.isfinite(value).all()) for name,value in arrays.items()}
                        selected=arrays['particle_selection']==0
                        pos=arrays['particle_x'][selected]
                        row={'substep':count,'frame':count//400,'dt':dt,'n_grid':model.n_grid,'dx':model.dx,'finite':finite}
                        if finite['particle_x']:
                            base=np.trunc(pos*model.inv_dx-.5).astype('int64')
                            row.update({'position_min':pos.min(axis=0).tolist(),'position_max':pos.max(axis=0).tolist(),
                                'base_min':base.min(axis=0).tolist(),'base_max':base.max(axis=0).tolist(),
                                'stencil_in_grid':bool((base>=0).all() and (base+2<model.n_grid).all())})
                        else:row['stencil_in_grid']=False
                        for name in ['particle_v','particle_F_trial','particle_stress']:
                            values=np.abs(arrays[name][np.isfinite(arrays[name])])
                            row[name+'_finite_abs_max']=float(values.max()) if values.size else None
                        report['rows'].append(row)
                        if not all(finite.values()) or not row['stencil_in_grid']:
                            report['status']='NONFINITE_OR_OUT_OF_GRID_CAUGHT_BEFORE_P2G'
                            report['first_bad_substep']=count
                            report['failure']=row
                            # Preserve all actual struct arrays as a cloud-only witness.
                            saved={}
                            for group,obj in [('state',state),('model',model)]:
                                for field,var in obj._cls.vars.items():
                                    value=getattr(obj,field)
                                    if isinstance(var.type,wp.types.array) and value is not None:
                                        saved[group+'.'+field]=value.numpy().copy()
                            file=output/'guard_failure_state.npz';np.savez(file,**saved)
                            report['witness']={'path':str(file),'bytes':file.stat().st_size,'sha256':hashlib.sha256(file.read_bytes()).hexdigest()}
                            raise GuardViolation('Unsafe P2G input at substep '+str(count))
                        count+=1
                    return original(*args,**kw)
                wp.launch=launch
            with super().scope(phase):yield
    entry.Recorder=GuardRecorder
    try:
        entry.main()
        report['status']='NO_GUARD_VIOLATION_REPRODUCED'
    except GuardViolation as e:
        report['error']=str(e)
        # Expected diagnostic stop, before the dangerous kernel is launched.
    except BaseException as e:
        report['status']='UNRESOLVED_DIAGNOSTIC_FAILURE';report['error']=repr(e)
        raise
    finally:
        if original is not None:
            import warp as wp
            wp.launch=original
        output.mkdir(exist_ok=True,parents=True)
        report['p2g_inputs_checked_and_launched']=count
        report['driver_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        (output/'guard_diagnostic.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    print(report['status'],report.get('first_bad_substep'),flush=True)


if __name__=='__main__':main()
