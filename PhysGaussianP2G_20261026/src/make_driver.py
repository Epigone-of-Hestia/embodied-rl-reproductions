"""Adapt the archived, tested trajectory driver; official simulation untouched."""
from pathlib import Path
import ast,hashlib,json,sys
root=Path(sys.argv[1]);project=root/'project/PhysGaussianPrep'
source=project/'scripts/followup_entry_3080ti.py';text=source.read_text()
def replace_once(old,new):
    global text
    if text.count(old)!=1:raise RuntimeError('driver structure changed: '+old[:60])
    text=text.replace(old,new)
replace_once("    p.add_argument('--snapshots', default='')", "    p.add_argument('--optimization',choices=['B0','S1','C0','G1','G2'],default='B0')\n    p.add_argument('--group-size',type=int,default=8)\n    p.add_argument('--fixed-camera',action='store_true')\n    p.add_argument('--snapshots', default='')")
replace_once('        wp.init()', '''        wp.init()
        optimizer=None''')
replace_once('        def begin(frame, env):', '        def begin(frame, env):\n            nonlocal optimizer')
replace_once("                solver = env['mpm_solver']", '''                solver = env['mpm_solver']
                if a.optimization!='B0':
                    sys.path.insert(0,str(ROOT.parents[1]/'optimization'))
                    from p2g_optimization import Optimization
                    optimizer=Optimization(a.source,a.optimization,group_size=a.group_size)
                    optimizer.install()
                if a.fixed_camera:
                    original_camera=env['get_camera_view']
                    def fixed_camera(*args,**kwargs):
                        kwargs['move_camera']=False
                        return original_camera(*args,**kwargs)
                    env['get_camera_view']=fixed_camera''')
replace_once("            report['frames'].append(row)", "            report['frames'].append(row)\n            if optimizer is not None:optimizer.check()")
replace_once('    recorder = Recorder()', "    report['optimization']={'variant':a.optimization,'group_size':a.group_size,'fixed_camera':a.fixed_camera,'mass_reduction':'direct FP32 atomic; grouped momentum only'}\n    recorder = Recorder()")
ast.parse(text);dest=project/'scripts/optimization_entry.py';dest.write_text(text)
(root/'optimization/driver_identity.json').write_text(json.dumps({'base':hashlib.sha256(source.read_bytes()).hexdigest(),'adapted':hashlib.sha256(dest.read_bytes()).hexdigest(),'official_simulation_modified':False},indent=2))
print('OPTIMIZATION_DRIVER_PREPARED')
