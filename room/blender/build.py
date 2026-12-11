# 원룸 창가 홈랩 책상 — Blender(bpy)로 방을 만들고 Cycles로 렌더한다.
# 실행: python build.py [--samples N] [--res WxH] [--out file] [--blend file]
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, bmesh, math, sys, random
from mathutils import Vector

A = dict(samples=96, res='1600x1000', out=HERE + 'out/render.png', blend='', cam='main')
for i, a in enumerate(sys.argv):
    if a.startswith('--'): A[a[2:]] = sys.argv[i + 1]
T = HERE + 'tex/'
R = random.Random(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.unit_settings.system = 'METRIC'

# ───────────── 재질 도구 ─────────────
def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    return m, nt, b

def mat(name, color, rough=.5, metal=0., spec=.5, coat=0.):
    m, nt, b = node_mat(name)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Specular IOR Level'].default_value = spec
    if coat: b.inputs['Coat Weight'].default_value = coat
    return m

def noisy(name, color, rough=.5, scale=40., amt=.08, metal=0., bump=.05):
    """색과 거칠기에 잔잔한 얼룩, 표면에 약한 요철을 준다."""
    m, nt, b = node_mat(name)
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8
    ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.inputs['To Min'].default_value = 1 - amt; ramp.inputs['To Max'].default_value = 1 + amt
    nt.links.new(n.outputs['Fac'], ramp.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1
    mix.inputs[6].default_value = (*color, 1)
    nt.links.new(ramp.outputs['Result'], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = rough * .8; rr.inputs['To Max'].default_value = min(1, rough * 1.2)
    nt.links.new(n.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs['Result'], b.inputs['Roughness'])
    b.inputs['Metallic'].default_value = metal
    if bump:
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .002
        n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale * 8
        nt.links.new(n2.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def wood(name, base=(.42, .27, .16), dark=(.24, .14, .08), scale=(1., 18., 1.), rough=.42, planks=False):
    m, nt, b = node_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = scale
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'RINGS'; wv.inputs['Scale'].default_value = 2.2
    wv.inputs['Distortion'].default_value = 7; wv.inputs['Detail'].default_value = 6; wv.inputs['Detail Scale'].default_value = 1.4
    nt.links.new(mp.outputs['Vector'], wv.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*dark, 1); cr.color_ramp.elements[1].color = (*base, 1)
    cr.color_ramp.elements[0].position = .25
    nt.links.new(wv.outputs['Fac'], cr.inputs['Fac'])
    col = cr.outputs['Color']
    if planks:
        br = nt.nodes.new('ShaderNodeTexBrick'); br.inputs['Scale'].default_value = 1; br.inputs['Mortar Size'].default_value = .004
        br.inputs['Brick Width'].default_value = 1.2; br.inputs['Row Height'].default_value = .19; br.offset = .37
        br.inputs['Color1'].default_value = (1, 1, 1, 1); br.inputs['Color2'].default_value = (.78, .74, .7, 1); br.inputs['Mortar'].default_value = (.25, .22, .2, 1)
        nt.links.new(tc.outputs['Object'], br.inputs['Vector'])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
        nt.links.new(col, mx.inputs[6]); nt.links.new(br.outputs['Color'], mx.inputs[7]); col = mx.outputs[2]
    nt.links.new(col, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .06
    nt.links.new(wv.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m

def emit(name, color, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m

def img_mat(name, path, rough=.4, em_path=None, em_strength=0., emissive_main=0., metal=0., glossy_screen=False):
    m, nt, b = node_mat(name)
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(path); tx.extension = 'CLIP'
    nt.links.new(tx.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emissive_main:
        b.inputs['Base Color'].default_value = (0, 0, 0, 1)
        nt.links.remove(b.inputs['Base Color'].links[0])
        b.inputs['Base Color'].default_value = (.005, .005, .006, 1)
        nt.links.new(tx.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emissive_main
        b.inputs['Roughness'].default_value = .18 if glossy_screen else rough
    if em_path:
        te = nt.nodes.new('ShaderNodeTexImage'); te.image = bpy.data.images.load(em_path); te.extension = 'CLIP'
        nt.links.new(te.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = em_strength
    return m

def glass(name, tint=(1, 1, 1), rough=.02, drops=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    g = nt.nodes.new('ShaderNodeBsdfGlass'); g.inputs['Color'].default_value = (*tint, 1); g.inputs['Roughness'].default_value = rough; g.inputs['IOR'].default_value = 1.45
    if drops:
        tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(drops); tx.image.colorspace_settings.name = 'Non-Color'
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.6, 1.6, 1); tc = nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], tx.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .9; bp.inputs['Distance'].default_value = .004
        nt.links.new(tx.outputs['Color'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], g.inputs['Normal'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    lp = nt.nodes.new('ShaderNodeLightPath'); mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0]); nt.links.new(g.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m

# ───────────── 형태 도구 ─────────────
def obj_from(o, name, m, bevel=0., seg=3, smooth=True):
    o.name = name
    if m: o.data.materials.append(m)
    if bevel:
        bv = o.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.segments = seg; bv.limit_method = 'ANGLE'; bv.harden_normals = False
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
        try: o.data.shade_smooth_by_angle(angle=math.radians(35))
        except Exception: pass
    return o

def box(name, size, loc, m, bevel=.004, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(scale=True)
    return obj_from(o, name, m, bevel)

def cyl(name, r, h, loc, m, rot=(0, 0, 0), verts=48, bevel=.002, r2=None):
    if r2 is None: bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    else: bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, location=loc, rotation=rot, vertices=verts)
    return obj_from(bpy.context.object, name, m, bevel)

def plane(name, w, h, loc, m, rot=(math.pi / 2, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = (w, h, 1); bpy.ops.object.transform_apply(scale=True)
    return obj_from(o, name, m, 0, smooth=False)

def curve_tube(name, pts, r, m, res=24):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.resolution_u = res
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for p, c in zip(sp.bezier_points, pts):
        p.co = c; p.handle_left_type = p.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); S.collection.objects.link(o); o.data.materials.append(m)
    return o

# ───────────── 재질 ─────────────
M = dict(
    wall=noisy('wall', (.78, .77, .74), .85, 6, .04, bump=.15),
    ceil=noisy('ceiling', (.8, .8, .79), .9, 5, .03, bump=.05),
    floor=wood('floor', (.46, .33, .22), (.30, .20, .12), (1, 14, 1), .38, planks=True),
    desk=wood('desk', (.55, .40, .27), (.36, .24, .14), (1.2, 22, 1), .32),
    deskleg=mat('deskleg', (.03, .03, .032), .35, 1.),
    black=noisy('black_plastic', (.018, .018, .02), .42, 60, .05, bump=.02),
    bezel=mat('bezel', (.012, .012, .014), .3, 0, .5),
    metal=noisy('alu', (.6, .6, .62), .32, 80, .05, metal=1., bump=.01),
    darkmetal=noisy('dark_metal', (.08, .08, .09), .35, 70, .06, metal=1., bump=.01),
    white=noisy('white_plastic', (.82, .82, .8), .35, 50, .03, bump=.01),
    keycap=mat('keycap', (.06, .06, .065), .55),
    keycap2=mat('keycap_accent', (.68, .66, .62), .5),
    frame=mat('window_frame', (.86, .86, .84), .45),
    curtain=noisy('curtain', (.34, .36, .40), .9, 12, .1, bump=.08),
    mug=mat('mug', (.86, .84, .8), .18, 0, .6),
    tea=mat('tea', (.1, .05, .02), .05),
    leaf=noisy('leaf', (.06, .2, .07), .5, 20, .12, bump=.05),
    pot=noisy('pot', (.55, .33, .22), .8, 30, .08, bump=.1),
    book=[noisy(f'book{i}', c, .7, 30, .05, bump=.02) for i, c in enumerate([(.55, .12, .1), (.1, .2, .35), (.75, .7, .6), (.15, .3, .2), (.6, .45, .15), (.2, .2, .22), (.8, .8, .78)])],
    cable=[mat(f'cable{i}', c, .38, 0, .5) for i, c in enumerate([(.03, .25, .8), (.8, .55, .02), (.75, .06, .06), (.05, .5, .15), (.6, .6, .62), (.45, .1, .6)])],
    blackcable=mat('black_cable', (.015, .015, .015), .45),
    glass=glass('window_glass', (.92, .95, 1.0), drops=T + 'droplets.png'),
    lampbulb=emit('lamp_bulb', (1., .72, .42), 10),
    mattepaper=noisy('paper', (.9, .89, .86), .9, 20, .03, bump=.02),
    rubber=mat('rubber', (.02, .02, .02), .8),
)
M['screen_main'] = img_mat('screen_main', T + 'screen_main.png', emissive_main=3.2, glossy_screen=True)
M['screen_side'] = img_mat('screen_side', T + 'screen_side.png', emissive_main=2.8, glossy_screen=True)
M['patch'] = img_mat('patch_panel', T + 'patch_panel.png', .45, metal=.3)
M['switch'] = img_mat('switch', T + 'switch.png', .45, T + 'switch_em.png', 8)
M['minipc'] = img_mat('minipc', T + 'minipc.png', .4, T + 'minipc_em.png', 6, metal=.5)
M['minipc2'] = img_mat('minipc2', T + 'minipc2.png', .4, T + 'minipc2_em.png', 6, metal=.5)
M['nas'] = img_mat('nas', T + 'nas.png', .45, T + 'nas_em.png', 6)
M['ipad'] = img_mat('ipad_screen', T + 'screen_side.png', emissive_main=.0, glossy_screen=True)

# ───────────── 방 ─────────────
RX0, RX1, RY0, RY1, RH = -1.9, 1.7, -3.4, 0.0, 2.35   # 창 벽이 y=0
WX0, WX1, WZ0, WZ1 = -1.25, 0.95, 0.88, 2.18             # 창 구멍
# 바닥, 천장
box('floor', (RX1 - RX0, RY1 - RY0 + .4, .04), ((RX0 + RX1) / 2, (RY0 + RY1) / 2 - .2, -.02), M['floor'], 0)
box('ceiling', (RX1 - RX0, RY1 - RY0 + .4, .04), ((RX0 + RX1) / 2, (RY0 + RY1) / 2 - .2, RH + .02), M['ceil'], 0)
# 창 벽: 구멍 둘레 네 조각
T_W = .18
box('wall_win_l', (WX0 - RX0, T_W, RH), ((RX0 + WX0) / 2, T_W / 2, RH / 2), M['wall'], 0)
box('wall_win_r', (RX1 - WX1, T_W, RH), ((WX1 + RX1) / 2, T_W / 2, RH / 2), M['wall'], 0)
box('wall_win_b', (WX1 - WX0, T_W, WZ0), ((WX0 + WX1) / 2, T_W / 2, WZ0 / 2), M['wall'], 0)
box('wall_win_t', (WX1 - WX0, T_W, RH - WZ1), ((WX0 + WX1) / 2, T_W / 2, (WZ1 + RH) / 2), M['wall'], 0)
box('wall_left', (T_W, RY1 - RY0, RH), (RX0 - T_W / 2, (RY0 + RY1) / 2, RH / 2), M['wall'], 0)
box('wall_right', (T_W, RY1 - RY0, RH), (RX1 + T_W / 2, (RY0 + RY1) / 2, RH / 2), M['wall'], 0)
box('wall_back', (RX1 - RX0, T_W, RH), ((RX0 + RX1) / 2, RY0 - T_W / 2, RH / 2), M['wall'], 0)
# 걸레받이
for nm, sz, lc in [('base_l', (.012, RY1 - RY0, .08), (RX0 + .006, (RY0 + RY1) / 2, .04)), ('base_r', (.012, RY1 - RY0, .08), (RX1 - .006, (RY0 + RY1) / 2, .04)),
                   ('base_w1', (WX0 - RX0, .012, .08), ((RX0 + WX0) / 2, -.006, .04)), ('base_w2', (RX1 - WX1, .012, .08), ((WX1 + RX1) / 2, -.006, .04)), ('base_w3', (WX1 - WX0, .012, .08), ((WX0 + WX1) / 2, -.006, .04))]:
    box(nm, sz, lc, M['white'], .002)
# 창틀 (한국식 미닫이 샷시: 두 짝)
fw = .05
box('sill', (WX1 - WX0 + .08, .26, .03), ((WX0 + WX1) / 2, -.02, WZ0 - .005), M['frame'], .004)
for x in (WX0 + fw / 2, WX1 - fw / 2, (WX0 + WX1) / 2):
    box(f'mullion{x:.2f}', (fw, .07, WZ1 - WZ0), (x, .06 if abs(x - (WX0 + WX1) / 2) > .01 else .09, (WZ0 + WZ1) / 2), M['frame'], .004)
for z in (WZ0 + fw / 2, WZ1 - fw / 2):
    box(f'rail{z:.2f}', (WX1 - WX0, .12, fw), ((WX0 + WX1) / 2, .07, z), M['frame'], .004)
half = (WX1 - WX0) / 2
plane('glass_l', half - fw * 1.5, WZ1 - WZ0 - fw * 2, (WX0 + half / 2 + fw * .25, .05, (WZ0 + WZ1) / 2), M['glass'])
plane('glass_r', half - fw * 1.5, WZ1 - WZ0 - fw * 2, (WX1 - half / 2 - fw * .25, .1, (WZ0 + WZ1) / 2), M['glass'])
# 방충망 쪽은 생략. 창밖 도시
city_m = img_mat('city', T + 'city.png', emissive_main=1.6)
plane('city', 150, 56, (-8, 70, 14), city_m)
# 창밖 가까운 건물 벽 (옆 건물), 창 아래 난간
box('railing', (WX1 - WX0 + .4, .03, .03), ((WX0 + WX1) / 2, .6, WZ0 + .25), M['darkmetal'], .005)
for x in [WX0 + i * .22 for i in range(11)]:
    box(f'rail_bar{x:.2f}', (.015, .015, .45), (x, .6, WZ0 + .02), M['darkmetal'], .002)

# 커튼 (오른쪽에 모아 둔 주름)
def curtain(name, x0, x1, z0, z1, y, folds=9):
    bm = bmesh.new(); nx, nz = 80, 30
    verts = []
    for j in range(nz + 1):
        row = []
        for i in range(nx + 1):
            u = i / nx; x = x0 + (x1 - x0) * u; z = z0 + (z1 - z0) * j / nz
            yy = y - .035 * math.sin(u * folds * 2 * math.pi) * (1 + .3 * math.sin(j * .4)) - .01 * math.sin(u * 37)
            row.append(bm.verts.new((x, yy, z)))
        verts.append(row)
    for j in range(nz):
        for i in range(nx): bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    o.data.materials.append(M['curtain']); so = o.modifiers.new('s', 'SOLIDIFY'); so.thickness = .004
    for p in o.data.polygons: p.use_smooth = True
    return o
curtain('curtain_r', WX1 - .2, WX1 + .42, .05, RH - .06, -.08, folds=7)
curtain('curtain_l', WX0 - .38, WX0 + .12, .05, RH - .06, -.08, folds=6)
box('curtain_rod', (WX1 - WX0 + 1.0, .02, .02), ((WX0 + WX1) / 2, -.08, RH - .04), M['darkmetal'], .004)

# ───────────── 책상 ─────────────
DX0, DX1, DY0, DY1, DZ = -1.05, .55, -.74, -.06, .735
box('desk_top', (DX1 - DX0, DY1 - DY0, .03), ((DX0 + DX1) / 2, (DY0 + DY1) / 2, DZ - .015), M['desk'], .004)
for x in (DX0 + .05, DX1 - .05):
    box(f'desk_leg{x:.2f}', (.05, DY1 - DY0 - .06, .025), (x, (DY0 + DY1) / 2, .0125), M['deskleg'], .003)
    box(f'desk_post{x:.2f}', (.05, .05, DZ - .055), (x, (DY0 + DY1) / 2, (DZ - .03) / 2), M['deskleg'], .003)
box('desk_beam', (DX1 - DX0 - .1, .04, .06), ((DX0 + DX1) / 2, DY1 - .08, DZ - .06), M['deskleg'], .003)
# 데스크 매트
box('deskmat', (.92, .36, .003), (-.28, -.5, DZ + .0015), noisy('felt', (.12, .13, .15), .95, 90, .08, bump=.1), .002)

# 메인 모니터 27" (16:9)
def monitor(name, cx, cy, w, h, scr_mat, yaw=0., portrait=False, stand_h=.12):
    from mathutils import Matrix
    parts = []
    pw, ph = (h, w) if portrait else (w, h)
    zc = DZ + stand_h + ph / 2 + .03
    parts.append(box(name + '_panel', (pw + .018, .022, ph + .018), (0, 0, 0), M['bezel'], .004))
    parts.append(box(name + '_back', (pw * .6, .04, ph * .5), (0, .03, -ph * .08), M['black'], .02))
    scr = plane(name + '_screen', pw, ph, (0, -.0115, 0), scr_mat)
    parts.append(scr)
    parts.append(box(name + '_neck', (.05, .03, stand_h + ph * .3), (0, .06, -ph / 2 - stand_h / 2 + ph * .12), M['darkmetal'], .006))
    parts.append(box(name + '_foot', (.24, .18, .012), (0, .02, -ph / 2 - stand_h - .025), M['darkmetal'], .005))
    root = bpy.data.objects.new(name, None); S.collection.objects.link(root)
    for p in parts: p.parent = root
    root.location = (cx, cy, zc); root.rotation_euler = (0, 0, yaw)
    return root
monitor('mon_main', -.2, -.24, .597, .336, M['screen_main'])
monitor('mon_side', -.86, -.3, .597, .336, M['screen_side'], yaw=math.radians(28), portrait=True, stand_h=.06)

# 키보드 (75%)
kb_x, kb_y = -.25, -.55
box('kb_case', (.33, .125, .02), (kb_x, kb_y, DZ + .012), M['darkmetal'], .004)
for r in range(5):
    cols = 14 if r < 4 else 9
    for c in range(cols):
        kw = .0175 if not (r == 4 and c == 4) else .1
        x = kb_x - .155 + c * .0222 + (.004 * r)
        if r == 4 and c > 4: x += .085
        if x > kb_x + .158: continue
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x + kw / 2 - .009, kb_y + .046 - r * .0222, DZ + .029))
        k = bpy.context.object; k.scale = (kw, .0175, .012); bpy.ops.object.transform_apply(scale=True)
        obj_from(k, f'key{r}_{c}', M['keycap2'] if (r == 0 and c == 0) or (r == 2 and c == 13) else M['keycap'], .0025, 2)
# 마우스
bpy.ops.mesh.primitive_uv_sphere_add(radius=.03, location=(.03, -.55, DZ + .012)); ms = bpy.context.object
ms.scale = (.6, 1.05, .42); bpy.ops.object.transform_apply(scale=True); obj_from(ms, 'mouse', M['black'])
# 와콤 판 타블렛 + 펜
box('wacom', (.34, .22, .009), (.3, -.5, DZ + .005), M['black'], .006)
box('wacom_area', (.24, .155, .001), (.32, -.5, DZ + .0098), mat('wacom_area', (.03, .03, .033), .7), .001)
cyl('pen', .0055, .16, (.22, -.46, DZ + .012), M['black'], rot=(0, math.pi / 2, .4), verts=16)
# 스탠드 조명 (왼쪽 뒤)
lx, ly = -.58, -.14
cyl('lamp_base', .07, .02, (lx, ly, DZ + .01), M['darkmetal'], verts=48, bevel=.004)
a1 = cyl('lamp_arm1', .007, .42, (lx, ly + .06, DZ + .21), M['darkmetal'], rot=(math.radians(-18), 0, 0), verts=16)
a2 = cyl('lamp_arm2', .007, .36, (lx + .0, ly - .02, DZ + .48), M['darkmetal'], rot=(math.radians(62), 0, 0), verts=16)
hd = cyl('lamp_head', .055, .09, (lx, ly - .2, DZ + .51), M['darkmetal'], rot=(math.radians(-30), 0, 0), verts=48, r2=.022)
bpy.ops.mesh.primitive_uv_sphere_add(radius=.022, location=(lx, ly - .225, DZ + .47)); obj_from(bpy.context.object, 'lamp_bulb', M['lampbulb']).visible_shadow = False
hd.visible_shadow = False
# 헤드폰 거치대와 헤드폰
cyl('hp_base', .05, .012, (.52, -.38, DZ + .006), M['darkmetal'], verts=40)
cyl('hp_pole', .006, .26, (.52, -.38, DZ + .14), M['darkmetal'], verts=16)
bpy.ops.mesh.primitive_torus_add(major_radius=.085, minor_radius=.012, location=(.52, -.38, DZ + .2), rotation=(math.pi / 2, 0, math.pi / 2)); hb = bpy.context.object
obj_from(hb, 'hp_band', M['black'])
for sgn in (-1, 1):
    cyl(f'hp_cup{sgn}', .045, .035, (.52, -.38 + sgn * .085, DZ + .14), M['black'], rot=(math.pi / 2, 0, 0), verts=40, bevel=.008)
# 휴대폰, 포스트잇
box('phone', (.075, .155, .008), (.08, -.66, DZ + .004), M['bezel'], .006).rotation_euler = (0, 0, -.3)
box('sticky', (.05, .002, .05), (-.465, -.2555, .9), noisy('sticky', (.98, .85, .3), .8, 20, .03), .0005).rotation_euler = (0, 0, .05)
# 머그컵
cyl('mug', .042, .095, (-.72, -.56, DZ + .048), M['mug'], verts=48, bevel=.003)
cyl('tea', .037, .002, (-.72, -.56, DZ + .088), M['tea'], verts=32, bevel=0)
bpy.ops.mesh.primitive_torus_add(major_radius=.026, minor_radius=.007, location=(-.765, -.56, DZ + .05), rotation=(math.pi / 2, 0, 0)); obj_from(bpy.context.object, 'mug_handle', M['mug'])
# 작은 화분
cyl('pot', .05, .085, (.45, -.12, DZ + .043), M['pot'], verts=40, r2=.042, bevel=.004)
for i in range(14):
    a = i / 14 * math.tau + R.uniform(-.2, .2); r = R.uniform(.01, .04)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.03, location=(.45 + math.cos(a) * r, -.12 + math.sin(a) * r, DZ + .1 + R.uniform(0, .05)), rotation=(R.uniform(-.6, .6), R.uniform(-.6, .6), a))
    lf = bpy.context.object; lf.scale = (1.2, .35, .12); bpy.ops.object.transform_apply(scale=True); obj_from(lf, f'leaf{i}', M['leaf'])
# 책 몇 권 (책상 오른쪽 벽쪽)
bx = .02
for i in range(6):
    th = R.uniform(.018, .035); hh = R.uniform(.19, .25)
    box(f'book{i}', (th, .15, hh), (bx + .3, -.11, DZ + hh / 2), M['book'][i % len(M['book'])], .002); bx += th + .002
# 책상 위 노트와 메모
box('notebook', (.15, .21, .012), (-.6, -.42, DZ + .006), M['book'][1], .002).rotation_euler = (0, 0, .25)

# ───────────── 홈랩 랙 (책상 오른쪽, 10인치 오픈 랙) ─────────────
KX, KY = .98, -.42       # 랙 중심
KW, KD, KH = .32, .36, .78
U = .0445
for sx in (-1, 1):
    for sy in (-1, 1):
        box(f'rack_post{sx}{sy}', (.02, .02, KH), (KX + sx * KW / 2, KY + sy * KD / 2, KH / 2 + .03), M['darkmetal'], .002)
for z in (.03, KH + .03):
    box(f'rack_plate{z:.2f}', (KW + .02, KD + .02, .015), (KX, KY, z), M['darkmetal'], .003)
for sy in (-1, 1):
    pass
cyl('caster', .02, .02, (KX - KW / 2, KY - KD / 2, .01), M['rubber'], rot=(0, math.pi / 2, 0), verts=16)
def rack_unit(name, u0, units, m_front, depth=.3, body=None):
    z = .045 + u0 * U + units * U / 2
    b = box(name, (KW - .01, depth, units * U - .003), (KX, KY - KD / 2 + depth / 2, z + .03), body or M['darkmetal'], .003)
    f = plane(name + '_front', KW - .012, units * U - .005, (KX, KY - KD / 2 - .0015, z + .03), m_front)
    return b, f, z + .03
# 위에서부터: 패치 패널, 스위치, 미니PC 둘, 선반 위 NAS
units = []
patch = rack_unit('patch_panel', 13, 1, M['patch'], depth=.06)
sw = rack_unit('switch', 11, 1, M['switch'], depth=.2)
rack_unit('minipc1', 7, 2, M['minipc'], depth=.2)
rack_unit('minipc2', 4.5, 2, M['minipc2'], depth=.2)
rack_unit('nas', 0, 4, M['nas'], depth=.28)
box('rack_led', (KW - .03, .008, .006), (KX, KY - KD / 2 + .02, KH + .015), emit('led_strip', (.55, .7, 1.), 6), .001)
box('router', (.22, .14, .035), (KX - .02, KY + .02, KH + .055), M['white'], .008)
box('router_led', (.05, .002, .004), (KX - .02, KY - .051, KH + .06), emit('router_led', (.3, 1., .5), 20), .0005)
# 패치 케이블: 패치 패널 포트 → 스위치 포트 (짧은 고리)
pz, sz_ = patch[2], sw[2]
fy = KY - KD / 2 - .01
for i in range(15):
    t = (i + .5) / 16
    px = KX - (KW - .012) / 2 + .0542 * (KW - .012) / 2.4 * 2 + (KW - .012) * (130 / 2400 + (2400 - 260) / 2400 * t) - .054 * (KW - .012) / 2.4 * 2
    px = KX - (KW - .012) / 2 + (KW - .012) * (130 + (2400 - 260) / 16 * (i + .5)) / 2400
    sx = KX - (KW - .012) / 2 + (KW - .012) * (520 + (2400 - 640) / 16 * (i + .5)) / 2400
    c = M['cable'][[0, 0, 1, 0, 2, 0, 3, 0, 1, 4, 0, 5, 0, 2, 0][i]]
    sag = .03 + .012 * (i % 3)
    pts = [Vector((px, fy - .005, pz - .005)), Vector((px, fy - .035, pz - .01)), Vector(((px + sx) / 2, fy - .05 - sag, (pz + sz_) / 2 - .01)), Vector((sx, fy - .035, sz_ + .008)), Vector((sx, fy - .005, sz_))]
    curve_tube(f'patch_cable{i}', pts, .0022, c)
    box(f'plug_p{i}', (.008, .014, .007), (px, fy - .009, pz - .005), M['white'], .0015)
    box(f'plug_s{i}', (.008, .014, .007), (sx, fy - .009, sz_ + .001), M['white'], .0015)
# 전원선, 바닥 멀티탭
box('powerstrip', (.36, .06, .04), (.6, -.25, .02), M['white'], .006)
for i, (a, b2) in enumerate([((.98, -.3, .1), (.5, -.25, .03)), ((.95, -.25, .3), (.55, -.24, .03)), ((-.2, -.13, .75), (.62, -.25, .03)), ((-.86, -.2, .75), (.66, -.25, .03))]):
    a, b2 = Vector(a), Vector(b2)
    mid = (a + b2) / 2; mid.z = .02
    curve_tube(f'power{i}', [a, Vector((a.x, a.y + .03, max(.05, a.z - .3))), mid, b2], .0035, M['blackcable'])

# ───────────── 벽 장식: 액자, 선반 ─────────────
box('frame', (.42, .02, .3), (-1.6, -.012 - .5 * 0, 1.55), M['black'], .004).rotation_euler = (0, 0, 0)
box('shelf', (.6, .2, .02), (1.2, -.1, 1.45), M['desk'], .004)
for i in range(7):
    th = R.uniform(.02, .04); hh = R.uniform(.17, .24)
    box(f'shelf_book{i}', (th, .14, hh), (.98 + i * .045, -.1, 1.46 + hh / 2), M['book'][(i + 3) % len(M['book'])], .002)

# ───────────── 방 나머지: 고개를 돌리면 보이는 침대, 현관, 책장 (이름이 f_ 로 시작하면 'furn' 묶음으로 굽는다) ─────────────
M['linen'] = noisy('linen', (.80, .78, .74), .95, 24, .06, bump=.12)
M['duvet'] = noisy('duvet', (.22, .29, .36), .95, 18, .07, bump=.18)
M['book2'] = [noisy(f'cbook{i}', c, .75, 30, .05, bump=.02) for i, c in enumerate([(.42, .14, .12), (.16, .22, .3), (.7, .66, .58), (.2, .28, .22), (.55, .45, .25), (.12, .12, .13), (.78, .77, .74), (.35, .3, .26), (.5, .25, .2), (.24, .3, .38), (.62, .58, .5)])]
M['cork'] = noisy('cork', (.52, .38, .24), .9, 200, .15, bump=.3)
M['rug'] = noisy('rug', (.50, .46, .41), 1., 120, .12, bump=.35)
M['door'] = noisy('door', (.30, .31, .33), .45, 50, .03, metal=.4, bump=.01)
M['tile'] = noisy('tile', (.42, .42, .41), .35, 30, .06, bump=.02)
M['oak'] = wood('oak', (.62, .47, .32), (.44, .31, .19), (1, 20, 1), .45)
M['wallpad'] = img_mat('wallpad', T + 'wallpad.png', emissive_main=1.4, glossy_screen=True)
M['doorlock'] = img_mat('doorlock', T + 'doorlock.png', .35, T + 'doorlock_em.png', 6, metal=.3)
M['lampshade'] = emit('lampshade', (1., .62, .34), 3.5)
for i in range(3): M[f'photo{i}'] = img_mat(f'photo{i}', T + f'photo{i}.png', .5)

def turn(o, r):
    """물체 중심을 기준으로 돌린다 (box 등은 정점이 월드 좌표에 있고 원점이 0이라 그냥 돌리면 자리가 바뀐다)."""
    from mathutils import Matrix, Euler
    c = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
    o.data.transform(Matrix.Translation(-c)); o.location = c; o.rotation_euler = Euler(r)
    return o

def soft_box(name, size, loc, m, r=.04, noise=0., seed=0):
    """매트리스·베개처럼 모서리가 둥글고 표면이 살짝 울퉁불퉁한 상자."""
    o = box(name, size, loc, m, 0)
    sub = o.modifiers.new('sub', 'SUBSURF'); sub.levels = 2; sub.render_levels = 2
    bv = o.modifiers.new('bevel', 'BEVEL'); bv.width = r; bv.segments = 4
    o.modifiers.move(1, 0)
    if noise:
        tex = bpy.data.textures.new(name + '_n', 'CLOUDS'); tex.noise_scale = .25
        dp = o.modifiers.new('disp', 'DISPLACE'); dp.texture = tex; dp.strength = noise; dp.mid_level = .5
    return o

def drape(name, x0, x1, y0, y1, ztop, hang, m, nx=60, ny=70, fold_seed=3):
    """침대 위에 덮인 이불: 윗면은 평평하게 잔주름, 옆은 아래로 떨어진다."""
    rr = random.Random(fold_seed)
    waves = [(rr.uniform(3, 8), rr.uniform(1.5, 5), rr.uniform(0, 6), rr.uniform(.002, .006)) for _ in range(6)]
    bm = bmesh.new(); grid = []
    ov = hang + .06   # 옆으로 늘어진 폭
    for j in range(ny + 1):
        v = j / ny; row = []
        for i in range(nx + 1):
            u = i / nx
            x = (x0 - ov) + (x1 - x0 + 2 * ov) * u
            y = y0 + (y1 - y0) * v
            dx = max(x0 - x, 0, x - x1)   # 매트리스 밖으로 나간 거리
            z = ztop + sum(a * math.sin(fx * x * 6.28 + fy * y * 6.28 + ph) for fx, fy, ph, a in waves)
            if dx > 0:   # 모서리에서 둥글게 꺾여 아래로 떨어진다
                sgn = 1 if x > x1 else -1; edge = x1 if x > x1 else x0
                k = min(dx / .06, 1.)
                x = edge + sgn * (.035 * math.sin(k * math.pi / 2) + .006 * math.sin(y * 40 + dx * 9))
                z = z - .035 * (1 - math.cos(k * math.pi / 2)) - max(0., dx - .06)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(ny):
        for i in range(nx): bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); o = bpy.data.objects.new(name, me); S.collection.objects.link(o)
    o.data.materials.append(m); so = o.modifiers.new('s', 'SOLIDIFY'); so.thickness = .025; so.offset = -1
    for p in o.data.polygons: p.use_smooth = True
    return o

# 침대 (왼쪽 벽, 머리는 뒤쪽 벽)
BX0, BX1, BY0, BY1 = RX0 + .02, RX0 + 1.14, RY0 + .04, RY0 + 2.12
box('f_bed_frame', (BX1 - BX0, BY1 - BY0, .2), ((BX0 + BX1) / 2, (BY0 + BY1) / 2, .17), M['oak'], .008)
for x in (BX0 + .05, BX1 - .05):
    for y in (BY0 + .05, BY1 - .05): box(f'f_bed_leg{x:.1f}{y:.1f}', (.05, .05, .08), (x, y, .04), M['oak'], .004)
box('f_headboard', (BX1 - BX0, .05, .62), ((BX0 + BX1) / 2, BY0 + .025, .55), M['oak'], .01)
soft_box('f_mattress', (BX1 - BX0 - .04, BY1 - BY0 - .1, .2), ((BX0 + BX1) / 2, (BY0 + BY1) / 2 + .02, .37), M['linen'], .05)
drape('f_duvet', BX0 + .02, BX1 - .02, BY0 + .62, BY1 - .1, .52, .3, M['duvet'])
# 이불 끝을 접어 둔 단
soft_box('f_duvet_fold', (BX1 - BX0 + .02, .22, .05), ((BX0 + BX1) / 2, BY0 + .7, .5), M['duvet'], .025, .01)
for k, x in enumerate(((BX0 + BX1) / 2 - .24, (BX0 + BX1) / 2 + .26)):
    turn(soft_box(f'f_pillow{k}', (.48, .3, .12), (x, BY0 + .3, .53), M['linen'], .06, .012), (math.radians(-8), 0, R.uniform(-.08, .08)))
# 침대 옆 협탁과 작은 스탠드 (따뜻한 빛 하나 더)
NX, NY = BX1 + .26, RY0 + .26
box('f_nightstand', (.4, .36, .48), (NX, NY, .24), M['oak'], .008)
box('f_nightstand_drawer', (.34, .006, .16), (NX, NY + .182, .34), M['oak'], .004)
cyl('f_ns_knob', .012, .02, (NX, NY + .19, .34), M['metal'], rot=(math.pi / 2, 0, 0), verts=16)
cyl('f_nlamp_base', .06, .14, (NX - .06, NY - .02, .55), M['mug'], verts=40, r2=.045, bevel=.004)
cyl('f_nlamp_shade', .11, .15, (NX - .06, NY - .02, .69), M['lampshade'], verts=48, r2=.08, bevel=0).visible_shadow = False
turn(box('f_ns_book', (.16, .22, .025), (NX + .08, NY + .02, .4925), M['book'][0], .002), (0, 0, .2))
turn(box('f_ns_phone', (.07, .15, .008), (NX + .1, NY + .05, .51), M['bezel'], .006), (0, 0, -.15))
# 침대 위 액자 두 개 (사진은 창밖 야경 사진)
for i, (x, z, w, h) in enumerate([(BX0 + .3, 1.32, .36, .27), (BX0 + .74, 1.4, .28, .37)]):
    box(f'f_frame{i}', (w + .03, .02, h + .03), (x, RY0 + .012, z), M['black'], .003)
    plane(f'f_photo{i}', w, h, (x, RY0 + .0235, z), M[f'photo{i if i < 2 else 0}'], rot=(math.pi / 2, 0, math.pi))
box('f_frame2', (.02, .44, .33), (RX0 + .012, RY0 + 2.6, 1.5), M['black'], .003)
plane('f_photo2', .41, .30, (RX0 + .0235, RY0 + 2.6, 1.5), M['photo2'], rot=(math.pi / 2, 0, math.pi / 2))
# 침대 위 벽 선반 (왼쪽 벽): 책 몇 권, 작은 화분, 사진 한 장
WSY0, WSY1, WSZ = -2.95, -1.75, 1.22
box('f_wshelf', (.18, WSY1 - WSY0, .025), (RX0 + .09, (WSY0 + WSY1) / 2, WSZ), M['oak'], .004)
for y in (WSY0 + .15, WSY1 - .15): box(f'f_wshelf_br{y:.1f}', (.12, .02, .1), (RX0 + .06, y, WSZ - .06), M['darkmetal'], .003)
yb = WSY0 + .06
for k in range(7):
    th = R.uniform(.02, .04); hh = R.uniform(.17, .23)
    box(f'f_wbook{k}', (.14, th, hh), (RX0 + .09, yb + th / 2, WSZ + .0125 + hh / 2), M['book2'][(k * 3) % len(M['book2'])], .002); yb += th + .002
turn(box('f_wbook_lean', (.14, .03, .21), (RX0 + .09, yb + .05, WSZ + .0125 + .1), M['book2'][4], .002), (math.radians(-18), 0, 0))
cyl('f_wpot', .045, .08, (RX0 + .09, WSY0 + .62, WSZ + .053), M['white'], verts=32, r2=.038, bevel=.003)
for i in range(9):   # 늘어지는 덩굴 식물
    a = i / 9 * math.tau
    pts = [Vector((RX0 + .09 + math.cos(a) * .02, WSY0 + .62 + math.sin(a) * .02, WSZ + .09)), Vector((RX0 + .12 + math.cos(a) * .06, WSY0 + .62 + math.sin(a) * .07, WSZ + .05)),
           Vector((RX0 + .17 + R.uniform(0, .04), WSY0 + .62 + math.sin(a) * .1, WSZ - .1 - R.uniform(0, .25)))]
    curve_tube(f'f_vine{i}', pts, .0025, M['leaf'], res=8)
    for t in range(5):
        p_ = pts[1].lerp(pts[2], t / 5) if t else pts[1]
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.018, segments=10, ring_count=6, location=p_, rotation=(R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(0, 6)))
        lf = bpy.context.object; lf.scale = (1., .6, .15); bpy.ops.object.transform_apply(scale=True); obj_from(lf, f'f_vleaf{i}_{t}', M['leaf'])
box('f_wframe', (.02, .16, .2), (RX0 + .1, WSY1 - .22, WSZ + .1125), M['black'], .003)
plane('f_wphoto', .13, .17, (RX0 + .1115, WSY1 - .22, WSZ + .1125), M['photo1'], rot=(math.pi / 2, 0, math.pi / 2))
# 러그
soft_box('f_rug', (1.5, 1.05, .012), (.05, -2.2, .006), M['rug'], .006)

# 현관 (뒤쪽 벽): 철문, 도어락, 신발장, 월패드
DOX0, DOX1, DOH = .3, 1.2, 2.08
box('f_doorframe_l', (.05, .08, DOH + .05), (DOX0 - .025, RY0 + .04, (DOH + .05) / 2), M['frame'], .004)
box('f_doorframe_r', (.05, .08, DOH + .05), (DOX1 + .025, RY0 + .04, (DOH + .05) / 2), M['frame'], .004)
box('f_doorframe_t', (DOX1 - DOX0 + .1, .08, .05), ((DOX0 + DOX1) / 2, RY0 + .04, DOH + .025), M['frame'], .004)
box('f_door', (DOX1 - DOX0, .05, DOH), ((DOX0 + DOX1) / 2, RY0 + .025, DOH / 2), M['door'], .006)
for z in (.5, 1.55): box(f'f_door_rib{z}', (DOX1 - DOX0 - .16, .006, .38), ((DOX0 + DOX1) / 2, RY0 + .052, z), M['door'], .004)
box('f_doorlock', (.075, .03, .15), (DOX1 - .12, RY0 + .065, 1.05), M['darkmetal'], .006)
plane('f_doorlock_face', .06, .108, (DOX1 - .12, RY0 + .0805, 1.06), M['doorlock'], rot=(math.pi / 2, 0, math.pi))
box('f_door_handle', (.13, .025, .022), (DOX1 - .17, RY0 + .1, .93), M['metal'], .008)
box('f_door_closer', (.3, .06, .06), (DOX1 - .25, RY0 + .08, DOH - .06), M['darkmetal'], .01)
# 현관 바닥 타일과 단 (한 단 낮은 느낌으로 가장자리에 몰딩)
box('f_entry_tile', (DOX1 - DOX0 + .55, .7, .01), ((DOX0 + DOX1) / 2 + .2, RY0 + .35, .005), M['tile'], .002)
box('f_entry_edge', (DOX1 - DOX0 + .55, .04, .03), ((DOX0 + DOX1) / 2 + .2, RY0 + .72, .015), M['oak'], .004)
# 신발 두 켤레
for k, (x, y, a) in enumerate([(.62, RY0 + .3, .1), (.74, RY0 + .32, -.05), (1.0, RY0 + .42, .3), (1.11, RY0 + .4, .2)]):
    turn(soft_box(f'f_shoe{k}', (.1, .27, .075), (x, y, .05), M['white'] if k < 2 else M['black'], .03), (0, 0, a))
# 신발장 (오른쪽 벽, 현관 옆)
SX0 = RX1 - .38
box('f_shoecab', (.36, .9, 1.0), (SX0 + .18, RY0 + .6, .52), M['white'], .006)
for k in range(2): box(f'f_shoecab_door{k}', (.006, .44, .96), (SX0 - .003, RY0 + .375 + k * .45, .52), M['white'], .004)
for k in range(2): box(f'f_shoecab_pull{k}', (.012, .012, .12), (SX0 - .01, RY0 + .58 + k * .04, .85), M['metal'], .003)
box('f_tray', (.2, .14, .015), (SX0 + .17, RY0 + .5, 1.03), M['oak'], .004)
cyl('f_keys', .015, .006, (SX0 + .15, RY0 + .48, 1.043), M['metal'], verts=16)
# 신발장 위 코르크 보드와 꽂아 둔 메모
box('f_cork', (.015, .6, .45), (RX1 - .008, RY0 + .6, 1.45), M['cork'], .004)
for k, (dy, dz, w, h, a) in enumerate([(-.18, .08, .12, .16, .05), (-.02, .1, .1, .1, -.08), (.15, .06, .14, .1, .03), (-.12, -.11, .1, .13, -.04), (.1, -.1, .15, .11, .07)]):
    pc = M['mattepaper'] if k % 2 == 0 else noisy(f'sticky{k}', [(.98, .85, .3), (.6, .8, .95), (.98, .7, .7)][k % 3], .8, 20, .03)
    turn(box(f'f_note{k}', (.002, w, h), (RX1 - .017, RY0 + .6 + dy, 1.45 + dz), pc, .0005), (a, 0, 0))
    cyl(f'f_pin{k}', .005, .01, (RX1 - .02, RY0 + .6 + dy, 1.45 + dz + h / 2 - .02), M['cable'][k % 6], rot=(0, math.pi / 2, 0), verts=12, bevel=.001)
# 월패드와 스위치 (문 왼쪽)
box('f_wallpad', (.2, .02, .14), (DOX0 - .3, RY0 + .01, 1.38), M['white'], .006)
plane('f_wallpad_screen', .16, .1, (DOX0 - .3, RY0 + .0205, 1.385), M['wallpad'], rot=(math.pi / 2, 0, math.pi))
box('f_lightswitch', (.08, .012, .12), (DOX0 - .3, RY0 + .006, 1.12), M['white'], .004)
# 오른쪽 벽: 키 큰 책장
CX0, CY0, CY1, CH = RX1 - .32, -2.05, -1.05, 1.86
box('f_case_l', (.32, .025, CH), (CX0 + .16, CY0, CH / 2), M['oak'], .003)
box('f_case_r', (.32, .025, CH), (CX0 + .16, CY1, CH / 2), M['oak'], .003)
box('f_case_back', (.012, CY1 - CY0, CH), (RX1 - .008, (CY0 + CY1) / 2, CH / 2), M['oak'], .002)
SH = [.04, .42, .8, 1.16, 1.5, CH - .012]
for k, z in enumerate(SH): box(f'f_case_shelf{k}', (.32, CY1 - CY0, .025), (CX0 + .16, (CY0 + CY1) / 2, z), M['oak'], .003)
for k in range(4):   # 칸마다 책을 세우고 끝에 몇 권은 눕힌다
    z0 = SH[k] + .0125; y = CY0 + .03; nb = 0
    while y < CY1 - .14 - (k % 2) * .25:
        th = R.uniform(.018, .042); hh = R.uniform(.2, min(.33, SH[k + 1] - z0 - .03))
        box(f'f_cbook{k}_{nb}', (R.uniform(.17, .23), th, hh), (CX0 + .14, y + th / 2, z0 + hh / 2), M['book2'][R.randrange(len(M['book2']))], .002)
        y += th + .002; nb += 1
        if R.random() < .1: y += .03
    for j in range(R.randint(1, 3)):
        turn(box(f'f_cflat{k}_{j}', (.2, .26, .028), (CX0 + .14, CY1 - .16, z0 + .014 + j * .03), M['book2'][R.randrange(len(M['book2']))], .002), (0, 0, R.uniform(-.1, .1)))
# 맨 윗칸: 화분 하나, 필름 카메라, 작은 스피커
z5 = SH[4] + .0125
cyl('f_case_pot', .07, .12, (CX0 + .15, CY0 + .2, z5 + .06), M['pot'], verts=40, r2=.055, bevel=.004)
for i in range(18):
    a = i / 18 * math.tau + R.uniform(-.2, .2); r = R.uniform(.01, .05)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.04, location=(CX0 + .15 + math.cos(a) * r, CY0 + .2 + math.sin(a) * r, z5 + .16 + R.uniform(0, .07)), rotation=(R.uniform(-.7, .7), R.uniform(-.7, .7), a))
    lf = bpy.context.object; lf.scale = (1.2, .35, .12); bpy.ops.object.transform_apply(scale=True); obj_from(lf, f'f_case_leaf{i}', M['leaf'])
box('f_camera', (.13, .05, .08), (CX0 + .15, CY0 + .55, z5 + .04), M['black'], .008)
cyl('f_camera_lens', .025, .04, (CX0 + .1, CY0 + .55, z5 + .04), M['darkmetal'], rot=(0, math.pi / 2, 0), verts=32)
box('f_speaker', (.14, .14, .2), (CX0 + .16, CY0 + .82, z5 + .1), M['oak'], .01)
cyl('f_speaker_cone', .04, .01, (CX0 + .085, CY0 + .82, z5 + .12), M['black'], rot=(0, math.pi / 2, 0), verts=32)
# 벽걸이 에어컨 (오른쪽 벽 위), 천장 등(꺼짐)
soft_box('f_aircon', (.24, .86, .28), (RX1 - .13, -1.55, 2.08), M['white'], .03)
box('f_aircon_vent', (.01, .76, .03), (RX1 - .255, -1.55, 1.96), M['black'], .004)
cyl('f_ceiling_light', .26, .05, (0, -1.7, RH - .025), mat('diffuser', (.92, .92, .9), .5), verts=64, bevel=.01)
cyl('f_smoke', .05, .03, (.9, -2.6, RH - .015), M['white'], verts=32, bevel=.006)

# ───────────── 조명 ─────────────
W = S.world = bpy.data.worlds.new('night'); W.use_nodes = True
W.node_tree.nodes['Background'].inputs['Color'].default_value = (.008, .01, .022, 1); W.node_tree.nodes['Background'].inputs['Strength'].default_value = 1
def light(name, kind, loc, rot, energy, color, size=.1, spot=None):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.size = size
    elif kind in ('POINT', 'SPOT'): ld.shadow_soft_size = size
    if spot: ld.spot_size = spot[0]; ld.spot_blend = spot[1]
    o = bpy.data.objects.new(name, ld); o.location = loc; o.rotation_euler = rot; S.collection.objects.link(o)
    o.visible_camera = False; o.visible_glossy = False; o.visible_transmission = False; return o
# 스탠드 빛 (따뜻한 2700K)
light('lamp_spot', 'SPOT', (lx, ly - .235, DZ + .455), (math.radians(28), 0, 0), 55, (1., .66, .38), .02, (math.radians(115), .7))
light('lamp_fill', 'POINT', (lx, ly - .23, DZ + .5), (0, 0, 0), 4, (1., .7, .42), .04)
# 창밖 밤하늘·도시에서 들어오는 푸른 빛
light('sky_in', 'AREA', ((WX0 + WX1) / 2, .5, (WZ0 + WZ1) / 2 + .2), (math.radians(-90), 0, 0), 25, (.45, .55, 1.), WX1 - WX0)
# 천장 간접등(꺼진 방의 은은한 반사광 대신 아주 약하게)
light('room_bounce', 'AREA', (0, -1.8, RH - .05), (0, 0, 0), 1.5, (.7, .72, .9), 2.)
# 랙 LED가 비치는 작은 빛
light('rack_glow', 'POINT', (KX, KY - KD / 2 - .1, .5), (0, 0, 0), .6, (.4, 1., .55), .05)
# 침대 옆 스탠드 (방 뒤쪽을 따뜻하게)
light('nlamp', 'POINT', (NX - .06, NY - .02, .69), (0, 0, 0), 9, (1., .62, .34), .08)
# 월패드 화면이 비치는 아주 약한 빛
light('wallpad_glow', 'AREA', (DOX0 - .3, RY0 + .1, 1.38), (math.radians(90), 0, 0), .4, (.6, .75, 1.), .15)
light('rack_fill', 'AREA', (KX - .45, KY - .75, .7), (math.radians(80), 0, math.radians(-40)), 4, (.55, .62, 1.), .5)

# ───────────── 카메라 ─────────────
cam = bpy.data.cameras.new('cam'); cam.lens = 24; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 1.8
co = bpy.data.objects.new('cam', cam); S.collection.objects.link(co); S.camera = co
CAMS = {
    'main': ((.32, -2.0, 1.2), (.2, -.3, .92), 1.75),
    'rack': ((.55, -1.2, .75), (KX, KY - .1, .55), 1.0),
    # 웹 카메라 자리에서 고개를 돌린 모습 확인용
    'left': ((.32, -2.0, 1.2), (-1.9, -2.4, .9), 2.0),
    'back': ((.32, -2.0, 1.2), (.4, -3.4, 1.0), 1.4),
    'right': ((.32, -2.0, 1.2), (1.7, -2.0, 1.0), 1.4),
    'bed': ((.2, -1.2, 2.0), (-1.3, -3.0, .4), 2.0),
}
pos, tgt, focus = CAMS[A['cam']]
co.location = pos
d = Vector(tgt) - Vector(pos); co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
cam.dof.focus_distance = focus

# ───────────── 렌더 설정 ─────────────
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'
S.cycles.samples = int(A['samples']); S.cycles.use_denoising = True; S.cycles.denoiser = 'OPENIMAGEDENOISE'
S.cycles.max_bounces = 8; S.cycles.diffuse_bounces = 4; S.cycles.glossy_bounces = 3; S.cycles.transmission_bounces = 6
S.cycles.sample_clamp_indirect = 8; S.cycles.blur_glossy = 1.0
w, h = map(int, A['res'].split('x')); S.render.resolution_x, S.render.resolution_y = w, h; S.render.resolution_percentage = 100
S.view_settings.view_transform = 'AgX'
try: S.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
S.view_settings.exposure = .3
S.render.filepath = A['out']; S.render.image_settings.file_format = 'PNG'
if A['blend']: bpy.ops.wm.save_as_mainfile(filepath=A['blend'])
if A.get('norender'): sys.exit(0)
import time; t = time.time()
bpy.ops.render.render(write_still=True)
print('rendered in', round(time.time() - t, 1), 's ->', A['out'])
