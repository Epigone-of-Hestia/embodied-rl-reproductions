"""Cloud-only fresh-process, completed-device frame timings and quality snapshots."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from benchmark_transform import transform
from timing import summary, repeat_fixed


def main():
    p = argparse.ArgumentParser()
    for name in ['source', 'model', 'config', 'output']:
        p.add_argument('--' + name, required=True, type=Path)
    p.add_argument('--mode', choices=['mpm', 'combined', 'with-io', 'fixed-render'], required=True)
    p.add_argument('--variant', choices=['original', 'timers-off', 'diagnostics-off'], required=True)
    p.add_argument('--warmup', type=int, default=5)
    p.add_argument('--profile', action='store_true')
    p.add_argument('--fixed-input', type=Path)
    args = p.parse_args()
    import numpy as np
    import torch
    import taichi as ti
    import warp as wp
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    init = ti.init
    def small_init(*a, **kw):
        kw['device_memory_GB'] = 4.0
        return init(*a, **kw)
    ti.init = small_init
    os.chdir(args.source)
    sys.path[:0] = [str(args.source), str(args.source / 'gaussian-splatting')]
    raw = (args.source / 'gs_simulation.py').read_bytes()
    code, changes = transform(raw, args.mode)
    report = {'status': 'STARTED', 'mode': args.mode, 'variant': args.variant,
              'warmup_frames': args.warmup, 'seed': 42, 'taichi_gb': 4,
              'source_main_sha256': hashlib.sha256(raw).hexdigest(), 'ast_instrumentation': changes,
              'scope': 'Full-device synchronized frame-body host latency; no setup/JIT, PNG/CPU conversion except explicit with-io mode. Evolving frame states, fresh identical-start processes.',
              'frames': [], 'torch_current_stream': torch.cuda.current_stream().cuda_stream}
    state_names = ['particle_x', 'particle_v', 'particle_F', 'particle_F_trial', 'particle_C',
                   'particle_cov', 'particle_R', 'particle_stress', 'particle_mass', 'particle_vol', 'particle_density']
    def sync():
        wp.synchronize()
        torch.cuda.synchronize()
    def snapshot(context, label, image=True):
        sync()
        solver = context['mpm_solver']
        arrays = {}
        desc = {}
        for name in state_names:
            tensor = wp.to_torch(getattr(solver.mpm_state, name))
            array = tensor.detach().cpu().numpy().copy()
            if not np.isfinite(array).all():
                raise RuntimeError('Nonfinite ' + label + ': ' + name)
            arrays[name] = array
            desc[name] = {'shape': list(array.shape), 'sha256': hashlib.sha256(array.tobytes()).hexdigest(),
                          'min': float(array.min()), 'max': float(array.max())}
        if image and 'rendering' in context:
            array = context['rendering'].detach().cpu().numpy().copy()
            if not np.isfinite(array).all():
                raise RuntimeError('Nonfinite rendering')
            arrays['image'] = array
            desc['image'] = {'shape': list(array.shape), 'sha256': hashlib.sha256(array.tobytes()).hexdigest(),
                             'min': float(array.min()), 'max': float(array.max())}
            from PIL import Image
            Image.fromarray((np.clip(array.transpose(1, 2, 0), 0, 1) * 255).astype(np.uint8)).save(args.output / (label + '.png'))
        np.savez(args.output / (label + '.npz'), **arrays)
        report[label] = desc
        report['particles'] = solver.n_particles
        report['grid'] = solver.mpm_model.n_grid
        report['simulation_time'] = solver.time
    active_profiler = None
    def begin(frame, context):
        nonlocal active_profiler
        if frame == 0:
            # Setup remains official with verify_cuda=True. Change diagnostics only in the measured simulation.
            snapshot(context, 'initial', image=False)
            wp.ScopedTimer.enabled = args.variant == 'original'
            wp.config.verify_cuda = args.variant != 'diagnostics-off'
            report['verify_cuda_during_frames'] = wp.config.verify_cuda
            report['scoped_timers_during_frames'] = wp.ScopedTimer.enabled
            report['step_per_frame'] = context['step_per_frame']
            report['wp_stream'] = wp.get_stream('cuda:0').cuda_stream
        sync()
        if args.profile and frame == args.warmup:
            active_profiler = torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA])
            active_profiler.__enter__()
        report['_started'] = time.perf_counter()
    def end(frame, context):
        nonlocal active_profiler
        sync()
        elapsed = (time.perf_counter() - report.pop('_started')) * 1000
        report['frames'].append({'frame': frame, 'ms': elapsed, 'warmup': frame < args.warmup})
        if active_profiler is not None:
            active_profiler.__exit__(None, None, None)
            trace = args.output / 'trace.json'
            active_profiler.export_chrome_trace(str(trace))
            groups = defaultdict(lambda: {'count': 0, 'total_us': 0.0})
            for event in active_profiler.events():
                if event.device_type == torch.autograd.DeviceType.CUDA:
                    group = groups[event.name]
                    group['count'] += 1
                    group['total_us'] += event.time_range.elapsed_us()
            report['cuda_profile'] = sorted([{'name': k, **v} for k, v in groups.items()], key=lambda x: -x['total_us'])
            report['trace'] = {'bytes': trace.stat().st_size, 'sha256': hashlib.sha256(trace.read_bytes()).hexdigest(),
                               'scope': 'One evolving frame; profiler perturbs timing; raw trace retained cloud runtime'}
            active_profiler = None
        if frame == context['frame_num'] - 1:
            snapshot(context, 'final')
            profile = context['mpm_solver'].time_profile
            report['official_timer_groups'] = {k: {'count': len(v), 'sum_ms': sum(v),
                                                      'last_measured_substeps': summary(v[-context['step_per_frame'] * (context['frame_num'] - args.warmup):]) if v and context['frame_num'] > args.warmup else None}
                                                 for k, v in profile.items()}
    class FixedDone(Exception):
        pass
    if args.mode == 'fixed-render':
        from diff_gaussian_rasterization import GaussianRasterizer
        original = GaussianRasterizer.forward
        def fixed(self, *a, **kw):
            sync()
            if args.fixed_input is None:
                raise RuntimeError('A shared frozen rasterizer input path is required')
            if not args.fixed_input.exists():
                torch.save({'settings': self.raster_settings, 'args': a, 'kwargs': kw}, args.fixed_input)
            cached = torch.load(args.fixed_input, map_location='cuda:0')
            self = GaussianRasterizer(raster_settings=cached['settings'])
            a, kw = cached['args'], cached['kwargs']
            report['shared_fixed_input_sha256'] = hashlib.sha256(args.fixed_input.read_bytes()).hexdigest()
            for value in kw.values():
                if isinstance(value, torch.Tensor) and not bool(torch.isfinite(value).all().item()):
                    raise RuntimeError('Nonfinite fixed-render input')
            with torch.no_grad():
                report['fixed_render'] = repeat_fixed(lambda: original(self, *a, **kw), sync, warmup=5, repeats=100)
                image = original(self, *a, **kw)[0]
            sync()
            if not bool(torch.isfinite(image).all().item()):
                raise RuntimeError('Nonfinite fixed-render image')
            report['render_shape'] = list(image.shape)
            report['fixed_render_input_sha256'] = {k: hashlib.sha256(v.detach().cpu().numpy().tobytes()).hexdigest() for k, v in kw.items() if isinstance(v, torch.Tensor)}
            raise FixedDone()
        GaussianRasterizer.forward = fixed
    context = {'__name__': '__main__', '__file__': str(args.source / 'gs_simulation.py'),
               '__bench_begin': begin, '__bench_end': end, '__bench_mpm_ready': sync}
    sys.argv = ['gs_simulation.py', '--model_path', str(args.model), '--config', str(args.config),
                '--output_path', str(args.output / 'images'), '--white_bg']
    if args.mode != 'mpm':
        sys.argv.append('--render_img')
    try:
        exec(code, context)
        measured = [f['ms'] for f in report['frames'] if not f['warmup']]
        report['frame_summary'] = {**summary(measured), 'mean_ms': sum(measured) / len(measured)}
        report['status'] = 'COMPLETED_FINITE_FINAL_STATE'
    except FixedDone:
        report['status'] = 'COMPLETED_FIXED_RENDER'
    except BaseException:
        report['status'] = 'FAILED'
        raise
    finally:
        report.pop('_started', None)
        report['torch_peak_allocated_bytes'] = torch.cuda.max_memory_allocated()
        (args.output / 'benchmark.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
