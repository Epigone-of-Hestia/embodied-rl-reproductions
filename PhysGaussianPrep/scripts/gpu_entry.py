"""Executed in a fresh cloud process. Timings are explicitly diagnostic only."""
import argparse
import json
import os
from pathlib import Path
import random
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from timing import repeat_fixed, summary, timed_call


def main():
    parser = argparse.ArgumentParser()
    for name in ['source', 'model', 'config', 'output']:
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--mode', choices=['smoke', 'diagnostic', 'fixed-render'], required=True)
    parser.add_argument('--taichi-gb', type=float)
    args = parser.parse_args()
    import numpy as np
    import torch
    import taichi as ti
    import warp as wp
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    # Preserve original allocation unless the caller explicitly records an override.
    if args.taichi_gb is not None:
        original_init = ti.init
        def init(*a, **kw):
            kw['device_memory_GB'] = args.taichi_gb
            return original_init(*a, **kw)
        ti.init = init
    os.chdir(args.source)
    sys.path[:0] = [str(args.source), str(args.source / 'gaussian-splatting')]
    observations = {'status': 'STARTED', 'mode': args.mode, 'phases': {},
                    'warning': 'Synchronized hooks perturb scheduling. MPM samples follow evolving states. Not end-to-end steady-state latency.'}
    def synchronize():
        wp.synchronize()
        torch.cuda.synchronize()
    fixed_complete = False
    class FixedRenderComplete(Exception):
        pass
    if args.mode in ('smoke', 'diagnostic', 'fixed-render'):
        from mpm_solver_warp.mpm_solver_warp import MPM_Simulator_WARP
        from diff_gaussian_rasterization import GaussianRasterizer
        original_mpm = MPM_Simulator_WARP.p2g2p
        original_render = GaussianRasterizer.forward
        def mpm(self, *a, **kw):
            value, elapsed = timed_call(lambda: original_mpm(self, *a, **kw), synchronize)
            observations['phases'].setdefault('mpm_substep_evolving_state_ms', []).append(elapsed)
            return value
        def render(self, *a, **kw):
            for name, tensor in kw.items():
                if isinstance(tensor, torch.Tensor) and not bool(torch.isfinite(tensor).all().item()):
                    raise RuntimeError('Nonfinite rasterizer input: ' + name)
            if args.mode == 'smoke':
                value = original_render(self, *a, **kw)
                if not bool(torch.isfinite(value[0]).all().item()):
                    raise RuntimeError('Nonfinite rendered image')
                observations['finite_render_frames'] = observations.get('finite_render_frames', 0) + 1
                observations['render_shape'] = list(value[0].shape)
                return value
            if args.mode == 'fixed-render':
                # Capture the first frame's fixed inputs, exclude preceding simulation from timing.
                with torch.no_grad():
                    observations['fixed_render'] = repeat_fixed(lambda: original_render(self, *a, **kw), synchronize)
                    out = original_render(self, *a, **kw)
                    observations['render_finite'] = bool(torch.isfinite(out[0]).all().item())
                    observations['render_shape'] = list(out[0].shape)
                if not observations['render_finite']:
                    raise RuntimeError('Nonfinite rendered image')
                raise FixedRenderComplete()
            value, elapsed = timed_call(lambda: original_render(self, *a, **kw), synchronize)
            observations['phases'].setdefault('render_evolving_state_ms', []).append(elapsed)
            return value
        if args.mode == 'diagnostic':
            MPM_Simulator_WARP.p2g2p = mpm
        GaussianRasterizer.forward = render
    sys.argv = ['gs_simulation.py', '--model_path', str(args.model), '--output_path', str(args.output / 'images'),
                '--config', str(args.config), '--render_img', '--white_bg']
    try:
        context = runpy.run_path(str(args.source / 'gs_simulation.py'), run_name='__main__')
        solver = context['mpm_solver']
        state = {}
        for name in ['particle_x', 'particle_v', 'particle_F', 'particle_cov', 'particle_mass']:
            tensor = wp.to_torch(getattr(solver.mpm_state, name))
            finite = bool(torch.isfinite(tensor).all().item())
            state[name] = {'finite': finite, 'shape': list(tensor.shape),
                           'min': float(tensor.min().item()), 'max': float(tensor.max().item())}
            if not finite:
                raise RuntimeError('Nonfinite final MPM state: ' + name)
        observations['final_state'] = state
        observations['particles'] = solver.n_particles
        observations['grid'] = solver.mpm_model.n_grid
        observations['status'] = 'SCRIPT_COMPLETED_REVIEW_IMAGES'
    except FixedRenderComplete:
        fixed_complete = True
        observations['status'] = 'FIXED_RENDER_COMPLETED'
    except BaseException:
        observations['status'] = 'FAILED'
        raise
    finally:
        for key, samples in list(observations['phases'].items()):
            # First call often includes JIT; remaining calls are NOT independent trajectories.
            observations[key + '_summary'] = {'first_call_ms': samples[0],
                'remaining': summary(samples[1:]) if len(samples) > 1 else None}
        observations['torch_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
        observations['memory_warning'] = 'Does not include all Warp/Taichi allocations; record device/process memory separately.'
        (args.output / 'diagnostics.json').write_text(json.dumps(observations, indent=2), encoding='utf-8')
    if args.mode == 'fixed-render' and not fixed_complete:
        raise RuntimeError('Rasterizer hook was never reached')
    if args.mode == 'diagnostic' and not all(k in observations['phases'] for k in ['mpm_substep_evolving_state_ms', 'render_evolving_state_ms']):
        raise RuntimeError('Expected phase hooks were not reached')


if __name__ == '__main__':
    main()

