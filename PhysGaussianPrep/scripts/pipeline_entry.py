"""GPU-only execution; inspect-only is safe without any GPU package on the PC."""
import argparse
from contextlib import nullcontext
from importlib.metadata import version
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
from pipeline_accounting import Recorder, analyze_trace
from timing import summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--inspect-only', action='store_true')
    for name in ['model', 'config', 'output']:
        p.add_argument('--' + name, type=Path)
    p.add_argument('--variant', choices=['original', 'diagnostics-off'], default='diagnostics-off')
    p.add_argument('--clock-mode', choices=['async', 'isolated'], default='async')
    p.add_argument('--include-io', action='store_true')
    p.add_argument('--warmup', type=int, default=5)
    p.add_argument('--trace-frames', default='')
    p.add_argument('--trace-startup', action='store_true')
    p.add_argument('--compiled-cc', default='7.5')
    args = p.parse_args()
    source = args.source.resolve()
    raw = (source / 'gs_simulation.py').read_bytes()
    code, instrumentation = transform_pipeline(raw, args.include_io)
    if args.inspect_only:
        print(json.dumps({'status': 'CPU_AST_INSPECTION_ONLY', **instrumentation}, indent=2))
        return 0
    if os.name != 'posix':
        p.error('Execution is cloud Linux only; local PC uses --inspect-only')
    if not all([args.model, args.config, args.output]) or args.warmup < 1:
        p.error('model/config/output and warmup>=1 required')
    args.model = args.model.resolve()
    args.config = args.config.resolve()
    args.output = args.output.resolve()
    config = json.loads(args.config.read_text())
    frame_count = config['frame_num']
    trace_frames = {int(x) for x in args.trace_frames.split(',') if x}
    if any(x < args.warmup or x >= frame_count for x in trace_frames):
        p.error('Profile frames must be measured frame indices')
    recorder = Recorder()
    report = {'status': 'STARTED', 'scope': 'Pinned pretrained ficus forward pipeline; not training/reconstruction',
              'instrumentation': instrumentation, 'variant': args.variant, 'clock_mode': args.clock_mode,
              'warmup_frames': args.warmup, 'frames': [], 'traces': {}, 'jit_observations': [],
              'cache_policy': 'Fresh processes, existing Warp/driver caches preserved. Not forced cache-cold compilation.',
              'accounting_policy': 'Host phase durations partition frame wall time; GPU sum/union and API waits are separate overlapping views.'}
    report['startup_trace_scope'] = 'CUDA trace starts after package imports and driver/seed initialization. Those bootstrap stages have host timing only; CUDA attribution coverage refers only to recorded activities, not the whole startup.'
    context, active_profiler, frame_annotation = {}, None, None
    try:
        with recorder.scope('startup.package_imports'):
            import numpy as np
            import torch
            import taichi as ti
            import warp as wp
            import warp.context as wp_context
            import warp.build as wp_build
        with recorder.scope('startup.seed_driver_init'):
            random.seed(42)
            np.random.seed(42)
            torch.manual_seed(42)
            torch.cuda.manual_seed_all(42)
            torch.cuda.current_stream()
            wp.init()
            cap = torch.cuda.get_device_capability()
            if f'{cap[0]}.{cap[1]}' != args.compiled_cc:
                raise RuntimeError('GPU capability differs from recorded extension build target; verify/rebuild extensions before running')
            report['device'] = {'name': torch.cuda.get_device_name(), 'cc': list(cap),
                                'torch': torch.__version__, 'warp': version('warp-lang'),
                                'python': sys.version.split()[0], 'torch_stream': torch.cuda.current_stream().cuda_stream,
                                'warp_stream': wp.get_stream('cuda:0').cuda_stream, 'taichi_gb': 4}
        def synchronize():
            wp.synchronize()
            torch.cuda.synchronize()
        recorder.synchronize = synchronize
        recorder.isolated = args.clock_mode == 'isolated'
        profiler_factory = None
        if args.trace_startup or trace_frames:
            with recorder.scope('instrumentation.profiler_tool_setup'):
                from cupti_session import collector_factory
                profiler_factory = collector_factory()
        original_ti_init = ti.init
        def ti_init(*a, **kw):
            kw['device_memory_GB'] = 4.0
            return original_ti_init(*a, **kw)
        ti.init = ti_init
        seen = set()
        module_load = wp_context.Module.load
        def load(module, *a, **kw):
            key = (module.name, str(a[0] if a else kw.get('device')))
            if key in seen:
                return module_load(module, *a, **kw)
            seen.add(key)
            start = time.perf_counter()
            with recorder.scope('warp.module_first_load'):
                value = module_load(module, *a, **kw)
            report['jit_observations'].append({'kind': 'module_first_load', 'module': module.name,
                'host_ms': (time.perf_counter() - start) * 1000, 'frame': recorder.frame,
                'interpretation': 'Includes cache lookup/code generation/module load, not necessarily compilation'})
            return value
        wp_context.Module.load = load
        build_cuda = wp_build.build_cuda
        def build(*a, **kw):
            start = time.perf_counter()
            with recorder.scope('warp.cuda_build'):
                value = build_cuda(*a, **kw)
            report['jit_observations'].append({'kind': 'observed_warp_build_cuda', 'frame': recorder.frame,
                                             'host_ms': (time.perf_counter() - start) * 1000})
            return value
        wp_build.build_cuda = build
        def start_profile():
            nonlocal active_profiler
            synchronize()
            active_profiler = profiler_factory()
            active_profiler.__enter__()
            recorder.annotation = active_profiler.annotation
        def finish_profile(label):
            nonlocal active_profiler
            recorder.annotation = None
            active_profiler.__exit__(None, None, None)
            path = args.output / ('trace_' + label + '.json')
            active_profiler.export_chrome_trace(str(path))
            data = json.loads(path.read_text())
            report['traces'][label] = {'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                                     'analysis': analyze_trace(data)}
            active_profiler = None
        names = ['particle_x', 'particle_v', 'particle_F', 'particle_F_trial', 'particle_C',
                 'particle_cov', 'particle_R', 'particle_stress', 'particle_mass', 'particle_vol', 'particle_density']
        def snapshot(label, env):
            synchronize()
            arrays, info = {}, {}
            for name in names:
                array = wp.to_torch(getattr(env['mpm_solver'].mpm_state, name)).detach().cpu().numpy().copy()
                if not np.isfinite(array).all():
                    raise RuntimeError('Nonfinite state: ' + name)
                arrays[name] = array
                info[name] = {'dtype': str(array.dtype), 'shape': list(array.shape), 'sha256': hashlib.sha256(array.tobytes()).hexdigest()}
            if 'rendering' in env:
                arrays['image'] = env['rendering'].detach().cpu().numpy().copy()
                if not np.isfinite(arrays['image']).all():
                    raise RuntimeError('Nonfinite image')
            np.savez(args.output / (label + '.npz'), **arrays)
            report[label] = info
            report['particles'] = env['mpm_solver'].n_particles
            report['grid'] = env['mpm_solver'].mpm_model.n_grid
        def begin(frame, env):
            nonlocal frame_annotation
            if frame == 0:
                with recorder.scope('startup.ready_wait'):
                    recorder.sync('startup_complete')
                startup_end = recorder.clock() - recorder.zero
                report['startup_completed_ms'] = startup_end / 1e6
                startup_budget = recorder.frame_budget(None, 0, startup_end)
                startup_budget['host_startup_ms'] = startup_budget.pop('host_frame_ms')
                report['startup_host_budget'] = startup_budget
                if active_profiler is not None:
                    finish_profile('startup')
                snapshot('initial', env)
                wp.ScopedTimer.enabled = args.variant == 'original'
                wp.config.verify_cuda = args.variant == 'original'
                report['substeps_per_frame'] = env['step_per_frame']
            recorder.frame = frame
            recorder.sync('before_frame_excluded')
            if frame in trace_frames:
                start_profile()
            frame_annotation = active_profiler.annotation(f'budget_frame|frame={frame}') if active_profiler else nullcontext()
            frame_annotation.__enter__()
            report['_frame_start'] = recorder.clock()
        def end(frame, env):
            nonlocal frame_annotation
            stop = recorder.clock()
            row = recorder.frame_budget(frame, report.pop('_frame_start') - recorder.zero, stop - recorder.zero)
            row.update({'warmup': frame < args.warmup, 'profiled': frame in trace_frames})
            if row['outside_stage_ms'] < -1e-5 or abs(row['stage_overlap_ms']) > 1e-5:
                raise RuntimeError('Host phase partition overlaps or exceeds frame')
            report['frames'].append(row)
            frame_annotation.__exit__(None, None, None)
            if active_profiler is not None:
                finish_profile(f'frame_{frame:04d}')
            if frame == frame_count - 1:
                snapshot('final', env)
                recorder.frame = None
        os.chdir(source)
        sys.path[:0] = [str(source), str(source / 'gaussian-splatting')]
        sys.argv = ['gs_simulation.py', '--model_path', str(args.model.resolve()), '--config', str(args.config.resolve()),
                    '--output_path', str(args.output / 'images'), '--white_bg', '--render_img']
        context = {'__name__': '__main__', '__file__': str(source / 'gs_simulation.py'), '__budget_scope': recorder.scope,
                   '__budget_sync': recorder.sync, '__budget_frame_begin': begin, '__budget_frame_end': end}
        if args.trace_startup:
            with recorder.scope('instrumentation.trace_start'):
                start_profile()
        exec(code, context)
        measured = [r['host_frame_ms'] for r in report['frames'] if not r['warmup'] and not r['profiled']]
        report['unprofiled_frame_summary'] = {**summary(measured), 'mean_ms': sum(measured) / len(measured)} if measured else None
        report['status'] = 'COMPLETED_FINITE_STATE_GPU_ATTRIBUTION_REVIEW_REQUIRED'
    except BaseException:
        report['status'] = 'FAILED'
        raise
    finally:
        report.pop('_frame_start', None)
        report['stage_host_records'] = recorder.rows
        report['wait_records'] = recorder.waits
        report['wait_warning'] = 'Wait records are nested within host stages except explicitly excluded before-frame waits; do not add them again.'
        (args.output / 'pipeline.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
