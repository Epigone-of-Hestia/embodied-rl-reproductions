"""Run CPU tests and freeze source/protocol identity. No GPU or network use."""
from pathlib import Path
import ast
import hashlib
import json
import subprocess
import sys
from gpu_common import write_json

HERE=Path(__file__).resolve().parent


def original_protocol(path=None):
    tree=ast.parse((Path(path) if path else HERE.parent/'优化实现/campaign.py').read_text(encoding='utf-8'))
    main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    node=next(n for n in main.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='protocol' for t in n.targets))
    # The archived literal includes one arithmetic expression for the quantile.
    allowed=(ast.Expression,ast.Dict,ast.List,ast.Tuple,ast.Constant,ast.BinOp,ast.UnaryOp,ast.Sub,ast.Add,ast.Div,ast.Mult,ast.USub,ast.Load)
    constants={}
    for statement in main.body:
        if statement is node:break
        if isinstance(statement,ast.Assign):
            for target in statement.targets:
                if isinstance(target,ast.Name) and target.id in ['variants','group']:
                    constants[target.id]=ast.literal_eval(statement.value)
    class Resolve(ast.NodeTransformer):
        def visit_Name(self,n):
            if n.id not in constants:raise ValueError('unknown archived protocol name')
            return ast.parse(repr(constants[n.id]),mode='eval').body
    expr=ast.fix_missing_locations(Resolve().visit(ast.Expression(node.value)))
    if any(not isinstance(n,allowed) for n in ast.walk(expr)):raise ValueError('nonliteral archived protocol')
    return eval(compile(expr,'archived_protocol','eval'),{'__builtins__':{}},{})


def check_gates():
    old=original_protocol();new=json.loads((HERE/'protocol.json').read_text(encoding='utf-8'))
    q=new['formal_quality'];oq=old['quality']
    for field in ['trials','frames']:
        if q[field]!=oq[field]:raise ValueError('changed formal quality '+field)
    if q['checkpoints_zero_based']!=oq['checkpoints']:raise ValueError('changed checkpoints')
    for ours,original in [('position','x'),('velocity','v'),('F','F')]:
        for metric in ['max','rmse']:
            if q[ours+'_'+metric]!=oq[original][metric]:raise ValueError('changed state gate')
    if q['image_psnr_min']!=oq['image']['psnr_min'] or q['image_mae_max']!=oq['image']['mae_max']:raise ValueError('changed image gate')
    for ours,original in [('stress_C_paired_excess_relative_L2_margin','excess_margin'),('stress_C_bootstrap','bootstrap'),('stress_C_seed','seed'),('stress_C_upper_quantile','upper_quantile')]:
        if q[ours]!=oq['stress_C'][original]:raise ValueError('changed stress/C gate')
    perf=new['formal_performance'];op=old['performance_gate'];timing=old['formal_timing']
    for ours,original in [('processes','trials'),('warmup_frames','warmup_frames'),('measured_frames','measured_frames')]:
        if perf[ours]!=timing[original]:raise ValueError('changed timing repetitions')
    if perf['paired_median_speedup_min']!=op['paired_median_min'] or perf['bootstrap_95_lower_gt']!=op['bootstrap_95_lower_gt']:raise ValueError('changed performance gate')
    if perf['bootstrap']!=op['bootstrap'] or perf['seed']!=op['seed']:raise ValueError('changed performance statistics')
    if not new['no_threshold_relaxation'] or not perf['include_sort_sync_PNG']:raise ValueError('changed measurement scope')
    return 'PASS_UNCHANGED_FORMAL_GATES'


def main():
    gate=check_gates()
    run=subprocess.run([sys.executable,'-B',str(HERE/'test_cpu.py')],cwd=HERE,capture_output=True,text=True)
    (HERE/'CPU_TESTS.log').write_text(run.stdout+run.stderr,encoding='utf-8')
    if run.returncode:raise RuntimeError('CPU tests failed; see CPU_TESTS.log')
    files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        for p in sorted(HERE.iterdir()) if p.is_file() and (p.suffix in ['.py','.cu','.md'] or p.name in ['protocol.json','late_window_plan.json'])}
    write_json(HERE/'CODE_MANIFEST.json',dict(files=files,gates=gate))
    write_json(HERE/'LOCAL_PREPARATION_VERIFICATION.json',dict(status='PASS_CPU_PREPARATION_ONLY',python=sys.version,
        tests_returncode=run.returncode,tests_log_sha256=hashlib.sha256((HERE/'CPU_TESTS.log').read_bytes()).hexdigest(),
        code_manifest_sha256=hashlib.sha256((HERE/'CODE_MANIFEST.json').read_bytes()).hexdigest(),formal_gates=gate,
        scope='CPU tests + identity + unchanged gates; GPU outcomes are separate receipts'))
    print(gate);print(run.stderr.splitlines()[-4:])


if __name__=='__main__':main()
