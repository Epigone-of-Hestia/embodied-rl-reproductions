"""New measurement run, same owned instance. Old rent/start intents are never replayed."""
import getpass,importlib.util,json,shlex,socket,sys,time,uuid,subprocess
from pathlib import Path
N=Path(__file__).resolve().parent;R=N.parent;F=N/'cloud_runtime';F.mkdir(exist_ok=True)
src=R.parent/'AutoDL_单实例监控_20261026/autodl_watch.py';sp=importlib.util.spec_from_file_location('adapter',src);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.ROOT=R/'cloud_adapter';m.WRITE_PATHS.add('/api/v1/instance/power_off')
old=json.loads((R/'cloud_runtime_overnight_20261105/state.json').read_text());ident=old['created_instance_uuid'];assert ident=='849b4f85da-06c8c36f'
c=json.loads((R/'cloud_adapter/config.json').read_text('utf8'));c.update(mode='recover_existing',max_hourly_yuan=2,max_watch_hours=.25,target_data_disk_gib=50,recovery_instance_uuid=ident,recovery_machine_id=old['candidate']['machine_id'])
if not (F/'state.json').exists():m.atomic_json(F/'state.json',dict(job_id=uuid.uuid4().hex[:12],phase='recovery_waiting',created_instance_uuid=ident,candidate=old['candidate'],instance_name=old['instance_name']))
(F/'OWNERSHIP.json').write_text(json.dumps(dict(conversation_id='01a19b4c-a180-7bd3-944f-3f806935449b',conversation_title='OmniPhysGS->Fluids',run_id='GF_time_attribution_20261105',instance_uuid=ident,max_hourly_yuan=2,purpose='Original complete-algorithm timing attribution only, no A/B hardware expansion',old_intents_not_replayed=True),ensure_ascii=False,indent=2),encoding='utf8')
sys.path.insert(0,str(R.parent/'OmniPhysGS_加速设计_20261102/补齐验证_20261104/dependencies'));import paramiko
client=m.Client(getpass.getpass('AutoDL token (masked, RAM only): '));w=m.Watcher(client,c,folder=F);ssh=None
def owned():
 row=next(x for x in client.list_instances() if x['uuid']==ident);assert row['machine_id']==old['candidate']['machine_id'];return row
def safe(row):return {k:row.get(k) for k in ['uuid','status','start_mode','snapshot_gpu_alias_name','machine_id','req_gpu_amount']}
def op(d):
 global ssh
 if d['op']=='status':return safe(owned())
 if d['op']=='resume':
  with m.SingleProcess(F):
   w.frontend_check();row=owned()
   if row['status']=='shutdown' and not w.state.get('recovery_pending'):
    offered=[m.candidate(x,c) for x in client.market(c)];offered=[x for x in offered if x and x['machine_id']==c['recovery_machine_id']]
    if not offered:return dict(status='OWNED_GPU_UNAVAILABLE_NO_WRITE',uuid=ident)
    assert offered[0]['hourly_yuan_before_discount']<=2
   w.recover_existing();row=owned();assert row.get('start_mode')!='non_gpu';m.atomic_json(F/'GPU_RUNNING.json',safe(row));return safe(row)
 if d['op']=='connect':
  row=owned();assert row['status']=='running';words=shlex.split(row.get('ssh_command') or row.get('ssh_cmd'));user,host=words[-1].split('@');ssh=paramiko.SSHClient();kh=F/'known_hosts'
  if kh.exists():ssh.load_host_keys(str(kh))
  ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy());ssh.connect(host,port=int(words[words.index('-p')+1]),username=user,password=row.get('root_password') or row.get('ssh_password'),timeout=25,allow_agent=False,look_for_keys=False);ssh.save_host_keys(str(kh));ssh.get_transport().set_keepalive(20);return dict(status='SSH_CONNECTED',uuid=ident)
 if d['op']=='exec':
  assert ssh;_,out,err=ssh.exec_command(d['cmd'],timeout=d.get('timeout',120));a=out.read().decode('utf8','replace');b=err.read().decode('utf8','replace');return dict(exit=out.channel.recv_exit_status(),stdout=a,stderr=b)
 if d['op'] in ['get','put']:
  assert ssh
  with ssh.open_sftp() as s:
   if d['op']=='put':s.put(d['local'],d['remote'])
   else:s.get(d['remote'],d['local'])
  return dict(status='TRANSFER_COMPLETE')
 if d['op']=='shutdown':
  row=owned()
  if row['status']=='shutdown':return safe(row)
  intent=F/('CPU_SHUTDOWN_INTENT.json' if d.get('cpu') else 'GPU_SHUTDOWN_INTENT.json');assert row['status']=='running' and not intent.exists();m.atomic_json(intent,dict(uuid=ident,at=m.stamp(),reason=d['reason']));r=client.request('/api/v1/instance/power_off',dict(instance_uuid=ident));assert r['code']=='Success';return dict(status='SHUTDOWN_ACCEPTED',uuid=ident)
 if d['op']=='boot_cpu':
  assert owned()['status']=='shutdown';intent=F/'CPU_BOOT_INTENT.json';assert not intent.exists();m.atomic_json(intent,dict(uuid=ident,payload='non_gpu',at=m.stamp()));r=client.request('/api/v1/instance/power_on',dict(instance_uuid=ident,payload='non_gpu'));assert r['code']=='Success';return dict(status='CPU_BOOT_ACCEPTED',uuid=ident)
 if d['op']=='archive_github':
  assert ssh
  token=subprocess.run(['D:/Tools/GitHubCLI/bin/gh.exe','auth','token'],check=True,capture_output=True,text=True).stdout.strip();assert token
  stdin,out,err=ssh.exec_command('/root/miniconda3/bin/python -u /root/autodl-tmp/GaussianFluids_audit_20261104/time_attribution_20261105/archive_github.py',timeout=60);stdin.write(token+'\n');stdin.flush();stdin.channel.shutdown_write();token=None;a=out.read().decode();b=err.read().decode();return dict(exit=out.channel.recv_exit_status(),stdout=a,stderr=b)
 if d['op']=='stop':return dict(status='STOPPED')
 raise ValueError('Not allowed')
with socket.socket() as listener:
 listener.bind(('127.0.0.1',18801));listener.listen(3);print('READY 18801',flush=True)
 while True:
  conn,_=listener.accept()
  with conn:
   raw=b''
   while not raw.endswith(b'\n'):raw+=conn.recv(65536)
   d=json.loads(raw)
   try:result=op(d)
   except Exception as e:result=dict(error_type=type(e).__name__,error=str(e))
   conn.sendall(json.dumps(result,ensure_ascii=False).encode()+b'\n')
  if d['op']=='stop':break
