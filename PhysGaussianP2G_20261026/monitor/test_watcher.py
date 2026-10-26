"""Offline transaction-safety tests. No internet, credentials, purchases or power calls."""
import copy
import tempfile
import unittest
from pathlib import Path
from autodl_watch import (Watcher,SingleProcess,StopWork,UnknownOutcome,
                         AuthRequired,Client,candidate,payload,gpu_key,load_config,GIB,source_digest,RequestNotSent)

def machine(**kw):
    d={'machine_id':'test-machine','gpu_name':'RTX 2080 Ti','region_sign':'test-region',
       'chip_corp':'nvidia','cpu_arch':'x86','on_line':1,'gpu_idle_num':1,
       'max_instance_num':8,'binding_instance_num':0,'cpu_per_gpu':10,
       'mem_per_gpu':30*GIB,'gpu_memory':11*GIB,'highest_cuda_version':'12.4',
       'max_instance_disk_size':50*GIB,'max_data_disk_expand_size':100*GIB,
       'machine_sku_info':[{'current_price':1080}]}
    d.update(kw);return d

class Fake:
    def __init__(self):self.rows=[];self.create_calls=0;self.power_calls=0;self.init_calls=0;self.failure=None
    def list_instances(self):return copy.deepcopy(self.rows)
    def create(self,body):
        self.create_calls+=1
        if self.failure=='not_sent':raise RequestNotSent('test handshake failure')
        if self.failure=='no_stock':return {'code':'MachineGpuNumUpdateFailed','data':None}
        if self.failure!='lost_without_create':
            self.rows=[{'uuid':'test-instance','name':body['instance_info']['instance_name'],
                'status':'running','req_gpu_amount':1,'charge_type':'payg','snapshot_gpu_alias_name':'RTX 2080 Ti'}]
        if self.failure in ['lost_with_create','lost_without_create']:raise UnknownOutcome('test network failure')
        return {'code':'Success','data':'test-instance'}
    def power_on(self,ident):self.power_calls+=1;return {'code':'Success'}
    def initialize_new(self,ident):
        self.init_calls+=1
        for r in self.rows:
            if r['uuid']==ident:r['status']='running'
        return {'code':'Success'}

