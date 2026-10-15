"""Derive concise tables from exported evidence without NumPy/GPU dependencies."""
import argparse
import ast
import json
from pathlib import Path
import statistics


def summarize(root):
    formal = json.loads((root / 'formal/analysis.json').read_text())
    trace = json.loads((root / 'trace/analysis.json').read_text())
    rows, indexed = [], {}
    for key, values in formal['performance'].items():
        variant, clock, io = ast.literal_eval(key)
        indexed[(variant, clock, io)] = values
        rows.append({'variant': variant, 'clock': clock, 'io': io,
                     'trials': values['process_trials'], 'trial_means_ms': values['trial_means_ms'],
                     'median_trial_mean_ms': values['median_trial_mean_ms'],
                     'pooled_p95_ms': values['pooled_descriptive'].get('p95_ms'),
                     'startup_median_ms': statistics.median(values['startup_completed_ms'])})
    speedups = []
    for clock in ['async', 'isolated']:
        for io in [False, True]:
            original = indexed[('original', clock, io)]['trial_means_ms']
            off = indexed[('diagnostics-off', clock, io)]['trial_means_ms']
            speedups.append({'clock': clock, 'io': io, 'paired_original_over_off':
                [a / b for a, b in zip(original, off)],
                'median_paired_speedup': statistics.median(a / b for a, b in zip(original, off))})
    quality = {}
    for name, analysis in [('formal', formal), ('long_trace', trace)]:
        comparisons = analysis['comparisons']
        quality[name] = {'comparisons': len(comparisons)}
        for field in ['particle_x', 'particle_v', 'particle_F']:
            quality[name][field] = {metric: max(c['metrics'][field][metric] for c in comparisons)
                                   for metric in ['max_abs', 'rmse']}
        psnr = [c['metrics']['image']['psnr_db'] for c in comparisons if not c['metrics']['image']['psnr_infinite']]
        quality[name]['image'] = {'min_psnr_db': min(psnr) if psnr else None,
                                 'max_mae': max(c['metrics']['image']['mae'] for c in comparisons)}
        for field in ['particle_C', 'particle_stress']:
            quality[name][field] = {'max_relative_l2': max(c['metrics'][field]['relative_l2'] for c in comparisons),
                                   'gate': 'REVIEW_NOT_DECLARED_EQUIVALENT'}
    traces, closure = [], []
    startup_roots = {}
    for campaign in ['pilot', 'formal', 'trace']:
        meta = json.loads((root / campaign / 'suite.json').read_text())
        campaign_rows = []
        for run in meta['runs']:
            report = json.loads((root / campaign / run['name'] / 'pipeline.json').read_text())
            campaign_rows += [(r['outside_stage_ms'] / r['host_frame_ms'] * 100, abs(r['stage_overlap_ms'])) for r in report['frames']]
            if campaign == 'formal' and report['variant'] == 'diagnostics-off' and report['clock_mode'] == 'async' and report['instrumentation']['include_io']:
                for phase in report['stage_host_records']:
                    if phase['frame'] is None and phase['parent'] is None and phase['end_ns'] <= report['startup_completed_ms'] * 1e6:
                        startup_roots.setdefault(phase['phase'], []).append(phase['host_elapsed_ms'])
            for label, item in report['traces'].items():
                a = item['analysis']
                traces.append({'campaign': campaign, 'run': run['name'], 'label': label,
                    **{k:a[k] for k in ['attributed_duration_pct', 'gpu_activity_sum_ms', 'gpu_busy_union_ms', 'gpu_overlap_ms',
                        'annotated_frame_wall_ms', 'gpu_activity_outside_frame_ms', 'stage_gpu_activities', 'collector', 'activity_kind_us']},
                    'top_kernels_us': sorted(a['kernel_duration_sum_us'].items(), key=lambda item:item[1], reverse=True)[:8]})
        closure.append({'campaign': campaign, 'processes': len(meta['runs']), 'frames': len(campaign_rows),
                        'max_outside_host_pct': max(x[0] for x in campaign_rows), 'max_stage_overlap_ms': max(x[1] for x in campaign_rows)})
    return {'performance': rows, 'paired_speedups': speedups, 'quality': quality, 'traces': traces,
            'closure': closure, 'startup_stage_mean_ms_off_async_io': {k:statistics.mean(v) for k,v in startup_roots.items()},
            'host_stage_off_async_io': indexed[('diagnostics-off', 'async', True)]['stage_mean_ms'],
            'host_shares_off_async_io': indexed[('diagnostics-off', 'async', True)]['host_wall_shares_pct'],
            'host_stage_original_async_io': indexed[('original', 'async', True)]['stage_mean_ms'],
            'isolation_slowdowns': formal['isolation_slowdowns']}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('--output', type=Path)
    args = p.parse_args()
    data = json.dumps(summarize(args.root), indent=2)
    if args.output:
        args.output.write_text(data, encoding='utf-8')
    else:
        print(data)
