# 밤의 서재 — 책장으로 둘러싼 모퉁이 책상. Blender(bpy)로 방을 만들고 Cycles로 미리보기를 렌더한다.
# 실행: blender -b --python build.py -- [--samples N] [--res WxH] [--out file] [--blend file] [--cam main|left|right|back]
#       또는 pip bpy로 python build.py ...
# 좌표: 미터, Z 위. 북쪽 벽(y=0)에 책상, 서쪽 벽(x=-2)에 창, 동·남·서쪽 벽에 책장. 카메라는 의자 뒤에서 북쪽을 본다.
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
if HERE not in _sys.path: _sys.path.insert(0, HERE)
import importlib, lib; importlib.reload(lib)
from lib import *
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler

A = dict(samples='64', res='1600x1000', out=HERE + 'out/render.png', blend='', cam='main', render='')
for i, a in enumerate(_sys.argv):
    if a.startswith('--') and len(a) > 2 and i + 1 < len(_sys.argv): A[a[2:]] = _sys.argv[i + 1]
T = HERE + 'tex/'
P = HERE + 'tex/ph/'           # Poly Haven 텍스처 (fetch.py가 받아 둔다)
R = random.Random(23)
S = reset()
S.unit_settings.system = 'METRIC'
rad = math.radians

# ───────────── 방 크기 ─────────────
X0, X1, Y0, Y1, H = -2.0, 2.0, -4.4, 0.0, 2.75
TW = .15                                   # 벽 두께
WY0, WY1, WZ0, WZ1 = -2.30, -1.22, .86, 2.30   # 서쪽 벽 창 구멍 (y 범위, 높이 범위)
WAIN = .92                                 # 징두리 판벽 높이

# ───────────── 재질 ─────────────
MAH = wood_set('mahogany', (.135, .05, .027), (.05, .017, .009), rough=.36, coat=.2)
MAH_D = wood_set('mahogany_dark', (.085, .032, .018), (.035, .012, .007), rough=.42, coat=.15)
WAL = wood_set('walnut', (.16, .085, .045), (.06, .03, .016), rough=.45, coat=.1)
M = dict(
    wall=noisy('wall_paint', (.062, .066, .045), .85, 5, .05, bump=.08),
    plaster=noisy('plaster', (.32, .28, .21), .9, 4, .04, bump=.05),
    brass=noisy('brass', (.72, .5, .2), .3, 120, .08, metal=1., bump=.01),
    brass_old=noisy('brass_aged', (.5, .34, .13), .42, 90, .15, metal=1., bump=.02),
    black=noisy('black_plastic', (.015, .015, .017), .42, 60, .05, bump=.02),
    matte_black=noisy('powder_steel', (.02, .02, .022), .55, 80, .06, metal=.6, bump=.03),
    bezel=mat('bezel', (.01, .01, .012), .3, 0, .5),
    alu=noisy('aluminium', (.55, .56, .58), .3, 80, .04, metal=1., bump=.01),
    fabric=noisy('chair_fabric', (.025, .025, .028), .9, 140, .12, bump=.2),
    mesh=noisy('chair_mesh', (.02, .02, .022), .8, 300, .2, bump=.3),
    rubber=mat('rubber', (.015, .015, .015), .8),
    keycap=noisy('keycap_cream', (.62, .58, .48), .55, 60, .04, bump=.01),
    keycap2=noisy('keycap_grey', (.30, .29, .26), .55, 60, .04, bump=.01),
    keycap_red=mat('keycap_red', (.6, .08, .04), .5),
    ceramic=mat('ceramic', (.78, .74, .66), .15, 0, .6),
    coffee=mat('coffee', (.035, .015, .006), .05),
    paper=noisy('paper', (.72, .66, .52), .9, 20, .04, bump=.02),
    leather=noisy('leather_brown', (.18, .07, .03), .5, 40, .12, bump=.1),
    deskpad=noisy('desk_mat', (.03, .028, .025), .8, 90, .06, bump=.05),
    pot=noisy('terracotta', (.42, .16, .07), .75, 30, .1, bump=.15),
    soil=noisy('soil', (.03, .02, .012), .95, 60, .2, bump=.3),
    leaf=noisy('leaf', (.04, .16, .035), .45, 20, .15, bump=.05),
    leaf2=noisy('leaf_light', (.10, .26, .05), .45, 20, .15, bump=.05),
    succulent=noisy('succulent', (.18, .30, .22), .55, 20, .1, bump=.03),
    snake=noisy('snake_plant', (.06, .16, .05), .4, 30, .2, bump=.04),
    cord=mat('cord', (.02, .018, .015), .5),
    cable=mat('cable', (.012, .012, .014), .45),
    cable_blue=mat('cable_blue', (.02, .06, .25), .4),
    glass_clear=glass('glass_clear', (.95, .97, 1.)),
    window_glass=glass('window_glass', (.92, .95, 1.0), drops=T + 'droplets.png'),
    shade=colored_glass('green_glass', (.01, .22, .05), .6),
    bulb=emit('bulb_warm', (1., .62, .28), 18.),
    bulb_dim=emit('sconce_glow', (1., .7, .4), 6.),
    led_blue=emit('led_blue', (.05, .35, 1.), 25.),
    led_green=emit('led_green', (.1, 1., .3), 20.),
    stand=noisy('monitor_stand', (.035, .035, .038), .45, 80, .04, metal=.8, bump=.01),
    gilt=noisy('gilt_frame', (.45, .3, .1), .35, 50, .1, metal=1., bump=.02),
    lampshade=noisy('lampshade_linen', (.62, .5, .36), .9, 120, .06, bump=.1),
    globe=noisy('globe_paper', (.42, .36, .22), .5, 8, .25, bump=.05),
)
M['books'] = book_mat()
M['floor'] = tiled_mat('floor_parquet', P + 'herringbone_parquet', 1 / 3.4, tint=(.42, .25, .17), rough_mul=.8) if _os.path.isdir(P + 'herringbone_parquet') else wood('floor_parquet', (.16, .08, .04), (.07, .033, .016), 'X', .4, 1.)
M['rug'] = img_mat('persian_rug', T + 'rug.png', .95, fallback=(.25, .05, .03))
M['rug_fringe'] = noisy('rug_fringe', (.55, .5, .4), .95, 200, .2, bump=.3)
M['screen_main'] = img_mat('screen_main', T + 'screen_main.png', emissive_main=3.0, glossy_screen=True, fallback=(.05, .06, .09))
M['screen_side'] = img_mat('screen_side', T + 'screen_side.png', emissive_main=2.6, glossy_screen=True, fallback=(.05, .06, .09))
M['screen_right'] = img_mat('screen_right', T + 'screen_right.png', emissive_main=2.6, glossy_screen=True, fallback=(.05, .06, .09))
M['laptop_screen'] = img_mat('laptop_screen', T + 'screen_laptop.png', emissive_main=1.8, glossy_screen=True, fallback=(.05, .06, .09))
M['rack_front'] = img_mat('rack_unit', T + 'rack_unit.png', .45, T + 'rack_unit_em.png', 10, metal=.4, fallback=(.03, .03, .035))
M['outside'] = img_mat('outside', T + 'outside.png', emissive_main=1.4, fallback=(.01, .012, .02))
PRINTS = [img_mat(f'print{i}', T + f'print{i}.png', .8, fallback=(.6, .55, .45)) for i in range(6)]
NOTES = [img_mat(f'note{i}', T + f'note{i}.png', .85, fallback=(.95, .82, .3)) for i in range(6)]

