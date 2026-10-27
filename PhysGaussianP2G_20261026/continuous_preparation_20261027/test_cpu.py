import ast
import hashlib
from pathlib import Path
import tempfile
import unittest
import os
import sys
import importlib
import numpy as np
from diagnostic_metrics import distance,grid_diagnosis,first_observed_phase
from reference_transfer import stencil,transfer,gather,local_sum
from prepare_cuda import generate,FROZEN_SHA

HERE=Path(__file__).resolve().parent


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.dx=.04;self.grid=20;self.rng=np.random.default_rng(42)
        self.x=self.rng.uniform(.2,.5,(17,3))

    def test_weights_sum_to_one(self):
        for x in self.x:self.assertAlmostEqual(sum(w for _,w,_,_ in stencil(x,self.dx,self.grid)),1.,places=13)

    def test_weighted_displacement_zero(self):
        for x in self.x:np.testing.assert_allclose(sum(w*d for _,w,d,_ in stencil(x,self.dx,self.grid)),0,atol=1e-16)

    def test_weight_gradient_zero(self):
        for x in self.x:np.testing.assert_allclose(sum(dw for _,_,_,dw in stencil(x,self.dx,self.grid)),0,atol=3e-14)

    def test_mass_and_momentum_conservation(self):
        m=10**self.rng.uniform(-7,-2,len(self.x));v=self.rng.normal(size=(len(m),3))
        gm,q=transfer(self.x,v,m,np.zeros((len(m),3,3)),np.zeros((len(m),3,3)),m,self.dx,self.grid,1e-4)
        self.assertAlmostEqual(gm.sum(),m.sum(),places=14)
        np.testing.assert_allclose(q.sum((0,1,2)),(m[:,None]*v).sum(0),atol=1e-16)

    def test_affine_and_internal_stress_zero_net_force(self):
        m=np.ones(len(self.x));v=self.rng.normal(size=(len(m),3))
        C=self.rng.normal(size=(len(m),3,3));s=self.rng.normal(size=C.shape)
        gm,q=transfer(self.x,v,m,C,s,m,self.dx,self.grid,1e-4,damping=.5)
        np.testing.assert_allclose(q.sum((0,1,2)),v.sum(0),atol=1e-12)

    def test_constant_velocity_g2p(self):
        u=np.ones((self.grid,)*3+(3,))*[.1,.3,-.2]
        v,C,grad=gather(self.x,u,self.dx,self.grid)
        np.testing.assert_allclose(v,np.broadcast_to([.1,.3,-.2],v.shape),atol=1e-14)
        np.testing.assert_allclose(C,0,atol=1e-13);np.testing.assert_allclose(grad,0,atol=1e-13)

    def test_linear_velocity_g2p(self):
        A=np.array([[1,2,0],[-1,.3,2],[.1,0,-.2]]);b=np.array([.2,-.1,.3])
        nodes=np.moveaxis(np.indices((self.grid,)*3),0,-1)*self.dx
        u=nodes@A.T+b
        v,C,grad=gather(self.x,u,self.dx,self.grid)
        np.testing.assert_allclose(v,self.x@A.T+b,atol=1e-13)
        np.testing.assert_allclose(C,np.broadcast_to(A,C.shape),atol=1e-12)
        np.testing.assert_allclose(grad,np.broadcast_to(A,grad.shape),atol=1e-12)

    def test_out_of_bounds_rejected(self):
        with self.assertRaises(ValueError):list(stencil([-1,0,0],self.dx,self.grid))

    def test_precision_examples(self):
        values=[1e8,-1e8,1,1,1,1,1,1]
        self.assertEqual(local_sum(values,'fp64'),6)
        self.assertEqual(local_sum(values,'compensated'),6)
        self.assertEqual(local_sum(values,'tree'),0)


class MetricTests(unittest.TestCase):
    def test_zero_reference_is_not_fake_relative_zero(self):
        self.assertIsNone(distance([1],[0])['relative_l2'])

    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):distance([float('nan')],[1])

    def test_shape_rejected(self):
        with self.assertRaises(ValueError):distance([1],[[1]])

    def test_quotient_error_decomposition(self):
        rng=np.random.default_rng(6);m=10**rng.uniform(-14,-2,99);q=rng.normal(size=(99,3))*m[:,None]
        r=m*(1+rng.uniform(-.01,.01,99));p=q+rng.normal(size=q.shape)*1e-8
        d=grid_diagnosis(m,q,r,p)
        self.assertLess(d['quotient_identity_residual']['max_abs'],2e-9)
        self.assertEqual(sum(row['nodes'] for row in d['mass_bins']),99)

    def test_preserve_official_cutoff(self):
        m=np.array([0,1e-16,1e-15,2e-15]);q=np.ones((4,3))*m[:,None]
        d=grid_diagnosis(m,q,m,q,[1,1,1])
        self.assertEqual(d['reference_active_nodes'],1)
        self.assertEqual(d['constant_velocity_residual']['max_abs'],0)

    def test_active_topology_changes_visible(self):
        d=grid_diagnosis([1e-14],[[1,0,0]],[0],[[0,0,0]])
        self.assertEqual(d['active_topology_changes'],1)

    def test_cancelling_mass_momentum_errors(self):
        d=grid_diagnosis([2],[[4,6,8]],[1],[[2,3,4]])
        self.assertEqual(d['velocity_fp64_quotient']['max_abs'],0)
        self.assertGreater(d['mass_bins'][-1]['mass_term_l2'],0)

    def test_first_phase_not_formal_acceptance(self):
        z=distance([0],[0]);small=distance([.1],[0]);large=distance([.2],[0])
        rows=[dict(phase='P2G',difference=small,self_control=large),dict(phase='G2P',difference=large,self_control=small)]
        d=first_observed_phase(rows)
        self.assertEqual(d['first_observed_bit_difference'],'P2G')
        self.assertEqual(d['first_observed_above_self_control'],'G2P')
        self.assertIsNone(first_observed_phase([dict(phase='P2G',difference=small)])['first_observed_above_self_control'])


