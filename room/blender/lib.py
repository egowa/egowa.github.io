# 방을 짓는 데 쓰는 도구: 장면 비우기, 재질, 상자·원통·관, 많은 물체를 한 메시로 모으는 묶음.
# Blender 5.x (pip bpy 또는 blender.exe) 어느 쪽에서도 돈다. 노드는 이름이 아니라 종류로 찾는다 (UI 언어에 따라 이름이 바뀌므로).
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, Euler

def reset():
    """장면을 비운다. 창이 떠 있는 Blender에서는 애드온을 건드리지 않게 데이터만 지운다."""
    if bpy.app.background:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        return bpy.context.scene
    S = bpy.context.scene
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.lights, bpy.data.cameras,
                 bpy.data.materials, bpy.data.node_groups, bpy.data.images, bpy.data.worlds):
        for x in list(coll):
            try: coll.remove(x)
            except Exception: pass
    for c in list(S.collection.children): S.collection.children.unlink(c)
    return S

def use_gpu(S):
    """Cycles를 GPU(OptiX → CUDA)로. 없으면 CPU."""
    S.render.engine = 'CYCLES'
    try:
        cp = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA'):
            try:
                cp.compute_device_type = t; cp.refresh_devices()
            except Exception: continue
            gpus = [d for d in cp.devices if d.type == t]
            if gpus:
                for d in cp.devices: d.use = d.type == t
                S.cycles.device = 'GPU'; return t
    except Exception: pass
    S.cycles.device = 'CPU'; return 'CPU'

# ───────────── 재질 ─────────────
def _nodes(m):
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree
    b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    return nt, b, out

def node_mat(name):
    m = bpy.data.materials.new(name); nt, b, out = _nodes(m)
    if b is None:
        b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs['Surface'])
    return m, nt, b

def mat(name, color, rough=.5, metal=0., spec=.5, coat=0.):
    m, nt, b = node_mat(name)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    if coat: b.inputs['Coat Weight'].default_value = coat
    m.diffuse_color = (*color, 1)
    return m

def _mix(nt, a, b_, mode='MULTIPLY', fac=1.):
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = mode; mx.inputs['Factor'].default_value = fac
    for sock, v in ((mx.inputs[6], a), (mx.inputs[7], b_)):
        if isinstance(v, tuple): sock.default_value = (*v[:3], 1)
        else: nt.links.new(v, sock)
    return mx.outputs[2]

