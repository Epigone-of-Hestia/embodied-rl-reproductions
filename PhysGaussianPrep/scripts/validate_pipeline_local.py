"""Prepare inspect evidence without importing torch/warp/taichi or running GPU code."""
import hashlib
import json
from pathlib import Path
import sys
from pipeline_entry import transform_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from pipeline_accounting import analyze_trace


def main():
    raw = (ROOT / 'runtime/upstream-reference/gs_simulation.py').read_bytes()
    checks = {str(io): transform_pipeline(raw, io)[1] for io in [False, True]}
    old = ROOT / 'results/baseline_20261014/profile-2080ti-002/combined_diagnostics-off_00/trace.json'
    analysis = analyze_trace(json.loads(old.read_text()))
    if analysis['status'] != 'INCOMPLETE_ATTRIBUTION' or analysis['frame_annotation_count']:
        raise RuntimeError('Legacy trace must not be mislabeled as complete phase-accounting evidence')
    result = {'status': 'PASS_CPU_PREPARATION_ONLY_GPU_PILOT_REQUIRED',
              'source_sha256': hashlib.sha256(raw).hexdigest(), 'real_pinned_ast_modes': checks,
              'legacy_trace_negative_control': {k: analysis[k] for k in ['status', 'gpu_activity_sum_ms', 'gpu_busy_union_ms', 'attributed_duration_pct', 'frame_annotation_count']},
              'not_done': ['New GPU execution', 'New CUDA external-id coverage validation', 'New quality measurement', 'Hardware counters']}
    out = ROOT / 'results/pipeline_preparation_20261014'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'local_inspection.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(result['status'])


if __name__ == '__main__':
    main()
