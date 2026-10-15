"""Representative scaling CUPTI run; no profiled frame is ordinary timing."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys

import followup_entry as entry
from pipeline_accounting import Recorder,analyze_trace
from cupti_session import collector_factory


def main():
    factory=collector_factory()
    trace_result={}
    output=Path(sys.argv[sys.argv.index('--output')+1]).resolve()
    class ProfileRecorder(Recorder):
        @contextmanager
        def scope(self,phase):
            if phase=='camera' and self.frame==5:
                self.synchronize()
                self.collector=factory()
                self.collector.__enter__()
                self.annotation=self.collector.annotation
                self.frame_annotation=self.collector.annotation('budget_frame|frame=5')
                self.frame_annotation.__enter__()
            with super().scope(phase):
                yield

        def frame_budget(self,frame,start,end):
            row=super().frame_budget(frame,start,end)
            if frame==5:
                self.frame_annotation.__exit__(None,None,None)
                self.annotation=None
                self.collector.__exit__(None,None,None)
                file=output/'trace_frame_0005.json'
                self.collector.export_chrome_trace(str(file))
                trace=json.loads(file.read_text())
                trace_result.update({'frame':5,'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),
                                     'bytes':file.stat().st_size,'analysis':analyze_trace(trace)})
            return row
    entry.Recorder=ProfileRecorder
    entry.main()
    result=json.loads((output/'result.json').read_text())
    result['profile_adapter_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result['trace']=trace_result
    for frame in result['frames']:
        frame['profiled']=frame['frame']==5
    result['interpretation']='Representative profiled run only. Exclude frame 5 from ordinary latency; collector/setup overhead is not production runtime.'
    if trace_result.get('analysis',{}).get('status')!='ATTRIBUTION_READY':
        result['status']='FAILED_ATTRIBUTION'
    (output/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    if result['status']=='FAILED_ATTRIBUTION':raise RuntimeError('Representative trace incomplete')


if __name__=='__main__':main()
