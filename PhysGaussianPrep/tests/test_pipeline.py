import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from pipeline_accounting import Recorder, analyze_trace, union_us
from pipeline_transform import transform_pipeline
from run_pipeline_suite import tasks_for
from analyze_pipeline import isolation_slowdowns

FAKE = b'''
import sys
wp.init()
wp.config.verify_cuda = True
ti.init()
class Dummy:
    pass
if __name__ == "__main__":
    events.append('cli')
    material, bc, times, preprocess, camera = decode_param_json()
    model_path = 'model'
    gaussians = load_checkpoint()
    params = load_params_from_gs()
    gs_num = 1
    mpm_init_vol = get_particle_volume()
    mpm_solver = Solver()
    mpm_space_viewpoint_center = 0
    substep_dt = 0.01
    step_per_frame = 4
    frame_num = 2
    height = width = None
    for frame in tqdm(range(frame_num)):
        current_camera = get_camera_view()
        rasterize = initialize_resterize()
        for step in range(step_per_frame):
            mpm_solver.p2g2p(frame, substep_dt)
        if args.output_ply or args.output_h5:
            save_data_at_frame()
        if args.render_img:
            pos = mpm_solver.export_particle_x_to_torch()
            cov3D = mpm_solver.export_particle_cov_to_torch()
            rot = mpm_solver.export_particle_R_to_torch()
            cov3D = cov3D.view(-1, 6)
            rot = rot.view(-1, 3, 3)
            pos = geometry(pos)
            colors_precomp = convert_SH()
            rendering, raddi = rasterize()
            cv2_img = rendering.cpu()
            cv2_img = cv2.cvtColor(cv2_img)
            if height is None:
                height = width = 2
            assert args.output_path is not None
            cv2.imwrite('image.png', cv2_img)
    if args.compile_video:
        video()
'''


def environment(events):
    class Tensor:
        def view(self, *args):
            return self
        def cpu(self):
            events.append('d2h')
            return self
    class Solver:
        def __init__(self):
            events.append('solver')
        def p2g2p(self, *args):
            events.append('step')
        def export_particle_x_to_torch(self):
            events.append('export_x')
            return Tensor()
        def export_particle_cov_to_torch(self):
            events.append('export_cov')
            return Tensor()
        def export_particle_R_to_torch(self):
            events.append('export_R')
            return Tensor()
    def mark(label, value=None):
        def run(*args, **kw):
            events.append(label)
            return value
        return run
    return {'__name__': '__main__', 'events': events, 'wp': SimpleNamespace(init=mark('wp.init'), config=SimpleNamespace()),
            'ti': SimpleNamespace(init=mark('ti.init')), 'args': SimpleNamespace(output_ply=False, output_h5=False, render_img=True, compile_video=False, output_path='output'),
            'decode_param_json': mark('config', (0, 0, 0, 0, 0)), 'load_checkpoint': mark('load'),
            'load_params_from_gs': mark('preprocess'), 'get_particle_volume': mark('volume'), 'Solver': Solver,
            'get_camera_view': mark('camera'), 'initialize_resterize': lambda: mark('rasterize', (Tensor(), None)),
            'geometry': mark('geometry', Tensor()), 'convert_SH': mark('SH'),
            'cv2': SimpleNamespace(cvtColor=mark('format'), imwrite=mark('png')), 'tqdm': lambda x: x}


