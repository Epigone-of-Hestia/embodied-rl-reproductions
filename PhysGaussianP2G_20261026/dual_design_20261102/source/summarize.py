"""Independent readback/derivation of the server and RTL evidence."""
from pathlib import Path
import json,hashlib,re
H=Path(__file__).resolve().parent;R=H/'RTL结果';D=H/'文档'
def main():
 m=json.loads((H/'云端结果/MODEL_RESULTS.json').read_text());assert m['status']=='PASSED' and len(m['runs'])==48
 assert m['source_sha256']==hashlib.sha256((H/'server_model.py').read_bytes()).hexdigest()
 window=json.loads((H/'云端结果/窗口修正/MODEL_RESULTS.json').read_text());assert window['status']=='PASSED' and len(window['runs'])==24
 assert window['source_sha256']==hashlib.sha256((H/'server_window_model.py').read_bytes()).hexdigest()
 pairs=[]
 for n in [24,2048,16384]:
  for k in ['dense','clustered','uniform','conflict']:
   for p in ['A','B']:
    pool=m['runs'] if p=='A' else window['runs'];variant='A' if p=='A' else 'B_window'
    a,b=[next(x for x in pool if x['particles']==n and x['distribution']==k and x['pair']==('A' if p=='A' else 'B_window') and x['variant']==v) for v in ['baseline',variant]]
    assert a['input_sha256']==b['input_sha256'] and a['numerical_bitwise_equal'] and b['numerical_bitwise_equal']
    assert a['fpadd_count']==b['fpadd_count']==4*27*n
    # Traffic conservation is checked using two independent accounts.
    for x in [a,b]:
     traffic=x['grid_bytes']+x['metadata_bytes']+x.get('scratch_data_bytes',0)
     requests=x['read_requests']+x['write_requests']+(125000 if x['variant'].startswith('B') else 0)
     assert traffic==requests*16
    pairs.append(dict(particles=n,distribution=k,pair=p,baseline_cycles=a['system_cycles'],candidate_cycles=b['system_cycles'],system_reduction_pct=100*(1-b['system_cycles']/a['system_cycles']),backend_reduction_pct=100*(1-b['backend_cycles']/a['backend_cycles']),baseline_bytes=a['grid_bytes'],candidate_grid_bytes=b['grid_bytes'],candidate_total_bytes=b['grid_bytes']+b['metadata_bytes']+b.get('scratch_data_bytes',0),baseline=a,candidate=b))
 rtl=json.loads((R/'SIM_RESULTS.json').read_text());assert rtl['status']=='PASSED' and len(rtl['runs'])==48
 wrtl=json.loads((R/'SIM_WINDOW.json').read_text());assert wrtl['status']=='PASSED' and len(wrtl['runs'])==12
 rows=[]
 for r in [x for x in rtl['runs'] if x['mode']!=2]+wrtl['runs']:
  runs=re.findall(r'PASS mode=(\d+) packets=(\d+) latency=(\d+) gap=(\d+) round=(\d+) clear=(\d+) backend=(\d+) reads=(\d+) writes=(\d+)',r['output']);assert len(runs)==2
  for line in runs:
   mode,p,lat,gap,round_,clear,backend,reads,writes=map(int,line)
   row=dict(case=r['case'],mode=mode,packets=p,latency=lat,gap=gap,round=round_,clear_cycles=clear,backend_cycles=backend,read_requests=reads,write_requests=writes,task_cycles=clear+backend,backend_bytes=16*(reads+writes))
   if mode==2:
    # Infers U only from requests then checks independently against the packets.
    packets=[int(s,16) for s in (H/'sim'/f"{r['case']}_packets.hex").read_text().split()]
    u=sum(len({v>>128 for v in packets[i:i+54]}) for i in range(0,len(packets),54));assert reads==3*p+2*u and writes==4*p+u
   rows.append(row)
 ppa=json.loads((R/'PPA.json').read_text());assert len(ppa['runs'])==4
 old_b=next(x for x in ppa['runs'] if x['name']=='B_script');new_b=json.loads((R/'PPA_B_WINDOW.json').read_text());ppa['runs']=[x for x in ppa['runs'] if x['name']!='B_script']+[new_b]
 for r in ppa['runs']:assert r['returncode']==0 and r['source_unchanged'] and r['min_setup_ns']>0 and r['min_hold_ns']>0
 edge=json.loads((R/'EDGE_RESULTS.json').read_text());assert edge['status']=='PASSED' and len(edge['runs'])==6
 ew=json.loads((R/'EDGE_WINDOW.json').read_text());assert ew['status']=='PASSED' and len(ew['runs'])==5
 out=dict(status='PASSED',server_pairs=pairs,rtl_rounds=rows,ppa=ppa,discarded_staged_B_ppa=old_b,counts=dict(server_runs=72,final_server_runs=48,rtl_jobs=60,final_rtl_jobs=48,rtl_rounds=120,final_rtl_rounds=96,edge_jobs=11,final_edge_jobs=6,quartus_configs=5,final_quartus_configs=4),limits=['no board/DDR/GPU runtime speed claim','no full physical trajectory/0.001 stress-C acceptance','B mechanism global novelty not established'],sources={str(p.relative_to(H)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [H/'云端结果/MODEL_RESULTS.json',H/'云端结果/窗口修正/MODEL_RESULTS.json',R/'SIM_RESULTS.json',R/'SIM_WINDOW.json',R/'EDGE_RESULTS.json',R/'EDGE_WINDOW.json',R/'PPA.json',R/'PPA_B_WINDOW.json',R/'LIFETIME_COUNTEREXAMPLE.json']})
 (D/'最终事实.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print('PASS independent result reconciliation')
if __name__=='__main__':main()
