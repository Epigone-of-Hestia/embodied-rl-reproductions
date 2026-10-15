"""Cloud-only attribution diagnostic, not an algorithm benchmark."""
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
    from scope_extension import native_annotation_factory
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    annotation = native_annotation_factory()
    wp.init()
    array = wp.zeros(16, dtype=wp.float32, device='cuda:0')
    wp.launch(probe_fill, dim=16, inputs=[array], device='cuda:0')
    wp.synchronize()
    torch.cuda.synchronize()
    with torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]) as profiler:
        with torch.profiler.record_function('budget_frame|frame=0'):
            with annotation('budget|frame=0|phase=mpm'):
                for _ in range(3):
                    wp.launch(probe_fill, dim=16, inputs=[array], device='cuda:0')
            with annotation('budget|frame=0|phase=torch_test'):
                value = torch.ones(16, device='cuda') + 2
            with annotation('budget|frame=0|phase=frame_drain'):
                wp.synchronize()
                torch.cuda.synchronize()
    trace = args.output / 'trace.json'
    profiler.export_chrome_trace(str(trace))
    analysis = analyze_trace(json.loads(trace.read_text()))
    analysis['scope'] = '16-value marker probe only; not PhysGaussian performance'
    (args.output / 'analysis.json').write_text(json.dumps(analysis, indent=2))
    print(analysis['status'], analysis['attributed_duration_pct'])
    return 0 if analysis['status'] == 'ATTRIBUTION_READY' else 1


if __name__ == '__main__':
    import warp as wp
    @wp.kernel
    def probe_fill(array: wp.array(dtype=wp.float32)):
        i = wp.tid()
        array[i] = wp.float32(i * 2 + 1)
    sys.exit(main())
