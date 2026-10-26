"""Direct CUPTI at frames 6 and 65. Profiled times are never ordinary latency."""
from pathlib import Path
from contextlib import contextmanager,nullcontext
import hashlib,json,sys
import warp as wp

index=sys.argv.index('--root');root=Path(sys.argv[index+1]).resolve();del sys.argv[index:index+2]
project=root/'project/PhysGaussianPrep'
sys.path[:0]=[str(project/'scripts'),str(project/'src'),str(root/'optimization')]
import optimization_entry as entry
from pipeline_accounting import Recorder,analyze_trace
from cupti_session import collector_factory
from p2g_optimization import Optimization

active=None;current_frame=None;traces=[]
factory=collector_factory();real=wp.launch
def annotation(label):
    return active.annotation(f'budget|frame={current_frame}|phase={label}') if active else nullcontext()
def launch(*args,**kwargs):
    kernel=kwargs.get('kernel',args[0] if args else None)
    with annotation('WP:'+getattr(kernel,'key','unknown')):return real(*args,**kwargs)
wp.launch=launch
sort_method=Optimization.sorted_order;scatter_method=Optimization.run_sorted
def sorted_order(self,*args,**kwargs):
    with annotation('key_generation_and_sort'):return sort_method(self,*args,**kwargs)
def run_sorted(self,*args,**kwargs):
    with annotation('P2G_scatter'):return scatter_method(self,*args,**kwargs)
Optimization.sorted_order=sorted_order;Optimization.run_sorted=run_sorted
output=Path(sys.argv[sys.argv.index('--output')+1]).resolve()

class ProfileRecorder(Recorder):
    @contextmanager
    def scope(self,phase):
        global active,current_frame
        if phase=='camera' and self.frame in [5,64] and active is None:
            self.synchronize();active=factory();active.__enter__();current_frame=self.frame
            self.collector=active;self.annotation=active.annotation
            self.frame_annotation=active.annotation(f'budget_frame|frame={self.frame}');self.frame_annotation.__enter__()
        with super().scope(phase):yield
    def frame_budget(self,frame,start,end):
        global active,current_frame
        row=super().frame_budget(frame,start,end)
        if frame in [5,64]:
            self.frame_annotation.__exit__(None,None,None);self.annotation=None
            active.__exit__(None,None,None);file=output/f'trace_frame_{frame:04}.json'
            active.export_chrome_trace(str(file));data=json.loads(file.read_text());analysis=analyze_trace(data)
            traces.append({'frame_one_based':frame+1,'file':str(file),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),
                           'bytes':file.stat().st_size,'analysis':analysis})
            active=None;current_frame=None
        return row

entry.Recorder=ProfileRecorder
entry.main()
report={'traces':traces,'scope':'profiled frame 6/65 only; not ordinary timing; no hardware performance counters',
        'status':'PASS' if len(traces)==2 and all(t['analysis']['status']=='ATTRIBUTION_READY' for t in traces) else 'FAILED_ATTRIBUTION'}
(output/'profile-summary.json').write_text(json.dumps(report,indent=2,allow_nan=False))
if report['status']!='PASS':raise RuntimeError('CUPTI attribution incomplete')
