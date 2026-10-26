"""Single-instance AutoDL standard-market watcher. Python standard library only.

Web endpoints were read from AutoDL's public frontend on 2026-10-26.
No browser credential extraction, authentication automation, shutdown or release.
"""
from pathlib import Path
import argparse
import hashlib
import http.client
import json
import math
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT=Path(__file__).resolve().parent
HOST='https://www.autodl.com'
GIB=1024**3
READ_PATHS={'/api/v1/user/machine/list','/api/v1/instance'}
WRITE_PATHS={'/api/v1/order/instance/create/payg','/api/v1/instance/power_on'}

class StopWork(Exception):pass
class AuthRequired(StopWork):pass
class UnknownOutcome(StopWork):pass
class RetryRead(Exception):pass
class RequestNotSent(Exception):pass

def stamp():
    # UTC timestamp is unambiguous; the GUI uses local time for human display.
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')

def atomic_json(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_suffix(p.suffix+'.tmp')
    with temp.open('w',encoding='utf-8') as f:
        json.dump(d,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(temp,p)

def source_digest(data):
    return hashlib.sha256(data.decode('utf-8').replace('\r\n','\n').encode('utf-8')).hexdigest()

def load_config():
    c=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
    if c.get('mode') not in ['watch','inspect_only','inventory_only','old_source_cpu','archive_source_cpu','recover_existing']:raise StopWork('未明确选择监控模式。')
    if c.get('mode')=='recover_existing' and (not c.get('recovery_instance_uuid') or not c.get('recovery_machine_id')):
        raise StopWork('恢复模式必须指定原实例和原主机。')
    if c['gpu_count']!=1 or c['charge_type']!='payg':raise StopWork('仅允许单卡按量计费。')
    if c['market_url']!=HOST+'/market/list':raise StopWork('市场地址不匹配。')
    if c['gpu_priority']!=['RTX 2080 Ti','RTX 3080 Ti','RTX 3090']:raise StopWork('卡型范围已变化，请先核对授权。')
    if c['poll_seconds']<10 or c['max_watch_hours']<=0 or c['max_watch_hours']>24:raise StopWork('轮询至少10秒，单次最多24小时。')
    return c

class SingleProcess:
    def __init__(self,folder):self.folder=folder;self.f=None
    def __enter__(self):
        self.folder.mkdir(parents=True,exist_ok=True)
        self.f=(self.folder/'process.lock').open('a+b')
        if self.f.tell()==0:self.f.write(b'0');self.f.flush()
        self.f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.f.close();raise StopWork('已有监控进程；不会重复启动。')
        return self
    def __exit__(self,*exc):self.f.close()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class Client:
    def __init__(self,token):
        if not token or '\n' in token or '\r' in token:raise AuthRequired('缺少有效的网页登录token。')
        self.token=token.strip()
        self.trace={};self.audit=lambda *a,**kw:None
        owner=self
        class TrackedHTTPSConnection(http.client.HTTPSConnection):
            def send(connection,data):
                # TLS must finish before we mark the business request as started.
                if connection.sock is None:connection.connect()
                if not (isinstance(data,bytes) and data.startswith(b'CONNECT ')):
                    owner.trace['request_started']=True
                return super().send(data)
        class TrackedHTTPSHandler(urllib.request.HTTPSHandler):
            def https_open(handler,request):
                return handler.do_open(TrackedHTTPSConnection,request,context=handler._context)
        self.opener=urllib.request.build_opener(NoRedirect,TrackedHTTPSHandler)
    def request(self,path,body):
        if path not in READ_PATHS|WRITE_PATHS:raise StopWork('接口不在允许列表。')
        if path in WRITE_PATHS and path not in getattr(self,'allowed_write_paths',WRITE_PATHS):
            raise StopWork('当前模式禁止此写接口。')
        req=urllib.request.Request(HOST+path,data=json.dumps(body).encode(),method='POST',headers={
            'Authorization':self.token,'Content-Type':'application/json',
            'Referer':HOST+'/market/list','Origin':HOST,'User-Agent':'Mozilla/5.0'})
        self.trace={'request_started':False}
        try:
            with self.opener.open(req,timeout=20) as r:
                if r.geturl()!=HOST+path:raise StopWork('接口发生跳转，停止。')
                d=json.loads(r.read(8*1024*1024))
        except (OSError,ValueError,urllib.error.HTTPError) as e:
            status=getattr(e,'code',None)
            self.audit('transport_failure',path=path,error_type=type(e).__name__,
                       http_status=status,request_started=self.trace['request_started'])
            if status in [401,403] and path in READ_PATHS:raise AuthRequired('账户查询被拒绝，需要重新核对网页登录token。') from e
            if isinstance(e,urllib.error.HTTPError):
                try:failure=json.loads(e.read(1024*1024))
                except (OSError,ValueError):failure={}
                # Only explicit no-allocation/auth errors are considered definitive.
                if failure.get('code')=='AuthorizeFailed':raise AuthRequired('网页登录token失效。') from e
                if failure.get('code')=='MachineGpuNumUpdateFailed':return failure
            if path in WRITE_PATHS:
                if not self.trace['request_started']:raise RequestNotSent('连接在发送业务请求前中断，服务器未收到创建请求。') from e
                raise UnknownOutcome('写请求响应不确定：先核对实例，禁止再次创建。') from e
            raise RetryRead('查询暂不可用；将退避重试。') from e
        if not isinstance(d,dict) or not isinstance(d.get('code'),str):
            if path in WRITE_PATHS:raise UnknownOutcome('写请求响应结构变化，禁止重试。')
            raise StopWork('查询响应结构变化，停止。')
        if d['code']=='AuthorizeFailed':raise AuthRequired('网页登录token失效；未自动重新登录。')
        return d
    def list_instances(self):
        rows=[]
        for page in range(1,101):
            d=self.request('/api/v1/instance',{'page_index':page,'page_size':100,'status':[],
                'charge_type':[],'sub_name':'','unbind_sub_user':False})
            if d['code']!='Success':raise StopWork('实例查询失败：'+d['code'])
            data=d.get('data')
            if not isinstance(data,dict) or not isinstance(data.get('list'),list):raise StopWork('实例列表结构变化。')
            part=data['list'];rows.extend(part)
            if len(part)<100:return rows
        raise StopWork('实例分页超过上限，不能确认全量状态。')
    def market(self,c):
        rows=[]
        for page in range(1,31):
            d=self.request('/api/v1/user/machine/list',{
                'charge_type':'payg','region_sign':'','region_sign_list':[],
                'gpu_type_name':c['gpu_priority'],'machine_tag_name':[],
                'gpu_idle_num':1,'mount_net_disk':False,'cpu_arch':['x86'],
                'chip_corp':['nvidia'],'instance_disk_size_order':'','date_range':'',
                'date_from':'','date_to':'','page_index':page,'page_size':90,
                'pay_price_order':'','gpu_idle_type':'','default_order':True})
            if d['code']!='Success':raise StopWork('市场查询失败：'+d['code'])
            data=d.get('data')
            if not isinstance(data,dict) or not isinstance(data.get('list'),list):raise StopWork('市场列表结构变化。')
            part=data['list'];rows.extend(part)
            if len(part)<90:return rows
        raise StopWork('市场分页超过上限；需检查过滤条件。')
    def create(self,body):return self.request('/api/v1/order/instance/create/payg',body)
    def power_on(self,ident):return self.request('/api/v1/instance/power_on',{'instance_uuid':ident})
    def power_on_old_cpu(self):
        return self.request('/api/v1/instance/power_on',{'instance_uuid':'352c469ce5-87f10030','payload':'non_gpu'})
    def power_on_archive_cpu(self):
        return self.request('/api/v1/instance/power_on',{'instance_uuid':'rml149b1gp-8b0e78f7','payload':'non_gpu'})

def gpu_key(name):
    s=re.sub(r'[^A-Z0-9]','',str(name).upper())
    return s.removeprefix('NVIDIA').removeprefix('GEFORCE')

def version(v):
    m=re.fullmatch(r'(\d{1,2})\.(\d{1,2})(?:\.\d+)?',str(v))
    return tuple(map(int,m.groups())) if m else (0,0)

def candidate(row,c):
    try:
        priority=[gpu_key(n) for n in c['gpu_priority']]
        if gpu_key(row['gpu_name']) not in priority:return None
        if row['chip_corp']!='nvidia' or row['cpu_arch'] not in ['x86','x86_64']:return None
        if int(row['on_line']) in [3,4,5,6] or int(row['gpu_idle_num'])<1:return None
        if int(row['max_instance_num'])<=int(row['binding_instance_num']):return None
        if float(row['cpu_per_gpu'])<c['min_cpu_cores'] or float(row['mem_per_gpu'])<c['min_ram_gib']*GIB:return None
        if float(row['gpu_memory'])<c['min_gpu_memory_gib']*GIB:return None
        if version(row['highest_cuda_version'])<version(c['minimum_cuda']):return None
        base=int(row['max_instance_disk_size'])
        expand=max(0,c['target_data_disk_gib']*GIB-base)
        if expand>int(row['max_data_disk_expand_size']):return None
        # Market UI uses machine_sku_info[0] for payg, current_price / 1000 yuan.
        price=float(row['machine_sku_info'][0]['current_price'])/1000
        if not math.isfinite(price) or price<=0:return None
        if c['max_hourly_yuan'] is not None and price>c['max_hourly_yuan']:return None
        ident=str(row['machine_id'])
        if not ident or len(ident)>100:return None
        return {'machine_id':ident,'gpu_name':row['gpu_name'],'region_sign':row['region_sign'],
                'hourly_yuan_before_discount':price,'expand_data_disk_bytes':expand,
                'rank':priority.index(gpu_key(row['gpu_name']))}
    except (KeyError,TypeError,ValueError,IndexError):return None

def payload(p,c,name):
    common={'machine_id':p['machine_id'],'charge_type':'payg','expand_data_disk':p['expand_data_disk_bytes']}
    return {'instance_info':dict(common,req_gpu_amount=1,base_image_uuid=c['image_uuid'],
        private_image_uuid='',reproduction_uuid='',cg_application_uuid='',
        cg_application_info={'image_name':'','current_version_id':0,'current_version':'','image_id':0},
        instance_name=name,reproduction_id=0),
        'price_info':dict(common,coupon_id_list=[],duration=1,num=1)}

class Watcher:
    def __init__(self,client,c,folder=None,notify=None):
        self.client=client;self.c=c;self.folder=folder or ROOT/'runtime'
        self.folder.mkdir(parents=True,exist_ok=True)
        self.stop_event=threading.Event();self.notify=notify or (lambda m:None)
        self.state_path=self.folder/'state.json'
        self.state=json.loads(self.state_path.read_text(encoding='utf-8')) if self.state_path.exists() else {
            'job_id':uuid.uuid4().hex[:12],'phase':'new','created_instance_uuid':None}
        self.last_message='';self.succeeded=False;self.active=False
        self.client.audit=self.event
    def save(self,phase=None,**kw):
        if phase:self.state['phase']=phase
        self.state.update(kw,updated_at=stamp());atomic_json(self.state_path,self.state)
    def say(self,message):
        self.last_message=message;self.notify(message)
        atomic_json(self.folder/'status.json',{'time':stamp(),'pid':os.getpid(),
            'phase':self.state['phase'],'message':message,
            'worker_active':self.active,
            'created_instance_uuid':self.state.get('created_instance_uuid')})
    def event(self,kind,**kw):
        # Never log raw HTTP responses, credentials, account rows or SSH details.
        with (self.folder/'events.jsonl').open('a',encoding='utf-8') as f:
            f.write(json.dumps(dict(time=stamp(),kind=kind,**kw),ensure_ascii=False)+'\n')
    def wait(self,seconds):
        self.stop_event.wait(seconds)
        if self.stop_event.is_set() or (self.folder/'STOP').exists():raise StopWork('监控已停止；不会关闭或释放云实例。')
    def frontend_check(self):
        pins=json.loads((ROOT/'frontend_pins.json').read_text(encoding='utf-8'))
        opener=urllib.request.build_opener(NoRedirect)
        def read_public(url):
            for attempt in range(3):
                try:
                    request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
                    with opener.open(request,timeout=20) as response:return response.read()
                except OSError:
                    if attempt==2:raise
                    self.wait(2+attempt)
        try:
            html=read_public(HOST+'/market/list').decode()
            if self.c['frontend_entry_path'] not in html:raise StopWork('网站前端版本已变化，需要重新核对接口。')
            for p in pins:
                b=read_public(HOST+p['path'])
                if source_digest(b)!=p['sha256']:raise StopWork('前端源码散列变化，需要重新核对。')
        except OSError as e:raise StopWork('启动前网站版本核对失败，未开启自动租用。') from e
    def identify(self,rows):
        ident=self.state.get('created_instance_uuid')
        if ident:
            return next((r for r in rows if r.get('uuid')==ident),None)
        name=self.state.get('instance_name')
        hits=[r for r in rows if name and r.get('name')==name]
        if len(hits)>1:raise StopWork('检测到多个同任务实例，请人工核对；停止所有创建。')
        if hits:return hits[0]
        # Some server versions may ignore instance_name. Use machine and creation time.
        p=self.state.get('candidate',{});attempt=self.state.get('attempt_at')
        if not attempt or not p:return None
        import datetime
        after=datetime.datetime.fromisoformat(attempt)-datetime.timedelta(seconds=5)
        fallback=[]
        for r in rows:
            if r.get('machine_id')!=p.get('machine_id'):continue
            try:created=datetime.datetime.fromisoformat(str(r.get('created_at')).replace('Z','+00:00'))
            except ValueError:continue
            if created.tzinfo and created>=after:fallback.append(r)
        if len(fallback)>1:raise StopWork('出现多个可能属于该任务的新实例，需要人工核对。')
        return fallback[0] if fallback else None
    def reconcile(self):
        for _ in range(6):
            try:row=self.identify(self.client.list_instances())
            except RetryRead:
                self.wait(10);continue
            if row:
                self.save('created',created_instance_uuid=row['uuid']);return row
            self.wait(5)
        self.save('ambiguous')
        raise UnknownOutcome('创建结果未确认；已停止。先在实例列表核对，禁止自动再建。')
    def resume_or_guard(self):
        rows=self.client.list_instances()
        known=self.identify(rows)
        if known:
            self.save('created',created_instance_uuid=known['uuid']);return known
        if self.state['phase'] in ['creating','ambiguous','created','starting','running'] or self.state.get('created_instance_uuid'):
            return self.identify(rows) or self.reconcile()
        matching=[r for r in rows if r.get('status') in ['running','starting','creating']
            and gpu_key(r.get('snapshot_gpu_alias_name','')) in [gpu_key(n) for n in self.c['gpu_priority']]]
        if matching:
            self.save('existing_resource_detected')
            raise StopWork('账户已有目标卡型的运行/启动实例；为避免重复租用，请先核对。')
        return None
    def try_create(self,p):
        if self.c.get('mode')!='watch':raise StopWork('当前模式禁止新建实例。')
        # Durable intent precedes the non-idempotent create. A crash cannot silently retry it.
        self.save('creating',candidate=p,instance_name=self.c['instance_name_prefix']+'-'+self.state['job_id'],attempt_at=stamp())
        self.event('create_attempt',machine_id=p['machine_id'],gpu_name=p['gpu_name'])
        try:d=self.client.create(payload(p,self.c,self.state['instance_name']))
        except RequestNotSent:
            self.save('watching');self.event('request_not_sent');return None
        except UnknownOutcome:
            self.save('ambiguous');return self.reconcile()
        if d['code']=='MachineGpuNumUpdateFailed':
            self.save('watching');self.event('stock_lost');return None
        if d['code']!='Success':
            # Unknown error codes may have side effects; never guess that retrying is safe.
            self.save('ambiguous',last_error_code=d['code'])
            raise StopWork('创建返回 '+d['code']+'；已停止，需核查实例列表。')
        ident=d.get('data')
        if not isinstance(ident,str) or not ident or len(ident)>128:
            self.save('ambiguous');return self.reconcile()
        self.save('created',created_instance_uuid=ident)
        self.event('created',instance_uuid=ident)
        return {'uuid':ident,'status':'creating'}
    def finish_start(self,row):
        deadline=time.monotonic()+self.c['startup_wait_seconds']
        while time.monotonic()<deadline:
            self.wait(0)
            if row.get('status')=='running':
                if row.get('charge_type')!='payg' or row.get('req_gpu_amount')!=1:raise StopWork('实际实例规格与单卡按量约定不符，请检查。')
                actual=gpu_key(row.get('snapshot_gpu_alias_name',''))
                if actual not in [gpu_key(n) for n in self.c['gpu_priority']]:raise StopWork('实际卡型不在授权范围，请检查。')
                self.save('running',ever_running=True);self.succeeded=True
                self.say('已租到并确认运行：'+row['uuid']+'。监控已完成；实例继续按量计费。')
                self.event('running_confirmed',instance_uuid=row['uuid']);return
            if row.get('status')=='shutdown' and not self.state.get('power_on_attempted'):
                self.save('starting',power_on_attempted=True)
                try:d=self.client.power_on(self.state['created_instance_uuid'])
                except RequestNotSent:
                    self.save('starting',power_on_attempted=False)
                    self.wait(10);continue
                if d['code']!='Success':raise StopWork('开机返回 '+d['code']+'；保留实例待核查。')
            if row.get('status') in ['create_failed','re_init_failed','shutdown_by_starting_error','shutdown_by_running_error','released']:
                raise StopWork('实例状态 '+row['status']+'；不创建第二台、不擅自关机或释放。')
            self.say('已保留实例 '+self.state['created_instance_uuid']+'，等待运行状态：'+str(row.get('status')))
            self.wait(10)
            try:row=self.identify(self.client.list_instances()) or {'status':'not_yet_visible'}
            except RetryRead:
                self.say('实例已保留；状态查询暂不可用，只重试查询。')
        raise StopWork('等待开机超时；实例已保留，需在控制台核对。不会再次创建。')
    def inspect_only(self):
        rows=self.client.list_instances()
        ident=self.state.get('created_instance_uuid')
        row=next((r for r in rows if r.get('uuid')==ident),None)
        fields=['uuid','status','charge_type','req_gpu_amount','snapshot_gpu_alias_name',
                'machine_id','gpu_idle_num','created_at','started_at','stopped_at','status_at']
        safe={k:row[k] for k in fields if row and k in row}
        atomic_json(self.folder/'inspection.json',{'time':stamp(),'read_only':True,
            'found':row is not None,'instance':safe})
        self.say('只读核查：'+ident+'，当前状态 '+str(row.get('status') if row else '未找到')+'。未进行任何云端修改。')
    def inventory_only(self):
        self.client.allowed_write_paths=set()
        fields=['uuid','name','status','charge_type','machine_id','region_sign','region_name',
                'snapshot_gpu_alias_name','created_at','stopped_at']
        rows=self.client.list_instances()
        safe=[{k:r[k] for k in fields if k in r} for r in rows]
        atomic_json(self.folder/'inventory.json',{'time':stamp(),'read_only':True,'instances':safe})
        self.say('只读实例清单已保存：'+str(len(safe))+'个；未开关机、迁移或复制磁盘。')
    def old_source_cpu(self):
        ident='352c469ce5-87f10030';intent=self.folder/'old-source-cpu-intent.json'
        self.client.allowed_write_paths={'/api/v1/instance/power_on'}
        for _ in range(120):
            rows=self.client.list_instances();row=next((r for r in rows if r.get('uuid')==ident),None)
            if not row or row.get('machine_id')!='352c469ce5' or row.get('charge_type')!='payg':raise StopWork('旧源实例身份不符。')
            if row.get('status')=='running':
                if row.get('start_mode')!='non_gpu':raise StopWork('旧源实例不是无卡模式；未继续操作。')
                safe={k:row[k] for k in ['uuid','status','start_mode','ssh_command','region_sign'] if k in row}
                atomic_json(self.folder/'old-source-cpu.json',safe)
                self.say('已确认指定旧源实例无卡运行；连接信息已保存，不含密码。');return
            if row.get('status')=='shutdown':
                if intent.exists():raise StopWork('已有一次无卡开机意图记录，不重复提交。')
                atomic_json(intent,{'instance_uuid':ident,'payload':'non_gpu','time':stamp(),'authorization':'human approved this exact source CPU-only boot and data copy'})
                d=self.client.power_on_old_cpu()
                if d['code']!='Success':raise StopWork('旧源无卡开机返回 '+d['code']+'；停止。')
            elif row.get('status') not in ['starting','creating']:raise StopWork('旧源状态异常，停止。')
            self.say('仅等待旧源无卡启动，不操作当前GPU实例。');self.wait(10)
        raise StopWork('旧源无卡开机等待超时，未重复请求。')
    def archive_source_cpu(self):
        ident='rml149b1gp-8b0e78f7';intent=self.folder/'archive-source-cpu-intent.json'
        self.client.allowed_write_paths={'/api/v1/instance/power_on'}
        for _ in range(120):
            self.wait(0)
            row=next((r for r in self.client.list_instances() if r.get('uuid')==ident),None)
            if not row or row.get('machine_id')!='rml149b1gp' or row.get('charge_type')!='payg':raise StopWork('备份源身份不符。')
            if row.get('status')=='running':
                if row.get('start_mode')!='non_gpu':raise StopWork('备份源不是无卡模式；未继续操作。')
                safe={k:row[k] for k in ['uuid','status','start_mode','ssh_command','region_sign'] if k in row}
                atomic_json(self.folder/'archive-source-cpu.json',safe)
                self.say('已确认本轮备份源无卡运行；未申请GPU。');return
            if row.get('status')=='shutdown':
                if intent.exists():raise StopWork('已有备份源无卡开机意图，不重复提交。')
                atomic_json(intent,{'instance_uuid':ident,'payload':'non_gpu','time':stamp(),'authorization':'human approved current instance CPU boot for archive and shutdown after verification'})
                d=self.client.power_on_archive_cpu()
                if d['code']!='Success':raise StopWork('备份源无卡开机返回 '+d['code']+'；停止。')
            elif row.get('status') not in ['starting','creating']:raise StopWork('备份源状态异常。')
            self.say('仅等待本轮备份源无卡启动。');self.wait(10)
        raise StopWork('备份源无卡启动超时；不重复请求。')
    def recover_existing(self):
        ident=self.c['recovery_instance_uuid'];machine=self.c['recovery_machine_id']
        if self.state.get('created_instance_uuid')!=ident or self.state.get('candidate',{}).get('machine_id')!=machine:
            raise StopWork('恢复配置与原交易不一致，未操作云端。')
        end=time.monotonic()+self.c['max_watch_hours']*3600
        while time.monotonic()<end:
            self.wait(0)
            try:rows=self.client.list_instances()
            except RetryRead:
                self.say('原实例查询暂不可用；仅重试查询。');self.wait(30);continue
            hits=[r for r in rows if r.get('uuid')==ident]
            if len(hits)!=1:raise StopWork('原实例未唯一找到；停止，不新建实例。')
            row=hits[0];status=row.get('status')
            if (row.get('machine_id')!=machine or row.get('charge_type')!='payg' or row.get('req_gpu_amount')!=1
                or gpu_key(row.get('snapshot_gpu_alias_name',''))!=gpu_key(self.state['candidate']['gpu_name'])):
                raise StopWork('原实例主机、卡型或计费信息不符；未操作。')
            self.wait(0)
            if status=='running':return self.finish_start(row)
            if status not in ['shutdown','starting','creating']:
                raise StopWork('原实例状态 '+str(status)+'；需核查，不执行初始化或重新创建。')
            pending=self.state.get('recovery_pending')
            if pending:
                # Once sent, observe only, including after a process restart.
                if time.time()-pending['at_epoch']>self.c['startup_wait_seconds']:
                    raise StopWork('原实例开机结果未确认；停止写请求，保留实例待核查。')
                self.say('已发送原实例开机请求；仅查询状态：'+str(status))
            elif status=='shutdown':
                idle=row.get('gpu_idle_num')
                if type(idle) is not int or idle<0:
                    raise StopWork('实例查询未提供有效空闲GPU数量；停止，不猜测开机条件。')
                self.event('recovery_poll',instance_uuid=ident,status=status,gpu_idle_num=idle)
                if idle<1:
                    self.save('recovery_waiting');self.say('等待原主机GPU空闲：'+ident+'；当前空闲 '+str(idle)+' 张。')
                else:
                    self.wait(0)
                    pending={'at':stamp(),'at_epoch':time.time(),'instance_uuid':ident}
                    attempts=list(self.state.get('recovery_attempts',[]))+[pending]
                    self.save('recovery_starting',recovery_pending=pending,recovery_attempts=attempts)
                    self.event('recovery_power_on_attempt',instance_uuid=ident)
                    try:d=self.client.power_on(ident)
                    except RequestNotSent:
                        self.save('recovery_waiting',recovery_pending=None)
                        self.say('开机请求在发送前中断；30秒后重新核查原实例。');self.wait(30);continue
                    except UnknownOutcome:
                        self.say('开机响应不确定；仅查询原实例，不重复提交。');self.wait(10);continue
                    if d['code']=='MachineGpuNumUpdateFailed':
                        self.save('recovery_waiting',recovery_pending=None)
                        self.event('recovery_stock_lost',instance_uuid=ident)
                        self.say('开机时GPU已被占用；继续等待同一主机。');self.wait(30);continue
                    if d['code']!='Success':
                        self.save('recovery_needs_review',recovery_error_code=d['code'])
                        raise StopWork('原实例开机返回 '+d['code']+'；停止，禁止初始化或重建。')
                    self.say('原实例开机请求已接受，等待运行确认。')
            else:self.say('原实例正在启动；只查询：'+str(status))
            self.wait(self.c['poll_seconds']+random.uniform(0,3))
        raise StopWork('本次原实例恢复监控已到期；未关闭、释放或新建实例。')
    def run(self):
        self.active=True
        try:
            with SingleProcess(self.folder):
                if self.c.get('mode')=='archive_source_cpu':return self.archive_source_cpu()
                if self.c.get('mode')=='old_source_cpu':return self.old_source_cpu()
                if self.c.get('mode')=='inventory_only':return self.inventory_only()
                if self.c.get('mode')=='inspect_only':return self.inspect_only()
                if (self.folder/'STOP').exists():raise StopWork('检测到STOP文件；未启动。')
                if self.c.get('mode')=='recover_existing':
                    self.client.allowed_write_paths={'/api/v1/instance/power_on'}
                self.say('正在核对前端版本与账户实例。')
                self.frontend_check()
                if self.c.get('mode')=='recover_existing':return self.recover_existing()
                row=self.resume_or_guard()
                if row:return self.finish_start(row)
                self.save('watching');self.say('监控已运行：10–13秒查询一次，只租一台单卡按量实例。')
                end=time.monotonic()+self.c['max_watch_hours']*3600;backoff=10
                while time.monotonic()<end:
                    self.wait(0)
                    try:
                        rows=self.client.market(self.c)
                        picks=[p for r in rows if (p:=candidate(r,self.c))]
                        picks.sort(key=lambda p:(p['rank'],p['hourly_yuan_before_discount']))
                        self.event('poll',market_rows=len(rows),eligible=len(picks))
                        self.say('监控中；符合条件的空闲主机：'+str(len(picks)))
                        if picks:
                            # A fresh account check before every write also catches manual rentals.
                            row=self.resume_or_guard() or self.try_create(picks[0])
                            if row:return self.finish_start(row)
                        backoff=10
                        self.wait(self.c['poll_seconds']+random.uniform(0,3))
                    except RetryRead:
                        self.say('查询暂不可用，'+str(backoff)+'秒后重试。')
                        self.wait(backoff);backoff=min(300,backoff*2)
                self.save('watch_expired');raise StopWork('本次24小时监控已到期；未自动续期。')
        except (StopWork,AuthRequired,UnknownOutcome) as e:
            if isinstance(e,AuthRequired):self.save('needs_auth')
            self.say(str(e));self.event('stopped',phase=self.state['phase'],reason=str(e))
        except Exception as e:
            self.say('程序停止：'+type(e).__name__+'。请查看状态；不会重试创建。')
            self.event('unexpected_stop',error_type=type(e).__name__)
        finally:
            self.active=False
            if self.last_message:self.say(self.last_message)

def gui():
    import tkinter as tk
    from tkinter import ttk,messagebox
    c=load_config();win=tk.Tk();win.title('AutoDL 单实例监控 · 本机凭据输入');win.geometry('720x470')
    atomic_json(ROOT/'runtime/ui_status.json',{'phase':'waiting_auth','pid':os.getpid(),'time':stamp(),
        'message':'授权窗口已创建；监控尚未启动。'})
    box=ttk.Frame(win,padding=20);box.pack(fill='both',expand=True)
    recovery=c.get('mode')=='recover_existing'
    title=('恢复已有 RTX 3080 Ti 实例 · 单卡按量计费' if recovery else '2080 Ti → 3080 Ti → 3090，单卡，按量计费，无单价上限')
    details=('仅启动 '+c['recovery_instance_uuid']+'，等待原主机GPU空闲。\n不初始化、不重新租机；确认运行后停止监控，实例继续按量计费。' if recovery else '只租一台；成功后停止监控。数据盘目标100GiB，扩容可能收费。')
    if c.get('mode')=='inventory_only':
        title='AutoDL 所有实例 · 只读数据位置核查'
        details='仅查询实例名称、地区、卡型和开关机状态。\n禁止开关机、创建、迁移、初始化或覆盖磁盘。'
    if c.get('mode')=='old_source_cpu':
        title='已获授权：仅旧源实例无卡开机'
        details='仅启动352c469ce5-87f10030的无卡模式，不改当前3080Ti。\n请提交后保持窗口，等显示无卡运行确认再关闭；token不保存到磁盘。'
    ttk.Label(box,text=title,font=('Microsoft YaHei',12,'bold')).pack(anchor='w')
    ttk.Label(box,text=details+'\n关闭窗口只停止本机监控；单次监控最多24小时。',wraplength=670).pack(anchor='w',pady=12)
    ttk.Label(box,text='AutoDL网页登录 token（不是SSH密码；只留在本进程内存）：').pack(anchor='w')
    token=tk.StringVar(value=os.environ.get('AUTODL_TOKEN',''))
    entry=ttk.Entry(box,textvariable=token,show='●',width=90);entry.pack(fill='x',pady=6)
    ttk.Label(box,text='获取位置：已登录AutoDL → F12 → Application/应用 → Local Storage/本地存储\n→ https://www.autodl.com → token。手动复制值到上方，勿发到聊天或写入文件。',wraplength=670).pack(anchor='w',pady=6)
    status=tk.StringVar(value='等待本机凭据；监控尚未启动。')
    ttk.Label(box,textvariable=status,wraplength=670,font=('Microsoft YaHei',11)).pack(anchor='w',pady=15)
    holder={};messages=[];guard=threading.Lock()
    def notify(m):
        with guard:messages.append(m)
    def refresh():
        with guard:
            if messages:status.set(messages[-1]);messages.clear()
        w=holder.get('watcher')
        resume=ROOT/'runtime/RESUME'
        if resume.exists() and w and not w.active:
            resume.unlink();start()
            w=holder.get('watcher')
        if w and not w.active:
            button.configure(state='normal',text='重试监控（复用本机凭据）')
            if w.state['phase']=='needs_auth':entry.configure(state='normal')
        if w and w.succeeded and not holder.get('notified'):
            holder['notified']=True
            if os.name=='nt':
                import winsound
                winsound.MessageBeep()
        win.after(500,refresh)
    def start():
        old=holder.get('watcher')
        if old and old.active:return
        secret=token.get().strip() or (old.client.token if old else '')
        if not secret:return messagebox.showinfo('需要本机凭据','请先填入网页登录token。')
        try:
            # Reload the task-owned module on retry, keeping credentials in RAM.
            import importlib.util
            spec=importlib.util.spec_from_file_location('autodl_watch_live',Path(__file__))
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            w=module.Watcher(module.Client(secret),module.load_config(),notify=notify)
        except StopWork as e:return messagebox.showerror('未启动',str(e))
        token.set('');entry.configure(state='disabled');button.configure(state='disabled')
        holder['watcher']=w
        w.active=True
        atomic_json(ROOT/'runtime/ui_status.json',{'phase':'submitted','pid':os.getpid(),'time':stamp()})
        threading.Thread(target=w.run,daemon=True).start()
    def close():
        if 'watcher' in holder:holder['watcher'].stop_event.set()
        atomic_json(ROOT/'runtime/ui_status.json',{'phase':'closed','pid':os.getpid(),'time':stamp()})
        win.destroy()
    button=ttk.Button(box,text='提交本机凭据并启动监控',command=start);button.pack(anchor='w',pady=4)
    ttk.Button(box,text='停止监控（不操作云实例）',command=lambda:holder.get('watcher') and holder['watcher'].stop_event.set()).pack(anchor='w')
    win.protocol('WM_DELETE_WINDOW',close);refresh();win.mainloop()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--gui',action='store_true');p.add_argument('--stop',action='store_true');p.add_argument('--status',action='store_true');a=p.parse_args()
    if a.stop:
        (ROOT/'runtime').mkdir(exist_ok=True);(ROOT/'runtime/STOP').touch();print('仅请求停止监控，不操作云实例。')
    elif a.status:
        f=ROOT/'runtime/status.json';print(f.read_text(encoding='utf-8') if f.exists() else '尚无运行状态记录。')
    elif a.gui:gui()
    else:
        import getpass
        c=load_config();w=Watcher(Client(os.environ.get('AUTODL_TOKEN') or getpass.getpass('AutoDL网页登录token（不回显）: ')),c)
        w.notify=print;w.run()