class Tests(unittest.TestCase):
    def setUp(self):
        self.c=load_config();self.c['mode']='watch';self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)
        self.fake=Fake();self.w=Watcher(self.fake,self.c,self.folder);self.w.wait=lambda n:None
        self.p=candidate(machine(),self.c)
    def tearDown(self):self.tmp.cleanup()
    def test_allowed_cards_and_names(self):
        self.assertEqual(gpu_key('NVIDIA GeForce RTX 2080 Ti'),'RTX2080TI')
        for name in self.c['gpu_priority']:self.assertIsNotNone(candidate(machine(gpu_name=name),self.c))
        for name in ['RTX 4090','RTX 3090 Ti','RTX 3090-48G','RTX 2080']:self.assertIsNone(candidate(machine(gpu_name=name),self.c))
    def test_no_unavailable_or_insufficient_resources(self):
        for changes in [{'gpu_idle_num':0},{'on_line':3},{'max_instance_num':0},
            {'cpu_per_gpu':4},{'mem_per_gpu':16*GIB},{'cpu_arch':'arm'},
            {'highest_cuda_version':'11.7'},{'max_data_disk_expand_size':0},
            {'gpu_memory':8*GIB},{'chip_corp':'huawei'}]:
            self.assertIsNone(candidate(machine(**changes),self.c),changes)
    def test_schema_drift_and_bad_price_rejected(self):
        for r in [{},machine(machine_sku_info=[]),machine(machine_sku_info=[{'current_price':float('nan')}]),machine(highest_cuda_version='unknown')]:
            self.assertIsNone(candidate(r,self.c))
    def test_only_payg_single_card_and_disk_expansion(self):
        b=payload(self.p,self.c,'test')
        self.assertEqual(b['instance_info']['charge_type'],'payg')
        self.assertEqual(b['instance_info']['req_gpu_amount'],1)
        self.assertEqual(b['price_info']['num'],1)
        self.assertEqual(b['instance_info']['expand_data_disk'],50*GIB)
    def test_success_restart_does_not_create_again(self):
        row=self.w.try_create(self.p)
        resumed=Watcher(self.fake,self.c,self.folder)
        found=resumed.resume_or_guard();self.assertEqual(found['uuid'],row['uuid'])
        resumed.finish_start(found)
        self.assertTrue(resumed.succeeded);self.assertEqual(self.fake.create_calls,1)
    def test_timeout_after_success_reconciles_by_name(self):
        self.fake.failure='lost_with_create';row=self.w.try_create(self.p)
        self.assertEqual(row['uuid'],'test-instance');self.assertEqual(self.fake.create_calls,1)
    def test_ambiguous_missing_result_stops_and_restart_cannot_create(self):
        self.fake.failure='lost_without_create'
        with self.assertRaises(UnknownOutcome):self.w.try_create(self.p)
        resumed=Watcher(self.fake,self.c,self.folder);resumed.wait=lambda n:None
        with self.assertRaises(UnknownOutcome):resumed.resume_or_guard()
        self.assertEqual(self.fake.create_calls,1)
    def test_definite_stock_loss_allows_later_poll(self):
        self.fake.failure='no_stock';self.assertIsNone(self.w.try_create(self.p))
        self.assertEqual(self.w.state['phase'],'watching')
        self.assertEqual(self.w.state['created_instance_uuid'],None)
    def test_existing_running_target_stops_duplicate_rental(self):
        self.fake.rows=[{'uuid':'already-there','status':'running','snapshot_gpu_alias_name':'RTX 3090'}]
        with self.assertRaises(StopWork):self.w.resume_or_guard()
        self.assertEqual(self.fake.create_calls,0)
    def test_process_lock_excludes_second_worker(self):
        with SingleProcess(self.folder):
            with self.assertRaises(StopWork):
                with SingleProcess(self.folder):pass
    def test_logs_and_state_do_not_contain_token_or_ssh_password(self):
        self.fake.rows=[{'uuid':'x','status':'running','snapshot_gpu_alias_name':'RTX 3090',
                         'root_password':'secret-not-for-output','jupyter_token':'another-secret'}]
        with self.assertRaises(StopWork):self.w.resume_or_guard()
        self.w.say('已停止')
        self.assertNotIn('secret', ''.join(p.read_text(encoding='utf-8') for p in self.folder.glob('*.json')))
    def test_client_refuses_unapproved_endpoints(self):
        c=Client('fake-token')
        for endpoint in ['/api/v1/instance/power_off','/api/v1/instance/release','/api/v1/instance/init',
                         '/api/v1/order/instance/create/prepay','https://example.com/']:
            with self.assertRaises(StopWork):c.request(endpoint,{})
    def test_source_check_normalizes_only_line_endings(self):
        self.assertEqual(source_digest(b'line1\r\nline2\r\n'),source_digest(b'line1\nline2\n'))
        self.assertNotEqual(source_digest(b'line1\nline2'),source_digest(b'line1\nchanged'))
    def test_confirmed_before_send_failure_can_poll_again(self):
        self.fake.failure='not_sent';self.assertIsNone(self.w.try_create(self.p))
        self.assertEqual(self.w.state['phase'],'watching');self.assertEqual(self.fake.rows,[])
    def test_name_ignored_reconciles_by_machine_and_time(self):
        self.w.save('creating',candidate=self.p,attempt_at='2026-10-26T08:24:00+00:00',instance_name='ignored')
        self.fake.rows=[{'uuid':'fallback','machine_id':'test-machine','created_at':'2026-10-26T16:24:01+08:00'}]
        self.assertEqual(self.w.identify(self.fake.rows)['uuid'],'fallback')
    def test_http_exception_before_and_after_send_are_different(self):
        import urllib.error
        c=Client('fake-token')
        class FailsBefore:
            def open(self,*a,**kw):raise urllib.error.URLError('test pre-send')
        class FailsAfter:
            def open(self,*a,**kw):
                c.trace['request_started']=True
                raise urllib.error.URLError('test post-send')
        c.opener=FailsBefore()
        with self.assertRaises(RequestNotSent):c.create({})
        c.opener=FailsAfter()
        with self.assertRaises(UnknownOutcome):c.create({})
    def test_https_handler_matches_installed_standard_library(self):
        from unittest.mock import Mock
        import urllib.request
        import inspect
        import http.client
        c=Client('fake-token')
        h=next(h for h in c.opener.handlers if type(h).__name__=='TrackedHTTPSHandler')
        h.do_open=Mock(return_value='fake-response')
        self.assertEqual(h.https_open(urllib.request.Request('https://www.autodl.com')),'fake-response')
        kwargs=h.do_open.call_args.kwargs
        inspect.signature(http.client.HTTPSConnection).bind_partial('www.autodl.com',**kwargs)
    def test_failed_state_never_authorizes_initialization(self):
        self.fake.rows=[{'uuid':'own','status':'create_failed','charge_type':'payg','req_gpu_amount':1,
                         'snapshot_gpu_alias_name':'RTX 2080 Ti'}]
        self.w.save('created',created_instance_uuid='own')
        with self.assertRaises(StopWork):self.w.finish_start(self.fake.rows[0])
        self.assertFalse(self.w.succeeded);self.assertEqual(self.fake.init_calls,0)
        self.assertEqual(self.fake.create_calls,0)
    def test_running_before_instance_must_not_be_reset(self):
        self.w.save('created',created_instance_uuid='own',ever_running=True)
        with self.assertRaises(StopWork):self.w.finish_start({'uuid':'own','status':'create_failed'})
        self.assertEqual(self.fake.init_calls,0)
    def test_inspect_only_uses_no_cloud_write_even_when_stop_marked(self):
        self.w.state['created_instance_uuid']='own'
        self.fake.rows=[{'uuid':'own','status':'shutdown','root_password':'must-not-be-written'}]
        self.w.c=copy.deepcopy(self.c);self.w.c['mode']='inspect_only'
        (self.folder/'STOP').touch();self.w.run()
        self.assertEqual(self.fake.init_calls+self.fake.power_calls+self.fake.create_calls,0)
        self.assertNotIn('must-not-be-written',(self.folder/'inspection.json').read_text(encoding='utf-8'))
    def prepare_recovery(self,**changes):
        self.w.c=copy.deepcopy(self.c)
        self.w.c.update(mode='recover_existing',recovery_instance_uuid='own',recovery_machine_id='test-machine')
        self.w.save('starting',created_instance_uuid='own',candidate=self.p,init_retry_attempted=True,power_on_attempted=True)
        row={'uuid':'own','machine_id':'test-machine','status':'shutdown','gpu_idle_num':0,
             'charge_type':'payg','req_gpu_amount':1,'snapshot_gpu_alias_name':'RTX 2080 Ti'}
        row.update(changes);self.fake.rows=[row]
    def stop_after_poll(self,n):
        if n>0:raise StopWork('test ends after one poll')
    def test_recovery_busy_host_never_writes(self):
        self.prepare_recovery();self.w.wait=self.stop_after_poll
        with self.assertRaises(StopWork):self.w.recover_existing()
        self.assertEqual(self.fake.create_calls+self.fake.power_calls+self.fake.init_calls,0)
        self.assertEqual(self.w.state['phase'],'recovery_waiting')
    def test_recovery_free_host_only_powers_same_instance_once(self):
        self.prepare_recovery(gpu_idle_num=1)
        def power(ident):
            self.assertEqual(ident,'own');self.fake.power_calls+=1
            self.fake.rows[0]['status']='running';return {'code':'Success'}
        self.fake.power_on=power;self.w.recover_existing()
        self.assertTrue(self.w.succeeded);self.assertEqual(self.fake.power_calls,1)
        self.assertEqual(self.fake.create_calls+self.fake.init_calls,0)
        self.assertTrue(self.w.state['init_retry_attempted'])
    def test_recovery_running_instance_is_observed_without_writes(self):
        self.prepare_recovery(status='running');self.w.recover_existing()
        self.assertTrue(self.w.succeeded);self.assertEqual(self.fake.power_calls+self.fake.create_calls+self.fake.init_calls,0)
    def test_recovery_missing_or_wrong_instance_fails_closed(self):
        for changes in [{'uuid':'other'},{'machine_id':'other'},{'charge_type':'prepay'},
                        {'req_gpu_amount':2},{'snapshot_gpu_alias_name':'RTX 3090'},
                        {'status':'create_failed'},{'gpu_idle_num':None},{'gpu_idle_num':'1'}]:
            self.prepare_recovery(**changes)
            with self.assertRaises(StopWork):self.w.recover_existing()
        self.assertEqual(self.fake.power_calls+self.fake.create_calls+self.fake.init_calls,0)
    def test_recovery_stop_prevents_power_on(self):
        self.prepare_recovery(gpu_idle_num=1);(self.folder/'STOP').touch()
        self.w.wait=lambda n:Watcher.wait(self.w,0)
        with self.assertRaises(StopWork):self.w.recover_existing()
        self.assertEqual(self.fake.power_calls,0)
    def test_recovery_unknown_response_cannot_resubmit_after_restart(self):
        self.prepare_recovery(gpu_idle_num=1);self.w.wait=self.stop_after_poll
        def power(ident):
            self.fake.power_calls+=1;raise UnknownOutcome('test dropped response')
        self.fake.power_on=power
        with self.assertRaises(StopWork):self.w.recover_existing()
        resumed=Watcher(self.fake,self.w.c,self.folder);resumed.wait=self.stop_after_poll
        with self.assertRaises(StopWork):resumed.recover_existing()
        self.assertEqual(self.fake.power_calls,1);self.assertIsNotNone(resumed.state['recovery_pending'])
    def test_recovery_bad_request_stays_pending_and_never_resets(self):
        self.prepare_recovery(gpu_idle_num=1)
        def power(ident):
            self.fake.power_calls+=1;return {'code':'BadRequest'}
        self.fake.power_on=power
        with self.assertRaises(StopWork):self.w.recover_existing()
        self.assertEqual(self.w.state['phase'],'recovery_needs_review')
        self.assertEqual(self.fake.power_calls,1);self.assertEqual(self.fake.init_calls,0)
    def test_recovery_dispatch_never_enters_create_flow(self):
        self.prepare_recovery(status='running');self.w.frontend_check=lambda:None
        self.w.resume_or_guard=lambda:self.fail('recovery must not enter rental branch')
        self.w.run();self.assertTrue(self.w.succeeded);self.assertEqual(self.fake.create_calls,0)
    def test_recovery_blocks_create_even_if_called_directly(self):
        self.prepare_recovery()
        with self.assertRaises(StopWork):self.w.try_create(self.p)
        c=Client('not-a-real-token');c.allowed_write_paths={'/api/v1/instance/power_on'}
        with self.assertRaises(StopWork):c.create({})
        self.assertEqual(self.fake.create_calls,0)
    def test_inventory_readonly_filters_secrets_and_blocks_writes(self):
        self.w.c['mode']='inventory_only';(self.folder/'STOP').touch()
        self.fake.rows=[{'uuid':'old','status':'shutdown','name':'research',
                         'root_password':'never-save','ssh_command':'never-save','jupyter_token':'never-save'}]
        self.w.run()
        self.assertEqual(self.fake.create_calls+self.fake.init_calls+self.fake.power_calls,0)
        self.assertEqual(self.fake.allowed_write_paths,set())
        self.assertNotIn('never-save',(self.folder/'inventory.json').read_text(encoding='utf-8'))
    def test_old_source_request_exact_cpu_payload(self):
        from unittest.mock import Mock
        c=Client('not-real');c.request=Mock(return_value={'code':'Success'})
        c.power_on_old_cpu()
        c.request.assert_called_once_with('/api/v1/instance/power_on',{'instance_uuid':'352c469ce5-87f10030','payload':'non_gpu'})
    def test_old_source_cpu_once_and_no_password_saved(self):
        self.fake.rows=[{'uuid':'352c469ce5-87f10030','machine_id':'352c469ce5','charge_type':'payg','status':'shutdown',
                         'root_password':'must-not-save','ssh_command':'ssh -p 1234 root@example.com'}]
        def boot():
            self.fake.power_calls+=1;self.fake.rows[0].update(status='running',start_mode='non_gpu');return {'code':'Success'}
        self.fake.power_on_old_cpu=boot;self.w.old_source_cpu()
        self.assertEqual(self.fake.power_calls,1);self.assertEqual(self.fake.create_calls+self.fake.init_calls,0)
        self.assertNotIn('must-not-save',(self.folder/'old-source-cpu.json').read_text(encoding='utf-8'))

    def test_archive_source_request_exact_cpu_payload(self):
        from unittest.mock import Mock
        c=Client('not-real');c.request=Mock(return_value={'code':'Success'});c.power_on_archive_cpu()
        c.request.assert_called_once_with('/api/v1/instance/power_on',{'instance_uuid':'rml149b1gp-8b0e78f7','payload':'non_gpu'})
    def test_archive_source_boots_once_and_observes_cpu(self):
        self.fake.rows=[{'uuid':'rml149b1gp-8b0e78f7','machine_id':'rml149b1gp','charge_type':'payg','status':'shutdown','root_password':'never-save'}]
        def boot():
            self.fake.power_calls+=1;self.fake.rows[0].update(status='running',start_mode='non_gpu');return {'code':'Success'}
        self.fake.power_on_archive_cpu=boot;self.w.archive_source_cpu()
        self.assertEqual(self.fake.power_calls,1);self.assertEqual(self.fake.create_calls+self.fake.init_calls,0)
        self.assertNotIn('never-save',(self.folder/'archive-source-cpu.json').read_text())
    def test_archive_source_stop_prevents_boot(self):
        (self.folder/'STOP').touch()
        with self.assertRaises(StopWork):self.w.archive_source_cpu()
        self.assertEqual(self.fake.power_calls,0)
    def test_archive_source_existing_intent_prevents_duplicate(self):
        self.fake.rows=[{'uuid':'rml149b1gp-8b0e78f7','machine_id':'rml149b1gp','charge_type':'payg','status':'shutdown'}]
        (self.folder/'archive-source-cpu-intent.json').write_text('{}')
        with self.assertRaises(StopWork):self.w.archive_source_cpu()
        self.assertEqual(self.fake.power_calls,0)
    def test_archive_source_wrong_identity_prevents_boot(self):
        self.fake.rows=[{'uuid':'rml149b1gp-8b0e78f7','machine_id':'other','charge_type':'payg','status':'shutdown'}]
        with self.assertRaises(StopWork):self.w.archive_source_cpu()
        self.assertEqual(self.fake.power_calls,0)

if __name__=='__main__':unittest.main(verbosity=2)
