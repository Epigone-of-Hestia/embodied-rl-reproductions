import ast
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from benchmark_transform import transform

FAKE = b'''\nfor frame in tqdm(range(frame_num)):
    current_camera = get_camera()
    rasterize = initialize_resterize(current_camera)
    for step in range(step_per_frame):
        step_fn(step)
    if args.render_img:
        rot = mpm_solver.export_particle_R_to_torch()
        rendering, radii = rasterize()
        cv2_img = rendering.cpu()
        cv2_img = cv2.cvtColor(cv2_img)
        cv2.imwrite("x.png", cv2_img)
'''


class TransformTests(unittest.TestCase):
    def test_all_modes_compile(self):
        for mode in ['mpm', 'combined', 'with-io', 'fixed-render']:
            code, report = transform(FAKE, mode, enforce_hash=False)
            self.assertIsNotNone(code)
            self.assertEqual(report['removed_png_cpu_tail'], mode in ['combined', 'fixed-render'])
            self.assertEqual(report['removed_frame_camera'], mode == 'mpm')

    def test_hash_must_match(self):
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            transform(FAKE, 'combined')

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            transform(FAKE, 'bad', enforce_hash=False)

    def test_ambiguous_loop_rejected(self):
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            transform(FAKE + FAKE, 'mpm', enforce_hash=False)

    def test_missing_io_anchor_rejected(self):
        with self.assertRaisesRegex(ValueError, 'conversion'):
            transform(FAKE.replace(b'cv2_img = rendering.cpu()', b'other = rendering.cpu()'), 'combined', enforce_hash=False)

    def test_semantics_and_fences(self):
        events = []
        class Args:
            render_img = True
        class FakeRender:
            def cpu(self):
                events.append('cpu')
                return self
        class Cv2:
            def cvtColor(self, image):
                return image
            def imwrite(self, *args):
                events.append('png')
        class Solver:
            def export_particle_R_to_torch(self):
                events.append('derived')
        for mode in ['combined', 'mpm', 'with-io']:
            events.clear()
            code, _ = transform(FAKE, mode, enforce_hash=False)
            env = {'args': Args(), 'frame_num': 2, 'step_per_frame': 3,
                   'get_camera': lambda: events.append('camera'),
                   'initialize_resterize': lambda x: lambda: (FakeRender(), None),
                   'step_fn': lambda x: events.append('step'), 'cv2': Cv2(), 'mpm_solver': Solver(),
                   '__bench_begin': lambda f, c: events.append('begin'),
                   '__bench_end': lambda f, c: events.append('end'),
                   '__bench_mpm_ready': lambda: events.append('fence')}
            exec(code, env)
            self.assertEqual(events.count('step'), 6)
            self.assertEqual(events.count('begin'), 2)
            self.assertEqual(events.count('end'), 2)
            self.assertEqual(events.count('camera'), 0 if mode == 'mpm' else 2)
            self.assertEqual(events.count('fence'), 0 if mode == 'mpm' else 4)
            for i, event in enumerate(events):
                if event == 'derived':
                    self.assertEqual(events[i + 1], 'fence')
            self.assertEqual(events.count('png'), 2 if mode == 'with-io' else 0)


if __name__ == '__main__':
    unittest.main()