# ───────────── 벽 좌표계 ─────────────
# 안에서 벽을 바라볼 때: o = 왼쪽 끝 바닥, r = 오른쪽, n = 방 안쪽. (u, d, z) → 세계 좌표
WALLS = {
    'N': (Vector((X0, Y1, 0)), Vector((1, 0, 0)), Vector((0, -1, 0)), 0.),
    'E': (Vector((X1, Y1, 0)), Vector((0, -1, 0)), Vector((-1, 0, 0)), -math.pi / 2),
    'S': (Vector((X1, Y0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), math.pi),
    'W': (Vector((X0, Y0, 0)), Vector((0, 1, 0)), Vector((1, 0, 0)), math.pi / 2),
}
def wp(w, u, d, z):
    o, r, n, _ = WALLS[w]; return o + r * u + n * d + Vector((0, 0, z))
def wsize(w, su, sd, sz):
    _, r, n, _ = WALLS[w]
    return (abs(r.x) * su + abs(n.x) * sd, abs(r.y) * su + abs(n.y) * sd, sz)
def wbox(name, w, u0, u1, d0, d1, z0, z1, m=None, bevel=.003, wset=None):
    """벽 좌표의 상자 (u0~u1, 벽에서 d0~d1 떨어짐, z0~z1)."""
    c = wp(w, (u0 + u1) / 2, (d0 + d1) / 2, (z0 + z1) / 2)
    return box(name, wsize(w, abs(u1 - u0), abs(d1 - d0), abs(z1 - z0)), c, m, bevel, wset=wset)

# ───────────── 바닥, 천장, 벽 ─────────────
box('floor', (X1 - X0 + .3, Y1 - Y0 + .3, .04), ((X0 + X1) / 2, (Y0 + Y1) / 2, -.02), M['floor'], 0)
box('ceiling', (X1 - X0 + .3, Y1 - Y0 + .3, .04), ((X0 + X1) / 2, (Y0 + Y1) / 2, H + .02), M['plaster'], 0)
box('wall_n', (X1 - X0 + 2 * TW, TW, H), ((X0 + X1) / 2, Y1 + TW / 2, H / 2), M['wall'], 0)
box('wall_s', (X1 - X0 + 2 * TW, TW, H), ((X0 + X1) / 2, Y0 - TW / 2, H / 2), M['wall'], 0)
box('wall_e', (TW, Y1 - Y0, H), (X1 + TW / 2, (Y0 + Y1) / 2, H / 2), M['wall'], 0)
# 서쪽 벽: 창 구멍 둘레 네 조각
box('wall_w_s', (TW, WY0 - Y0, H), (X0 - TW / 2, (Y0 + WY0) / 2, H / 2), M['wall'], 0)
box('wall_w_n', (TW, Y1 - WY1, H), (X0 - TW / 2, (WY1 + Y1) / 2, H / 2), M['wall'], 0)
box('wall_w_b', (TW, WY1 - WY0, WZ0), (X0 - TW / 2, (WY0 + WY1) / 2, WZ0 / 2), M['wall'], 0)
box('wall_w_t', (TW, WY1 - WY0, H - WZ1), (X0 - TW / 2, (WY0 + WY1) / 2, (WZ1 + H) / 2), M['wall'], 0)

# 징두리 판벽 + 몰딩 (책장이 없는 벽 구간에만): 판, 테두리 틀, 위 가로대(chair rail), 걸레받이
def wainscot(w, u0, u1, skip=(), top=WAIN):
    WAIN_ = top
    _, r, n, _ = WALLS[w]
    wbox(f'wain_{w}_{u0:.2f}', w, u0, u1, 0, .012, 0, WAIN_, MAH_D['Z'], 0)
    wbox(f'base_{w}_{u0:.2f}', w, u0, u1, 0, .022, 0, .14, MAH_D['X'] if abs(r.x) else MAH_D['Y'], .004)
    wbox(f'rail_{w}_{u0:.2f}', w, u0, u1, 0, .035, WAIN_ - .03, WAIN_ + .01, MAH['X'] if abs(r.x) else MAH['Y'], .006)
    # 판 테두리: 일정 간격의 세로 틀과 가로 틀
    nseg = max(1, round((u1 - u0) / .62)); sw = (u1 - u0) / nseg
    for i in range(nseg + 1):
        u = u0 + i * sw
        if any(a <= u <= b for a, b in skip): continue
        wbox(f'stile_{w}_{u0:.2f}_{i}', w, max(u0, u - .03), min(u1, u + .03), .012, .024, .14, WAIN_ - .03, MAH_D['Z'], .003)
    for z in (.2, WAIN_ - .1):
        wbox(f'railp_{w}_{u0:.2f}_{z}', w, u0, u1, .012, .024, z - .025, z + .025, MAH_D['X'] if abs(r.x) else MAH_D['Y'], .003)

# 천장 테두리 몰딩(크라운)
def crown(w, u0, u1):
    _, r, n, _ = WALLS[w]
    ws = MAH['X'] if abs(r.x) else MAH['Y']
    wbox(f'crown_a_{w}', w, u0, u1, 0, .07, H - .16, H, ws, .008)
    wbox(f'crown_b_{w}', w, u0, u1, 0, .11, H - .06, H, ws, .01)
    wbox(f'crown_c_{w}', w, u0, u1, 0, .04, H - .24, H - .16, ws, .006)

# ───────────── 격자 천장 (coffered) ─────────────
def coffered():
    nx, ny = 4, 4
    for i in range(nx + 1):
        x = X0 + (X1 - X0) * i / nx
        box(f'beam_x{i}', (.14, Y1 - Y0, .14), (x, (Y0 + Y1) / 2, H - .07), MAH['Y'], .01)
    for j in range(ny + 1):
        y = Y0 + (Y1 - Y0) * j / ny
        box(f'beam_y{j}', (X1 - X0, .14, .14), ((X0 + X1) / 2, y, H - .07), MAH['X'], .01)
    # 칸마다 안쪽 작은 테 몰딩
    for i in range(nx):
        for j in range(ny):
            cx = X0 + (X1 - X0) * (i + .5) / nx; cy = Y0 + (Y1 - Y0) * (j + .5) / ny
            w = (X1 - X0) / nx - .14; d = (Y1 - Y0) / ny - .14
            for k, (sx, sy, ox, oy) in enumerate([(w, .03, 0, d / 2 - .015), (w, .03, 0, -d / 2 + .015), (.03, d, w / 2 - .015, 0), (.03, d, -w / 2 + .015, 0)]):
                box(f'coffer_{i}{j}{k}', (sx, sy, .035), (cx + ox, cy + oy, H - .0175), MAH_D['X'] if sx > sy else MAH_D['Y'], .004)
coffered()

# ───────────── 창 (서쪽 벽, 위아래 미닫이 6+6 칸) ─────────────
def window():
    x_in = X0                      # 실내 벽면
    wy, wz = (WY0 + WY1) / 2, (WZ0 + WZ1) / 2
    W_, H_ = WY1 - WY0, WZ1 - WZ0
    # 창틀 깊이(벽 두께 안쪽)
    for nm, sz, c in [('jamb_s', (TW, .05, H_), (x_in - TW / 2, WY0 + .025, wz)), ('jamb_n', (TW, .05, H_), (x_in - TW / 2, WY1 - .025, wz)),
                      ('head', (TW, W_, .05), (x_in - TW / 2, wy, WZ1 - .025)), ('sillin', (TW, W_, .04), (x_in - TW / 2, wy, WZ0 + .02))]:
        box('win_' + nm, sz, c, MAH['Z'] if sz[2] > .5 else MAH['Y'], .003)
    # 실내 쪽 몰딩(케이싱)
    cw = .1
    box('win_casing_s', (.03, cw, H_ + cw), (x_in + .015, WY0 - cw / 2, wz + cw / 2), MAH['Z'], .006)
    box('win_casing_n', (.03, cw, H_ + cw), (x_in + .015, WY1 + cw / 2, wz + cw / 2), MAH['Z'], .006)
    box('win_casing_t', (.04, W_ + 2 * cw + .04, .14), (x_in + .02, wy, WZ1 + cw - .02), MAH['Y'], .008)
    box('win_stool', (.11, W_ + .26, .035), (x_in + .04, wy, WZ0 - .0175), MAH['Y'], .008)
    box('win_apron', (.025, W_ + .1, .09), (x_in + .012, wy, WZ0 - .08), MAH['Y'], .005)
    # 창짝 두 개: 아래(안쪽 레일), 위(바깥 레일). 가로 2칸 × 세로 3칸 창살
    mid = WZ0 + H_ * .5
    sashes = [('lo', WZ0 + .02, mid + .02, x_in - .045), ('up', mid - .02, WZ1 - .02, x_in - .085)]
    for nm, z0, z1, x in sashes:
        sw, sh = W_ - .06, z1 - z0
        fr = .045
        box(f'sash_{nm}_t', (.04, sw, fr), (x, wy, z1 - fr / 2), MAH['Y'], .004)
        box(f'sash_{nm}_b', (.04, sw, fr * 1.3), (x, wy, z0 + fr * .65), MAH['Y'], .004)
        box(f'sash_{nm}_s', (.04, fr, sh), (x, WY0 + .03 + fr / 2, (z0 + z1) / 2), MAH['Z'], .004)
        box(f'sash_{nm}_n', (.04, fr, sh), (x, WY1 - .03 - fr / 2, (z0 + z1) / 2), MAH['Z'], .004)
        box(f'muntin_{nm}_v', (.03, .018, sh - 2 * fr), (x, wy, (z0 + z1) / 2), MAH['Z'], .002)
        for k in (1, 2):
            box(f'muntin_{nm}_h{k}', (.03, sw - 2 * fr, .018), (x, wy, z0 + fr * 1.3 + (sh - fr * 2.3) * k / 3), MAH['Y'], .002)
        # 유리: 창짝 바깥쪽. 웹에서는 이 사각형에 빗방울 유리 셰이더를 입힌다 (glass_l = 아래, glass_r = 위)
        g = plane('glass_l' if nm == 'lo' else 'glass_r', sw - .02, sh - .02, (x - .012, wy, (z0 + z1) / 2), M['window_glass'], rot=(math.pi / 2, 0, math.pi / 2))
    box('sash_lock', (.03, .06, .015), (x_in - .02, wy, mid + .03), M['brass'], .004)
    # 바깥: 비 오는 밤거리 (멀리 큰 판 하나)
    plane('city', 150, 56, (-70, -8, 14), M['outside'], rot=(math.pi / 2, 0, math.pi / 2))
window()

wainscot('W', WY1 - Y0 + .1, Y1 - Y0 - .36)      # 창 북쪽 (랙 뒤)
wainscot('W', WY0 - Y0 - .1, WY1 - Y0 + .1, top=WZ0 - .14)   # 창 아래
crown('W', 0, Y1 - Y0); crown('E', 0, Y1 - Y0); crown('N', 0, X1 - X0); crown('S', 0, X1 - X0)
wainscot('S', 2.2, 2.45); wainscot('S', 3.55, 3.64)   # 문 양옆

# ───────────── 식물 ─────────────
def succulent(name, c, s):
    bm = bmesh.new()
    for ring, (cnt, tilt, ln) in enumerate([(8, 60, 1.), (7, 40, .85), (5, 20, .6)]):
        for k in range(cnt):
            a = 2 * math.pi * (k + ring * .5) / cnt
            g = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=s * .18, radius2=s * .02, depth=s * ln)
            vs = g['verts']
            bmesh.ops.translate(bm, vec=Vector((0, 0, s * ln / 2)), verts=vs)
            bmesh.ops.rotate(bm, cent=Vector(), matrix=Matrix.Rotation(rad(tilt), 3, 'X'), verts=vs)
            bmesh.ops.rotate(bm, cent=Vector(), matrix=Matrix.Rotation(a, 3, 'Z'), verts=vs)
    o = mesh_obj(name + '_plant', bm, [M['succulent']]); o.location = c
    for p in o.data.polygons: p.use_smooth = True

