"""Guarded instrumentation of pinned upstream AST; never edits upstream files."""
import ast
import hashlib

MAIN_SHA256 = '7c4651e66b6f5162b51a243f00e7b13f53152048ebddf1d193b311bbb091f7e8'


def target_name(node):
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        return node.targets[0].id
    return None


def transform(raw, mode, enforce_hash=True):
    if enforce_hash and hashlib.sha256(raw).hexdigest() != MAIN_SHA256:
        raise ValueError('Pinned gs_simulation.py SHA256 mismatch')
    if mode not in {'mpm', 'combined', 'with-io', 'fixed-render'}:
        raise ValueError('Unknown benchmark mode')
    tree = ast.parse(raw)
    loops = [n for n in ast.walk(tree) if isinstance(n, ast.For)
             and ast.unparse(n.target) == 'frame' and ast.unparse(n.iter) == 'tqdm(range(frame_num))']
    if len(loops) != 1:
        raise ValueError('Expected exactly one official frame loop')
    loop = loops[0]
    renders = [n for n in loop.body if isinstance(n, ast.If) and ast.unparse(n.test) == 'args.render_img']
    if len(renders) != 1:
        raise ValueError('Expected exactly one render block')
    render = renders[0]
    io = [i for i, n in enumerate(render.body) if target_name(n) == 'cv2_img']
    if len(io) != 2 or io[1] != io[0] + 1:
        raise ValueError('Expected original cv2 image conversion anchors')
    last = render.body[-1]
    if not isinstance(last, ast.Expr) or not isinstance(last.value, ast.Call) or ast.unparse(last.value.func) != 'cv2.imwrite':
        raise ValueError('Expected final PNG write')
    raster_calls = [n for n in ast.walk(render) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'rasterize']
    if len(raster_calls) != 1:
        raise ValueError('Expected one rasterizer call')
    report = {'mode': mode, 'removed_png_cpu_tail': False, 'removed_frame_camera': False,
              'injected_frame_boundary_sync': True, 'injected_mpm_to_torch_fence': mode != 'mpm',
              'injected_derived_state_to_torch_fence': mode != 'mpm'}
    if mode == 'mpm':
        cameras = [n for n in loop.body if target_name(n) in {'current_camera', 'rasterize'}]
        if len(cameras) != 2:
            raise ValueError('Expected two frame camera assignments')
        loop.body = [n for n in loop.body if n is not render and n not in cameras]
        report['removed_frame_camera'] = True
    else:
        if mode != 'with-io':
            render.body = render.body[:io[0]]
            report['removed_png_cpu_tail'] = True
        derived = [i for i, n in enumerate(render.body) if target_name(n) == 'rot'
                   and isinstance(n.value, ast.Call) and ast.unparse(n.value.func) == 'mpm_solver.export_particle_R_to_torch']
        if len(derived) != 1:
            raise ValueError('Expected one derived rotation export before Torch use')
        # cov/R exports launch additional Warp kernels after the first MPM fence.
        # wp.to_torch shares memory but does NOT insert cross-stream dependencies.
        render.body[derived[0] + 1:derived[0] + 1] = ast.parse('__bench_mpm_ready()').body
        render.body[:0] = ast.parse('__bench_mpm_ready()').body
    loop.body[:0] = ast.parse('__bench_begin(frame, locals())').body
    loop.body += ast.parse('__bench_end(frame, locals())').body
    # tqdm updates are outside the measured body, but disable them for consistent host load.
    loop.iter = ast.parse('range(frame_num)', mode='eval').body
    ast.fix_missing_locations(tree)
    return compile(tree, 'gs_simulation.py', 'exec'), report
