# room.blend 을 열어 정적 물체를 구역별 묶음으로 합치고, Cycles로 빛(반사 포함)을 라이트맵에 구운 뒤 glTF로 내보낸다.
# 실행: blender -b --python bake.py -- [--samples 256] [--only desk] [--noexport 1] [--scale 1]
#  - --only a,b 로 일부 묶음만 다시 구우면 나머지 묶음은 지난번 UV(out/bake/uvl_*.npz)를 그대로 쓴다.
#  - 반사광은 처음 보는 자리(home 카메라)에서 본 대로 굽는다 (view_from = ACTIVE_CAMERA). 웹에서는 그 둘레를 조금만 돌려 본다.
#  - 라이트맵 해상도는 바깥에서 보이는 면에 고르게 주고, 모니터 둘레(다가가면 크게 보이는 곳)에 더 준다.
#  - 돌려 볼 수 있는 범위와 모니터 앞 어느 자리에서도 등지는 면은 내보내기 전에 지운다 (파일 크기와 라이트맵 낭비 줄이기).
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

EXCLUDE = {'mon_main_screen', 'mon_side_screen', 'cam'}
# 묶음 이름 → 이름 접두사. 위에서부터 먼저 맞는 묶음으로 간다.
GROUPS = [
    ('table', ('table_',)),
    ('shell', ('shell_',)),
    ('floor', ('floor_', 'rug')),
    ('chair', ('chair_',)),      # 모니터로 다가갈 때 웹에서 따로 흐리게 지우려고 혼자 둔다
    ('wall', ('ns_', 'ws_', 'peg_', 'wb_', 'note_wall', 'note_peg', 'poster_')),
    ('stuff', ('bc_', 'rack_', 'fl_')),
    ('desk', ('desk_', 'mon_', 'kb_', 'mouse', 'lamp_', 'dk_', 'pc_', 'note_mon')),
]
NAMES = [g for g, _ in GROUPS]
SIZE = {'desk': 4096, 'wall': 3072, 'stuff': 3072, 'chair': 1024, 'table': 1024}
# 글자·그림이 있는 작은 판은 라이트맵을 더 준다 (재질 이름 접두사 → 배율)
BOOST = {'quest3_': 1.6, 'leaf': 1.4, 'note': 2.2, 'print_board': 2.2, 'print_peg': 1.7, 'print_poster': 1.5, 'rack_unit': 1.5, 'keys': 2.1, 'woven': 1.55, 'tabletop': .5}
def group_of(n):
    if n in EXCLUDE: return None
    for g, pre in GROUPS:
        if n.startswith(pre): return g
    print('묶음 없음 → desk:', n); return 'desk'

# 유리 상자는 웹에서 따로 그린다 (굽는 빛에 끼어들지 않게 지운다)
for o in [o for o in S.objects if o.name.startswith('case_')]: bpy.data.objects.remove(o)
# 보이는 면 판단용 자리들: 바깥에서 돌려 보는 둘레(멀리)와 모니터로 다가간 자리(가까이)
EYE = Vector(S['eye'])
ORBIT = [Vector(v) for v in S['views_orbit']] + [EYE]
ZOOM = [Vector(v) for v in S['views_zoom']]
VIEWS = ORBIT + ZOOM
scr = bpy.data.objects['mon_main_screen']
mc = scr.matrix_world @ (sum((v.co for v in scr.data.vertices), Vector()) / len(scr.data.vertices))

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
    """면마다 (보이는 무게, 어느 자리에서도 등지는지). 바깥 둘레에서는 어디나 비슷한 크기로 보이므로 무게가 고르고,
    모니터 가까이(다가갔을 때 크게 보이는 곳)만 더 준다."""
    me = ob.data; mw = ob.matrix_world; nm = mw.to_3x3()
    out = []
    for p in me.polygons:
        c = mw @ p.center; n = (nm @ p.normal).normalized()
        fo = [n.dot((v - c).normalized()) for v in ORBIT]; fz = [n.dot((v - c).normalized()) for v in ZOOM]
        fo = max(fo); fz = max(fz)
        if fo <= 1e-4 and fz <= 1e-4: out.append((.04, True)); continue
        w = (.5 + .5 * max(fo, 0) ** .5) if fo > 1e-4 else .35
        d = (c - mc).length
        if fz > .05 and d < 1.1: w = max(w, .6) * (1 + 1.2 * (1 - d / 1.1))
        out.append((w, False))
    return out