def leaf_mesh(bm, base, direction, size, up=Vector((0, 0, 1)), droop=.3):
    """하트 모양 잎 하나(포토스): 잎자루 끝에서 direction 쪽으로."""
    d = direction.normalized(); side = d.cross(up)
    if side.length < 1e-4: side = Vector((1, 0, 0))
    side.normalize(); nrm = side.cross(d).normalized()
    pts = [(0, 0), (.35, .32), (.7, .38), (1., 0)]
    vs = [bm.verts.new(base)]
    for t, wv in pts[1:3]:
        for sg in (-1, 1):
            vs.append(bm.verts.new(base + d * (t * size) + side * (sg * wv * size * .5) - nrm * (droop * t * t * size)))
    tip = bm.verts.new(base + d * size - nrm * (droop * size))
    v0, l1, r1, l2, r2 = vs
    for f in ([v0, r1, l1], [l1, r1, r2, l2], [l2, r2, tip]):
        try: bm.faces.new(f)
        except Exception: pass

def pothos(name, c, vines=6, length=.7, spread=.18):
    """화분에서 늘어지는 덩굴."""
    bm = bmesh.new(); stems = []
    for v in range(vines):
        a = 2 * math.pi * v / vines + R.uniform(-.3, .3)
        out = Vector((math.cos(a), math.sin(a), 0))
        L = length * R.uniform(.5, 1.2)
        pts = []
        for k in range(9):
            t = k / 8
            p = c + out * (spread * min(1, t * 3) + .02) + Vector((0, 0, .03 - L * max(0, t - .15) * 1.1 + .04 * math.sin(t * 6 + v)))
            p += Vector((math.sin(t * 5 + v) * .02, math.cos(t * 4 + v) * .02, 0))
            pts.append(p)
        stems.append(pts)
        for k in range(1, 9):
            p = pts[k]; d = (out + Vector((R.uniform(-.6, .6), R.uniform(-.6, .6), R.uniform(-.2, .5)))).normalized()
            leaf_mesh(bm, p, d, R.uniform(.045, .07) * (1 - k * .04))
    o = mesh_obj(name + '_leaves', bm, [M['leaf']])
    for p in o.data.polygons: p.use_smooth = True
    for i, pts in enumerate(stems): tube(f'{name}_stem{i}', pts, .002, M['leaf'], res=4, ring=4)

def potted_pothos(name, c, r=.07, **kw):
    cyl(name + '_pot', r, r * 1.2, c + Vector((0, 0, r * .6)), M['pot'], verts=24, r2=r * .8, bevel=.004)
    cyl(name + '_soil', r * .92, .005, c + Vector((0, 0, r * 1.15)), M['soil'], verts=24, bevel=0)
    pothos(name, c + Vector((0, 0, r * 1.2)), **kw)

def snake_plant(name, c, r=.07):
    cyl(name + '_pot', r, r * 1.3, c + Vector((0, 0, r * .65)), M['pot'], verts=24, r2=r * .85, bevel=.004)
    bm = bmesh.new()
    for k in range(9):
        a = 2 * math.pi * k / 9 + R.uniform(-.2, .2); h = R.uniform(.25, .42); wv = R.uniform(.025, .04)
        base = c + Vector((math.cos(a) * r * .4, math.sin(a) * r * .4, r * 1.25))
        lean = Vector((math.cos(a), math.sin(a), 0)) * R.uniform(.02, .08)
        side = Vector((-math.sin(a), math.cos(a), 0))
        prev = None
        for j in range(5):
            t = j / 4; ww = wv * (1 - t ** 2.2) + .002
            p = base + Vector((0, 0, h * t)) + lean * t * t
            pair = [bm.verts.new(p - side * ww), bm.verts.new(p + side * ww)]
            if prev: bm.faces.new([prev[0], prev[1], pair[1], pair[0]])
            prev = pair
    o = mesh_obj(name + '_blades', bm, [M['snake']])
    for p in o.data.polygons: p.use_smooth = True
    o.modifiers.new('solid', 'SOLIDIFY').thickness = .004

def frame_obj(name, c, fw, fh, rot, pm, lean=0., depth=.02, mw=.018, wall_normal=None):
    Rz = Matrix.Rotation(rot, 3, 'Z')
    rot_e = (lean, 0, rot)
    box(name + '_frame', (fw, depth, fh), c, MAH_D['X'], .004, rot=rot_e)
    Rm = Euler(rot_e).to_matrix()
    plane(name + '_art', fw - 2 * mw, fh - 2 * mw, c + Rm @ Vector((0, -depth / 2 - .001, 0)), pm, rot=(math.pi / 2 + lean, 0, rot))

def keyboard(c):
    """크림색 87키 기계식 키보드."""
    box('kb_case', (.36, .135, .025), c + Vector((0, 0, .0125)), M['keycap2'], .006, rot=(rad(3), 0, 0))
    kb = Batch('kb_keys', [M['keycap'], M['keycap2'], M['keycap_red']])
    rows = [14, 14, 13, 12, 8]
    for ri, n in enumerate(rows):
        yy = c.y + .045 - ri * .0225
        x = c.x - .165
        for k in range(n):
            wk = .019 if not (ri == 4 and k == 3) else .1
            if ri == 3 and k == 0: wk = .04
            mi = 2 if (ri == 0 and k == 0) else (1 if (k in (0, n - 1) or ri == 4) else 0)
            kb.box((wk - .003, .019, .012), Vector((x + wk / 2, yy, c.z + .03 + ri * .0012)), mi=mi, tilt=(rad(3), 0))
            x += wk
    kb.build()

# ───────────── 책장 ─────────────
PALETTE = [(.16, .03, .02), (.20, .05, .025), (.11, .025, .02), (.03, .07, .035), (.025, .05, .03), (.03, .04, .09),
           (.02, .03, .06), (.24, .12, .05), (.16, .08, .035), (.30, .2, .1), (.05, .03, .02), (.12, .1, .07), (.38, .3, .2), (.07, .02, .03)]
BATCH, REG = {}, ['misc']
def books(reg=None):
    """구역(책장)마다 책 메시를 따로 모은다: 굽기 묶음을 구역별로 나누려고."""
    reg = reg or REG[0]
    if reg not in BATCH: BATCH[reg] = Batch(f'books_{reg}', [M['books']])
    return BATCH[reg]

def fill_shelf(w, u0, u1, d_back, z, z_top, decor=True, density=1.):
    """한 칸을 책으로 채운다: 선 책 묶음, 기댄 책, 눕힌 더미, 가끔 소품."""
    _, r, n, rot = WALLS[w]
    u = u0 + R.uniform(.0, .03)
    hmax = z_top - z - .015
    while u < u1 - .03:
        k = R.random()
        if decor and k < .07 and u1 - u > .18:
            used = decor_item(w, u, d_back, z, hmax)
            u += used + R.uniform(.01, .03); continue
        if k < .2 and u1 - u > .28:      # 눕힌 더미
            L = R.uniform(.17, min(.27, u1 - u - .02)); zz = z; cnt = R.randint(2, 5)
            for i in range(cnt):
                t = R.uniform(.022, .045); dep = R.uniform(.13, .2); L2 = L * R.uniform(.82, 1.)
                if zz + t > z + hmax: break
                c = wp(w, u + L / 2 + R.uniform(-.01, .01), d_back + dep / 2 + R.uniform(0, .02), zz + t / 2)
                books().box((t, dep, L2), c, rot=rot + R.uniform(-.06, .06), colour=R.choice(PALETTE), rnd=R.random(), tilt=(0, math.pi / 2))
                zz += t
            u += L + R.uniform(.01, .04); continue
        # 선 책 한 묶음
        run = R.randint(4, 14); base_h = R.uniform(.62, .95) * hmax; first = True
        for i in range(run):
            t = R.uniform(.016, .05); h = min(hmax, max(.12, base_h * R.uniform(.8, 1.08))); dep = R.uniform(.12, min(.22, h * .85))
            if u + t > u1 - .005: break
            c = wp(w, u + t / 2, d_back + dep / 2 + R.uniform(0, .025), z + h / 2)
            books().box((t, dep, h), c, rot=rot, colour=R.choice(PALETTE), rnd=R.random())
            u += t + (R.uniform(0, .004) if R.random() < .7 else 0)
            first = False
        # 끝에 기댄 책
        if not first and R.random() < .45 * density and u1 - u > .1:
            t = R.uniform(.02, .04); h = min(hmax * .97, R.uniform(.16, .26)); dep = R.uniform(.13, .19); a = rad(R.uniform(8, 22))
            h = min(h, (hmax - t * math.sin(a)) / math.cos(a))
            cu = u + t / 2 * math.cos(a) + h / 2 * math.sin(a); cz = z + t / 2 * math.sin(a) + h / 2 * math.cos(a)
            books().box((t, dep, h), wp(w, cu, d_back + dep / 2 + .01, cz), rot=rot, colour=R.choice(PALETTE), rnd=R.random(), tilt=(0, -a))
            u += t * math.cos(a) + h * math.sin(a)
        u += R.uniform(.004, .05) / density

