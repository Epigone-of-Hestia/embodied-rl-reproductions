"""CPU control-flow tests; not substitutes for real CUPTI attribution."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import followup_profile as profile


class ProfileTests(unittest.TestCase):
    def exercise(self,ready):
        events=[]
        class Annotation:
            def __init__(self,label):self.label=label
            def __enter__(self):events.append(('enter',self.label));return self
            def __exit__(self,*a):events.append(('exit',self.label))
        class Session:
            annotation=Annotation
            def __enter__(self):events.append(('session','start'));return self
            def __exit__(self,*a):events.append(('session','stop'))
            def export_chrome_trace(self,path):Path(path).write_text(json.dumps({'traceEvents':[]}))
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)
            def fake_main():
                recorder=profile.entry.Recorder()
                recorder.frame=5
                start=recorder.clock()
                with recorder.scope('camera'):pass
                with recorder.scope('frame_drain'):pass
                row=recorder.frame_budget(5,start-recorder.zero,recorder.clock()-recorder.zero)
                (output/'result.json').write_text(json.dumps({'status':'COMPLETED','frames':[row]}))
            status='ATTRIBUTION_READY' if ready else 'INCOMPLETE_ATTRIBUTION'
            with patch.object(sys,'argv',['followup_profile.py','--output',str(output)]),patch.object(profile,'collector_factory',return_value=Session),patch.object(profile,'analyze_trace',return_value={'status':status}),patch.object(profile.entry,'Recorder',profile.Recorder),patch.object(profile.entry,'main',side_effect=fake_main):
                if ready:profile.main()
                else:
                    with self.assertRaisesRegex(RuntimeError,'incomplete'):profile.main()
            result=json.loads((output/'result.json').read_text())
            self.assertTrue(result['frames'][0]['profiled'])
            self.assertEqual(result['trace']['analysis']['status'],status)
            self.assertEqual(result['status'],'COMPLETED' if ready else 'FAILED_ATTRIBUTION')
            self.assertEqual(events[0],('session','start'))
            self.assertEqual(events[-1],('session','stop'))
            self.assertEqual(events.count(('enter','budget_frame|frame=5')),1)
            self.assertEqual(events.count(('exit','budget_frame|frame=5')),1)

    def test_profile_boundary_and_exclusion(self):self.exercise(True)
    def test_incomplete_attribution_cannot_pass(self):self.exercise(False)


if __name__=='__main__':unittest.main()
