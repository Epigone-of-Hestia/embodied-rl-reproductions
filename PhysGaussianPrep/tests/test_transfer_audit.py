import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from audit_pipeline_transfers import audit


class TransferAuditTests(unittest.TestCase):
    def test_device_initialization_is_not_a_copy(self):
        trace = {'traceEvents': [
            dict(ph='X', cat='user_annotation', name='budget_frame|frame=0', ts=0, dur=100, pid=1, tid=1),
            dict(ph='X', cat='user_annotation', name='budget|frame=0|phase=camera', ts=0, dur=10, pid=1, tid=1, args={'External id': 1}),
            dict(ph='X', cat='gpu_memcpy', name='memcpy_kind_1', ts=20, dur=2, args={'correlation': 3, 'bytes': 123}),
            dict(ph='X', cat='gpu_memset', name='memset', ts=30, dur=3, args={'correlation': 4, 'bytes': 666})],
            'budget_external_correlations': [dict(correlation_id=3, external_id=1, external_kind=5),
                                               dict(correlation_id=4, external_id=1, external_kind=5)]}
        result = audit(trace)
        phase = 'budget|frame=0|phase=camera'
        self.assertEqual(result['copies']['by_phase'][phase]['logical_bytes'], 123)
        self.assertEqual(result['initialization']['by_phase'][phase]['logical_bytes'], 666)


if __name__ == '__main__':
    unittest.main()