DECOR = []
def decor_item(w, u, d_back, z, hmax):
    """선반 위 작은 소품 하나를 놓고 차지한 폭을 돌려준다."""
    k = R.random(); _, r, n, rot = WALLS[w]
    name = f'{REG[0]}_decor{len(DECOR)}'
    if k < .35 and hmax > .14:                  # 작은 다육 화분
        rr = R.uniform(.045, .06); c = wp(w, u + rr + .01, d_back + .12, z)
        cyl(name + '_pot', rr, rr * 1.5, c + Vector((0, 0, rr * .75)), M['pot'], verts=20, r2=rr * .78)
        succulent(name, c + Vector((0, 0, rr * 1.5)), rr * 1.1)
        DECOR.append(name); return rr * 2 + .02
    if k < .55 and hmax > .2:                   # 작은 액자
        fw, fh = R.uniform(.12, .17), R.uniform(.15, .21); fh = min(fh, hmax - .01)
        c = wp(w, u + fw / 2, d_back + .03, z + fh / 2)
        frame_obj(name, c, fw, fh, rot, PRINTS[R.randrange(len(PRINTS))], lean=rad(-8))
        DECOR.append(name); return fw + .01
    if k < .7 and hmax > .2:                    # 유리 종 안의 작은 식물
        c = wp(w, u + .06, d_back + .12, z)
        cyl(name + '_base', .055, .02, c + Vector((0, 0, .01)), MAH_D['Z'], verts=24)
        succulent(name, c + Vector((0, 0, .02)), .045)
        cyl(name + '_jar', .045, .13, c + Vector((0, 0, .085)), M['glass_clear'], verts=24, bevel=0)
        sphere(name + '_dome', .045, c + Vector((0, 0, .15)), M['glass_clear'], 16, 8, (1, 1, .9))
        DECOR.append(name); return .13
    if k < .85:                                 # 선물 상자 / 나무 상자
        bw, bh = R.uniform(.12, .18), R.uniform(.05, .09)
        c = wp(w, u + bw / 2, d_back + .1, z + bh / 2)
        box(name + '_box', wsize(w, bw, .12, bh), c, R.choice([M['paper'], MAH['X'], M['leather']]), .004)
        DECOR.append(name); return bw + .01
    # 작은 탁상시계
    c = wp(w, u + .05, d_back + .1, z)
    cyl(name + '_clock', .045, .03, c + Vector((0, 0, .06)) + n * 0, M['brass_old'], rot=(math.pi / 2, 0, rot), verts=24)
    cyl(name + '_face', .036, .032, c + Vector((0, 0, .06)), M['ceramic'], rot=(math.pi / 2, 0, rot), verts=24)
    box(name + '_foot', wsize(w, .08, .04, .015), c + Vector((0, 0, .0075)), M['brass_old'], .003)
    DECOR.append(name); return .1

def bookcase(name, w, u0, u1, depth=.36, bays=3, shelves=(.86, 1.22, 1.58, 1.94, 2.3), lower=True, top=H - .24, fill=True, open_back=False):
    """벽에 붙박은 책장: 옆판, 칸막이, 선반, 아래 수납장(문, 놋쇠 손잡이), 위 몰딩."""
    REG[0] = name
    _, r, n, rot = WALLS[w]
    ws_u = MAH['X'] if abs(r.x) else MAH['Y']
    th = .028
    wbox(f'{name}_back', w, u0, u1, 0, .012, 0, top, MAH_D['Z'], 0)
    posts = [u0 + (u1 - u0) * i / bays for i in range(bays + 1)]
    for i, pu in enumerate(posts):
        a = pu - (0 if i else 0) ; a0 = max(u0, pu - th / 2) if 0 < i < bays else (u0 if i == 0 else u1 - th)
        wbox(f'{name}_side{i}', w, a0, a0 + th, 0, depth, 0, top, MAH['Z'], .003)
        # 기둥 앞에 붙인 얕은 판 (깊이감)
        wbox(f'{name}_pil{i}', w, a0 - .012, a0 + th + .012, depth, depth + .018, .1, top - .02, MAH['Z'], .004)
    zb = .1
    if lower:   # 아래 수납장: 조금 더 튀어나오고, 위에 상판
        wbox(f'{name}_cab_top', w, u0, u1, 0, depth + .06, .74, .78, ws_u, .006)
        wbox(f'{name}_plinth', w, u0, u1, depth - .02, depth + .04, 0, .1, ws_u, .004)
        for i in range(bays):
            a, b = posts[i] + th / 2 + .004, posts[i + 1] - th / 2 - .004
            half = (b - a) / 2
            for j in range(2):
                da, db = a + j * half + .003, a + (j + 1) * half - .003
                wbox(f'{name}_door{i}{j}', w, da, db, depth + .02, depth + .045, .11, .72, MAH['Z'], .004)
                # 문짝 가운데 패널 (오목)
                wbox(f'{name}_dpanel{i}{j}', w, da + .05, db - .05, depth + .045, depth + .05, .2, .63, MAH_D['Z'], .006)
                kn = wp(w, (db - .03) if j == 0 else (da + .03), depth + .06, .46)
                sphere(f'{name}_knob{i}{j}', .012, kn, M['brass'], 12, 8)
        zb = .78
    else:
        wbox(f'{name}_plinth', w, u0, u1, depth - .03, depth, 0, .1, ws_u, .004)
        wbox(f'{name}_bottom', w, u0, u1, 0, depth, .08, .1, ws_u, .003)
    levels = [zb] + [z for z in shelves if z > zb + .1]
    for z in levels[1:]:
        wbox(f'{name}_shelf_{z:.2f}', w, u0 + .005, u1 - .005, .012, depth - .005, z - th, z, ws_u, .003)
        wbox(f'{name}_lip_{z:.2f}', w, u0 + .005, u1 - .005, depth - .02, depth, z - th - .02, z, ws_u, .004)
    # 위 몰딩
    wbox(f'{name}_cornice_a', w, u0 - .02, u1 + .02, 0, depth + .05, top, top + .05, ws_u, .008)
    wbox(f'{name}_cornice_b', w, u0 - .04, u1 + .04, 0, depth + .08, top + .05, top + .09, ws_u, .01)
    wbox(f'{name}_frieze', w, u0, u1, depth, depth + .02, top - .12, top, ws_u, .004)
    if fill:
        zs = levels + [top - .12]
        for i in range(bays):
            a, b = posts[i] + th / 2 + .01, posts[i + 1] - th / 2 - .01
            for z, z2 in zip(zs[:-1], zs[1:]):
                fill_shelf(w, a, b, .02, z, z2 - th)
    return posts

# 북쪽 벽 왼쪽: 사다리 책장 N1
N1 = bookcase('n1', 'N', 0, 1.62, bays=3)
# 동쪽 벽 남쪽: 책장 E1 (방 뒤쪽)
E1 = bookcase('e1', 'E', 2.12, Y1 - Y0, bays=4, lower=True)
# 남쪽 벽: 문 오른쪽(안에서 볼 때 왼쪽) 책장 S1
S1 = bookcase('s1', 'S', 0, 2.2, bays=4, lower=True)
# 서쪽 벽 남쪽: 책장 W2 (창 왼쪽)
W2 = bookcase('w2', 'W', 0, WY0 - Y0 - .14, bays=3, lower=True)

# ───────────── 책상 모퉁이: 북쪽 벽 오른쪽 + 동쪽 벽 북쪽 ─────────────
NU0 = 1.62          # 북쪽 벽에서 책상 자리가 시작하는 u
REG[0] = 'nook'
# 책상 위 벽: 붙박이 위 선반 두 줄 + 몰딩, 옆판
wbox('nook_side_l', 'N', NU0, NU0 + .03, 0, .36, 0, H - .24, MAH['Z'], .003)
for z in (1.66, 2.06):
    wbox(f'nook_shelf_n_{z}', 'N', NU0 + .03, X1 - X0, .0, .3, z - .03, z, MAH['X'], .004)
    wbox(f'nook_shelf_e_{z}', 'E', .3, 2.12, .0, .3, z - .03, z, MAH['Y'], .004)
    fill_shelf('N', NU0 + .06, X1 - X0 - .32, .01, z, z + .38)
    fill_shelf('E', .32, 2.0, .01, z, z + .38)
    # 받침 까치발
    for u in (NU0 + .25, NU0 + 1.2, X1 - X0 - .35):
        wbox(f'corbel_n_{z}_{u:.2f}', 'N', u - .02, u + .02, 0, .2, z - .17, z - .03, MAH['Z'], .006)
    for u in (.6, 1.4):
        wbox(f'corbel_e_{z}_{u:.2f}', 'E', u - .02, u + .02, 0, .2, z - .17, z - .03, MAH['Z'], .006)
