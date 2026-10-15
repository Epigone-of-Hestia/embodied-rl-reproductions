"""P2G capture at exact wp.launch entry, with complete struct-array restoration.

Frozen replay tolerance for atomic grid outputs: atol=1e-6, rtol=1e-4.
This is replay verification, not a new stress/C trajectory-equivalence threshold.
"""
import ctypes
import hashlib
import json
import time


class MicroCapture:
    frames = {0, 64, 124}

    def __init__(self, wp, torch, output, warmup, repeats):
        self.wp, self.torch, self.output = wp, torch, output
        self.warmup, self.repeats = warmup, repeats
        self.count = 0
        self.results = []

    def install(self, solver):
        self.solver = solver
        self.original = self.wp.launch
        def launch(*args, **kw):
            kernel = kw.get('kernel', args[0] if args else None)
            if getattr(kernel, 'key', '').endswith('p2g_apic_with_stress'):
                index = self.count
                self.count += 1
                if index in {i*400 for i in self.frames}:
                    return self.measure(index, args, kw)
            return self.original(*args, **kw)
        self.wp.launch = launch

    def measure(self, index, args, kw):
        import numpy as np
        wp, torch = self.wp, self.torch
        inputs = kw['inputs']
        state, model, dt = inputs
        if state is not self.solver.mpm_state or model is not self.solver.mpm_model:
            raise RuntimeError('P2G binding mismatch')
        if kw.get('outputs') or kw.get('stream'):
            raise RuntimeError('Unexpected P2G launch binding/stream')
        wp.synchronize()
        torch.cuda.synchronize()
        structs = {'state': state, 'model': model}
        arrays, scalar_values, scalar_json = {}, {}, {}
        for group, obj in structs.items():
            for field, var in obj._cls.vars.items():
                value = getattr(obj, field)
                key = group + '.' + field
                if isinstance(var.type, wp.types.array):
                    if value is not None:
                        arrays[key] = value
                    else:
                        scalar_json[key] = None
                else:
                    scalar_values[key] = (obj, field, value)
                    scalar_json[key] = list(value) if isinstance(value, ctypes.Array) else getattr(value, 'value', value)
        before = {k: wp.clone(v) for k, v in arrays.items()}
        wp.synchronize()
        def host_data(items):
            return {k: v.numpy().copy() for k, v in items.items()}
        def hashes(data):
            return {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in data.items()}
        initial = host_data(before)
        expected_hashes = hashes(initial)
        if not all(np.isfinite(v).all() for v in initial.values()):
            raise RuntimeError('Nonfinite micro input')
        dest = self.output / ('p2g_entry_%05d' % index)
        dest.mkdir()
        np.savez(dest/'input.npz', **initial)
        value = self.original(*args, **kw)
        wp.synchronize()
        after = {k: wp.clone(v) for k, v in arrays.items()}
        wp.synchronize()
        reference = host_data(after)
        np.savez(dest/'sequential_output.npz', **reference)
        stream = wp.get_stream('cuda:0')
        external = torch.cuda.ExternalStream(stream.cuda_stream, device=0)
        start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        rows = []
        def restore(saved):
            for key, array in arrays.items():
                wp.copy(array, saved[key], stream=stream)
            for key, (obj, field, v) in scalar_values.items():
                setattr(obj, field, v)
            wp.synchronize()
        # Every invocation, including warmup, restores all arrays and scalars.
        # Full CPU byte hashes/finiteness are outside the timed invocation.
        for r in range(self.warmup + self.repeats):
            t = time.perf_counter()
            restore(before)
            restore_ms = (time.perf_counter()-t)*1000
            h = time.perf_counter()
            restored = host_data(arrays)
            if hashes(restored) != expected_hashes or not all(np.isfinite(v).all() for v in restored.values()):
                raise RuntimeError('Restored micro input drift')
            hash_ms = (time.perf_counter()-h)*1000
            t = time.perf_counter()
            start.record(external)
            self.original(*args, **kw)
            end.record(external)
            end.synchronize()
            host_ms = (time.perf_counter()-t)*1000
            device_ms = start.elapsed_time(end)
            output = host_data(arrays)
            if not all(np.isfinite(v).all() for v in output.values()):
                raise RuntimeError('Nonfinite micro output')
            comparisons = {}
            for key in ['state.grid_m', 'state.grid_v_in']:
                diff = output[key].astype('float64')-reference[key]
                comparisons[key] = {'max': float(abs(diff).max()), 'rmse': float(np.sqrt(np.mean(diff*diff))),
                                    'relative_l2': float(np.linalg.norm(diff.ravel()) / max(np.linalg.norm(reference[key].ravel()),1e-30)),
                                    'allclose': bool(np.allclose(output[key],reference[key],atol=1e-6,rtol=1e-4))}
            if not all(v['allclose'] for v in comparisons.values()):
                raise RuntimeError('P2G replay exceeds frozen atomic tolerance: '+repr(comparisons))
            # No writes other than the two atomic accumulators are permitted.
            untouched = {k:v for k,v in output.items() if k not in comparisons}
            if hashes(untouched) != {k:v for k,v in expected_hashes.items() if k not in comparisons}:
                raise RuntimeError('Unexpected P2G write set')
            rows.append({'iteration':r, 'warmup':r<self.warmup,'restore_ms':restore_ms,
                         'hash_and_host_copy_ms':hash_ms,'device_ms':device_ms,'synchronized_host_ms':host_ms,
                         'all_input_hashes_match':True,'output':comparisons})
        # Resume the real trajectory from its original single sequential result,
        # not from a replay. Restore every state/model array, even read-only ones.
        restore(after)
        if hashes(host_data(arrays)) != hashes(reference):
            raise RuntimeError('Sequential continuation restoration failed')
        metadata = {'substep_index':index,'frame':index//400,'substep_within_frame':0,
                    'time':self.solver.time,'dt':dt,'dim':kw['dim'],'kernel':kw['kernel'].key,
                    'array_inventory':{k:{'shape':list(v.shape),'dtype':str(v.dtype),'sha256':expected_hashes[k]} for k,v in initial.items()},
                    'scalars':scalar_json,'stream':stream.cuda_stream,'event_stream':external.cuda_stream,
                    'replay_tolerance':{'atol':1e-6,'rtol':1e-4},'warmup':self.warmup,'measured':self.repeats,
                    'read_set':['state.particle_selection','state.particle_stress','state.particle_x','state.particle_C','state.particle_vol','state.particle_mass','state.particle_v','model.inv_dx','model.dx','model.rpic_damping','dt'],
                    'write_set':['state.grid_m','state.grid_v_in'], 'rows':rows,
                    'interpretation':'Fixed-state hot-cache isolated kernel; restoration, CPU copies/hashing/output verification excluded. Host interval includes event calls and completion wait. Not trajectory throughput.'}
        (dest/'micro.json').write_text(json.dumps(metadata,indent=2,allow_nan=False))
        self.results.append({'frame':index//400,'path':str(dest),'metadata':str(dest/'micro.json'),
                             'measured':self.repeats,'restored_and_replayed':True})
        return value

    def finish(self):
        self.wp.launch = self.original
        return self.results
