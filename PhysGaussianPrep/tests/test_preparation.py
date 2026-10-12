import io
import json
import math
from pathlib import Path
import random
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from reference import stencil, p2g_pic, g2p_pic, deform_covariance, composite
from fetch_model import safe_members
from preflight import collect
from timing import summary, timed_call, repeat_fixed
from run_cloud import build_config


class ReferenceTests(unittest.TestCase):
    def test_partition_unity_and_linear_reproduction(self):
        rng = random.Random(42)
        for _ in range(100):
            p = [rng.uniform(-2, 2) for _ in range(3)]
            nodes = stencil(p, 0.1)
            self.assertEqual(len(nodes), 27)
            self.assertTrue(all(w >= 0 for _, w in nodes))
            self.assertAlmostEqual(sum(w for _, w in nodes), 1.)
            for d in range(3):
                self.assertAlmostEqual(sum(node[d] * 0.1 * w for node, w in nodes), p[d])

    def test_p2g_mass_momentum(self):
        particles = [([0.12, 0.24, 0.36], 2., [1., -2., 3.]), ([0.21, 0.22, 0.3], 3., [-2., 1., 0.])]
        grid = p2g_pic(particles, 0.1)
        self.assertAlmostEqual(sum(v[0] for v in grid.values()), 5.)
        for d, expected in enumerate([-4., -1., 6.]):
            self.assertAlmostEqual(sum(v[1][d] for v in grid.values()), expected)

    def test_constant_velocity_round_trip(self):
        position, velocity = [0.23, 0.34, 0.45], [1., -2., 0.5]
        grid = p2g_pic([(position, 2., velocity)], 0.1)
        for a, b in zip(g2p_pic(position, grid, 0.1), velocity):
            self.assertAlmostEqual(a, b)

    def test_pic_dissipation_not_energy_conservation(self):
        p = [0.25, 0.25, 0.25]
        grid = p2g_pic([(p, 1., [1., 0., 0.]), (p, 1., [-1., 0., 0.])], 0.1)
        self.assertEqual(g2p_pic(p, grid, 0.1), [0., 0., 0.])

    def test_covariance_rotation(self):
        F = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        self.assertEqual(deform_covariance(F, [[1, 0, 0], [0, 4, 0], [0, 0, 9]]), [[4, 0, 0], [0, 1, 0], [0, 0, 9]])

    def test_covariance_scale(self):
        self.assertEqual(deform_covariance([[2, 0, 0], [0, 3, 0], [0, 0, 1]], [[1, 0, 0], [0, 1, 0], [0, 0, 1]]), [[4, 0, 0], [0, 9, 0], [0, 0, 1]])

    def test_alpha_blend(self):
        self.assertEqual(composite([(0.5, [1, 0, 0]), (0.5, [0, 1, 0])], [0, 0, 1]), [0.5, 0.25, 0.25])

    def test_alpha_order_matters(self):
        self.assertNotEqual(composite([(0.5, [1, 0, 0]), (0.5, [0, 1, 0])], [0, 0, 0]), composite([(0.5, [0, 1, 0]), (0.5, [1, 0, 0])], [0, 0, 0]))

    def test_invalid_input(self):
        for position, dx in [([math.nan, 0, 0], 1), ([0, 0, 0], 0)]:
            with self.assertRaises(ValueError):
                stencil(position, dx)
        with self.assertRaises(ValueError):
            p2g_pic([([0, 0, 0], -1, [0, 0, 0])], 1)
        with self.assertRaises(ValueError):
            composite([(1.1, [0, 0, 0])], [0, 0, 0])


class InfrastructureTests(unittest.TestCase):
    def test_timer_synchronizes_before_and_after(self):
        events = []
        clock = iter([1., 1.002])
        value, ms = timed_call(lambda: events.append('call') or 7, lambda: events.append('sync'), lambda: next(clock))
        self.assertEqual(events, ['sync', 'call', 'sync'])
        self.assertEqual(value, 7)
        self.assertAlmostEqual(ms, 2.)

    def test_nearest_rank_summary(self):
        result = summary(list(range(1, 21)))
        self.assertEqual(result['median_ms'], 10.5)
        self.assertEqual(result['p95_ms'], 19)
        for bad in [[], [math.nan], [-1]]:
            with self.assertRaises(ValueError):
                summary(bad)

    def test_fixed_repeats(self):
        calls = []
        result = repeat_fixed(lambda: calls.append(1), lambda: None, warmup=2, repeats=3)
        self.assertEqual(len(calls), 5)
        self.assertEqual(result['samples'], 3)

    def test_smoke_config_only_shortens_duration(self):
        original = {'frame_num': 125, 'substep_dt': 1e-4, 'n_grid': 64}
        config = build_config(original, 3)
        self.assertEqual(original['frame_num'], 125)
        self.assertEqual(config, {**original, 'frame_num': 3})
        with self.assertRaises(ValueError):
            build_config(original, 0)

    def test_archive_rejects_traversal(self):
        for name in ['../escape', '/absolute', 'C:/escape', '..\\escape']:
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, 'w') as zf:
                zf.writestr(name, 'x')
            with zipfile.ZipFile(buffer) as zf, tempfile.TemporaryDirectory() as temp:
                with self.assertRaises(ValueError):
                    safe_members(zf, Path(temp))

    def test_archive_accepts_model(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as zf:
            zf.writestr('ficus/point_cloud.ply', 'x')
        with zipfile.ZipFile(buffer) as zf, tempfile.TemporaryDirectory() as temp:
            self.assertEqual(len(safe_members(zf, Path(temp))), 1)

    def test_source_lock(self):
        lock = json.loads((ROOT / 'config/source_lock.json').read_text())
        for sha in [lock['commit'], *lock['submodules'].values()]:
            self.assertRegex(sha, r'^[0-9a-f]{40}$')

    def test_no_fabricated_gpu_metrics(self):
        config = json.loads((ROOT / 'config/experiment_template.json').read_text())
        self.assertEqual(config['status'], 'NOT_RUN_ON_GPU')
        for key in ['A_mpm', 'B_fixed_state_render', 'C_end_to_end']:
            self.assertTrue(all(x is None for x in config[key].values()))

    def test_cpu_preflight_does_not_import_gpu_packages(self):
        report = collect(False)
        self.assertEqual(report['status'], 'CPU_ONLY_GPU_NOT_TESTED')
        self.assertEqual(report['errors'], [])
        self.assertNotIn('torch', sys.modules)


if __name__ == '__main__':
    unittest.main()
