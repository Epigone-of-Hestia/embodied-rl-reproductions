"""CPU simulation of the replay controller, not CUDA performance validation."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from followup_micro import MicroCapture


class ReplayTests(unittest.TestCase):
    def run_fake(self,bad_write=False):
        import numpy as np
        class Array:
            def __init__(self,value):self.data=np.array(value,dtype='float32')
            def numpy(self):return self.data.copy()
        def struct(values):
            obj=NS(**values)
            obj._cls=NS(vars={k:NS(type=Array([]) if isinstance(v,Array) else type(v)) for k,v in values.items()})
            return obj
        state=struct({'grid_m':Array([0,0]),'grid_v_in':Array([0,0]),'grid_v_out':Array([3,4]),
                      'particle_x':Array([2,5]),'particle_mass':Array([1,2])})
        model=struct({'E':Array([9,10]),'dx':.04})
        calls=[]
        def launch(*args,**kw):
            calls.append(1)
            state.grid_m.data+=state.particle_mass.data
            state.grid_v_in.data+=state.particle_x.data
            if bad_write:model.E.data+=1
        wp=NS(launch=launch,types=NS(array=Array),synchronize=lambda:None,
              clone=lambda a:Array(a.data),copy=lambda dst,src,stream:np.copyto(dst.data,src.data),
              get_stream=lambda d:NS(cuda_stream=7))
        class Event:
            def __init__(self,**kw):pass
            def record(self,stream):self.stream=stream.cuda_stream
            def synchronize(self):pass
            def elapsed_time(self,other):
                self.asserted_stream=self.stream==other.stream==7
                if not self.asserted_stream:raise RuntimeError('Wrong stream')
                return .25
        torch=NS(cuda=NS(synchronize=lambda:None,ExternalStream=lambda stream,device:NS(cuda_stream=stream),Event=Event))
        solver=NS(mpm_state=state,mpm_model=model,time=.004)
        with tempfile.TemporaryDirectory() as folder:
            micro=MicroCapture(wp,torch,Path(folder),2,3)
            micro.install(solver)
            wp.launch(kernel=NS(key='p2g_apic_with_stress'),dim=2,inputs=[state,model,.0001],device='cuda:0')
            metadata=json.loads((Path(folder)/'p2g_entry_00000/micro.json').read_text())
            self.assertEqual(len(metadata['rows']),5)
            self.assertTrue(all(row['all_input_hashes_match'] for row in metadata['rows']))
            self.assertEqual(len(calls),6)
            self.assertEqual(state.grid_m.numpy().tolist(),[1,2])
            self.assertEqual(state.grid_v_in.numpy().tolist(),[2,5])
            self.assertEqual(state.grid_v_out.numpy().tolist(),[3,4])
            self.assertEqual(model.E.numpy().tolist(),[9,10])
            self.assertEqual(len(micro.finish()),1)

    def test_every_call_restores_and_continuation_is_single_call(self):
        self.run_fake()

    def test_unexpected_write_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'Unexpected P2G write set'):
            self.run_fake(True)


if __name__=='__main__':unittest.main()
