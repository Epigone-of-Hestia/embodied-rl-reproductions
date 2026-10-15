"""CPU-only interval accounting; sums and unions have deliberately different meanings."""
from collections import defaultdict
from contextlib import contextmanager, nullcontext
import math
import time


def union_us(intervals):
    total, end = 0.0, None
    for start, stop in sorted(intervals):
        if not math.isfinite(start + stop) or stop < start:
            raise ValueError('Invalid interval')
        if end is None or start >= end:
            total += stop - start
        elif stop > end:
            total += stop - end
        end = max(end, stop) if end is not None else stop
    return total


class Recorder:
    def __init__(self, clock=time.perf_counter_ns, synchronize=lambda: None, isolated=False):
        self.clock, self.synchronize, self.isolated = clock, synchronize, isolated
        self.zero = clock()
        self.frame = None
        self.rows, self.waits = [], []
        self.annotation = None
        self.stack = []

    def label(self, phase):
        return f'budget|frame={self.frame if self.frame is not None else "startup"}|phase={phase}'

    @contextmanager
    def scope(self, phase):
        start = self.clock()
        parent = self.stack[-1] if self.stack else None
        self.stack.append(phase)
        status = 'COMPLETED'
        try:
            with self.annotation(self.label(phase)) if self.annotation else nullcontext():
                yield
                if self.isolated and not parent:
                    self.sync('isolated_end:' + phase)
        except BaseException:
            status = 'FAILED'
            raise
        finally:
            self.stack.pop()
            end = self.clock()
            self.rows.append({'frame': self.frame, 'phase': phase, 'parent': parent, 'status': status,
                              'start_ns': start - self.zero, 'end_ns': end - self.zero,
                              'host_elapsed_ms': (end - start) / 1e6})

    def sync(self, reason):
        start = self.clock()
        with self.annotation(self.label('wait:' + reason)) if self.annotation else nullcontext():
            self.synchronize()
        self.waits.append({'frame': self.frame, 'parent_phase': self.stack[-1] if self.stack else None,
                           'reason': reason, 'host_wait_ms': (self.clock() - start) / 1e6})

    def frame_budget(self, frame, start, end):
        rows = [r for r in self.rows if r['frame'] == frame and r['parent'] is None]
        intervals = [(r['start_ns'] / 1000, r['end_ns'] / 1000) for r in rows]
        total = (end - start) / 1e6
        stage_sum = sum(r['host_elapsed_ms'] for r in rows)
        coverage = union_us(intervals) / 1000
        return {'frame': frame, 'host_frame_ms': total, 'stage_host_sum_ms': stage_sum,
                'stage_host_union_ms': coverage, 'outside_stage_ms': total - coverage,
                'stage_overlap_ms': stage_sum - coverage,
                'closure_residual_ms': total - stage_sum - (total - coverage)}


