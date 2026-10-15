"""Explicit single-factor adapters; not equal-physics optimizations."""
import ast
import hashlib
import math


def install_scaling(code, raw, args, env, report):
    # Reuse verified AST partition, then add one checked startup hook and camera hook.
    import pipeline_transform as pt
    saved = getattr(pt, 'compile', None)
    pt.compile = lambda tree, *a: tree
    try:
        tree, _ = pt.transform_pipeline(raw, True)
    finally:
        if saved is None:
            del pt.compile
        else:
            pt.compile = saved
    hits = {'subset':0,'camera':0}
    class Adapt(ast.NodeTransformer):
        def visit_Assign(self, node):
            if len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
                name=node.targets[0].id
                if name=='gs_num' and ast.unparse(node.value)=='transformed_pos.shape[0]':
                    # This first gs_num is immediately after full-scene geometric
                    # normalization and covariance transforms, before volume init.
                    hits['subset']+=1
                    return ast.parse('transformed_pos, init_cov, init_opacity, init_shs, init_screen_points = __scale_subset(transformed_pos, init_cov, init_opacity, init_shs, init_screen_points)\ngs_num = transformed_pos.shape[0]').body
                if name=='current_camera':
                    hits['camera']+=1
                    node.value=ast.Call(func=ast.Name(id='__scale_camera',ctx=ast.Load()),args=[node.value],keywords=[])
            return node
    tree=Adapt().visit(tree)
    if hits!={'subset':1,'camera':1}:
        raise RuntimeError('Scaling AST anchor mismatch '+repr(hits))
    def subset(pos,cov,opacity,shs,screen):
        import numpy as np
        import torch
        count=pos.shape[0]
        chosen=max(1,int(count*args.particle_fraction))
        indices=np.linspace(0,count-1,chosen,dtype=np.int64)
        index=torch.from_numpy(indices).to(pos.device)
        report['particle_selection']={'strategy':'sorted evenly spaced original indices; full-scene transform retained; volume/mass recomputed by official initialization',
            'before':count,'after':chosen,'fraction':args.particle_fraction,'sha256':hashlib.sha256(indices.tobytes()).hexdigest()}
        return tuple(v[index] for v in [pos,cov,opacity,shs,screen])
    def camera(cam):
        old_w,old_h=cam.image_width,cam.image_height
        old_fx=old_w/(2*math.tan(cam.FoVx/2));old_fy=old_h/(2*math.tan(cam.FoVy/2))
        cam.image_width=cam.image_height=args.resolution
        report.setdefault('camera_scaling',{'original_wh':[old_w,old_h],'new_wh':[args.resolution,args.resolution],
            'FoVxy':[cam.FoVx,cam.FoVy],'original_fxy':[old_fx,old_fy],
            'new_fxy':[args.resolution/(2*math.tan(cam.FoVx/2)),args.resolution/(2*math.tan(cam.FoVy/2))],
            'policy':'Same camera pose/FOV/projection; change raster dimensions, effective focal pixels scale. Physical simulation unchanged.'})
        return cam
    env['__scale_subset']=subset
    env['__scale_camera']=camera
    ast.fix_missing_locations(tree)
    return compile(tree,'gs_simulation.py','exec')
