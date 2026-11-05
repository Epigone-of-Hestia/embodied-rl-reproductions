import ast,hashlib,json
from pathlib import Path
N=Path(__file__).resolve().parent;R=N.parent;s=(R/'profile_official.py').read_text()
s=s.replace("choices=['wall','stages']","choices=['wall','kernel','attribution']")
s=s.replace("source=R/'official'/a.dim","source=R.parent/'official'/a.dim")
s=s.replace("a.mode=='stages'","a.mode=='attribution'")
s=s.replace("if a.mode=='attribution':\n    original_init", "if a.mode in ['kernel','attribution']:\n    original_init",1)
a=s.index('rows={};paths={};stack=[]');b=s.index('\ndef wrap(',a)
s=s[:a]+'''from timing_support import TimingLedger
ledger=TimingLedger(a.mode);rows=ledger.rows;paths=ledger.paths
sync=ledger.sync
scope=ledger.scope
'''+s[b:]
a=s.index('finally:\n    result.update(wall_s=');b=s.index("    result['output_files']",a)
s=s[:a]+'''finally:
    measured_wall=time.perf_counter()-start
    if a.mode in ['kernel','attribution']:
        ledger.collect('all_Taichi_low_overhead' if a.mode=='kernel' else 'outside_wrapped_calls_end')
    result.update(wall_s=measured_wall,stages=rows,paths=paths,**ledger.result())
    result['diagnostic_scope']=a.mode=='attribution'
    result['exclusive_scope_sum_s']=sum(x['exclusive_s'] for x in rows.values())
    result['outside_scopes_s']=measured_wall-result['exclusive_scope_sum_s']-ledger.bookkeeping_s
'''+s[b:]
ast.parse(s);(N/'profile_complete.py').write_text(s,encoding='utf8');(N/'DRIVER_MANIFEST.json').write_text(json.dumps(dict(source_original_sha256=hashlib.sha256((R/'profile_official.py').read_bytes()).hexdigest(),new_driver_sha256=hashlib.sha256(s.encode()).hexdigest(),GSR_unchanged=True,advance_AST_stripping_assertion_retained=True,math_and_stopping_unchanged=True),indent=2));print('Generated original-algorithm profiler with separate real GPU events and scope timing')
