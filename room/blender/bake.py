# room.blend 을 열어 정적 물체를 여섯 묶음(벽·창, 바닥·천장, 책상, 랙, 방 뒤쪽 가구, 침대)으로 합치고, Cycles로 조명을 라이트맵에 구운 뒤 glTF로 내보낸다.
# 실행: python bake.py [--size 2048] [--samples 256] [--only desk] [--noexport]
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, sys, json, time, math, os
A = dict(size='2048', samples='256', only='', out=HERE + 'out/bake', noexport='')
for i, a in enumerate(sys.argv):
    if a.startswith('--'): A[a[2:]] = sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith('--') else '1'
os.makedirs(A['out'], exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=HERE + 'out/room.blend')
S = bpy.context.scene

EXCLUDE = {'glass_l', 'glass_r', 'city', 'mon_main_screen', 'mon_side_screen', 'cam'}
def group_of(n):
    if n in EXCLUDE: return None
    # 고개를 돌리면 보이는 것들. 침대 쪽은 가까이 크게 보이므로 따로 한 장을 준다
    if n.startswith(('f_bed', 'f_mattress', 'f_duvet', 'f_pillow', 'f_headboard', 'f_rug', 'f_nightstand', 'f_ns_', 'f_nlamp')): return 'bed'
    if n.startswith('f_'): return 'furn'
    if n.startswith(('floor', 'ceiling', 'base_')): return 'floor'
    if n.startswith(('floor', 'ceiling', 'wall_', 'base_', 'sill', 'mullion', 'rail0', 'rail1', 'rail2', 'rail.', 'curtain', 'railing', 'rail_bar', 'frame', 'shelf')) or n.startswith('rail'):
        return 'shell'
    if n.startswith(('rack_', 'caster', 'patch_panel', 'switch', 'minipc', 'nas', 'patch_cable', 'plug_', 'powerstrip', 'power', 'router')):
        return 'rack'
    return 'desk'

# 카메라·화면·포트 위치는 meta.py 가 room.blend 에서 따로 뽑는다

# 부모 관계를 풀고 묶음별로 합친다 (모디파이어와 커브는 메시로 굳힌다)
bpy.ops.object.select_all(action='DESELECT')
for o in S.objects:
    if o.parent:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
groups = {'shell': [], 'floor': [], 'desk': [], 'rack': [], 'furn': [], 'bed': []}
for o in list(S.objects):
    if o.type not in ('MESH', 'CURVE'): continue
    g = group_of(o.name)
    if g: groups[g].append(o)
merged = {}
for g, objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = 'baked_' + g
    me = ob.data
    # 라이트맵용 UV
    uv = me.uv_layers.new(name='bake'); me.uv_layers.active = uv
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.004, area_weight=.6, scale_to_bounds=True)
    bpy.ops.uv.pack_islands(margin=.004, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    merged[g] = ob
    print(g, len(me.polygons), 'faces', len(objs), 'objects', flush=True)

# 굽기
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'
S.cycles.samples = int(A['samples']); S.cycles.use_denoising = False
S.render.bake.use_pass_direct = True; S.render.bake.use_pass_indirect = True
S.render.bake.margin = 6; S.render.bake.margin_type = 'EXTEND'
SIZE = {g: int(A['size']) for g in merged}
for g, ob in merged.items():
    if A['only'] and g != A['only']: continue
    img = bpy.data.images.new('bake_' + g, SIZE[g], SIZE[g], float_buffer=True)
    for slot in ob.material_slots:
        m = slot.material
        if not m or not m.use_nodes: continue
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; n.name = '__bake'
        for x in m.node_tree.nodes: x.select = False
        n.select = True; m.node_tree.nodes.active = n
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    t = time.time()
    bpy.ops.object.bake(type='COMBINED', pass_filter={'DIRECT', 'INDIRECT', 'DIFFUSE', 'TRANSMISSION', 'EMIT'}, use_clear=True, margin=6)
    print('baked', g, round(time.time() - t, 1), 's', flush=True)
    img.filepath_raw = f"{A['out']}/bake_{g}.exr"; img.file_format = 'OPEN_EXR'; img.save()
    for slot in ob.material_slots:
        m = slot.material
        if m and '__bake' in m.node_tree.nodes: m.node_tree.nodes.remove(m.node_tree.nodes['__bake'])

if not A['noexport']:
    bpy.ops.wm.save_as_mainfile(filepath=HERE + 'out/baked.blend')
    # 형태만 GLB로 (재질은 웹에서 구운 텍스처로 입힌다)
    bpy.ops.object.select_all(action='DESELECT')
    for g, ob in merged.items():
        me = ob.data
        for l in [l for l in me.uv_layers if l.name != 'bake']: me.uv_layers.remove(l)
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=A['out'] + '/room.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=True, export_materials='NONE', export_normals=True, export_texcoords=True)
    import subprocess
    for g in merged:
        if A['only'] and g != A['only']: continue
        subprocess.run([sys.executable, HERE + 'denoise.py', f"{A['out']}/bake_{g}.exr", f"{A['out']}/bake_{g}.png", '0.3'], capture_output=True)
print('done', flush=True)
