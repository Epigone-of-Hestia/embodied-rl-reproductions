"""Post-collection semantic audit: GPU memset bytes are not transfer bytes.

Original trace/pipeline reports and their frozen code identities are untouched.
Use the copy-only view below instead of the legacy transfer_bytes field that
includes bytes attached to memset activities. Duration/attribution are unchanged.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from pipeline_accounting import analyze_trace


def audit(trace):
    result = {}
    for kind, name in [('gpu_memcpy', 'copies'), ('gpu_memset', 'initialization')]:
        filtered = {**trace, 'traceEvents': [event for event in trace['traceEvents']
                    if event.get('cat') not in {'kernel', 'gpu_memcpy', 'gpu_memset'} or event.get('cat') == kind]}
        a = analyze_trace(filtered)
        by_kind = defaultdict(lambda: {'logical_bytes': 0, 'duration_us': 0.0, 'activities': 0})
        for e in filtered['traceEvents']:
            if e.get('cat') == kind:
                by_kind[e['name']]['logical_bytes'] += e['args'].get('bytes', 0)
                by_kind[e['name']]['duration_us'] += e['dur']
                by_kind[e['name']]['activities'] += 1
        result[name] = {'duration_ms': a['gpu_activity_sum_ms'], 'by_activity_name': dict(by_kind),
            'by_phase': {label: {'logical_bytes': group['transfer_bytes'], 'duration_us': group['duration_sum_us'],
                                'activities': group['count']} for label,group in a['stage_gpu_activities'].items()}}
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    result = {'policy': 'Copies include gpu_memcpy only. GPU memset is device initialization, not transfer. Logical byte counts are not DRAM/PCIe hardware traffic counters.',
              'legacy_field_correction': 'Frozen pipeline analysis stage_gpu_activities.transfer_bytes includes memset bytes. Use this audit for byte counts; original raw evidence is preserved.', 'traces': []}
    for campaign in ['pilot', 'trace']:
        for path in sorted((args.root / campaign).rglob('trace_*.json')):
            result['traces'].append({'trace': path.relative_to(args.root).as_posix(), **audit(json.loads(path.read_text()))})
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('AUDITED_COPY_VS_MEMSET', len(result['traces']))
