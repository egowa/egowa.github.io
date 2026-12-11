# room.blend 을 열어 정적 물체를 구역별 묶음으로 합치고, Cycles로 빛(반사 포함)을 라이트맵에 구운 뒤 glTF로 내보낸다.
# 실행: blender -b --python bake.py -- [--samples 256] [--only desk] [--noexport 1] [--scale 1]
#  - 카메라 자리가 고정이라(고개만 돌린다) 반사광도 카메라 자리에서 본 대로 굽는다 (view_from = ACTIVE_CAMERA).
#  - 라이트맵 해상도는 카메라에서 보이는 만큼 나눠 준다: 가까운 면은 크게, 먼 면은 작게, 등진 면은 아주 작게.
#  - 카메라 쪽을 한 번도 향하지 않는 면은 내보내기 전에 지운다 (파일 크기와 라이트맵 낭비 줄이기).
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, bmesh, json, time, math, os
from mathutils import Vector
A = dict(samples='256', only='', out=HERE + 'out/bake', noexport='', scale='1', device='', view='camera')
for i, a in enumerate(_sys.argv):
    if a.startswith('--') and len(a) > 2 and i + 1 < len(_sys.argv): A[a[2:]] = _sys.argv[i + 1]
os.makedirs(A['out'], exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=HERE + 'out/room.blend')
S = bpy.context.scene
if HERE not in _sys.path: _sys.path.insert(0, HERE)
from lib import use_gpu

EXCLUDE = {'glass_l', 'glass_r', 'city', 'mon_main_screen', 'mon_side_screen', 'cam'}
# 묶음 이름 → 이름 접두사. 위에서부터 먼저 맞는 묶음으로 간다.
GROUPS = [
    ('n1', ('n1_', 'books_n1', 'brass_rail', 'rail_bracket', 'ladder_', 'lights_n1', 'pothos_n1')),
    ('nook', ('nook_', 'books_nook', 'corbel_', 'wallframe', 'note_', 'lights_nook', 'pothos_nook')),
    ('e1', ('e1_', 'books_e1', 'lights_e1', 'pothos_e1', 'flamp_', 'stable_', 'globe')),
    ('s1w', ('s1_', 'books_s1', 'w2_', 'books_w2', 'door_')),
    ('ceiling', ('ceiling', 'beam_', 'coffer_', 'crown_')),
    ('floor', ('floor', 'rug', 'chair_', 'pc_')),
    ('shell', ('wall_', 'wain_', 'base_', 'rail_', 'stile_', 'railp_', 'win_', 'sash_', 'muntin_', 'sconce_', 'rack_')),
    ('desk', ('desk_', 'mon_', 'riser', 'deskmat', 'kb_', 'mouse', 'notebook', 'pen', 'lamp_', 'mug', 'coaster', 'laptop_', 'sticky', 'books_desk', 'snake_')),
]
NAMES = [g for g, _ in GROUPS]
SIZE = {'desk': 4096, 'n1': 4096, 'nook': 4096, 'e1': 4096, 's1w': 4096, 'ceiling': 1024}
# 글자·그림이 있는 작은 판은 라이트맵을 더 준다 (재질 이름 접두사 → 배율)
BOOST = {'note': 3., 'print': 2.5, 'screen_right': 2.5, 'laptop_screen': 2., 'rack_unit': 1.6, 'keycap': 1.4}
def group_of(n):
    if n in EXCLUDE: return None
    for g, pre in GROUPS:
        if n.startswith(pre): return g
    print('묶음 없음 → desk:', n); return 'desk'

# 카메라 자리와, 모니터로 다가갈 때 지나는 자리들 (보이는 면 판단용)
EYE = Vector(S['eye'])
scr = bpy.data.objects['mon_main_screen']
mc = scr.matrix_world @ (sum((v.co for v in scr.data.vertices), Vector()) / len(scr.data.vertices))
mn = (scr.matrix_world.to_3x3() @ scr.data.polygons[0].normal).normalized()
if mn.dot(EYE - mc) < 0: mn = -mn
VIEWS = [EYE] + [mc + mn * d for d in (.3, .55, .9, 1.4)]

# 부모를 풀고 묶음별로 합친다
for o in S.objects:
    if o.parent:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
groups = {g: [] for g in NAMES}
for o in list(S.objects):
    if o.type not in ('MESH', 'CURVE'): continue
    g = group_of(o.name)
    if g: groups[g].append(o)
merged = {}
for g, objs in groups.items():
    if not objs: continue
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = 'baked_' + g
    merged[g] = ob

def visibility(ob):
    """면마다 (보이는 무게, 아무 자리에서도 등지는지). 무게는 가장 가까운 시점 거리의 역수."""
    me = ob.data; mw = ob.matrix_world; nm = mw.to_3x3()
    out = []
    for p in me.polygons:
        c = mw @ p.center; n = (nm @ p.normal).normalized()
        front = [v for v in VIEWS if n.dot(v - c) > 1e-4]
        if not front: out.append((.04, True)); continue
        d = min((v - c).length for v in front)
        facing = max(n.dot((v - c).normalized()) for v in front)
        w = 1 / max(d, .45) * (.35 + .65 * max(facing, 0) ** .5)
        out.append((w, False))
    return out