wbox('nook_cornice_n', 'N', NU0, X1 - X0, 0, .36, H - .24, H - .19, MAH['X'], .008)
wbox('nook_cornice_e', 'E', 0, 2.12, 0, .36, H - .24, H - .19, MAH['Y'], .008)
wbox('nook_frieze_n', 'N', NU0, X1 - X0, .3, .36, 2.26, H - .24, MAH['X'], .004)
wbox('nook_frieze_e', 'E', .36, 2.12, .3, .36, 2.26, H - .24, MAH['Y'], .004)
wainscot('N', NU0 + .03, X1 - X0)
wainscot('E', 0, 2.12)

# L자 책상: 본체(북쪽 벽, x 0.0~2.0), 날개(동쪽 벽, y -0.72~-1.9)
DZ = .76
DESK_X0 = X0 + NU0 + .06; DESK_Y = -.74
def desk():
    t = .045
    box('desk_top_n', (X1 - DESK_X0, -DESK_Y, t), ((DESK_X0 + X1) / 2, DESK_Y / 2, DZ - t / 2), MAH['X'], .008)
    box('desk_top_e', (.7, 1.9 + DESK_Y, t), (X1 - .35, (DESK_Y - 1.9) / 2, DZ - t / 2), MAH['Y'], .008)
    box('desk_edge_n', (X1 - DESK_X0 - .7, .025, .06), ((DESK_X0 + X1 - .7) / 2, DESK_Y + .0125, DZ - .045), MAH['X'], .008)
    box('desk_edge_e', (.025, 1.9 + DESK_Y + .025, .06), (X1 - .7 - .0125, (DESK_Y - 1.9) / 2 + .0125, DZ - .045), MAH['Y'], .008)
    box('desk_edge_e2', (.7, .025, .06), (X1 - .35, -1.9 - .0125, DZ - .045), MAH['X'], .008)
    # 서랍 받침(왼쪽, 오른쪽 날개 끝)
    def pedestal(nm, x0, x1, y0, y1, front):
        box(nm, (x1 - x0, y1 - y0, DZ - t - .06), ((x0 + x1) / 2, (y0 + y1) / 2, (DZ - t - .06) / 2 + .06), MAH['Z'], .006)
        box(nm + '_plinth', (x1 - x0 - .02, y1 - y0 - .02, .06), ((x0 + x1) / 2, (y0 + y1) / 2, .03), MAH_D['X'], .004)
        hs = [.16, .2, .3]; z = DZ - t - .01
        for i, hh in enumerate(hs):
            z0 = z - hh
            if front == '-y':
                box(f'{nm}_dr{i}', (x1 - x0 - .03, .02, hh - .012), ((x0 + x1) / 2, y0 - .008, z0 + hh / 2), MAH['X'], .005)
                box(f'{nm}_pull{i}', (.1, .015, .015), ((x0 + x1) / 2, y0 - .025, z0 + hh * .62), M['brass'], .004)
            else:
                box(f'{nm}_dr{i}', (.02, y1 - y0 - .03, hh - .012), (x0 - .008, (y0 + y1) / 2, z0 + hh / 2), MAH['Y'], .005)
                box(f'{nm}_pull{i}', (.015, .1, .015), (x0 - .025, (y0 + y1) / 2, z0 + hh * .62), M['brass'], .004)
            z = z0
    pedestal('desk_ped_l', DESK_X0 + .02, DESK_X0 + .44, DESK_Y + .03, -.02, '-y')
    pedestal('desk_ped_e', X1 - .66, X1 - .02, -1.88, -1.38, '-x')
    # 모델스티 판 (가운데 뒤, 발 쪽 가림판)
    box('desk_modesty', (X1 - DESK_X0 - .5, .02, .5), ((DESK_X0 + .44 + X1) / 2, -.05, DZ - .3), MAH_D['X'], .004)
desk()

# ───────────── 모니터 셋 (팔 거치대) ─────────────
MON_C = Vector((.68, -.30, 1.12))     # 가운데 모니터 화면 중심
MON_W, MON_H = .60, .34                            # 27인치 화면
def monitor(name, center, yaw, screen_mat, w=MON_W, h=MON_H, screen_name=None):
    """얇은 모니터. yaw는 화면이 바라보는 방향(남쪽 기준)."""
    rotz = yaw
    bz = .018
    o = box(name + '_body', (w + bz * 2, .022, h + bz * 2), center, M['bezel'], .004, rot=(0, 0, rotz))
    back = box(name + '_back', (w * .7, .04, h * .6), center + Matrix.Rotation(rotz, 3, 'Z') @ Vector((0, .03, -.02)), M['black'], .01, rot=(0, 0, rotz))
    sc = plane(screen_name or (name + '_screen'), w, h, center + Matrix.Rotation(rotz, 3, 'Z') @ Vector((0, -.0115, 0)), screen_mat, rot=(math.pi / 2, 0, rotz))
    return sc
YAWS = (rad(24), 0, rad(-24))
for i, (dx, yw) in enumerate(zip((-.645, 0, .645), YAWS)):
    off = Matrix.Rotation(yw, 3, 'Z') @ Vector((0, 0, 0))
    c = MON_C + Vector((dx, -abs(dx) * .42, 0))
    nm = ['mon_side', 'mon_main', 'mon_right'][i]
    monitor(nm, c, yw, [M['screen_side'], M['screen_main'], M['screen_right']][i], screen_name=nm + '_screen')
# 팔 거치대: 책상 뒤 기둥 하나, 팔 셋
POLE = Vector((MON_C.x, -.1, DZ))
cyl('mon_pole', .018, .62, POLE + Vector((0, 0, .31)), M['stand'], verts=20)
cyl('mon_clamp', .03, .05, POLE + Vector((0, 0, .025)), M['stand'], verts=20)
for i, dx in enumerate((-.645, 0, .645)):
    tgt = MON_C + Vector((dx, -abs(dx) * .42 + .06, -.02))
    p0 = POLE + Vector((0, 0, .36))
    tube(f'mon_arm{i}', [p0, (p0 + tgt) / 2 + Vector((0, .05, .03)), tgt], .014, M['stand'], res=6, ring=8)

# 모니터 받침대 위 나무 선반(라이저)과 키보드 등
def desk_items():
    y = -.42
    box('riser', (.55, .2, .02), (MON_C.x, -.17, DZ + .09), WAL['X'], .006)
    box('riser_leg_l', (.02, .2, .09), (MON_C.x - .26, -.17, DZ + .045), WAL['Z'], .004)
    box('riser_leg_r', (.02, .2, .09), (MON_C.x + .26, -.17, DZ + .045), WAL['Z'], .004)
    box('deskmat', (.9, .36, .004), (MON_C.x + .05, -.47, DZ + .002), M['deskpad'], .002)
    keyboard(Vector((MON_C.x - .06, -.47, DZ + .004)))
    # 마우스
    m = sphere('mouse', .032, (MON_C.x + .33, -.47, DZ + .016), M['black'], 16, 8, (1, 1.7, .5))
    # 펼친 노트와 만년필
    box('notebook_l', (.15, .21, .012), (MON_C.x - .62, -.5, DZ + .006), M['paper'], .002, rot=(0, rad(-3), rad(8)))
    box('notebook_r', (.15, .21, .012), (MON_C.x - .47, -.48, DZ + .006), M['paper'], .002, rot=(0, rad(3), rad(8)))
    box('notebook_cover', (.31, .22, .004), (MON_C.x - .545, -.49, DZ + .001), M['leather'], .002, rot=(0, 0, rad(8)))
    cyl('pen', .006, .14, (MON_C.x - .45, -.52, DZ + .02), M['black'], rot=(0, rad(90), rad(30)), verts=12)
    cyl('pen_nib', .004, .02, (MON_C.x - .385, -.482, DZ + .02), M['brass'], rot=(0, rad(90), rad(30)), verts=12, r2=.001)
desk_items()

# ───────────── 탁상 소품 (오른쪽 날개) ─────────────
def bankers_lamp(c, yaw=0.):
    """은행원 스탠드: 놋쇠 받침, 초록 유리 갓. yaw=0이면 남쪽(-y)을 본다."""
    Rz = Matrix.Rotation(yaw, 3, 'Z'); P_ = lambda v: c + Rz @ Vector(v)
    cyl('lamp_base', .085, .02, P_((0, 0, .01)), M['brass'], verts=40, bevel=.004)
    cyl('lamp_base2', .06, .025, P_((0, 0, .03)), M['brass'], verts=40, r2=.045, bevel=.003)
    cyl('lamp_stem', .012, .3, P_((0, 0, .19)), M['brass'], verts=16)
    tube('lamp_arm', [P_((0, 0, .33)), P_((0, -.02, .38)), P_((0, -.08, .39))], .01, M['brass'], res=8, ring=8)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=.075, radius2=.075, depth=.34)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -1e-4], context='VERTS')
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.004)
    sh = mesh_obj('lamp_shade', bm, [M['shade']])
    sh.location = P_((0, -.1, .38)); sh.rotation_euler = (rad(90), 0, rad(90) + yaw); sh.scale = (1, .75, 1)
    for p_ in sh.data.polygons: p_.use_smooth = True
    for sx in (-1, 1):   # 갓 양 끝: 놋쇠 반원 테
        bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=32, radius=.079)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -1e-4], context='VERTS')
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.006)
        o = mesh_obj(f'lamp_cap{sx}', bm, [M['brass']]); o.location = P_((sx * .17, -.1, .38)); o.rotation_euler = (rad(90), 0, rad(90) + yaw); o.scale = (1, .75, 1)
    sphere('lamp_bulb', .02, P_((0, -.1, .37)), M['bulb'], 12, 8)
    tube('lamp_chain', [P_((.06, -.13, .37)), P_((.065, -.135, .3)), P_((.07, -.14, .25))], .0018, M['brass'], res=6, ring=4)
    sphere('lamp_chain_end', .006, P_((.07, -.14, .245)), M['brass'], 8, 6)