def lightmap_uv(ob):
    me = ob.data
    uv = me.uv_layers.new(name='bake'); me.uv_layers.active = uv
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=.003, area_weight=0., scale_to_bounds=False)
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
    try: bpy.ops.uv.pack_islands(rotate=True, margin=.003, scale=True, shape_method='AABB')
    except TypeError: bpy.ops.uv.pack_islands(rotate=True, margin=.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    return vis

# UV 펴기는 섬이 많은 묶음에서 실행할 때마다 조금씩 다르게 나온다 (작은 섬 자리가 바뀐다). 그래서 좌표와 꼭짓점 순서 확인용 해시를 묶음마다 적어 두고,
# --only 로 일부만 다시 구울 때 나머지 묶음은 지난번 UV를 그대로 되살린다. 안 그러면 예전 텍스처와 새 UV가 어긋나 작은 물체에 엉뚱한 색이 묻는다.
import numpy as _np
import hashlib

def corner_order(me):
    """편집 모드는 면의 첫 꼭짓점을 바꾸기도 한다. 면과 꼭짓점 번호로 모서리 순서를 맞춘다."""
    vertices = _np.empty(len(me.loops), dtype='int32')
    me.loops.foreach_get('vertex_index', vertices)
    sizes = _np.empty(len(me.polygons), dtype='int32')
    me.polygons.foreach_get('loop_total', sizes)
    faces = _np.repeat(_np.arange(len(sizes)), sizes)
    order = _np.lexsort((vertices, faces))
    xyz = _np.empty(len(me.vertices)*3, dtype='float32')
    me.vertices.foreach_get('co', xyz)
    signature = hashlib.sha256(xyz.tobytes()+sizes.tobytes()+vertices[order].tobytes()).hexdigest()
    return order, signature

ONLY = [x for x in A['only'].split(',') if x]
VIS = {}
for g, ob in merged.items():
    t = time.time(); keep = f"{A['out']}/uvl_{g}.npz"
    if ONLY and g not in ONLY:
        order, signature = corner_order(ob.data)
        if not os.path.exists(keep) or _np.load(keep)['signature'].item() != signature:
            _sys.exit(f"묶음 '{g}' 의 형태가 지난번과 다르거나 지난 UV가 없다. --only 에 넣어 함께 굽거나, --only 없이 전부 다시 굽는다.")
        flat = _np.empty((len(order),2),dtype='float32')
        flat[order] = _np.load(keep)['uv']
        ob.data.uv_layers.new(name='bake').data.foreach_set('uv', flat.ravel()); ob.data.uv_layers.active = ob.data.uv_layers['bake']
        VIS[g] = visibility(ob); print(g, '지난 UV 그대로', flush=True); continue
    VIS[g] = lightmap_uv(ob)
    order, signature = corner_order(ob.data)
    flat = _np.empty(len(order) * 2, dtype='float32')
    ob.data.uv_layers['bake'].data.foreach_get('uv', flat)
    _np.savez(keep, uv=flat.reshape(-1,2)[order], signature=signature)
    print(g, len(ob.data.polygons), 'faces', round(time.time() - t, 1), 's', flush=True)

# 묶음마다 UV 삼각형을 적어 둔다. pack.py가 이걸로 섬 바깥(여백)을 가려내, 노이즈 제거 때 여백에 스민 얼룩을 섬 안쪽 색으로 다시 채운다
for g, ob in merged.items():
    me = ob.data; me.calc_loop_triangles(); uvd = me.uv_layers['bake'].data
    _np.save(f"{A['out']}/uv_{g}.npy", _np.array([[uvd[l].uv[:] for l in t.loops] for t in me.loop_triangles], dtype='float32'))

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
    if ONLY and g not in ONLY: continue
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
    bpy.ops.object.bake(type='COMBINED', pass_filter={'DIRECT', 'INDIRECT', 'DIFFUSE', 'GLOSSY', 'TRANSMISSION', 'EMIT'}, use_clear=True, margin=max(6, size // 340), uv_layer='bake')   # 섬 사이 틈(0.3%)만큼 색을 번지게 해, 멀리서 볼 때(밉맵) 이웃 섬 색이 스미지 않게
    print('baked', g, size, round(time.time() - t, 1), 's', flush=True)
    img.filepath_raw = f"{A['out']}/bake_{g}.exr"; img.file_format = 'OPEN_EXR'; img.save()
    bpy.data.images.remove(img)
    # 바로 노이즈를 지우고 PNG로 (EXR은 커서 하나씩만 남긴다)
    import subprocess
    subprocess.run([bpy.app.binary_path, '-b', '--factory-startup', '--python-exit-code', '1', '--python', HERE + 'denoise.py', '--', f"{A['out']}/bake_{g}.exr", f"{A['out']}/bake_{g}.png", str(S.view_settings.exposure)], check=True)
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