def lightmap_uv(ob):
    me = ob.data
    uv = me.uv_layers.new(name='bake'); me.uv_layers.active = uv
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=.002, area_weight=0., scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    # 섬마다 보이는 무게에 맞춰 크기를 바꾼다 (면적 비율 = 무게², 즉 한 변은 무게에 비례)
    vis = visibility(ob)
    boost = [next((v for k, v in BOOST.items() if m and m.name.startswith(k)), 1.) for m in (s.material for s in ob.material_slots)]
    vis = [(w * boost[p.material_index] if not back else w, back) for (w, back), p in zip(vis, me.polygons)]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    lay = bm.loops.layers.uv['bake']
    parent = list(range(len(bm.faces)))
    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for e in bm.edges:
        lf = e.link_faces
        if len(lf) != 2: continue
        a, b = lf
        def uvs(f):
            return {l.vert.index: l[lay].uv.copy() for l in f.loops if l.vert in e.verts}
        ua, ub = uvs(a), uvs(b)
        if all((ua[k] - ub[k]).length < 1e-6 for k in ua): parent[find(a.index)] = find(b.index)
    islands = {}
    for f in bm.faces: islands.setdefault(find(f.index), []).append(f)
    for faces in islands.values():
        area = sum(f.calc_area() for f in faces) or 1
        w = sum(vis[f.index][0] * f.calc_area() for f in faces) / area
        loops = [l for f in faces for l in f.loops]
        cen = sum((l[lay].uv for l in loops), Vector((0, 0))) / len(loops)
        for l in loops: l[lay].uv = cen + (l[lay].uv - cen) * w
    bm.to_mesh(me); bm.free()
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    try: bpy.ops.uv.pack_islands(rotate=True, margin=.0015, scale=True, shape_method='AABB')
    except TypeError: bpy.ops.uv.pack_islands(rotate=True, margin=.0015)
    bpy.ops.object.mode_set(mode='OBJECT')
    return vis

VIS = {}
for g, ob in merged.items():
    t = time.time(); VIS[g] = lightmap_uv(ob)
    print(g, len(ob.data.polygons), 'faces', round(time.time() - t, 1), 's', flush=True)

# 굽기: 직접광 + 간접광 + 반사(카메라 자리에서) + 발광
print('device', use_gpu(S) if A['device'] != 'CPU' else 'CPU')
if A['device'] == 'CPU': S.cycles.device = 'CPU'
if A['device'] == 'CUDA':
    cp = bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type = 'CUDA'; cp.refresh_devices()
    for d in cp.devices: d.use = d.type == 'CUDA'
S.cycles.samples = int(A['samples']); S.cycles.use_denoising = False
S.cycles.use_auto_tile = False   # 타일로 나누면 임시 폴더에 큰 EXR을 쓴다 (디스크를 많이 먹는다)
S.render.bake.use_pass_direct = True; S.render.bake.use_pass_indirect = True
S.render.bake.margin = 8; S.render.bake.margin_type = 'EXTEND'
try: S.render.bake.view_from = 'ACTIVE_CAMERA' if A['view'] == 'camera' else 'ABOVE_SURFACE'
except Exception as e: print('view_from', e)
S.camera.location = EYE
for g, ob in merged.items():
    if A['only'] and g != A['only']: continue
    size = int(SIZE.get(g, 2048) * float(A['scale']))
    img = bpy.data.images.new('bake_' + g, size, size, float_buffer=True)
    for slot in ob.material_slots:
        m = slot.material
        if not m: continue
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; n.name = '__bake'
        uvn = m.node_tree.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'bake'; uvn.name = '__bake_uv'; m.node_tree.links.new(uvn.outputs[0], n.inputs[0])
        for x in m.node_tree.nodes: x.select = False
        n.select = True; m.node_tree.nodes.active = n
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    t = time.time()
    bpy.ops.object.bake(type='COMBINED', pass_filter={'DIRECT', 'INDIRECT', 'DIFFUSE', 'GLOSSY', 'TRANSMISSION', 'EMIT'}, use_clear=True, margin=8, uv_layer='bake')
    print('baked', g, size, round(time.time() - t, 1), 's', flush=True)
    img.filepath_raw = f"{A['out']}/bake_{g}.exr"; img.file_format = 'OPEN_EXR'; img.save()
    bpy.data.images.remove(img)
    # 바로 노이즈를 지우고 PNG로 (EXR은 커서 하나씩만 남긴다)
    import subprocess
    subprocess.run([bpy.app.binary_path, '-b', '--factory-startup', '--python', HERE + 'denoise.py', '--', f"{A['out']}/bake_{g}.exr", f"{A['out']}/bake_{g}.png", str(S.view_settings.exposure)], capture_output=True)
    if os.path.exists(f"{A['out']}/bake_{g}.png") and not A.get('keepexr'): os.remove(f"{A['out']}/bake_{g}.exr")
    print('denoised', g, flush=True)
    for slot in ob.material_slots:
        m = slot.material
        if m:
            for k in ('__bake', '__bake_uv'):
                if k in m.node_tree.nodes: m.node_tree.nodes.remove(m.node_tree.nodes[k])

if not A['noexport']:
    bpy.ops.wm.save_as_mainfile(filepath=HERE + 'out/baked.blend')
    # 어느 자리에서도 등진 면은 지우고, 형태와 라이트맵 UV만 GLB로
    bpy.ops.object.select_all(action='DESELECT')
    for g, ob in merged.items():
        me = ob.data
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
        dead = [bm.faces[i] for i, (_, back) in enumerate(VIS[g]) if back]
        bmesh.ops.delete(bm, geom=dead, context='FACES_ONLY')
        bm.to_mesh(me); bm.free()
        for l in [l for l in me.uv_layers if l.name != 'bake']: me.uv_layers.remove(l)
        for a in [a.name for a in me.attributes if a.name in ('colour', 'rnd') or a.name.startswith('sharp')]:
            try: me.attributes.remove(me.attributes[a])
            except Exception: pass
        print(g, 'faces kept', len(me.polygons), 'removed', len(dead))
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=A['out'] + '/room.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_apply=True, export_materials='NONE', export_normals=False, export_texcoords=True)
    json.dump({'groups': list(merged)}, open(A['out'] + '/groups.json', 'w'))
print('done', flush=True)