LAMP = Vector((X1 - .28, -1.0, DZ))
bankers_lamp(LAMP, rad(-90))

def mug(c):
    cyl('mug', .042, .095, c + Vector((0, 0, .0475)), M['ceramic'], verts=32, bevel=.003, cap=True)
    cyl('mug_coffee', .037, .002, c + Vector((0, 0, .085)), M['coffee'], verts=32, bevel=0)
    tube('mug_handle', [c + Vector((.04, 0, .075)), c + Vector((.075, 0, .065)), c + Vector((.075, 0, .03)), c + Vector((.04, 0, .025))], .008, M['ceramic'], res=8, ring=8)
    cyl('coaster', .055, .006, c + Vector((0, 0, .003)), M['leather'], verts=32)
mug(Vector((X1 - .55, -.6, DZ)))
# 날개 위 책 더미
zz = DZ
for i, (l, d, t, col) in enumerate([(.26, .19, .045, (.2, .05, .025)), (.24, .17, .04, (.03, .07, .035)), (.22, .16, .035, (.3, .2, .1))]):
    books('desk').box((l, d, t), Vector((X1 - .22, -.28 + i * .005, zz + t / 2)), rot=rad(80 + i * 6), colour=col, rnd=.1 + i * .3)
    zz += t
# 노트북(닫힌 맥북 느낌 대신 반쯤 연 노트북)
def laptop(c, yaw):
    Rz = Matrix.Rotation(yaw, 3, 'Z')
    box('laptop_base', (.31, .215, .012), c + Vector((0, 0, .006)), M['alu'], .004, rot=(0, 0, yaw))
    hinge = c + Rz @ Vector((0, .1, .012))
    lid = box('laptop_lid', (.31, .006, .2), hinge + Rz @ Matrix.Rotation(rad(-15), 3, 'X') @ Vector((0, 0, .1)), M['alu'], .003, rot=(rad(-15), 0, yaw))
    plane('laptop_screen', .28, .175, hinge + Rz @ Matrix.Rotation(rad(-15), 3, 'X') @ Vector((0, -.0035, .1)), M['laptop_screen'], rot=(rad(90 - 15), 0, yaw))
laptop(Vector((X1 - .4, -1.48, DZ)), rad(-75))

# ───────────── 의자 ─────────────
def chair(c, yaw):
    Rz = Matrix.Rotation(yaw, 3, 'Z')
    P_ = lambda v: c + Rz @ Vector(v)
    # 다섯 갈래 받침과 바퀴
    cyl('chair_hub', .045, .05, P_((0, 0, .1)), M['matte_black'], verts=24)
    for k in range(5):
        a = yaw + k * 2 * math.pi / 5
        d = Vector((math.cos(a), math.sin(a), 0))
        box(f'chair_leg{k}', (.3, .04, .03), c + d * .16 + Vector((0, 0, .09)), M['matte_black'], .01, rot=(0, rad(-6), a))
        cyl(f'chair_wheel{k}', .028, .025, c + d * .31 + Vector((0, 0, .03)), M['rubber'], rot=(rad(90), 0, a + rad(90)), verts=16)
    cyl('chair_gas', .02, .3, P_((0, 0, .27)), M['alu'], verts=16)
    cyl('chair_gas_cover', .032, .14, P_((0, 0, .18)), M['matte_black'], verts=16)
    box('chair_mech', (.22, .2, .05), P_((0, 0, .43)), M['matte_black'], .01, rot=(0, 0, yaw))
    # 좌판(쿠션): 둥근 모서리 상자
    s = box('chair_seat', (.5, .48, .08), P_((0, .0, .49)), M['fabric'], .035, rot=(rad(-2), 0, yaw), seg=4)
    # 등받이: 살짝 뒤로 젖힌 둥근 판 + 허리 받침
    box('chair_back', (.46, .06, .5), P_((0, -.29, .82)), M['mesh'], .03, rot=(rad(12), 0, yaw), seg=4)
    box('chair_back_frame', (.5, .03, .54), P_((0, -.315, .82)), M['matte_black'], .015, rot=(rad(12), 0, yaw), seg=3)
    box('chair_spine', (.06, .04, .4), P_((0, -.27, .57)), M['matte_black'], .01, rot=(rad(25), 0, yaw))
    for sx in (-1, 1):
        box(f'chair_arm_post{sx}', (.03, .05, .2), P_((sx * .25, .02, .6)), M['matte_black'], .008, rot=(0, 0, yaw))
        box(f'chair_arm_pad{sx}', (.07, .26, .03), P_((sx * .255, .0, .715)), M['rubber'], .012, rot=(0, 0, yaw), seg=3)
CHAIR = Vector((-.02, -1.3, 0))
chair(CHAIR, rad(40))