class PipelineTests(unittest.TestCase):
    def test_computational_order_and_substep_count(self):
        baseline_events = []
        exec(compile(FAKE, 'fake', 'exec'), environment(baseline_events))
        for io in [True, False]:
            events = []
            rec = Recorder()
            env = environment(events)
            env.update({'__budget_scope': rec.scope, '__budget_sync': lambda reason: events.append('sync:' + reason),
                        '__budget_frame_begin': lambda f, c: setattr(rec, 'frame', f),
                        '__budget_frame_end': lambda f, c: None})
            code, report = transform_pipeline(FAKE, io, enforce_hash=False)
            exec(code, env)
            computational = [e for e in events if not e.startswith('sync:')]
            expected = baseline_events if io else [e for e in baseline_events if e not in {'d2h', 'format', 'png'}]
            self.assertEqual(computational, expected)
            self.assertEqual(events.count('step'), 8)
            self.assertEqual(events.count('sync:exports_to_torch'), 2)
            for i, event in enumerate(events):
                if event == 'export_R':
                    self.assertEqual(events[i + 1], 'sync:exports_to_torch')

    def test_hash_guard(self):
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            transform_pipeline(FAKE, True)

    def test_missing_export_guard(self):
        with self.assertRaisesRegex(ValueError, 'rotation export'):
            transform_pipeline(FAKE.replace(b'export_particle_R_to_torch()', b'other_export()'), True, False)

    def test_union_not_sum(self):
        self.assertEqual(union_us([(0, 10), (5, 15), (15, 20)]), 20)
        with self.assertRaises(ValueError):
            union_us([(5, 1)])

    def test_host_partition_nested_not_double_counted(self):
        tick = iter(range(0, 100000, 1000))
        rec = Recorder(clock=lambda: next(tick))
        rec.frame = 0
        start = rec.clock() - rec.zero
        with rec.scope('mpm'):
            with rec.scope('warp.cuda_build'):
                pass
        with rec.scope('render'):
            pass
        end = rec.clock() - rec.zero
        budget = rec.frame_budget(0, start, end)
        self.assertEqual(budget['stage_overlap_ms'], 0)
        self.assertAlmostEqual(budget['closure_residual_ms'], 0)
        self.assertGreater(budget['outside_stage_ms'], 0)

    def test_exception_is_not_completed(self):
        rec = Recorder()
        with self.assertRaises(RuntimeError):
            with rec.scope('bad'):
                raise RuntimeError('failed')
        self.assertEqual(rec.rows[0]['status'], 'FAILED')

    def test_isolation_pairing_not_independent_medians(self):
        reports = {}
        for mode, value in [('async', 10), ('isolated', 15)]:
            reports['original_' + mode + '_io_00'] = {'variant': 'original', 'clock_mode': mode,
                'instrumentation': {'include_io': True}, 'unprofiled_frame_summary': {'mean_ms': value}}
        self.assertEqual(isolation_slowdowns(reports)[0]['isolated_over_async'], 1.5)
        reports.pop('original_async_io_00')
        self.assertEqual(isolation_slowdowns(reports), [])

    def test_gpu_launch_not_gpu_timestamp_attribution(self):
        e = [dict(ph='X', cat='user_annotation', name='budget_frame|frame=5', pid=1, tid=1, ts=0, dur=200),
             dict(ph='X', cat='user_annotation', name='budget|frame=5|phase=mpm', pid=1, tid=1, ts=0, dur=30, args={'External id': 5}),
             dict(ph='X', cat='user_annotation', name='budget|frame=5|phase=rasterizer', pid=1, tid=1, ts=30, dur=150, args={}),
             dict(ph='X', cat='cuda_runtime', name='cudaLaunchKernel', pid=1, tid=1, ts=10, dur=5, args={'correlation': 9}),
             dict(ph='X', cat='kernel', name='p2g', pid=0, tid=13, ts=50, dur=100, args={'correlation': 9})]
        r = analyze_trace({'traceEvents': e})
        self.assertEqual(r['attributed_duration_pct'], 100)
        self.assertIn('budget|frame=5|phase=mpm', r['stage_gpu_activities'])
        self.assertEqual(r['status'], 'ATTRIBUTION_READY')
        self.assertEqual(r['annotated_frame_wall_ms'], 0.2)
        self.assertEqual(r['gpu_busy_inside_frame_ms'], 0.1)
        self.assertEqual(r['no_recorded_gpu_activity_inside_frame_ms'], 0.1)
        self.assertEqual(r['gpu_activity_outside_frame_ms'], 0)

    def test_external_annotation_attribution(self):
        e = [dict(ph='X', cat='user_annotation', name='budget_frame|frame=5', pid=1, tid=1, ts=0, dur=200),
             dict(ph='X', cat='user_annotation', name='budget|frame=5|phase=mpm', pid=1, tid=1, ts=0, dur=30, args={'External id': 5}),
             dict(ph='X', cat='kernel', name='p2g', pid=0, tid=13, ts=50, dur=100, args={'External id': 5})]
        self.assertEqual(analyze_trace({'traceEvents': e})['attributed_duration_pct'], 100)

    def test_unlinked_correlation_id_collision_is_not_external_ancestry(self):
        e = [dict(ph='X', cat='user_annotation', name='budget_frame|frame=0', pid=1, tid=1, ts=0, dur=200),
             dict(ph='X', cat='cpu_op', name='budget|frame=0|phase=other', pid=1, tid=1, ts=30, dur=100, args={'External id': 3}),
             dict(ph='X', cat='kernel', name='warp_probe', pid=0, tid=13, ts=10, dur=2, args={'External id': 3, 'correlation': 3})]
        r = analyze_trace({'traceEvents': e})
        self.assertEqual(r['attributed_duration_pct'], 0)
        self.assertEqual(r['status'], 'INCOMPLETE_ATTRIBUTION')

    def test_unassigned_is_not_pass(self):
        r = analyze_trace({'traceEvents': [dict(ph='X', cat='kernel', name='p2g', ts=0, dur=10, args={})]})
        self.assertEqual(r['status'], 'INCOMPLETE_ATTRIBUTION')
        self.assertEqual(r['attributed_duration_pct'], 0)

    def test_verified_cupti_link_is_not_an_id_guess(self):
        e = [dict(ph='X', cat='user_annotation', name='budget_frame|frame=0', pid=1, tid=1, ts=0, dur=200),
             dict(ph='X', cat='user_annotation', name='budget|frame=0|phase=mpm', pid=1, tid=1, ts=0, dur=30, args={'External id': 3}),
             dict(ph='X', cat='kernel', name='unknown_name', pid=0, tid=13, ts=50, dur=100, args={'correlation': 3})]
        trace = {'traceEvents': e, 'budget_external_correlations': [dict(correlation_id=3, external_id=3, external_kind=5)],
                 'collector': {'dropped_records': 0, 'invalid_timestamps': 0, 'errors': []}}
        self.assertEqual(analyze_trace(trace)['status'], 'ATTRIBUTION_READY')
        trace['collector']['dropped_records'] = 1
        self.assertEqual(analyze_trace(trace)['status'], 'INCOMPLETE_ATTRIBUTION')
        trace['collector']['dropped_records'] = 0
        trace['budget_external_correlations'][0]['external_kind'] = 4
        self.assertEqual(analyze_trace(trace)['attributed_duration_pct'], 0)

    def test_plan_counts_and_reversal(self):
        plan = json.loads((ROOT / 'config/pipeline_plan.json').read_text())
        self.assertEqual(len(tasks_for('pilot', plan)), 8)
        tasks = tasks_for('formal', plan)
        self.assertEqual(len(tasks), 40)
        self.assertEqual([x[:3] for x in tasks[:8]], list(reversed([x[:3] for x in tasks[8:16]])))
        self.assertFalse('shutdown' in str(tasks_for('trace', plan)))


if __name__ == '__main__':
    unittest.main()
