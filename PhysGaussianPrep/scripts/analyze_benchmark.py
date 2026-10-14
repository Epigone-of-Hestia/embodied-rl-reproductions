"""Cloud quality comparison uses raw float snapshots; export only small evidence."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from timing import summary


def main():
    import numpy as np
    p = argparse.ArgumentParser()
    p.add_argument('suite', type=Path)
    p.add_argument('--original-repeat-reference', type=Path)
    args = p.parse_args()
    suite = args.suite.resolve()
    metadata = json.loads((suite / 'suite.json').read_text())
    groups = defaultdict(list)
    runs = {}
    for item in metadata['runs']:
        if item['exit_code'] != 0:
            raise RuntimeError('Failed process: ' + item['name'])
        path = suite / item['name']
        report = json.loads((path / 'benchmark.json').read_text())
        if not report['status'].startswith('COMPLETED'):
            raise RuntimeError('Incomplete benchmark')
        runs[item['name']] = report
        groups[report['mode'] + '/' + report['variant']].append(report)
    result = {'status': 'QUALITY_REVIEW_REQUIRED', 'suite': suite.name,
              'quality_gates': metadata['quality_gates_declared_before_runs'],
              'timing_scope': 'Full-device completed frame-body latency. Excludes setup and warmup. Twenty evolving measured frame indices per fresh process; pooled frames are correlated, not 100 independent identical-input trials.',
              'performance': {}, 'comparisons': [], 'initial_state_identical': None}
    for name, reports in groups.items():
        frame_samples = []
        trial_means = []
        for report in reports:
            samples = report.get('fixed_render', {}).get('samples_ms') if report['mode'] == 'fixed-render' else [f['ms'] for f in report['frames'] if not f['warmup']]
            frame_samples.extend(samples)
            trial_means.append(statistics.mean(samples))
        result['performance'][name] = {'process_trials': len(reports), 'trial_means_ms': trial_means,
                                       'median_trial_mean_ms': statistics.median(trial_means),
                                       'trial_mean_range_ms': [min(trial_means), max(trial_means)],
                                       'pooled_descriptive': summary(frame_samples)}
    initial = [report['initial'] for report in runs.values()]
    result['initial_state_identical'] = all(v == initial[0] for v in initial)
    if not result['initial_state_identical']:
        raise RuntimeError('Initial particle arrays differ')
    fixed = groups.get('fixed-render/original', [])
    if fixed:
        result['fixed_render_inputs_identical'] = all(r['fixed_render_input_sha256'] == fixed[0]['fixed_render_input_sha256'] and r['shared_fixed_input_sha256'] == fixed[0]['shared_fixed_input_sha256'] for r in fixed)
        result['shared_fixed_input_sha256'] = fixed[0]['shared_fixed_input_sha256']
        if not result['fixed_render_inputs_identical']:
            raise RuntimeError('Fixed renderer inputs differ')
    gates = result['quality_gates']
    thresholds = {'particle_x': ('x_max_abs', 'x_rmse'), 'particle_v': ('v_max_abs', 'v_rmse'),
                  'particle_F': ('F_max_abs', 'F_rmse')}
    def compare(a_name, b_name, category, physics_only=False, reference_root=None):
        a = np.load((reference_root or suite) / a_name / 'final.npz')
        b = np.load(suite / b_name / 'final.npz')
        metrics = {}
        keys = list(a.files)
        if physics_only:
            # R and cov are derived lazily only when rendering; omit those from A-vs-C physical equivalence.
            keys = [k for k in keys if k not in {'particle_R', 'particle_cov', 'image'}]
        for key in keys:
            if key not in b.files:
                raise RuntimeError('Missing comparison array')
            if a[key].shape != b[key].shape:
                raise RuntimeError('Shape mismatch')
            diff = a[key].astype('float64') - b[key].astype('float64')
            mse = float(np.mean(diff ** 2))
            metric = {'max_abs': float(np.max(np.abs(diff))), 'rmse': mse ** 0.5,
                      'mae': float(np.mean(np.abs(diff)))}
            reference_rms = float(np.sqrt(np.mean(a[key].astype('float64') ** 2)))
            reference_peak = float(np.max(np.abs(a[key])))
            metric['relative_l2'] = metric['rmse'] / reference_rms if reference_rms else None
            metric['max_abs_over_reference_peak'] = metric['max_abs'] / reference_peak if reference_peak else None
            if key in thresholds:
                max_gate, rmse_gate = thresholds[key]
                metric['gate_pass'] = metric['max_abs'] <= gates[max_gate] and metric['rmse'] <= gates[rmse_gate]
            if key == 'image':
                metric['psnr_db'] = float(-10 * np.log10(mse)) if mse else None
                metric['psnr_infinite'] = mse == 0
                metric['gate_pass'] = (mse == 0 or metric['psnr_db'] >= gates['image_psnr_db_min']) and metric['mae'] <= gates['image_mae_max']
            metrics[key] = metric
        comparison = {'reference': a_name, 'candidate': b_name, 'category': category, 'metrics': metrics,
                      'declared_gates_pass': all(v.get('gate_pass', True) for v in metrics.values())}
        result['comparisons'].append(comparison)
    if args.original_repeat_reference:
        reference_root = args.original_repeat_reference.resolve()
        other = json.loads((reference_root / 'suite.json').read_text())
        if other['config_sha256'] != metadata['config_sha256'] or other['source'] != metadata['source'] or other['asset_manifest'] != metadata['asset_manifest']:
            raise RuntimeError('Repeat reference input locks differ')
        other_report = json.loads((reference_root / 'combined_original_00/benchmark.json').read_text())
        if other_report['initial'] != runs['combined_original_00']['initial'] or other_report['variant'] != 'original' or not other_report['verify_cuda_during_frames'] or not other_report['scoped_timers_during_frames']:
            raise RuntimeError('Repeat reference was not synchronized original')
        compare('combined_original_00', 'combined_original_00', 'original_long_repeat_redundant_fence_difference', reference_root=reference_root)
        result['original_repeat_reference'] = {'suite': reference_root.name,
            'scope': 'Earlier original had verify_cuda=True and synchronous export timers, so export fence was already guaranteed. Later explicit additional fence is redundant for original. Used only for long-run nondeterminism context, not pooled timing.'}
    for mode in ['mpm', 'combined']:
        originals = sorted(n for n, r in runs.items() if r['mode'] == mode and r['variant'] == 'original')
        if not originals:
            continue
        for name in originals[1:]:
            compare(originals[0], name, 'original_repeat_nondeterminism')
        for name, report in runs.items():
            if report['mode'] == mode and report['variant'] != 'original':
                trial = name.rsplit('_', 1)[1]
                ref = f'{mode}_original_{trial}'
                compare(ref if ref in runs else originals[0], name, 'diagnostic_removal')
            if report['mode'] == 'with-io' and mode == 'combined':
                compare(originals[0], name, 'io_removal')
    if 'mpm_original_00' in runs and 'combined_original_00' in runs:
        compare('mpm_original_00', 'combined_original_00', 'physical_only_A_vs_C', physics_only=True)
    result['paired_speedups'] = {}
    for mode in ['mpm', 'combined']:
        values = []
        for name, report in runs.items():
            if report['mode'] == mode and report['variant'] == 'diagnostics-off':
                ref = mode + '_original_' + name.rsplit('_', 1)[1]
                if ref in runs:
                    values.append(runs[ref]['frame_summary']['mean_ms'] / report['frame_summary']['mean_ms'])
        if values:
            result['paired_speedups'][mode] = {'ratios': values, 'median': statistics.median(values),
                                              'range': [min(values), max(values)]}
    result['status'] = 'PASS_DECLARED_ENGINEERING_GATES' if all(c['declared_gates_pass'] for c in result['comparisons']) else 'FAIL_DECLARED_ENGINEERING_GATES'
    if not result['comparisons']:
        result['status'] = 'NO_QUALITY_PAIRS_PROFILE_ONLY'
    (suite / 'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'comparisons'}, indent=2))
    return 1 if result['status'].startswith('FAIL') else 0


if __name__ == '__main__':
    sys.exit(main())
