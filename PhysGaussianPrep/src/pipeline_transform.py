"""Partition the pinned forward pipeline, preserving every computational statement."""
import ast
import hashlib
from benchmark_transform import MAIN_SHA256, target_name

FRAME_PHASES = ['camera', 'mpm', 'simulation_output', 'mpm_dependency_wait',
                'derived_state_export', 'derived_dependency_wait', 'geometry_transform',
                'sh_colors', 'rasterizer', 'image_d2h', 'image_cpu_format', 'png_write', 'frame_drain']


def scope(name, statements):
    node = ast.parse("with __budget_scope('" + name + "'):\n    pass").body[0]
    node.body = statements or [ast.Pass()]
    return node


def find_one(items, predicate, label):
    indices = [i for i, n in enumerate(items) if predicate(n)]
    if len(indices) != 1:
        raise ValueError('Expected one anchor: ' + label)
    return indices[0]


def call_name(node):
    value = node.value if isinstance(node, (ast.Assign, ast.Expr)) else None
    return ast.unparse(value.func) if isinstance(value, ast.Call) else None


def transform_pipeline(raw, include_io, enforce_hash=True):
    if enforce_hash and hashlib.sha256(raw).hexdigest() != MAIN_SHA256:
        raise ValueError('Pinned main SHA256 mismatch')
    tree = ast.parse(raw)
    main_index = find_one(tree.body, lambda n: isinstance(n, ast.If) and ast.unparse(n.test) == "__name__ == '__main__'", 'main')
    framework_index = find_one(tree.body, lambda n: call_name(n) == 'wp.init', 'wp.init')
    ti_index = find_one(tree.body, lambda n: call_name(n) == 'ti.init', 'ti.init')
    if not framework_index < ti_index < main_index:
        raise ValueError('Unexpected module initialization order')
    body = tree.body[main_index].body
    loop_index = find_one(body, lambda n: isinstance(n, ast.For) and ast.unparse(n.iter) == 'tqdm(range(frame_num))', 'frame loop')
    loop = body[loop_index]
    anchors = [(0, 'startup.cli_output_setup'),
               (find_one(body, lambda n: call_name(n) == 'decode_param_json', 'config'), 'startup.config_decode'),
               (find_one(body, lambda n: target_name(n) == 'model_path', 'model path'), 'startup.model_load'),
               (find_one(body, lambda n: target_name(n) == 'params', 'preprocess'), 'startup.gaussian_preprocess'),
               (find_one(body, lambda n: target_name(n) == 'gs_num', 'fill'), 'startup.particle_fill'),
               (find_one(body, lambda n: target_name(n) == 'mpm_init_vol', 'volume'), 'startup.particle_volume_cov'),
               (find_one(body, lambda n: target_name(n) == 'mpm_solver', 'solver'), 'startup.solver_material_bc'),
               (find_one(body, lambda n: target_name(n) == 'mpm_space_viewpoint_center', 'camera'), 'startup.camera_basis'),
               (find_one(body, lambda n: target_name(n) == 'substep_dt', 'time'), 'startup.frame_setup')]
    if [i for i, _ in anchors] != sorted(set(i for i, _ in anchors)) or anchors[-1][0] >= loop_index:
        raise ValueError('Unexpected startup partition')
    camera_end = find_one(loop.body, lambda n: isinstance(n, ast.For) and ast.unparse(n.target) == 'step', 'substep loop')
    if camera_end != 2 or [target_name(n) for n in loop.body[:2]] != ['current_camera', 'rasterize']:
        raise ValueError('Unexpected camera/MPM ordering')
    render_i = find_one(loop.body, lambda n: isinstance(n, ast.If) and ast.unparse(n.test) == 'args.render_img', 'render')
    if render_i != 4 or not isinstance(loop.body[3], ast.If):
        raise ValueError('Unexpected frame output ordering')
    render = loop.body[render_i]
    rot_i = find_one(render.body, lambda n: call_name(n) == 'mpm_solver.export_particle_R_to_torch', 'rotation export')
    sh_i = find_one(render.body, lambda n: target_name(n) == 'colors_precomp', 'SH')
    rast_i = find_one(render.body, lambda n: call_name(n) == 'rasterize', 'rasterizer')
    cpu_indices = [i for i, n in enumerate(render.body) if target_name(n) == 'cv2_img']
    if rot_i != 2 or rast_i != sh_i + 1 or cpu_indices != [rast_i + 1, rast_i + 2] or call_name(render.body[-1]) != 'cv2.imwrite':
        raise ValueError('Unexpected render partition')
    io_i = cpu_indices[0]
    render.body = [scope('mpm_dependency_wait', ast.parse("__budget_sync('mpm_to_export')").body),
                   scope('derived_state_export', render.body[:rot_i + 1]),
                   scope('derived_dependency_wait', ast.parse("__budget_sync('exports_to_torch')").body),
                   scope('geometry_transform', render.body[rot_i + 1:sh_i]),
                   scope('sh_colors', render.body[sh_i:rast_i]),
                   scope('rasterizer', render.body[rast_i:io_i])] + (
                       [scope('image_d2h', render.body[io_i:io_i + 1]),
                        scope('image_cpu_format', render.body[io_i + 1:-1]),
                        scope('png_write', render.body[-1:])] if include_io else [])
    loop.body = ast.parse('__budget_frame_begin(frame, locals())').body + [
        scope('camera', loop.body[:2]), scope('mpm', [loop.body[2]]),
        scope('simulation_output', [loop.body[3]]), render,
        scope('frame_drain', ast.parse("__budget_sync('frame_end')").body)] + ast.parse('__budget_frame_end(frame, locals())').body
    loop.iter = ast.parse('range(frame_num)', mode='eval').body
    preloop = []
    for j, (start, name) in enumerate(anchors):
        end = anchors[j + 1][0] if j + 1 < len(anchors) else loop_index
        preloop.append(scope(name, body[start:end]))
    tree.body[main_index].body = preloop + [loop] + [scope('shutdown.video', body[loop_index + 1:])]
    tree.body = [scope('startup.upstream_imports', tree.body[:framework_index]),
                 scope('startup.framework_init', tree.body[framework_index:ti_index + 1]),
                 scope('startup.definitions', tree.body[ti_index + 1:main_index]), tree.body[main_index]]
    ast.fix_missing_locations(tree)
    return compile(tree, 'gs_simulation.py', 'exec'), {'source_sha256': hashlib.sha256(raw).hexdigest(),
        'startup_phases': ['startup.upstream_imports', 'startup.framework_init', 'startup.definitions'] + [n for _, n in anchors],
        'frame_phases': FRAME_PHASES, 'include_io': include_io,
        'added_cross_stream_dependencies': ['mpm_to_export', 'exports_to_torch', 'frame_end'],
        'removed': ['PNG/CPU tail'] if not include_io else [], 'source_files_modified': False}
