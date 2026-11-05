"""Execute official initialization/advance; diagnostic wrappers never change math/loop limits."""
import argparse,ast,contextlib,copy,functools,hashlib,json,os,runpy,sys,time,traceback
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--dim',choices=['2D','3D'],required=True);p.add_argument('--scene',required=True)
p.add_argument('--phase',choices=['initialize','advance'],required=True);p.add_argument('--mode',choices=['wall','kernel','attribution'],default='wall')
p.add_argument('--output',required=True);p.add_argument('--receipt',required=True);p.add_argument('--dt',type=float,default=.001);p.add_argument('--duration',type=float,default=.001)
a=p.parse_args();R=Path(__file__).resolve().parent;source=R.parent/'official'/a.dim
driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
out=Path(a.output).resolve();out.mkdir(exist_ok=True,parents=True);receipt=Path(a.receipt).resolve()
os.environ.setdefault('MPLBACKEND','Agg');os.environ.setdefault('OMP_NUM_THREADS','8')
os.chdir(source);sys.path.insert(0,str(source));sys.argv=[a.phase+'.py','--device','0','--init_cond',a.scene,'--dir',str(out),'--dt',str(a.dt),'--last_time',str(a.duration)]
import torch,taichi as ti
torch.set_num_threads(8)
from timing_support import TimingLedger
ledger=TimingLedger(a.mode);rows=ledger.rows;paths=ledger.paths
sync=ledger.sync
scope=ledger.scope

def wrap(name,fn):
    @functools.wraps(fn)
    def call(*args,**kw):
        label=name+('.evaluation' if kw.get('backward') is False else '')
        if a.dim=='3D' and name=='GSR.get_losses':
            if kw.get('weight_vor',0) or kw.get('weight_div',0):label+='.physics_gradient'
            elif kw.get('weight_boundary',0):label+='.boundary_gradient'
            elif kw.get('weight_val',0) or kw.get('weight_grad',0):label+='.fit_gradient'
            else:label+='.query_only'
        with scope(label):return fn(*args,**kw)
    return call
def audit_wrap(name):return lambda fn:wrap(name,fn)
if a.mode in ['kernel','attribution']:
    original_init=ti.init
    def init(*args,**kw):kw['kernel_profiler']=True;return original_init(*args,**kw)
    ti.init=init
import GSR
if a.mode=='attribution':
    cls=GSR.GaussianSplattingFast if a.dim=='2D' else GSR.GaussianSplatting3DFast
    for name in ['get_losses','get_grad_losses','advection_rk4','reinitialize_grid','get_all_neighbors','zero_grad','step']:
        if hasattr(cls,name):setattr(cls,name,wrap('GSR.'+name,getattr(cls,name)))
    base=GSR.GaussianSplatting if a.dim=='2D' else GSR.GaussianSplatting3D
    base.step=wrap('Adam_and_schedulers',base.step)
    torch.optim.Adam.step=wrap('Adam.step',torch.optim.Adam.step)
    if hasattr(GSR,'write_vti'):GSR.write_vti=wrap('write_vti',GSR.write_vti)
    if hasattr(GSR,'show_field'):GSR.show_field=wrap('show_field',GSR.show_field)
path=source/(a.phase+'.py');text=path.read_text('utf-8');tree=ast.parse(text);original_ast=ast.dump(tree,include_attributes=False)
selected={'clone_velocity_field','advect_covector_field','project','get_losses','vorticity','fit_velocity_with_gradient','SimulationInitialize','default_data_generator','default_generator','default_test_generator'}
if a.mode=='attribution':
    class Annotate(ast.NodeTransformer):
        def visit_FunctionDef(self,n):
            self.generic_visit(n)
            if a.dim=='3D' and a.phase=='advance' and n.name=='get_losses' and n.lineno==183:
                ranges=[(188,195,'gradient_buffer_allocations'),(202,225,'constraint_gradient_conflict'),(228,244,'regularization_residuals_and_backward')]
                def group(body):
                    result=[];chunk=[];last=None
                    def flush():
                        nonlocal chunk,last
                        if chunk:
                            node=ast.With(items=[ast.withitem(context_expr=ast.Call(func=ast.Name(id='audit_scope',ctx=ast.Load()),args=[ast.Constant(last)],keywords=[]))],body=chunk)
                            ast.copy_location(node,chunk[0]);node.end_lineno=chunk[-1].end_lineno;node.end_col_offset=chunk[-1].end_col_offset
                            result.append(node);chunk=[];last=None
                    for node in body:
                        label=next((label for lo,hi,label in ranges if node.lineno>=lo and node.end_lineno<=hi),None)
                        if label:
                            if last!=label:flush();last=label
                            chunk.append(node)
                        else:
                            flush()
                            for field in ['body','orelse','finalbody']:
                                if hasattr(node,field):setattr(node,field,group(getattr(node,field)))
                            result.append(node)
                    flush();return result
                n.body=group(n.body)
            if n.name in selected:
                n.decorator_list.insert(0,ast.Call(func=ast.Name(id='audit_wrap',ctx=ast.Load()),args=[ast.Constant(n.name+'@'+str(n.lineno))],keywords=[]))
            return n
    tree=ast.fix_missing_locations(Annotate().visit(tree))
    class Strip(ast.NodeTransformer):
        def visit_FunctionDef(self,n):
            self.generic_visit(n)
            n.decorator_list=[d for d in n.decorator_list if not (isinstance(d,ast.Call) and isinstance(d.func,ast.Name) and d.func.id=='audit_wrap')]
            return n
        def visit_With(self,n):
            self.generic_visit(n)
            if len(n.items)==1 and isinstance(n.items[0].context_expr,ast.Call) and isinstance(n.items[0].context_expr.func,ast.Name) and n.items[0].context_expr.func.id=='audit_scope':return n.body
            return n
    assert ast.dump(Strip().visit(copy.deepcopy(tree)),include_attributes=False)==original_ast,'Instrumentation changed original AST'
result=dict(mode=a.mode,dim=a.dim,scene=a.scene,phase=a.phase,dt=a.dt,duration=a.duration,official_loop_limits_unchanged=True,
            driver_sha256=driver_sha256,instrumentation_ast_parity_verified=True,
            source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),torch=torch.__version__,taichi=str(ti.__version__),
            gpu=torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,stage_times_are_intrusive_diagnostics=a.mode=='attribution')
start=time.perf_counter()
try:
    exec(compile(tree,str(path),'exec'),dict(__name__='__main__',__file__=str(path),audit_wrap=audit_wrap,audit_scope=scope))
    sync();result['status']='COMPLETE'
except BaseException as e:
    result.update(status='FAILED',error_type=type(e).__name__,error=str(e));traceback.print_exc()
finally:
    measured_wall=time.perf_counter()-start
    if a.mode in ['kernel','attribution']:
        ledger.collect('all_Taichi_low_overhead' if a.mode=='kernel' else 'outside_wrapped_calls_end')
    result.update(wall_s=measured_wall,stages=rows,paths=paths,**ledger.result())
    result['diagnostic_scope']=a.mode=='attribution'
    result['exclusive_scope_sum_s']=sum(x['exclusive_s'] for x in rows.values())
    result['outside_scopes_s']=measured_wall-result['exclusive_scope_sum_s']-ledger.bookkeeping_s
    result['output_files']=[dict(name=p.name,bytes=p.stat().st_size) for p in out.iterdir() if p.is_file()]
    receipt.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if result['status']!='COMPLETE':raise SystemExit(1)
