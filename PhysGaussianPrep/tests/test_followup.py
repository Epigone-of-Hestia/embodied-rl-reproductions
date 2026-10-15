"""CPU checks for the follow-up execution adapters; no GPU imports."""
import ast
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'src')]
from followup_entry import safe_code
from benchmark_transform import MAIN_SHA256
from followup_scaling import install_scaling


class FollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        candidates=[ROOT.parent/'gs_simulation_reference.py',ROOT/'runtime/PhysGaussian/gs_simulation.py',ROOT/'runtime/upstream-reference/gs_simulation.py']
        source=next((file for file in candidates if file.exists()),None)
        if source is None:
            raise FileNotFoundError('Run scripts/audit_upstream.py for the pinned small CPU reference; no model or GPU packages needed.')
        cls.raw=source.read_bytes()

    def test_pinned_source(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(),MAIN_SHA256)

    def test_both_safe_paths_compile(self):
        for minimal in [False,True]:
            code,metadata=safe_code(self.raw,minimal)
            self.assertEqual(metadata['added_cross_stream_dependencies'],['mpm_to_export','exports_to_torch','frame_end'])
            self.assertIsNotNone(code)

    def test_minimal_removes_stage_contexts_only(self):
        import pipeline_transform as pt
        old=getattr(pt,'compile',None)
        trees=[]
        pt.compile=lambda tree,*a: trees.append(tree) or tree
        try:
            pt.transform_pipeline(self.raw,True)
        finally:
            if old is None: del pt.compile
            else: pt.compile=old
        tree=trees[0]
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call)]
        self.assertEqual(sum(isinstance(n.func,ast.Name) and n.func.id=='__budget_sync' for n in calls),3)
        self.assertEqual(sum(isinstance(n.func,ast.Name) and n.func.id=='__budget_frame_begin' for n in calls),1)
        self.assertEqual(sum(isinstance(n.func,ast.Name) and n.func.id=='__budget_frame_end' for n in calls),1)

    def test_scaling_checked_anchors(self):
        args=SimpleNamespace(particle_fraction=.25,resolution=400)
        env={};report={}
        self.assertIsNotNone(install_scaling(None,self.raw,args,env,report))
        self.assertEqual(set(env),{'__scale_subset','__scale_camera'})

    def test_camera_keeps_fov_and_pose(self):
        args=SimpleNamespace(particle_fraction=1,resolution=1200)
        env={};report={}
        install_scaling(None,self.raw,args,env,report)
        cam=SimpleNamespace(image_width=800,image_height=800,FoVx=1.0,FoVy=1.0,R='pose',T='translation')
        changed=env['__scale_camera'](cam)
        self.assertEqual((changed.R,changed.T,changed.FoVx),('pose','translation',1.0))
        self.assertEqual(changed.image_width,1200)
        self.assertAlmostEqual(report['camera_scaling']['new_fxy'][0]/report['camera_scaling']['original_fxy'][0],1.5)

    def test_source_hash_guard(self):
        with self.assertRaises(ValueError): safe_code(self.raw+b'\n')


if __name__=='__main__':
    unittest.main()
