"""Describe repetitions without counting reference-vs-itself as a control sample."""
from pathlib import Path
import argparse
import json
import statistics
from gpu_common import write_json


def main():
    p=argparse.ArgumentParser();p.add_argument('result',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    d=json.loads(a.result.read_text())
    if d['status']!='COMPLETED_DIAGNOSTIC_NOT_FORMAL_PASS':raise ValueError('screen incomplete')
    summary=[]
    for case in sorted({r['case'] for r in d['rows']}):
        rows=[r for r in d['rows'] if r['case']==case]
        for name in dict.fromkeys(r['candidate']['name'] for r in rows):
            rr=[r for r in rows if r['candidate']['name']==name and (name not in ['B0','C0'] or r['repeat']>0)]
            row=dict(case=case,candidate=name,repetitions=len(rr),
                grid_quotient_rmse_median=statistics.median(r['grid']['velocity_fp64_quotient']['rmse'] for r in rr),
                grid_actual_velocity_rmse_median=statistics.median(r['phases']['grid_out']['rmse'] for r in rr),
                C_rmse_median=statistics.median(r['phases']['particle_C']['rmse'] for r in rr),
                mass_max_abs_max=max(r['grid']['mass']['max_abs'] for r in rr),
                active_topology_changes_max=max(r['grid']['active_topology_changes'] for r in rr),
                mass_bins=[dict(lower_exclusive=rr[0]['grid']['mass_bins'][i]['lower_exclusive'],
                    nodes=rr[0]['grid']['mass_bins'][i]['nodes'],
                    velocity_rmse_median=statistics.median(r['grid']['mass_bins'][i]['velocity']['rmse'] for r in rr),
                    momentum_term_l2_median=statistics.median(r['grid']['mass_bins'][i]['momentum_term_l2'] for r in rr),
                    mass_term_l2_median=statistics.median(r['grid']['mass_bins'][i]['mass_term_l2'] for r in rr)) for i in range(5)])
            if 'invariant' in rr[0]:
                row['invariant_velocity_rmse_median']=statistics.median(r['invariant']['g2p_velocity']['rmse'] for r in rr)
                row['invariant_C_rms_median']=statistics.median(r['invariant']['C_zero']['rmse'] for r in rr)
            else:row['stress_rmse_median']=statistics.median(r['phases']['particle_stress']['rmse'] for r in rr)
            summary.append(row)
    write_json(a.output,dict(status='COMPLETED_SAME_INPUT_SUMMARY',source_sha256=__import__('hashlib').sha256(a.result.read_bytes()).hexdigest(),
        rows=summary,formal_acceptance=False,scope='3 repeats per candidate; B0/C0 control excludes reference-vs-itself. No formal significance claim.'))


if __name__=='__main__':main()
