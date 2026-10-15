"""New, isolated follow-up driver. Never modifies the pinned official tree.

bare: exact official statements, no frame/state hooks. Common seed and Taichi
4-GiB resource shim are disclosed; this is not an untouched launch environment.
minimal/full: same dependency-safe AST, snapshots and frame boundaries; minimal
removes stage context managers (not just their clocks).
"""
import argparse
import ast
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from pipeline_transform import transform_pipeline
from pipeline_accounting import Recorder
from benchmark_transform import MAIN_SHA256

NAMES = ['particle_x', 'particle_v', 'particle_F', 'particle_F_trial',
         'particle_C', 'particle_cov', 'particle_R', 'particle_stress',
         'particle_mass', 'particle_vol', 'particle_density']


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def safe_code(raw, minimal=False):
    # Obtain the verified transformer output as AST without changing its source.
    import pipeline_transform as pt
    saved = pt.compile if hasattr(pt, 'compile') else None
    pt.compile = lambda tree, *a: tree
    try:
        tree, identity = transform_pipeline(raw, True)
    finally:
        if saved is None:
            del pt.compile
        else:
            pt.compile = saved
    if minimal:
        class StripStages(ast.NodeTransformer):
            def visit_With(self, node):
                node = self.generic_visit(node)
                call = node.items[0].context_expr
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == '__budget_scope':
                    return node.body
                return node
        tree = StripStages().visit(tree)
    ast.fix_missing_locations(tree)
    return compile(tree, 'gs_simulation.py', 'exec'), identity


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--mode', choices=['bare', 'minimal', 'full'], required=True)
    p.add_argument('--variant', choices=['original', 'diagnostics-off'], default='original')
    for k in ['source', 'model', 'config', 'output']:
        p.add_argument('--' + k, type=Path, required=True)
    p.add_argument('--snapshots', default='')
    p.add_argument('--warmup', type=int, default=5)
    p.add_argument('--particle-fraction', type=float, default=1.0)
    p.add_argument('--resolution', type=int, default=800)
    p.add_argument('--micro', action='store_true')
    p.add_argument('--micro-warmup', type=int, default=20)
    p.add_argument('--micro-repeats', type=int, default=100)
    a = p.parse_args()
    for k in ['source', 'model', 'config', 'output']:
        setattr(a, k, getattr(a, k).resolve())
    a.output.mkdir(parents=True, exist_ok=False)
    raw = (a.source / 'gs_simulation.py').read_bytes()
    if digest(raw) != MAIN_SHA256:
        raise RuntimeError('Pinned main changed')
    if a.mode == 'bare' and (a.snapshots or a.micro or a.particle_fraction != 1 or a.resolution != 800):
        raise ValueError('bare must not have execution hooks')
    code = compile(raw, str(a.source / 'gs_simulation.py'), 'exec') if a.mode == 'bare' else safe_code(raw, a.mode == 'minimal')[0]
    cfg = json.loads(a.config.read_text())
    snapshot_frames = {int(i) for i in a.snapshots.split(',') if i}
    report = {'status': 'STARTED', 'mode': a.mode, 'variant': a.variant,
              'source_sha256': digest(raw), 'driver_sha256': digest(Path(__file__).read_bytes()),
              'config': cfg, 'frames': [], 'snapshots': {},
              'common_adapter': 'Seed 42, Taichi allocation 4 GiB; official statements unchanged in bare; no frame timers/snapshots there.',
              'cache_policy': 'Fresh process, existing driver/Warp caches retained',
              'snapshot_boundary': 'After simulation, derived covariance/rotation exports, rendering and frame completion; snapshot outside frame timing'}
    recorder = Recorder()
    try:
        import numpy as np
        import torch
        import taichi as ti
        import warp as wp
        random.seed(42)
        np.random.seed(42)
        torch.manual_seed(42)
        torch.cuda.manual_seed_all(42)
        wp.init()
        if torch.cuda.get_device_capability() != (7, 5):
            raise RuntimeError('Unexpected compiled GPU capability')
        report['device'] = {'name': torch.cuda.get_device_name(), 'torch': torch.__version__, 'python': sys.version,
                            'torch_stream': torch.cuda.current_stream().cuda_stream, 'warp_stream': wp.get_stream('cuda:0').cuda_stream}
        ti_init = ti.init
        def init(*args, **kw):
            kw['device_memory_GB'] = 4.0
            return ti_init(*args, **kw)
        ti.init = init
        def sync():
            wp.synchronize()
            torch.cuda.synchronize()
        recorder.synchronize = sync
        def snapshot(label, env):
            t = time.perf_counter()
            sync()
            arrays = {n: wp.to_torch(getattr(env['mpm_solver'].mpm_state, n)).detach().cpu().numpy().copy() for n in NAMES}
            if 'rendering' in env:
                arrays['image'] = env['rendering'].detach().cpu().numpy().copy()
            if not all(np.isfinite(v).all() for v in arrays.values()):
                raise RuntimeError('Nonfinite ' + label)
            path = a.output / (label + '.npz')
            np.savez(path, **arrays)
            report['snapshots'][label] = {'arrays': {n: {'sha256': digest(v.tobytes()), 'shape': list(v.shape), 'dtype': str(v.dtype)} for n, v in arrays.items()},
                'mass_sum': float(arrays['particle_mass'].astype('float64').sum()), 'file_sha256': digest(path.read_bytes()),
                'bytes': path.stat().st_size, 'excluded_ms': (time.perf_counter() - t) * 1000}
        micro = None
        if a.micro:
            from followup_micro import MicroCapture
            micro = MicroCapture(wp, torch, a.output, a.micro_warmup, a.micro_repeats)
        def begin(frame, env):
            if frame == 0:
                sync()
                snapshot('initial', env)
                wp.ScopedTimer.enabled = a.variant == 'original'
                wp.config.verify_cuda = a.variant == 'original'
                solver = env['mpm_solver']
                report['actual'] = {'particles': solver.n_particles, 'grid': solver.mpm_model.n_grid,
                    'dx': solver.mpm_model.dx, 'grid_shape': list(solver.mpm_state.grid_m.shape),
                    'substeps': env['step_per_frame'], 'dt': env['substep_dt']}
                if micro:
                    micro.install(solver)
            sync()
            recorder.frame = frame
            report['_start'] = recorder.clock()
        def end(frame, env):
            stop = recorder.clock()
            start = report.pop('_start')
            row = recorder.frame_budget(frame, start-recorder.zero, stop-recorder.zero) if a.mode == 'full' else {'frame': frame, 'host_frame_ms': (stop-start)/1e6}
            row.update({'warmup': frame < a.warmup, 'snapshot_frame': frame in snapshot_frames,
                        'after_snapshot': frame-1 in snapshot_frames, 'micro_frame': bool(micro and frame in micro.frames)})
            report['frames'].append(row)
            if frame in snapshot_frames or frame == cfg['frame_num']-1:
                snapshot('frame_%04d' % frame, env)
            report['actual']['resolution'] = list(env['rendering'].shape)
            report['actual']['torch_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
        os.chdir(a.source)
        sys.path[:0] = [str(a.source), str(a.source / 'gaussian-splatting')]
        sys.argv = ['gs_simulation.py', '--model_path', str(a.model), '--config', str(a.config),
                    '--output_path', str(a.output / 'images'), '--white_bg', '--render_img']
        env = {'__name__': '__main__', '__file__': str(a.source / 'gs_simulation.py'),
               '__budget_scope': recorder.scope if a.mode == 'full' else lambda n: nullcontext(),
               '__budget_sync': recorder.sync if a.mode == 'full' else lambda reason: sync(),
               '__budget_frame_begin': begin, '__budget_frame_end': end}
        # Scaling adapter is installed only in scaling experiments; never in bare.
        if a.particle_fraction != 1 or a.resolution != 800:
            from followup_scaling import install_scaling
            code = install_scaling(code, raw, a, env, report)
        exec(code, env)
        if micro:
            report['micro'] = micro.finish()
        sync()
        import cv2
        images = sorted((a.output / 'images').glob('*.png'))
        if len(images) != cfg['frame_num']:
            raise RuntimeError('Output frame count mismatch')
        last = cv2.imread(str(images[-1]))
        if last is None or last.std() < 0.1:
            raise RuntimeError('Unreadable or flat output')
        report['output_check'] = {'png_count': len(images), 'last_shape': list(last.shape), 'last_std': float(last.std())}
        report['status'] = 'COMPLETED_FINITE_REVIEW_REQUIRED' if a.mode != 'bare' else 'COMPLETED_OFFICIAL_STATEMENTS_NO_STATE_HOOKS'
    except BaseException as e:
        report['status'] = 'FAILED'
        report['error'] = repr(e)
        raise
    finally:
        report.pop('_start', None)
        report['stages'] = recorder.rows
        report['waits'] = recorder.waits
        (a.output / 'result.json').write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