def analyze_trace(trace):
    events = [e for e in trace['traceEvents'] if e.get('ph') == 'X' and 'dur' in e]
    stages = [e for e in events if e.get('cat') in {'user_annotation', 'cpu_op'} and e.get('name', '').startswith('budget|')
              and '|phase=wait:' not in e['name'] and '|phase=warp.' not in e['name']]
    cpu = [e for e in events if e.get('cat') in {'cpu_op', 'user_annotation', 'cuda_runtime', 'cuda_driver'}]
    external = defaultdict(list)
    correlation = defaultdict(list)
    verified_links = defaultdict(set)
    for link in trace.get('budget_external_correlations', []):
        if link['external_kind'] == 5:  # CUDA 11.8 CUSTOM2, our explicitly recorded scope stack.
            verified_links[link['correlation_id']].add(link['external_id'])
    for e in cpu:
        args = e.get('args', {})
        if 'External id' in args:
            external[args['External id']].append(e)
        if e.get('cat') in {'cuda_runtime', 'cuda_driver'} and 'correlation' in args:
            correlation[args['correlation']].append(e)
    groups = defaultdict(lambda: {'count': 0, 'duration_sum_us': 0.0, 'intervals': [], 'transfer_bytes': 0})
    kinds, runtime, kernels, all_gpu = defaultdict(float), defaultdict(float), defaultdict(float), []
    for e in events:
        category = e.get('cat')
        if category in {'cuda_runtime', 'cuda_driver'}:
            runtime[e['name']] += e['dur']
        if category not in {'kernel', 'gpu_memcpy', 'gpu_memset'}:
            continue
        all_gpu.append((e['ts'], e['ts'] + e['dur']))
        kinds[category] += e['dur']
        if category == 'kernel':
            kernels[e['name']] += e['dur']
        args = e.get('args', {})
        linked_ids = verified_links.get(args.get('correlation'), set())
        candidates = [source for identity in linked_ids for source in external.get(identity, [])]
        if not candidates:
            candidates = correlation.get(args.get('correlation'), [])
        # Kineto can export the CUDA correlation id as "External id" when no
        # external-correlation link was recorded. Those two id namespaces may
        # collide with an unrelated CPU op; equality is not ancestry evidence.
        if not candidates and ('correlation' not in args or args.get('External id') != args['correlation']):
            candidates = external.get(args.get('External id'), [])
        labels = set()
        for source in candidates:
            containing = [s for s in stages if s.get('pid') == source.get('pid') and s.get('tid') == source.get('tid')
                          and s['ts'] <= source['ts'] and source['ts'] + source['dur'] <= s['ts'] + s['dur'] + 1]
            if containing:
                smallest = min(containing, key=lambda s: s['dur'])
                labels.add(smallest['name'])
        label = next(iter(labels)) if len(labels) == 1 else 'UNATTRIBUTED'
        group = groups[label]
        group['count'] += 1
        group['duration_sum_us'] += e['dur']
        group['intervals'].append((e['ts'], e['ts'] + e['dur']))
        group['transfer_bytes'] += args.get('bytes', 0)
    total = sum(kinds.values())
    unknown = groups.get('UNATTRIBUTED', {}).get('duration_sum_us', 0)
    for group in groups.values():
        group['duration_union_us'] = union_us(group.pop('intervals'))
        group['pct_of_gpu_activity_sum'] = group['duration_sum_us'] / total * 100 if total else None
    frames = [e for e in events if e.get('name', '').startswith('budget_frame|')]
    frame_spans = [(e['ts'], e['ts'] + e['dur']) for e in frames]
    inside = [(max(a, c), min(b, d)) for a, b in all_gpu for c, d in frame_spans if max(a, c) < min(b, d)]
    frame_wall = union_us(frame_spans)
    inside_union = union_us(inside)
    collector = trace.get('collector', {})
    collector_valid = not (collector.get('dropped_records', 0) or collector.get('invalid_timestamps', 0) or collector.get('errors'))
    return {'scope': 'CUDA activities assigned by CPU launch/correlation or external-id ancestry, not by GPU timestamp overlap or guessed kernel names.',
            'gpu_activity_sum_ms': total / 1000, 'gpu_busy_union_ms': union_us(all_gpu) / 1000,
            'gpu_overlap_ms': (total - union_us(all_gpu)) / 1000,
            'attributed_duration_pct': (total - unknown) / total * 100 if total else 0,
            'status': 'ATTRIBUTION_READY' if total > 0 and unknown / total <= 0.01 and frames and collector_valid else 'INCOMPLETE_ATTRIBUTION',
            'collector': collector, 'collector_valid': collector_valid,
            'verified_external_link_count': sum(len(v) for v in verified_links.values()),
            'stage_gpu_activities': dict(groups), 'activity_kind_us': dict(kinds),
            'runtime_api_host_us': dict(runtime), 'kernel_duration_sum_us': dict(kernels),
            'frame_annotation_count': len(frames),
            'annotated_frame_wall_ms': frame_wall / 1000 if frames else None,
            'gpu_busy_inside_frame_ms': inside_union / 1000 if frames else None,
            'no_recorded_gpu_activity_inside_frame_ms': (frame_wall - inside_union) / 1000 if frames else None,
            'gpu_activity_outside_frame_ms': (union_us(all_gpu) - inside_union) / 1000 if frames else None,
            'frame_partition_warning': 'No recorded GPU activity is not automatically CPU computation or removable overhead. Includes waits, submission gaps, I/O and missing activities. Startup trace has no frame partition.',
            'warning': 'Host spans, GPU activities and CUDA API wait spans overlap; never add them into a 100-percent pie. Isolated stage host times are a separate perturbed experiment.'}