def noisy(name, color, rough=.5, scale=40., amt=.08, metal=0., bump=.05):
    """색과 거칠기에 잔잔한 얼룩, 표면에 약한 요철."""
    m, nt, b = node_mat(name)
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8
    r = nt.nodes.new('ShaderNodeMapRange'); r.inputs['To Min'].default_value = 1 - amt; r.inputs['To Max'].default_value = 1 + amt
    nt.links.new(n.outputs['Fac'], r.inputs['Value'])
    nt.links.new(_mix(nt, color, r.outputs['Result']), b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = rough * .8; rr.inputs['To Max'].default_value = min(1, rough * 1.2)
    nt.links.new(n.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs['Result'], b.inputs['Roughness'])
    b.inputs['Metallic'].default_value = metal
    if bump:
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .002
        n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale * 8
        nt.links.new(n2.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (*color, 1)
    return m

WOOD = {}
def wood(name, base, dark, axis='X', rough=.38, fine=1., coat=.25, figure=.5):
    """곧은 결의 나무. axis 방향으로 결이 흐른다 (물체 좌표 = 세계 좌표로 굳힌 뒤 쓰므로 세계 축 기준)."""
    m, nt, b = node_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    # 결 방향 축을 길게 늘인다: 늘인 축으로는 무늬가 천천히, 나머지 두 축으로는 촘촘히 바뀐다
    sc = {'X': (1.2, 34, 34), 'Y': (34, 1.2, 34), 'Z': (34, 34, 1.2)}[axis]
    mp.inputs['Scale'].default_value = tuple(v * fine for v in sc)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = .9; ns.inputs['Detail'].default_value = 4; ns.inputs['Distortion'].default_value = .6
    nt.links.new(mp.outputs['Vector'], ns.inputs['Vector'])
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
    wv.inputs['Scale'].default_value = 1.6; wv.inputs['Distortion'].default_value = 4; wv.inputs['Detail'].default_value = 3; wv.inputs['Detail Scale'].default_value = 1.2
    nt.links.new(ns.outputs['Color'], wv.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
    e[0].position = .2; e[0].color = (*dark, 1); e[1].position = .85; e[1].color = (*base, 1)
    nt.links.new(wv.outputs['Fac'], cr.inputs['Fac'])
    # 큰 얼룩(색 편차)
    big = nt.nodes.new('ShaderNodeTexNoise'); big.inputs['Scale'].default_value = 3; big.inputs['Detail'].default_value = 3
    nt.links.new(tc.outputs['Object'], big.inputs['Vector'])
    br = nt.nodes.new('ShaderNodeMapRange'); br.inputs['To Min'].default_value = 1 - .18 * figure; br.inputs['To Max'].default_value = 1 + .18 * figure
    nt.links.new(big.outputs['Fac'], br.inputs['Value'])
    nt.links.new(_mix(nt, cr.outputs['Color'], br.outputs['Result']), b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    if coat: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .2
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .05; bp.inputs['Distance'].default_value = .001
    nt.links.new(wv.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (*base, 1)
    return m

def wood_set(prefix, base, dark, **kw):
    """결 방향 X·Y·Z 세 벌. box()가 물체의 가장 긴 축을 보고 고른다."""
    return {ax: wood(f'{prefix}_{ax.lower()}', base, dark, ax, **kw) for ax in 'XYZ'}

def emit(name, color, strength):
    m = bpy.data.materials.new(name); nt, b, out = _nodes(m)
    if b: nt.nodes.remove(b)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*color, 1)
    return m

def load_img(path, noncolor=False):
    im = bpy.data.images.load(path, check_existing=True)
    if noncolor: im.colorspace_settings.name = 'Non-Color'
    return im

def img_mat(name, path, rough=.4, em_path=None, em_strength=0., emissive_main=0., metal=0., glossy_screen=False, uv='UVMap', fallback=(.3, .3, .3)):
    m, nt, b = node_mat(name)
    if not os.path.exists(path):
        b.inputs['Base Color'].default_value = (*fallback, 1); return m
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = load_img(path); tx.extension = 'CLIP'
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = uv; nt.links.new(uvn.outputs['UV'], tx.inputs['Vector'])
    nt.links.new(tx.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emissive_main:
        nt.links.remove(b.inputs['Base Color'].links[0])
        b.inputs['Base Color'].default_value = (.005, .005, .006, 1)
        nt.links.new(tx.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emissive_main
        b.inputs['Roughness'].default_value = .18 if glossy_screen else rough
    if em_path and os.path.exists(em_path):
        te = nt.nodes.new('ShaderNodeTexImage'); te.image = load_img(em_path); te.extension = 'CLIP'
        nt.links.new(uvn.outputs['UV'], te.inputs['Vector'])
        nt.links.new(te.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = em_strength
    return m

def tiled_mat(name, folder, scale=1., rough_mul=1., tint=None, bump=.6, uv=None):
    """Poly Haven 같은 PBR 텍스처 폴더(…_diff, …_rough, …_nor_gl)를 세계 좌표(또는 UV)로 깐다."""
    m, nt, b = node_mat(name)
    files = {}
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            k = f.lower()
            for key in ('diff', 'rough', 'nor_gl', 'ao', 'arm'):
                if f'_{key}_' in k or k.endswith(f'_{key}.jpg') or k.endswith(f'_{key}.png'): files[key] = os.path.join(folder, f)
    if 'diff' not in files:
        b.inputs['Base Color'].default_value = (*(tint or (.4, .3, .2)), 1); return m
    if uv:
        vec = nt.nodes.new('ShaderNodeUVMap'); vec.uv_map = uv; vout = vec.outputs['UV']
    else:
        tc = nt.nodes.new('ShaderNodeTexCoord'); vout = tc.outputs['Object']
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(vout, mp.inputs['Vector'])
    def tex(path, nc):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = load_img(path, nc)
        if not uv: t.projection = 'BOX'; t.projection_blend = .2
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector']); return t
    d = tex(files['diff'], False)
    col = d.outputs['Color']
    if tint: col = _mix(nt, col, tint)
    nt.links.new(col, b.inputs['Base Color'])
    if 'rough' in files:
        r = tex(files['rough'], True)
        if rough_mul != 1:
            mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = rough_mul
            nt.links.new(r.outputs['Color'], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs['Roughness'])
        else: nt.links.new(r.outputs['Color'], b.inputs['Roughness'])
    if 'nor_gl' in files and bump:
        n = tex(files['nor_gl'], True); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = bump
        nt.links.new(n.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m

def glass(name, tint=(1, 1, 1), rough=.02, drops=None):
    m = bpy.data.materials.new(name); nt, b, out = _nodes(m)
    if b: nt.nodes.remove(b)
    g = nt.nodes.new('ShaderNodeBsdfGlass'); g.inputs['Color'].default_value = (*tint, 1); g.inputs['Roughness'].default_value = rough; g.inputs['IOR'].default_value = 1.45
    if drops and os.path.exists(drops):
        tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = load_img(drops, True)
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.6, 1.6, 1); tc = nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], tx.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .9; bp.inputs['Distance'].default_value = .004
        nt.links.new(tx.outputs['Color'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], g.inputs['Normal'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0]); nt.links.new(g.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*tint, .3)
    return m

def colored_glass(name, color, strength=0., rough=.15):
    """초록 유리 갓처럼 빛이 비치는 색유리: 바깥은 광택, 안쪽 불빛이 살짝 비친다."""
    m, nt, b = node_mat(name)
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Coat Weight'].default_value = .8; b.inputs['Coat Roughness'].default_value = .05
    if strength:
        b.inputs['Emission Color'].default_value = (*color, 1); b.inputs['Emission Strength'].default_value = strength
    m.diffuse_color = (*color, 1)
    return m

def book_mat(name='books'):
    """책 한 묶음용 재질: 꼭짓점 색(colour)이 가죽 색, 면 속성 rnd로 책마다 금박 띠·제목 딱지를 다르게, 윗면은 종이 색."""
    m, nt, b = node_mat(name)
    ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'colour'
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_type = 'GEOMETRY'; at.attribute_name = 'rnd'
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(uvn.outputs['UV'], sep.inputs[0])
    v, u, r = sep.outputs['Y'], sep.outputs['X'], at.outputs['Fac']
    def band(lo, hi, src=None):
        a = nt.nodes.new('ShaderNodeMath'); a.operation = 'GREATER_THAN'; a.inputs[1].default_value = lo; nt.links.new(src or v, a.inputs[0])
        c = nt.nodes.new('ShaderNodeMath'); c.operation = 'LESS_THAN'; c.inputs[1].default_value = hi; nt.links.new(src or v, c.inputs[0])
        k = nt.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; nt.links.new(a.outputs[0], k.inputs[0]); nt.links.new(c.outputs[0], k.inputs[1])
        return k.outputs[0]
    def mul(x, y):
        k = nt.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'
        for s, val in ((k.inputs[0], x), (k.inputs[1], y)):
            if isinstance(val, float): s.default_value = val
            else: nt.links.new(val, s)
        return k.outputs[0]
    def add(x, y):
        k = nt.nodes.new('ShaderNodeMath'); k.operation = 'MAXIMUM'; nt.links.new(x, k.inputs[0]); nt.links.new(y, k.inputs[1]); return k.outputs[0]
    # 금박 띠: 절반쯤의 책에 위·아래 두 줄씩
    has_bands = band(.0, .62, r)
    gold = mul(has_bands, add(add(band(.055, .085), band(.105, .118)), add(band(.915, .945), band(.882, .895))))
    # 제목 딱지(검정·자주): rnd 0.35~0.8인 책에, 위쪽 1/4 지점
    lab = mul(band(.35, .8, r), mul(band(.64, .76), band(.16, .84, u)))
    # 가죽 얼룩
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 90; nz.inputs['Detail'].default_value = 6
    nr = nt.nodes.new('ShaderNodeMapRange'); nr.inputs['To Min'].default_value = .78; nr.inputs['To Max'].default_value = 1.12
    nt.links.new(nz.outputs['Fac'], nr.inputs['Value'])
    leather = _mix(nt, ca.outputs['Color'], nr.outputs['Result'])
    c1 = _mix(nt, leather, (.035, .02, .015), 'MIX'); mixer = c1.node
    nt.links.new(lab, mixer.inputs['Factor'])
    c2 = _mix(nt, c1, (.62, .42, .14), 'MIX'); nt.links.new(gold, c2.node.inputs['Factor'])
    # 윗면(종이)
    geo = nt.nodes.new('ShaderNodeNewGeometry'); sn = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Normal'], sn.inputs[0])
    top = nt.nodes.new('ShaderNodeMath'); top.operation = 'GREATER_THAN'; top.inputs[1].default_value = .6; nt.links.new(sn.outputs['Z'], top.inputs[0])
    c3 = _mix(nt, c2, (.5, .43, .32), 'MIX'); nt.links.new(top.outputs[0], c3.node.inputs['Factor'])
    nt.links.new(c3, b.inputs['Base Color'])
    nt.links.new(gold, b.inputs['Metallic'])
    rough = nt.nodes.new('ShaderNodeMapRange'); rough.inputs['To Min'].default_value = .62; rough.inputs['To Max'].default_value = .3
    nt.links.new(gold, rough.inputs['Value']); nt.links.new(rough.outputs['Result'], b.inputs['Roughness'])
    m.diffuse_color = (.25, .1, .06, 1)
    return m

# ───────────── 형태 ─────────────
S_ = lambda: bpy.context.scene

def _link(o):
    S_().collection.objects.link(o); return o

def mesh_obj(name, bm, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me)
    for m in mats: me.materials.append(m)
    return _link(o)

def finish(o, m=None, bevel=0., seg=2, smooth=True, angle=35, wset=None):
    """재질을 주고, 모서리를 살짝 굴리고, 부드럽게 칠한다. wset(결 세 벌)을 주면 가장 긴 축의 나무를 고른다."""
    if wset:
        d = o.dimensions; i = max(range(3), key=lambda k: d[k])
        w = o.matrix_world.to_3x3() @ Vector([1 if k == i else 0 for k in range(3)])
        m = wset['XYZ'[max(range(3), key=lambda k: abs(w[k]))]]
    if m is not None:
        if o.data.materials: o.data.materials[0] = m
        else: o.data.materials.append(m)
    if bevel:
        bv = o.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.segments = seg; bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(40)
        try: bv.harden_normals = False
        except Exception: pass
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
        try: o.data.shade_smooth_by_angle(angle=math.radians(angle))
        except Exception:
            try: o.data.set_sharp_from_angle(angle=math.radians(angle))
            except Exception: pass
    return o

def box(name, size, loc, m=None, bevel=.003, rot=(0, 0, 0), wset=None, seg=2):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = mesh_obj(name, bm, [])
    o.location = loc; o.rotation_euler = rot
    if wset: bpy.context.view_layer.update()
    return finish(o, m, bevel, seg=seg, wset=wset)

def cyl(name, r, h, loc, m=None, rot=(0, 0, 0), verts=32, bevel=.002, r2=None, cap=True, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=h)
    o = mesh_obj(name, bm, []); o.location = loc; o.rotation_euler = rot
    return finish(o, m, bevel, smooth=smooth, angle=60)

def sphere(name, r, loc, m=None, seg=16, rings=10, scale=(1, 1, 1)):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    o = mesh_obj(name, bm, []); o.location = loc
    return finish(o, m, 0, angle=80)

def plane(name, w, h, loc, m=None, rot=(math.pi / 2, 0, 0)):
    """w×h 판. 기본 회전이면 -Y를 바라보는 세운 판(정면이 남쪽)."""
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    bmesh.ops.scale(bm, vec=Vector((w, h, 1)), verts=bm.verts)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (l.vert.co.x / w + .5, l.vert.co.y / h + .5)
    o = mesh_obj(name, bm, []); o.location = loc; o.rotation_euler = rot
    return finish(o, m, 0, smooth=False)

def tube(name, pts, r, m=None, res=8, ring=6, closed=False):
    """점들을 지나는 관(전선, 손잡이). 메시로 바로 만든다."""
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = max(0, ring // 2 - 2)
    cu.resolution_u = res; cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1); sp.use_cyclic_u = closed
    for p, c in zip(sp.bezier_points, pts):
        p.co = c; p.handle_left_type = p.handle_right_type = 'AUTO'
    o = _link(bpy.data.objects.new(name, cu))
    if m: cu.materials.append(m)
    return o

def apply_all():
    """모든 물체의 변형과 모디파이어를 메시에 굳힌다 (물체 좌표 = 세계 좌표가 되어, 굽기 전후로 나무결이 같다)."""
    S = S_(); dg = bpy.context.evaluated_depsgraph_get()
    for o in list(S.objects):
        if o.type == 'CURVE':
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world)
            n = bpy.data.objects.new(o.name, me); name = o.name
            bpy.data.objects.remove(o); n.name = name; S.collection.objects.link(n)
            for p in me.polygons: p.use_smooth = True
        elif o.type == 'MESH':
            if o.modifiers:
                me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
                old = o.data; o.modifiers.clear(); o.data = me
                if old.users == 0: bpy.data.meshes.remove(old)
            if o.data.users > 1: o.data = o.data.copy()
            o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)

# ───────────── 묶음: 수많은 작은 상자(책 등)를 메시 하나로 ─────────────
class Batch:
    """상자를 계속 더해 메시 하나로 만든다. 면마다 재질 번호, 꼭짓점 색(colour), UV(spine: 책등 위아래 0→1)를 단다."""
    def __init__(self, name, mats):
        self.name, self.mats = name, mats
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new('colour')
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.rnd = self.bm.faces.layers.float.new('rnd')
    def box(self, size, loc, rot=0., mi=0, colour=(1, 1, 1), rnd=0., tilt=(0., 0.), drop=()):
        sx, sy, sz = size
        M = Matrix.Translation(loc) @ Euler((tilt[0], tilt[1], rot)).to_matrix().to_4x4()
        vs = [self.bm.verts.new(M @ Vector((x * sx / 2, y * sy / 2, z * sz / 2))) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        idx = {'-x': (0, 1, 3, 2), '+x': (4, 6, 7, 5), '-y': (0, 4, 5, 1), '+y': (2, 3, 7, 6), '-z': (0, 2, 6, 4), '+z': (1, 5, 7, 3)}
        for k, q in idx.items():
            if k in drop: continue
            f = self.bm.faces.new([vs[i] for i in q]); f.material_index = mi; f[self.rnd] = rnd
            for l in f.loops:
                co = (M.inverted() @ l.vert.co)
                l[self.col] = (*colour, 1)
                # 책등(어느 면이든) 기준: v = 높이 방향 0→1, u = 폭 방향
                l[self.uv].uv = (co.x / sx + .5 if k in ('-y', '+y', '-z', '+z') else co.y / sy + .5, co.z / sz + .5)
    def build(self, smooth=False):
        o = mesh_obj(self.name, self.bm, self.mats)
        if not smooth:
            for p in o.data.polygons: p.use_smooth = False
        return o

# ───────────── 장난감 방(유리 상자 디오라마)용 ─────────────
def hexc(h):
    """'#rrggbb'(sRGB) → 선형 RGB 튜플."""
    h = h.lstrip('#'); f = lambda v: (v / 12.92) if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))

def toy(name, color, rough=.48, coat=.12, metal=0., sheen=0.):
    """매끈한 장난감(점토·플라스틱) 재질. color는 '#rrggbb' 또는 선형 RGB."""
    c = hexc(color) if isinstance(color, str) else color
    m = mat(name, c, rough=rough, metal=metal, coat=coat)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Coat Roughness'].default_value = .25
    if sheen:
        b.inputs['Sheen Weight'].default_value = sheen; b.inputs['Sheen Roughness'].default_value = .5
    return m

def glow(name, color, strength, base=None, rough=.4):
    """스스로 빛나는 물체(전등갓, LED 띠): 바탕색 + 발광."""
    c = hexc(color) if isinstance(color, str) else color
    m, nt, b = node_mat(name)
    b.inputs['Base Color'].default_value = (*(hexc(base) if isinstance(base, str) else (base or c)), 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = strength
    m.diffuse_color = (*c, 1)
    return m

def vcol_mat(name, rough=.5, coat=.1, paper=None, grain=0.):
    """꼭짓점 색(colour)을 그대로 쓰는 재질 (책, 마루 조각, 자판). paper를 주면 위를 보는 면은 그 색(책 윗면의 종이)."""
    m, nt, b = node_mat(name)
    ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'colour'
    col = ca.outputs['Color']
    if grain:
        tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.5, 22, 22)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 2.2; n.inputs['Detail'].default_value = 3; n.inputs['Distortion'].default_value = 1.2
        nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
        r = nt.nodes.new('ShaderNodeMapRange'); r.inputs['To Min'].default_value = 1 - grain; r.inputs['To Max'].default_value = 1 + grain * .6
        nt.links.new(n.outputs['Fac'], r.inputs['Value']); col = _mix(nt, col, r.outputs['Result'])
    if paper:
        geo = nt.nodes.new('ShaderNodeNewGeometry'); sn = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(geo.outputs['Normal'], sn.inputs[0])
        top = nt.nodes.new('ShaderNodeMath'); top.operation = 'GREATER_THAN'; top.inputs[1].default_value = .7; nt.links.new(sn.outputs['Z'], top.inputs[0])
        col = _mix(nt, col, hexc(paper) if isinstance(paper, str) else paper, 'MIX'); nt.links.new(top.outputs[0], col.node.inputs['Factor'])
    nt.links.new(col, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    if coat: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .25
    return m

def lathe(name, profile, loc, m=None, seg=32, rot=(0, 0, 0), cap=True, smooth=True):
    """(반지름, 높이) 점들을 Z축 둘레로 돌려 만든 회전체 (화분, 컵, 전등갓)."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for a, b_ in zip(rings, rings[1:]):
        for i in range(seg): bm.faces.new((a[i], a[(i + 1) % seg], b_[(i + 1) % seg], b_[i]))
    if cap:
        if profile[0][0] > 1e-6: bm.faces.new(reversed(rings[0]))
        if profile[-1][0] > 1e-6: bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(name, bm, []); o.location = loc; o.rotation_euler = rot
    return finish(o, m, 0, smooth=smooth, angle=50)

def blob(name, size, loc, m=None, rot=(0, 0, 0), levels=2, pinch=1.):
    """모서리가 없는 말랑한 덩어리(방석, 과자 봉지): 상자를 서브디비전한 것. pinch<1이면 위가 좁다."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    for v in bm.verts:
        if v.co.z > 0: v.co.x *= pinch; v.co.y *= pinch
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = mesh_obj(name, bm, []); o.location = loc; o.rotation_euler = rot
    sd = o.modifiers.new('sub', 'SUBSURF'); sd.levels = levels; sd.render_levels = levels
    return finish(o, m, 0, angle=80)

def torus(name, R, r, loc, m=None, rot=(0, 0, 0), seg=28, ring=10, arc=1.):
    """도넛(또는 arc<1이면 일부). 바퀴, 손잡이, 머리띠."""
    bm = bmesh.new(); n = max(3, int(seg * arc)); rows = []
    for i in range(n + (0 if arc >= 1 else 1)):
        a = 2 * math.pi * arc * i / n; c = Vector((math.cos(a), math.sin(a), 0))
        rows.append([bm.verts.new(c * (R + r * math.cos(2 * math.pi * j / ring)) + Vector((0, 0, r * math.sin(2 * math.pi * j / ring)))) for j in range(ring)])
    for i in range(len(rows) - (0 if arc >= 1 else 1)):
        a, b_ = rows[i], rows[(i + 1) % len(rows)]
        for j in range(ring): bm.faces.new((a[j], b_[j], b_[(j + 1) % ring], a[(j + 1) % ring]))
    if arc < 1:
        bm.faces.new(reversed(rows[0])); bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(name, bm, []); o.location = loc; o.rotation_euler = rot
    return finish(o, m, 0, angle=80)
