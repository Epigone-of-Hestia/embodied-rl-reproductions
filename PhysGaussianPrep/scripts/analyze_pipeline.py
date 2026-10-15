"""Do not release a complete-budget claim when correlation, closure or quality fails."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from timing import summary


def isolation_slowdowns(reports):
    paired = defaultdict(dict)
    for name, report in reports.items():
        if report.get('unprofiled_frame_summary'):
            key = (report['variant'], report['instrumentation']['include_io'], name.rsplit('_', 1)[-1])
            paired[key][report['clock_mode']] = report['unprofiled_frame_summary']['mean_ms']
    return [{'variant': key[0], 'include_io': key[1], 'trial': key[2],
             'async_mean_ms': modes['async'], 'isolated_mean_ms': modes['isolated'],
             'isolated_over_async': modes['isolated'] / modes['async'],
             'review': 'Perturbation, not an algorithm speedup; profiler frames excluded'}
            for key, modes in paired.items() if set(modes) == {'async', 'isolated'} and modes['async'] > 0]


def main():
    import numpy as np
    p = argparse.ArgumentParser()
    p.add_argument('suite', type=Path)
    args = p.parse_args()
    suite = args.suite.resolve()
    meta = json.loads((suite / 'suite.json').read_text())
    reports, groups, failures = {}, defaultdict(list), []
    for run in meta['runs']:
        if run['exit_code']:
            failures.append(run['name'] + ': process failed')
            continue
        report = json.loads((suite / run['name'] / 'pipeline.json').read_text())
        reports[run['name']] = report
        if not report['status'].startswith('COMPLETED'):
            failures.append(run['name'] + ': incomplete')
        startup = report.get('startup_host_budget')
        if not startup or startup['outside_stage_ms'] / max(startup['host_startup_ms'], 1e-12) * 100 > meta['plan']['gates']['outside_host_stage_pct_max'] or abs(startup['stage_overlap_ms']) > meta['plan']['gates']['phase_overlap_ms_max']:
            failures.append(run['name'] + ': startup host partition not closed')
        for row in report['frames']:
            if row['outside_stage_ms'] / max(row['host_frame_ms'], 1e-12) * 100 > meta['plan']['gates']['outside_host_stage_pct_max'] or abs(row['stage_overlap_ms']) > meta['plan']['gates']['phase_overlap_ms_max']:
                failures.append(run['name'] + ': host partition not closed')
        for label, item in report['traces'].items():
            # Startup has no frame annotation by definition; demand phase coverage there too.
            analysis = item['analysis']
            if not analysis.get('collector_valid', True):
                failures.append(run['name'] + ':' + label + ': collector dropped records/errors/invalid timestamps')
            if analysis['gpu_activity_sum_ms'] <= 0 or analysis['attributed_duration_pct'] < 100 - meta['plan']['gates']['unassigned_gpu_activity_pct_max']:
                failures.append(run['name'] + ':' + label + ': GPU attribution incomplete')
            if label != 'startup' and (analysis['frame_annotation_count'] != 1 or analysis['gpu_activity_outside_frame_ms'] is None or analysis['gpu_activity_outside_frame_ms'] > 0.5):
                failures.append(run['name'] + ':' + label + ': frame annotation/stream completion incomplete')
        key = (report['variant'], report['clock_mode'], report['instrumentation']['include_io'])
        groups[key].append(report)
    if not reports or len(reports) != len(meta['runs']):
        failures.append('Some process evidence missing')
    values = list(reports.values())
    if values and any(r['initial'] != values[0]['initial'] for r in values):
        failures.append('Initial arrays differ')
    comparisons = []
    reference_name = 'original_async_io_00'
    if reference_name in reports:
        reference = np.load(suite / reference_name / 'final.npz')
        for name in reports:
            if name == reference_name:
                continue
            candidate = np.load(suite / name / 'final.npz')
            metric = {}
            for field, maximum, rmse in [('particle_x', 1e-3, 1e-4), ('particle_v', 1e-2, 1e-3), ('particle_F', 1e-2, 1e-3)]:
                diff = reference[field].astype('float64') - candidate[field]
                metric[field] = {'max_abs': float(np.max(np.abs(diff))), 'rmse': float(np.sqrt(np.mean(diff ** 2)))}
                if metric[field]['max_abs'] > maximum or metric[field]['rmse'] > rmse:
                    failures.append(name + ': quality ' + field)
            image_diff = reference['image'].astype('float64') - candidate['image']
            mse = float(np.mean(image_diff ** 2))
            metric['image'] = {'psnr_db': float(-10 * np.log10(mse)) if mse else None,
                               'psnr_infinite': not mse, 'mae': float(np.mean(np.abs(image_diff)))}
            if (mse and metric['image']['psnr_db'] < 40) or metric['image']['mae'] > 0.005:
                failures.append(name + ': image quality')
            # Full precision does not imply stress/C equivalence. Report both separately.
            for field in ['particle_C', 'particle_stress']:
                diff = reference[field].astype('float64') - candidate[field]
                norm = float(np.linalg.norm(reference[field].astype('float64')))
                metric[field] = {'relative_l2': float(np.linalg.norm(diff)) / norm if norm else None,
                                 'max_abs': float(np.max(np.abs(diff))), 'gate': 'REVIEW_NOT_DECLARED_EQUIVALENT'}
            comparisons.append({'reference': reference_name, 'candidate': name, 'metrics': metric})
    elif meta['campaign'] != 'trace':
        failures.append('Required synchronized-original quality reference missing')
    performance = {}
    for key, rs in groups.items():
        ordinary = [r for r in rs if r['unprofiled_frame_summary']]
        samples = [f['host_frame_ms'] for r in ordinary for f in r['frames'] if not f['warmup'] and not f['profiled']]
        phase_stats = defaultdict(list)
        for r in ordinary:
            excluded = {f['frame'] for f in r['frames'] if f['warmup'] or f['profiled']}
            for phase in r['stage_host_records']:
                if phase['frame'] is not None and phase['frame'] not in excluded and phase['parent'] is None:
                    phase_stats[phase['phase']].append(phase['host_elapsed_ms'])
        means = [r['unprofiled_frame_summary']['mean_ms'] for r in ordinary]
        elapsed = sum(samples)
        outside = [f['outside_stage_ms'] for r in ordinary for f in r['frames'] if not f['warmup'] and not f['profiled']]
        performance[str(key)] = {'process_trials': len(ordinary), 'trial_means_ms': means,
                                 'median_trial_mean_ms': statistics.median(means) if means else None,
                                 'pooled_descriptive': summary(samples) if samples else None,
                                 'stage_host_descriptive_ms': {k: summary(v) for k, v in phase_stats.items()},
                                 'stage_mean_ms': {k: statistics.mean(v) for k, v in phase_stats.items()},
                                 'host_wall_shares_pct': {**{k: sum(v) / elapsed * 100 for k, v in phase_stats.items()}, 'OUTSIDE_STAGE': sum(outside) / elapsed * 100} if elapsed else None,
                                 'host_share_denominator_ms': elapsed,
                                 'outside_stage_mean_ms': statistics.mean(outside) if outside else None,
                                 'startup_completed_ms': [r['startup_completed_ms'] for r in rs],
                                 'startup_host_budgets': [r.get('startup_host_budget') for r in rs]}
    result = {'status': ('PASS_PILOT_ACCOUNTING_AND_QUALITY' if meta['campaign'] == 'pilot' else 'COMPLETED_REVIEW_ISOLATION_OVERHEAD_AND_QUALITY') if not failures else 'FAIL_DO_NOT_CLAIM_COMPLETE_BUDGET',
              'campaign': meta['campaign'], 'failures': sorted(set(failures)), 'performance': performance,
              'isolation_slowdowns': isolation_slowdowns(reports),
              'comparisons': comparisons, 'code_identity': meta['code_identity'], 'source': meta['source'],
              'assets': meta['assets'], 'plan_sha256': meta['plan_sha256'],
              'warning': 'Async host-stage shares are not GPU execution shares. Isolated wall-stage shares include imposed serialization. Runtime waits/GPU spans overlap host spans. Profiled frames are excluded from ordinary statistics.'}
    (suite / 'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(result['status'], 'failures', len(result['failures']))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
