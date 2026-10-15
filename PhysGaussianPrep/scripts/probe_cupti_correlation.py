"""Tiny real-GPU causal-correlation regression, not an algorithm benchmark."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))


def main():
    import torch
    import warp as wp
    from pipeline_accounting import analyze_trace
    from cupti_session import collector_factory
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    factory = collector_factory()
    wp.init()
    array = wp.zeros(16, dtype=wp.float32, device='cuda:0')
    wp.launch(probe_fill, dim=16, inputs=[array], device='cuda:0')
    wp.synchronize()
    torch.cuda.synchronize()
    results = []
    # Two sessions in one process test reset/flush behaviour as well as mapping.
    for trial in range(2):
        with factory() as profiler:
            with profiler.annotation('budget_frame|frame=0'):
                with profiler.annotation('budget|frame=0|phase=mpm'):
                    for _ in range(3):
                        wp.launch(probe_fill, dim=16, inputs=[array], device='cuda:0')
                with profiler.annotation('budget|frame=0|phase=torch_test'):
                    value = torch.ones(16, device='cuda') + 2
                with profiler.annotation('budget|frame=0|phase=frame_drain'):
                    wp.synchronize()
                    torch.cuda.synchronize()
        profiler.export_chrome_trace(args.output / f'trace_{trial}.json')
        analysis = analyze_trace(profiler.trace)
        expected = {'budget|frame=0|phase=mpm': 3, 'budget|frame=0|phase=torch_test': 2}
        actual = {k: v['count'] for k, v in analysis['stage_gpu_activities'].items()}
        analysis['exact_expected_activity_counts_pass'] = actual == expected
        analysis['scope'] = '16-value correlation regression only; not PhysGaussian performance'
        (args.output / f'analysis_{trial}.json').write_text(json.dumps(analysis, indent=2))
        results.append(analysis['status'] == 'ATTRIBUTION_READY' and actual == expected)
        print(trial, analysis['status'], analysis['attributed_duration_pct'], actual, flush=True)
    return 0 if all(results) else 1


if __name__ == '__main__':
    import warp as wp
    @wp.kernel
    def probe_fill(array: wp.array(dtype=wp.float32)):
        i = wp.tid()
        array[i] = wp.float32(i * 2 + 1)
    sys.exit(main())