class PreparationTests(unittest.TestCase):
    def test_global_precision_route_preserves_other_kernels(self):
        from trajectory_global import original_kernel_required
        n='grid_normalization_and_gravity'
        self.assertFalse(original_kernel_required(n,False,False))
        self.assertTrue(original_kernel_required(n,False,True))
        self.assertTrue(original_kernel_required(n,True,False))
        for name in ['g2p','compute_stress_from_F_trial','zero_grid']:
            self.assertTrue(original_kernel_required(name,False,False))
        from global_backend import source_text
        text=source_text(HERE/'p2g_diagnostic.cu')
        self.assertIn('double* gm,double* gv',text)
        self.assertIn('double(sums[c+1])',text)
        self.assertIn('double(1e-15f)',text)
    def test_archive_binding_and_redirect_guards(self):
        from verify_continuous_archive import validate,safe_redirect
        import json
        self.assertTrue(safe_redirect('https://release-assets.githubusercontent.com/a'))
        self.assertFalse(safe_redirect('https://github.com.evil.example/a'))
        self.assertFalse(safe_redirect('http://release-assets.githubusercontent.com/a'))
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            p=Path(d);manifest=json.dumps(dict(regular_files=1,source_bytes=3)).encode();(p/'MANIFEST.json').write_bytes(manifest)
            row=dict(name='payload.tar.gz.part001',bytes=3,sha256=hashlib.sha256(b'abc').hexdigest())
            parts=dict(manifest_sha256=hashlib.sha256(manifest).hexdigest(),parts=[row]);(p/'PARTS.json').write_text(json.dumps(parts))
            audit=dict(status='VERIFIED_LOCAL_ARCHIVE_ONLY',verification=dict(file_entries_verified=1,source_bytes_verified=3));(p/'CLOUD_ARCHIVE_AUDIT.json').write_text(json.dumps(audit))
            validate(p)
            parts['parts'].append(row);(p/'PARTS.json').write_text(json.dumps(parts))
            with self.assertRaises(ValueError):validate(p)
            parts['parts']=[row];parts['manifest_sha256']='0'*64;(p/'PARTS.json').write_text(json.dumps(parts))
            with self.assertRaises(ValueError):validate(p)
    def test_formal_noninferiority_gate_catches_internal_state_failure(self):
        from formal_followup import quality
        from verify_local import original_protocol
        protocol=original_protocol()
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d)
            sample=dict(particle_x=np.zeros((1,3)),particle_v=np.zeros((1,3)),particle_F=np.eye(3)[None],particle_F_trial=np.eye(3)[None],particle_mass=np.ones(1),particle_C=np.ones((1,3,3)),particle_stress=np.ones((1,3,3)),image=np.zeros((3,2,2)))
            for label in ['control_B0','quality_B0','quality_DIRECT','quality_MATCHED']:
                for i in range(5):
                    p=root/f'{label}_{i:02}';p.mkdir();np.savez(p/'initial.npz',particle_x=sample['particle_x'])
                    arrays={k:v.copy() for k,v in sample.items()}
                    if label=='quality_MATCHED':arrays['particle_stress']+=.002
                    for f in protocol['quality']['checkpoints']:np.savez(p/f'frame_{f:04}.npz',**arrays)
            result=quality(root,protocol,['DIRECT','MATCHED'])
            self.assertTrue(result['DIRECT']['all_engineering_gates'])
            self.assertTrue(result['MATCHED']['primary_pass'])
            self.assertFalse(result['MATCHED']['all_engineering_gates'])

    def test_formal_timing_uses_five_processes_and_rejects_missing_frames(self):
        from formal_followup import timing
        import json
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d)
            for name,ms in [('B0',100),('DIRECT',80)]:
                for i in range(5):
                    p=root/f'timing_{name}_{i:02}';p.mkdir()
                    (p/'result.json').write_text(json.dumps(dict(frames=[dict(warmup=j<5,host_frame_ms=ms) for j in range(25)])))
            result=timing(root,['DIRECT'])
            self.assertEqual(result['DIRECT']['paired_speedup']['median'],1.25)
            self.assertTrue(result['DIRECT']['paired_speedup']['speed_gate'])
            p=root/'timing_DIRECT_00/result.json';data=json.loads(p.read_text());data['frames'].pop();p.write_text(json.dumps(data))
            with self.assertRaises(RuntimeError):timing(root,['DIRECT'])
    def test_direct_scheduling_keeps_contribution_formula(self):
        from direct_backend import source_text
        source=Path(os.environ.get('P2G_FROZEN_CUDA',str(HERE.parent/'优化实现/p2g_cuda.cu')))
        for kind in ['unrolled256','loop256','loop128']:
            text=source_text(source,kind)
            self.assertEqual(text.count('<<<'),1)
            self.assertNotIn('scatter<true>',text)
            self.assertIn('a[r]=valid?a0*(vel[r]+affine)+dt*force:0.f;',text)
            self.assertIn('direct-only backend',text)
        self.assertIn('<<<(n+127)/128,128',source_text(source,'loop128'))
    def test_trajectory_initial_state_guard(self):
        from summarize_short import verify_initial
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            np.savez(a/'initial.npz',particle_x=np.zeros((2,3)))
            np.savez(b/'initial.npz',particle_x=np.zeros((2,3)))
            verify_initial(a,b)
            np.savez(a/'initial.npz',particle_x=np.ones((2,3)))
            with self.assertRaises(ValueError):verify_initial(a,b)
    def test_trace_identity_and_duplicate_guards(self):
        from compare_traces import load
        import json
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            root=Path(d);file=root/'one.npz';np.savez(file,particle_ids=np.array([0]),particle_v=np.zeros((1,3)))
            row=dict(substep=0,phase='g2p',file=file.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
            (root/'index.json').write_text(json.dumps(dict(records=[row])))
            self.assertIn((0,'g2p'),load(root))
            (root/'index.json').write_text(json.dumps(dict(records=[row,row])))
            with self.assertRaises(ValueError):load(root)
            (root/'index.json').write_text(json.dumps(dict(records=[row])))
            with file.open('ab') as out:out.write(b'corrupted')
            with self.assertRaises(ValueError):load(root)
    def test_contribution_capture_uses_frozen_arithmetic_without_atomics(self):
        from contribution_oracle import capture_source
        source=Path(os.environ.get('P2G_FROZEN_CUDA',str(HERE.parent/'优化实现/p2g_cuda.cu')))
        text=capture_source(source)
        self.assertNotIn('atomicAdd(',text)
        self.assertNotIn('__shfl',text)
        self.assertIn('a[r]=valid?a0*(vel[r]+affine)+dt*force:0.f;',text)
        self.assertEqual(text.count('PYBIND11_MODULE'),1)
    def test_solver_namespace_beats_same_named_flat_module(self):
        from solver_import import pin_solver_package
        previous=sys.modules.pop('mpm_solver_warp',None)
        try:
            with tempfile.TemporaryDirectory(dir=HERE) as d:
                root=Path(d);folder=root/'mpm_solver_warp';folder.mkdir()
                (folder/'mpm_solver_warp.py').write_text('value="wrong flat module"')
                (folder/'engine_utils.py').write_text('value=42')
                sys.path.insert(0,str(folder));sys.path.insert(0,str(root))
                try:
                    pin_solver_package(root)
                    module=importlib.import_module('mpm_solver_warp.engine_utils')
                    self.assertEqual(module.value,42)
                    other=root/'other';(other/'mpm_solver_warp').mkdir(parents=True)
                    with self.assertRaises(RuntimeError):pin_solver_package(other)
                finally:
                    sys.path.remove(str(root));sys.path.remove(str(folder))
                    sys.modules.pop('mpm_solver_warp.engine_utils',None)
                    sys.modules.pop('mpm_solver_warp',None)
        finally:
            if previous is not None:sys.modules['mpm_solver_warp']=previous
    def test_pinned_original_unchanged_and_generated(self):
        source=Path(os.environ.get('P2G_FROZEN_CUDA',str(HERE.parent/'优化实现/p2g_cuda.cu')));before=source.read_bytes()
        self.assertEqual(hashlib.sha256(before).hexdigest(),FROZEN_SHA)
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            dest=Path(d)/'diag.cu';digest=generate(source,dest)
            self.assertEqual(generate(source,dest),digest)
            text=dest.read_text(encoding='utf-8')
            self.assertIn('std::conditional<ACC==1,double,float>',text)
            self.assertEqual(text.count('<<<'),12)
            self.assertNotIn('elsescatter',text)
            self.assertIn('if(n==0)return;',text)
            dest.write_text('different',encoding='utf-8')
            with self.assertRaises(ValueError):generate(source,dest)
        self.assertEqual(source.read_bytes(),before)

    def test_wrong_original_rejected(self):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            source=Path(d)/'x.cu';source.write_text('wrong')
            with self.assertRaises(ValueError):generate(source,Path(d)/'out.cu')

    def test_all_python_parses(self):
        for p in HERE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'),feature_version=(3,9))


if __name__=='__main__':unittest.main(verbosity=2)
