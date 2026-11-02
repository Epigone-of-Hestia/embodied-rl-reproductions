"""Integration counterexample: preserve RF until grid commit, not FIFO acceptance."""
from pathlib import Path
import json
H=Path(__file__).resolve().parent
def staged(n,slots):
 live=[];generated=0;events=[]
 while generated<n and len(live)<slots:
  live.append(generated);events.append(dict(event='prepare_and_store_27_packets',particle=generated,live=list(live)));generated+=1
 if generated<n:return dict(deadlock=True,generated_particles=generated,committed_particles=0,live_contexts=live,reason='all contexts live until grid commit; executor waits for all N inputs',events=events)
 return dict(deadlock=False,generated_particles=generated,committed_particles=n,live_contexts=[],events=events)
def windowed(n,slots):
 events=[];commits=[]
 for begin in range(0,n,slots):
  batch=list(range(begin,min(n,begin+slots)));events.append(dict(event='prepare_store_then_execute_batch',live=batch));commits.extend(batch)
 assert commits==list(range(n))
 return dict(deadlock=False,committed_particles=len(commits),order_preserved=True,events=events,boundary='architectural repair model only; not current all-input RTL')
bad=staged(3,2);good=windowed(3,2);assert bad['deadlock'] and not good['deadlock']
out=dict(status='PASSED_COUNTEREXAMPLE',two_context_all_input_B=bad,proposed_bounded_repair=good,minimum_retained_45word_bytes_for_N16384=16384*45*4,full_73word_live_set_bytes_for_N16384=16384*73*4,limitation='new backend tests use pre-generated packet input; no integrated RF lifecycle RTL test; do not claim fixed-size online frontend integration')
(H/'RTL结果/LIFETIME_COUNTEREXAMPLE.json').write_text(json.dumps(out,indent=2));print('PASS: 3 particles / 2 contexts deadlock; bounded-batch model repairs protocol, RTL repair not implemented')