# ───────────── 서버 랙, PC 본체, 전선 ─────────────
def server_rack(c, yaw):
    Rz = Matrix.Rotation(yaw, 3, 'Z'); P_ = lambda v: c + Rz @ Vector(v)
    w, d, h = .5, .5, .62
    for nm, sz, off in [('top', (w, d, .03), (0, 0, h - .015)), ('bot', (w, d, .04), (0, 0, .07)),
                        ('l', (.03, d, h - .05), (-w / 2 + .015, 0, h / 2 + .03)), ('r', (.03, d, h - .05), (w / 2 - .015, 0, h / 2 + .03)),
                        ('back', (w, .02, h - .05), (0, d / 2 - .01, h / 2 + .03))]:
        box('rack_' + nm, sz, P_(off), M['matte_black'], .006, rot=(0, 0, yaw))
    for k, (ox, oy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        cyl(f'rack_caster{k}', .022, .03, P_((ox * .2, oy * .2, .025)), M['rubber'], rot=(rad(90), 0, yaw), verts=12)
    # 앞쪽 장비 다섯 단 (텍스처에 LED 자리)
    LEDS = []
    for i in range(5):
        z = .14 + i * .095
        u = box(f'rack_unit{i}', (w - .07, .02, .08), P_((0, -d / 2 + .02, z + .04)), M['rack_front'], .003, rot=(0, 0, yaw))
        # 장비 앞면에 UV를 깔아 텍스처가 보이게
        uvl = u.data.uv_layers.new(name='UVMap')
        for p in u.data.polygons:
            for li in p.loop_indices:
                co = u.data.vertices[u.data.loops[li].vertex_index].co
                uvl.data[li].uv = (co.x / (w - .07) + .5, (co.z / .08 + .5) * .2 + i * .2)
        for k in range(4):
            LEDS.append((P_((.13 + k * .022, -d / 2 + .0085, z + .055)), 'blue' if k % 2 == 0 else 'green'))
    return LEDS
RACK_C, RACK_YAW = Vector((-1.6, -.95, 0)), rad(35)
RACK_LEDS = server_rack(RACK_C, RACK_YAW)

def pc_tower(c, yaw):
    box('pc_case', (.21, .45, .46), c + Vector((0, 0, .25)), M['matte_black'], .01, rot=(0, 0, yaw))
    for k in range(4):
        cyl(f'pc_foot{k}', .015, .02, c + Matrix.Rotation(yaw, 3, 'Z') @ Vector(((k % 2 - .5) * .17, (k // 2 - .5) * .4, .01)), M['rubber'], verts=10)
    Rz = Matrix.Rotation(yaw, 3, 'Z')
    for k in range(3):
        cyl(f'pc_fan{k}', .055, .01, c + Rz @ Vector((-.106, -.1 + k * .0, .12 + k * .13)), M['black'], rot=(0, rad(90), yaw), verts=24)
    box('pc_led', (.004, .005, .3), c + Rz @ Vector((-.106, .2, .26)), M['led_blue'], 0, rot=(0, 0, yaw))
pc_tower(Vector((X1 - .95, -1.62, .0)), rad(0))

# 바닥 전선: 랙에서 책상까지 러그 가장자리를 따라 (서너 가닥 묶음)
for k in range(3):
    o = Vector((0, 0, .012 + k * .008)); s = Vector((k * .015, k * .01, 0))
    tube(f'floor_cable{k}', [RACK_C + Vector((.18, -.12, .25)) + s, RACK_C + Vector((.3, -.25, .015)) + s + o, Vector((-.6, -.6, .015)) + s + o,
                              Vector((.2, -.3, .015)) + s + o, Vector((DESK_X0 + .5, -.12, .015)) + s + o, Vector((DESK_X0 + .6, -.06, .3)) + s],
         .006, M['cable_blue'] if k == 1 else M['cable'], res=10, ring=6)

# ───────────── 러그, 사다리 ─────────────
def rug(c, w, d, yaw):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    bmesh.ops.scale(bm, vec=Vector((w, d, 1)), verts=bm.verts)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for l in f.loops: l[uv].uv = (l.vert.co.x / w + .5, l.vert.co.y / d + .5)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-.008)
    o = mesh_obj('rug', bm, [M['rug']]); o.location = c + Vector((0, 0, .008)); o.rotation_euler = (0, 0, yaw)
    Rz = Matrix.Rotation(yaw, 3, 'Z')
    for sgn in (-1, 1):   # 술(fringe): 짧은 끈 묶음 대신 얇은 띠
        box(f'rug_fringe{sgn}', (w * .96, .07, .004), c + Rz @ Vector((0, sgn * (d / 2 + .035), .002)), M['rug_fringe'], .001, rot=(0, 0, yaw))
rug(Vector((.4, -1.7, 0)), 2.1, 3.0, rad(90 + 3))

def ladder(top, bottom_y, x):
    """놋쇠 레일에 걸린 굴림 사다리."""
    L = math.hypot(top.z - .03, top.y - bottom_y); a = math.atan2(top.y - bottom_y, top.z - .03)
    mid = Vector((x, (top.y + bottom_y) / 2, (top.z + .03) / 2))
    for sx in (-1, 1):
        box(f'ladder_rail{sx}', (.04, .065, L), mid + Vector((sx * .22, 0, 0)), MAH['Z'], .006, rot=(-a, 0, 0))
    n = 8
    for k in range(n):
        t = (k + .7) / (n + .3)
        p = Vector((x, bottom_y + (top.y - bottom_y) * t, .03 + (top.z - .03) * t))
        box(f'ladder_step{k}', (.44, .09, .022), p + Vector((0, -.01, 0)), MAH['X'], .004)
    for sx in (-1, 1):   # 위 갈고리 바퀴, 아래 바퀴
        cyl(f'ladder_hook{sx}', .025, .02, top + Vector((sx * .22, .0, .0)), M['brass'], rot=(0, rad(90), 0), verts=16)
        cyl(f'ladder_wheel{sx}', .03, .02, Vector((x + sx * .22, bottom_y - .02, .03)), M['brass'], rot=(0, rad(90), 0), verts=16)
RAIL_Y, RAIL_Z = -.45, 2.32
cyl('brass_rail', .014, 1.62, (X0 + .81, RAIL_Y, RAIL_Z), M['brass'], rot=(0, rad(90), 0), verts=16)
for u in (.1, .81, 1.52):
    cyl(f'rail_bracket{u}', .01, .1, (X0 + u, RAIL_Y + .05, RAIL_Z), M['brass'], rot=(rad(90), 0, 0), verts=12)
ladder(Vector((X0 + 1.1, RAIL_Y - .02, RAIL_Z)), -1.15, X0 + 1.1)

# 식물 배치: 위 선반 끝에서 늘어지는 덩굴, 책장 위, 책상 구석
potted_pothos('pothos_nook', Vector((X1 - .18, -.15, 2.06)), r=.065, vines=7, length=.75)
potted_pothos('pothos_n1', Vector((X0 + 1.3, -.2, H - .15)), r=.06, vines=6, length=.7)
potted_pothos('pothos_e1', Vector((X1 - .2, -3.4, H - .15)), r=.06, vines=6, length=.7)
snake_plant('snake_desk', Vector((X1 - .17, -1.8, DZ)), .06)

# ───────────── 액자, 포스트잇 ─────────────
# 책상 위 벽: 왼쪽 위 선반 아래 식물 그림 셋, 오른쪽 날개 위 동쪽 벽에 하나
frame_obj('wallframe0', wp('N', X1 - X0 - .2, .012, 1.3), .2, .26, 0, PRINTS[0])
frame_obj('wallframe1', wp('E', 1.0, .012, 1.38), .3, .38, -math.pi / 2, PRINTS[3])
frame_obj('wallframe2', wp('E', 1.75, .012, 1.3), .18, .23, -math.pi / 2, PRINTS[4])
frame_obj('wallframe3', wp('S', 1.0 + 1.6, .012, 1.5), .3, .4, math.pi, PRINTS[1]) if False else None
# 포스트잇: 위 선반 앞 끝과 모니터 테두리에
for i, (u, z) in enumerate([(NU0 + .55, 1.6), (NU0 + .95, 1.61), (NU0 + 1.4, 1.6), (NU0 + 1.75, 1.6)]):
    plane(f'note_shelf{i}', .065, .065, wp('N', u, .302, z - .02), NOTES[i], rot=(math.pi / 2 + rad(R.uniform(-4, 4)), rad(R.uniform(-5, 5)), 0))
plane('sticky_mon0', .05, .05, MON_C + Vector((-.25, -.0125, -.15)), NOTES[4], rot=(math.pi / 2, rad(4), 0))
plane('note_mon1', .05, .05, MON_C + Vector((.645, -.29, .14)), NOTES[5], rot=(math.pi / 2, rad(-3), rad(24)))

# ───────────── 남쪽 벽: 문과 벽등 ─────────────
def door():
    u0, u1 = 2.55, 3.45; dh = 2.15
    wbox('door_leaf', 'S', u0, u1, .0, .045, 0, dh, MAH['Z'], .006)
    for i, (a, b, z0, z1) in enumerate([(.1, .42, 1.15, 2.0), (.48, .8, 1.15, 2.0), (.1, .42, .15, 1.0), (.48, .8, .15, 1.0)]):
        wbox(f'door_panel{i}', 'S', u0 + a, u0 + b, .045, .055, z0, z1, MAH_D['Z'], .01)
    for i, (a, b, z0, z1, ws) in enumerate([(u0 - .1, u0, 0, dh + .1, 'Z'), (u1, u1 + .1, 0, dh + .1, 'Z'), (u0 - .1, u1 + .1, dh, dh + .12, 'X')]):
        wbox(f'door_casing{i}', 'S', a, b, 0, .03, z0, z1, MAH[ws], .006)
    sphere('door_knob', .028, wp('S', u1 - .08, .09, 1.0), M['brass'], 16, 10)
    cyl('door_rose', .035, .012, wp('S', u1 - .08, .05, 1.0), M['brass'], rot=(rad(90), 0, 0), verts=20)
door()
def sconce(name, p, n):
    cyl(name + '_plate', .05, .012, p, M['brass'], rot=(rad(90), 0, math.atan2(n.y, n.x) + rad(90)), verts=20)
    tube(name + '_arm', [p, p + n * .08 + Vector((0, 0, -.02)), p + n * .14 + Vector((0, 0, .03))], .008, M['brass'], res=6, ring=6)
    cyl(name + '_shade', .05, .1, p + n * .14 + Vector((0, 0, .1)), M['glass_clear'], verts=24, r2=.035)
    sphere(name + '_bulb', .022, p + n * .14 + Vector((0, 0, .08)), M['bulb_dim'], 12, 8)
sconce('sconce_s', wp('S', 2.35, .0, 1.75), Vector((0, 1, 0)))
sconce('sconce_w', wp('W', -.74 - Y0, .0, 1.75), Vector((1, 0, 0)))


# ───────────── 책상 왼쪽 끝 소품, 벽 쪽지 ─────────────
def desk_left():
    x, y = DESK_X0 + .12, -.22
    cyl('pencup', .035, .1, (x, y, DZ + .05), M['leather'], verts=20, bevel=.003)
    for k, (dx, dy, c) in enumerate([(.01, .005, M['black']), (-.012, .008, M['brass']), (.004, -.012, M['keycap_red']), (-.006, -.004, M['black'])]):
        cyl(f'pencil{k}', .0045, .16, (x + dx, y + dy, DZ + .13), c, rot=(rad(dx * 300), rad(dy * 300), 0), verts=8)
    zz = DZ
    for i, (l, d, t, col) in enumerate([(.24, .17, .05, (.03, .04, .09)), (.22, .16, .035, (.16, .03, .02)), (.2, .14, .04, (.3, .2, .1))]):
        books('desk').box((l, d, t), Vector((DESK_X0 + .16, -.55 + i * .004, zz + t / 2)), rot=rad(95 - i * 7), colour=col, rnd=.05 + i * .25)
        zz += t
    cyl('desk_succ_pot', .04, .055, (DESK_X0 + .16, -.55, zz + .0275), M['pot'], verts=20, r2=.032)
    succulent('desk_succ', Vector((DESK_X0 + .16, -.55, zz + .055)), .05)
desk_left()
for i, (u, z, a) in enumerate([(NU0 + .2, 1.38, -4), (NU0 + 1.62, 1.42, 3), (NU0 + 2.05, 1.36, -2)]):
    plane(f'note_wall{i}', .07, .07, wp('N', u, .013, z), NOTES[(i + 2) % 6], rot=(math.pi / 2, rad(a), 0))

# ───────────── 남동쪽 구석: 플로어 스탠드, 둥근 탁자와 지구본 ─────────────
def floor_lamp(c):
    cyl('flamp_base', .14, .025, c + Vector((0, 0, .0125)), M['brass'], verts=40, bevel=.004)
    cyl('flamp_pole', .012, 1.45, c + Vector((0, 0, .75)), M['brass'], verts=16)
    sh = cyl('flamp_shade', .2, .28, c + Vector((0, 0, 1.52)), M['lampshade'], verts=48, r2=.17, cap=False, bevel=0)
    sh.modifiers.new('solid', 'SOLIDIFY').thickness = .004
    m_ = sh.data.materials[0]; nt = m_.node_tree; b_ = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b_.inputs['Emission Color'].default_value = (1., .7, .4, 1); b_.inputs['Emission Strength'].default_value = .35   # 안에서 비치는 빛
    for z, r in ((1.38, .2), (1.66, .17)):
        cyl(f'flamp_rim{z}', r + .003, .012, c + Vector((0, 0, z)), M['brass'], verts=48, cap=False, bevel=0)
    sphere('flamp_bulb', .03, c + Vector((0, 0, 1.47)), M['bulb'], 12, 8)
def side_table(c):
    cyl('stable_top', .26, .03, c + Vector((0, 0, .6)), MAH['X'], verts=48, bevel=.006)
    cyl('stable_col', .035, .5, c + Vector((0, 0, .34)), MAH['Z'], verts=20)
    for k in range(3):
        a = k * 2 * math.pi / 3
        box(f'stable_foot{k}', (.22, .04, .04), c + Vector((math.cos(a) * .11, math.sin(a) * .11, .04)), MAH['X'], .008, rot=(0, 0, a))
    # 지구본: 받침 + 자오선 고리 + 구
    g = c + Vector((0, 0, .615))
    cyl('globe_foot', .07, .02, g + Vector((0, 0, .01)), MAH_D['Z'], verts=24)
    cyl('globe_stem', .012, .08, g + Vector((0, 0, .06)), M['brass'], verts=12)
    sphere('globe', .13, g + Vector((0, 0, .24)), M['globe'], 32, 18)
    bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=False, segments=48, radius=.142)
    o = mesh_obj('globe_ring', bm, [M['brass']]); o.location = g + Vector((0, 0, .24)); o.rotation_euler = (rad(90), rad(23), 0)
    o.modifiers.new('sk', 'SKIN')
    me = o.data
    for v in me.skin_vertices[0].data: v.radius = (.004, .004)
FLAMP = Vector((1.3, -3.85, 0))
floor_lamp(FLAMP)
side_table(Vector((.82, -3.78, 0)))

for b in BATCH.values(): b.build()

# ───────────── 꼬마전구 줄 ─────────────
BULBS = []
def string_lights(name, pts, n, sag=.06):
    """두 점 사이마다 처지는 전선과 전구 n개."""
    path = []
    for (a, b) in zip(pts[:-1], pts[1:]):
        for k in range(12):
            t = k / 12; p = a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
            path.append(p)
    path.append(pts[-1])
    tube(name + '_cord', path, .0016, M['cord'], res=2, ring=4)
    total = sum((b - a).length for a, b in zip(path[:-1], path[1:]))
    step = total / n; acc = 0; i = 0; nextd = step / 2
    bm = bmesh.new(); bmc = bmesh.new()
    for a, b in zip(path[:-1], path[1:]):
        seg = (b - a).length
        while nextd <= acc + seg:
            p = a.lerp(b, (nextd - acc) / seg)
            g = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=.0075)
            bmesh.ops.scale(bm, vec=Vector((1, 1, 1.25)), verts=g['verts'])
            bmesh.ops.translate(bm, vec=p - Vector((0, 0, .013)), verts=g['verts'])
            g2 = bmesh.ops.create_cone(bmc, cap_ends=True, segments=6, radius1=.004, radius2=.004, depth=.01)
            bmesh.ops.translate(bmc, vec=p - Vector((0, 0, .004)), verts=g2['verts'])
            BULBS.append(p - Vector((0, 0, .013))); nextd += step
        acc += seg
    o = mesh_obj(name + '_bulbs', bm, [M['bulb']])
    for pl in o.data.polygons: pl.use_smooth = True
    mesh_obj(name + '_sockets', bmc, [M['cord']])

# N1 책장 위쪽을 가로지르고, 책상 위 선반 앞 끝, 동쪽 위 선반
string_lights('lights_n1', [wp('N', .05, .4, 2.42), wp('N', .55, .4, 2.38), wp('N', 1.08, .4, 2.42), wp('N', 1.6, .4, 2.38)], 30, .09)
string_lights('lights_nook', [wp('N', NU0 + .05, .33, 2.02), wp('N', NU0 + .8, .33, 2.0), wp('N', X1 - X0 - .02, .33, 2.03), wp('E', .8, .33, 2.0), wp('E', 2.1, .33, 2.02)], 38, .08)
string_lights('lights_nook_lo', [wp('N', NU0 + .05, .33, 1.63), wp('N', X1 - X0 - .3, .33, 1.62)], 18, .05)
string_lights('lights_e1', [wp('E', 2.15, .42, 2.42), wp('E', 3.25, .42, 2.38), wp('E', Y1 - Y0 - .05, .42, 2.42)], 26, .1)
string_lights('lights_n1_mid', [wp('N', .03, .4, 1.98), wp('N', .56, .4, 1.92), wp('N', 1.09, .4, 1.98), wp('N', 1.6, .4, 1.92)], 24, .14)
string_lights('lights_e1_mid', [wp('E', 2.15, .42, 1.95), wp('E', 3.25, .42, 1.9), wp('E', Y1 - Y0 - .05, .42, 1.96)], 24, .15)

# ───────────── 조명 ─────────────
W = S.world = bpy.data.worlds.new('night')
try: W.use_nodes = True
except Exception: pass
bg = next(n for n in W.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs['Color'].default_value = (.004, .005, .01, 1); bg.inputs['Strength'].default_value = 1

def light(name, kind, loc, rot, energy, color, size=.1, spot=None):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind in ('POINT', 'SPOT'): ld.shadow_soft_size = size
    if kind == 'AREA': ld.size = size
    if spot: ld.spot_size, ld.spot_blend = spot
    o = bpy.data.objects.new(name, ld); o.location = loc; o.rotation_euler = rot; S.collection.objects.link(o)
    try: o.visible_camera = False; o.visible_glossy = False; o.visible_transmission = False
    except Exception: pass
    return o
light('lamp_spot', 'SPOT', LAMP + Vector((-.1, 0, .35)), (0, rad(18), 0), 22, (1., .62, .3), .03, (rad(130), .8))
light('lamp_shade_glow', 'POINT', LAMP + Vector((-.1, 0, .41)), (0, 0, 0), .6, (.4, 1., .4), .05)
for i, p in enumerate(BULBS):
    light(f'bulb{i}', 'POINT', p, (0, 0, 0), 1.6, (1., .6, .28), .01)
light('moon', 'AREA', (X0 - .6, (WY0 + WY1) / 2, 1.6), (0, rad(-90), 0), 10, (.5, .6, 1.), 1.)
light('street', 'SPOT', (X0 - 4, -.5, 3.5), (0, rad(-70), rad(-30)), 300, (1., .72, .4), .3, (rad(30), .6))
light('rack_glow', 'POINT', RACK_C + Vector((.15, -.3, .4)), (0, 0, 0), .5, (.3, .55, 1.), .05)
light('sconce_s_l', 'POINT', wp('S', 2.35, .14, 1.85), (0, 0, 0), 5, (1., .62, .32), .04)
light('sconce_w_l', 'POINT', wp('W', -.74 - Y0, .14, 1.85), (0, 0, 0), 5, (1., .62, .32), .04)
light('fill', 'AREA', (0, -2.0, H - .2), (0, 0, 0), 14, (1., .7, .45), 2.5)
light('flamp_l', 'POINT', FLAMP + Vector((0, 0, 1.47)), (0, 0, 0), 25, (1., .62, .32), .08)

# ───────────── 카메라 ─────────────
cam = bpy.data.cameras.new('cam'); cam.lens = 24; cam.sensor_width = 36
co = bpy.data.objects.new('cam', cam); S.collection.objects.link(co); S.camera = co
EYE = Vector((.55, -2.85, 1.45))
CAMS = {'main': (EYE, Vector((.5, -.3, 1.0)), 2.1),
        'left': (EYE, Vector((X0, -1.6, 1.3)), 2.3), 'right': (EYE, Vector((X1, -2.4, 1.2)), 1.6),
        'back': (EYE, Vector((0, Y0, 1.3)), 1.6), 'monitor': (MON_C + Vector((0, -.55, 0)), MON_C, .55),
        'over': (Vector((0, -3.5, 2.6)), Vector((0, -.5, .9)), 3.)}
pos, tgt, focus = CAMS.get(A['cam'], CAMS['main'])
co.location = pos
co.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
cam.dof.use_dof = False; cam.dof.focus_distance = focus

# ───────────── 렌더 설정 ─────────────
dev = use_gpu(S)
S.cycles.samples = int(A['samples']); S.cycles.use_denoising = True
try: S.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
S.cycles.max_bounces = 8; S.cycles.diffuse_bounces = 4; S.cycles.glossy_bounces = 3; S.cycles.transmission_bounces = 6
S.cycles.sample_clamp_indirect = 6; S.cycles.blur_glossy = 1.0
S.cycles.use_light_tree = True
w_, h_ = map(int, A['res'].split('x')); S.render.resolution_x, S.render.resolution_y = w_, h_; S.render.resolution_percentage = 100
S.view_settings.view_transform = 'AgX'
try: S.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
S.view_settings.exposure = 1.2
S.render.filepath = A['out']; S.render.image_settings.file_format = 'PNG'

apply_all()
# 웹에 넘길 위치 정보 (meta.py가 읽는다): 랙 LED
S['rack_leds'] = [[*p, 0 if c == 'blue' else 1] for p, c in RACK_LEDS]
S['eye'] = list(EYE)
if A['blend']: bpy.ops.wm.save_as_mainfile(filepath=A['blend'])
if A['render']: bpy.ops.render.render(write_still=True)
print('build ok', dev, len(S.objects), 'objects', len(BULBS), 'bulbs')
