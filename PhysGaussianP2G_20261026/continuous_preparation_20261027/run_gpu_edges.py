"""Reuse frozen 15-case/4-variant edge suite for all new arithmetic modes."""
from pathlib import Path
import argparse
import runpy
import sys
from gpu_common import initialize,write_json


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(exist_ok=False);wp,torch,mu,Base,ext,device=initialize(a.root)
    import p2g_optimization as module
    old=module.load_cuda;rows=[]
    try:
        for mode,mass in [(0,False),(1,False),(2,False),(0,True),(1,True)]:
            class Proxy:
                def p2g(self,*args):return ext.p2g(*args,mode,mass)
            module.load_cuda=lambda:Proxy()
            output=a.output/f'mode{mode}-mass{int(mass)}'
            sys.argv=['validate_edge_cases.py',str(a.root),str(output)]
            runpy.run_path(str(a.root/'optimization/validate_edge_cases.py'),run_name='__main__')
            import json
            proof=json.loads((output/'result.json').read_text())
            if proof['status']!='PASS':raise RuntimeError('edge suite failed')
            rows.append(dict(mode=mode,group_mass=mass,checks=len(proof['rows']),status='PASS'))
        write_json(a.output/'result.json',dict(status='PASS_GPU_BRANCH_CHECKS',rows=rows,device=device,
            checks=sum(r['checks'] for r in rows),formal_acceptance=False))
    finally:module.load_cuda=old


if __name__=='__main__':main()
