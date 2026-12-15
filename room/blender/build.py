# 유리 상자 속 작업실 — 둥글둥글한 장난감 같은 모퉁이 방. Blender(bpy)로 방을 만들고 Cycles로 미리보기를 렌더한다.
# 실행: blender -b --python build.py -- [--samples N] [--res WxH] [--out file] [--blend file] [--cam home|left|right|top|low|monitor] [--render 1] [--glass 1] [--look x,y,z --view 방위각,높이각,거리]
# 고친 뒤에는 check.py 로 물체끼리 파고들거나 떠 있는 곳이 없는지 본다.
# 좌표: 미터, Z 위. 벽은 둘뿐이다: 북쪽 벽(안쪽 면 y=+IN)과 서쪽 벽(안쪽 면 x=-IN). 동쪽과 남쪽은 트여 있고 유리 상자가 전체를 덮는다.
# 카메라는 상자 바깥 남동쪽 위에서 북서쪽 모퉁이를 내려다본다 (웹에서는 그 둘레를 조금 돌려 볼 수 있다).
import os as _os, sys as _sys
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
if HERE not in _sys.path: _sys.path.insert(0, HERE)
import importlib, lib; importlib.reload(lib)
from lib import *
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler

A = dict(samples='64', res='1400x1400', out=HERE + 'out/render.png', blend='', cam='home', render='', glass='1', look='', view='')
for i, a in enumerate(_sys.argv):
    if a.startswith('--') and len(a) > 2 and i + 1 < len(_sys.argv): A[a[2:]] = _sys.argv[i + 1]
T = HERE + 'tex/'
R = random.Random(11)
S = reset()
S.unit_settings.system = 'METRIC'
rad = math.radians

# ───────────── 크기 ─────────────
IN, OUT = 1.25, 1.39          # 벽 안쪽 면 / 바닥판 가장자리 (정사각형 바닥의 반 변)
WH = 2.1                     # 벽 높이
CASE, CASE_Z0, CASE_Z1 = 1.46, -.14, 2.36   # 유리 상자 (반 변, 바닥, 천장)
DESK_Z = .74                  # 책상 윗면

# ───────────── 재질 ─────────────
CREAM, HONEY, WALNUT, TERRA, MUSTARD, SAGE, BLUE, INK = '#f1e3cb', '#cf9152', '#8a5632', '#d8683f', '#e9b14c', '#8fae7c', '#7193bd', '#2c2e35'
M_wall = noisy('wallpaint', hexc('#efe0c6'), rough=.75, scale=14, amt=.035, bump=.02)
M_cream = toy('cream', CREAM); M_white = toy('white', '#f6f1e6', rough=.4)
M_dark = toy('dark', INK, rough=.42, coat=.2); M_black = toy('black', '#17181c', rough=.35, coat=.3)
M_lens = toy('lens', '#0b0c0f', rough=.7, coat=0)   # 고글 앞 센서 창: 주변 불빛이 비쳐 갈색으로 뜨지 않게 무광
M_grey = toy('grey', '#8d9099'); M_slate = toy('slate', '#4a4f5d', rough=.5, coat=.15)
M_terra = toy('terra', TERRA); M_mustard = toy('mustard', MUSTARD); M_sage = toy('sage', SAGE); M_blue = toy('blue', BLUE)
M_leaf = toy('leaf', '#6f9a58', rough=.5, coat=.2); M_leaf2 = toy('leaf2', '#4f7f4a', rough=.5, coat=.2); M_soil = toy('soil', '#4a3528', rough=.9, coat=0)
M_fabric = toy('fabric', '#ead9c2', rough=.85, coat=0, sheen=.6); M_rug = toy('rugc', '#ecdcc0', rough=.95, coat=0, sheen=.8); M_rug2 = toy('rugt', '#d27a52', rough=.95, coat=0, sheen=.8)
M_metal = toy('metal', '#b9bcc4', rough=.3, metal=1., coat=0); M_brass = toy('brass', '#c9a25a', rough=.32, metal=1., coat=0)
M_card = toy('cardboard', '#c69a66', rough=.85, coat=0)
W_honey = wood_set('honey', hexc(HONEY), hexc('#b97a40'), rough=.42, coat=.18, figure=.35, fine=.5)
W_walnut = wood_set('walnut', hexc(WALNUT), hexc('#6d4226'), rough=.45, coat=.18, figure=.35, fine=.5)
W_table = wood_set('tabletop', hexc('#3a2a22'), hexc('#241812'), rough=.38, coat=.3, figure=.5, fine=.35)
M_planks = vcol_mat('planks', rough=.46, coat=.15, grain=.1)
M_books = vcol_mat('books', rough=.55, coat=.08, paper='#efe6d2')
M_keys = vcol_mat('keys', rough=.45, coat=.15)
M_shade = glow('shade', '#ff9440', 1.2, base='#ffd9a3')
M_led_warm = glow('ledwarm', '#ffb060', 14.)
M_fan = glow('fan', '#6fd0ff', 5.)
M_candle = glow('bulb', '#ffb45e', 10.)
M_scr_main = img_mat('screen_main', T + 'screen_main.png', emissive_main=3.6, glossy_screen=True)
M_scr_side = img_mat('screen_term', T + 'screen_term.png', emissive_main=3., glossy_screen=True)
M_rackface = img_mat('rack_unit', T + 'rack_unit.png', rough=.4, em_path=T + 'rack_unit_em.png', em_strength=3.)
M_board = img_mat('print_board', T + 'whiteboard.png', rough=.25)
M_poster = img_mat('print_poster', T + 'poster.png', rough=.6)
M_pegface = img_mat('print_peg', T + 'pegboard.png', rough=.5)
M_notes = [img_mat(f'note{i}', T + f'note{i}.png', rough=.8) for i in range(6)]

def rb(name, x0, x1, y0, y1, z0, z1, m=None, r=.02, seg=3, wset=None):
    """두 귀퉁이로 주는 둥근 상자."""
    return box(name, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), m, bevel=min(r, .49 * min(x1 - x0, y1 - y0, z1 - z0)), seg=seg, wset=wset)

class Grp:
    """with 안에서 만든 물체를 모아 한꺼번에 옮기고 돌린다 (원점에서 만들고 제자리에 놓기)."""
    def __enter__(s): s.before = set(S.objects); return s
    def __exit__(s, *a): s.objs = [o for o in S.objects if o not in s.before]
    def place(s, loc, yaw=0., tilt=(0., 0.)):
        M = Matrix.Translation(loc) @ Euler((tilt[0], tilt[1], yaw)).to_matrix().to_4x4()
        for o in s.objs: o.matrix_basis = M @ o.matrix_basis
        return s

# ───────────── 탁자, 받침, 바닥, 벽 ─────────────
rb('table_top', -3.6, 3.6, -3.6, 3.6, -.50, -.34, r=.05, seg=4, wset=W_table)
rb('shell_plinth', -1.58, 1.58, -1.58, 1.58, -.34, -.14, M_slate, r=.045, seg=4)
rb('shell_slab', -OUT, OUT, -OUT, OUT, -.14, -.025, r=.03, seg=3, wset=W_walnut)
# 마루: 둥근 나무 조각을 줄마다 어긋나게 깐다
pl = Batch('floor_planks', [M_planks])
PW = (OUT + IN) / 13
tones = [hexc(c) for c in ('#c98b4e', '#d49a5c', '#bd7f45', '#cf9456', '#c58649')]
for r_ in range(13):
    x0 = -IN + r_ * PW; y = -OUT + .012; cut = R.uniform(.3, .9)
    while y < IN - .01:
        y1 = min(IN - .004, y + cut)
        if IN - y1 < .18: y1 = IN - .004
        pl.box((PW - .012, y1 - y - .012, .05), (x0 + PW / 2 + .006, (y + y1) / 2, -.025), colour=R.choice(tones))
        y = y1; cut = R.uniform(.55, .95)
finish(pl.build(), None, bevel=.009, seg=2)
# 벽 (서쪽 벽이 북쪽 벽 끝까지 닿고, 북쪽 벽은 그 안쪽에서 시작한다)
rb('shell_wall_w', -OUT, -IN, -OUT, OUT, -.03, WH, M_wall, r=.03, seg=3)
rb('shell_wall_n', -IN - .01, OUT, IN, OUT, -.03, WH, M_wall, r=.03, seg=3)
rb('shell_cap_w', -OUT - .03, -IN + .03, -OUT - .03, OUT + .03, WH - .01, WH + .1, r=.045, seg=4, wset=W_honey)
rb('shell_cap_n', -IN + .02, OUT + .03, IN - .03, OUT + .03, WH - .01, WH + .1, r=.045, seg=4, wset=W_honey)
BC_Y0, BC_Y1, BC_D, BC_H = -1.22, -.66, .3, 1.02   # 서쪽 벽 남쪽의 낮은 책장 자리
rb('shell_base_w0', -IN - .01, -IN + .035, -OUT + .02, BC_Y0 - .006, 0, .13, r=.02, wset=W_walnut)
rb('shell_base_w1', -IN - .01, -IN + .035, BC_Y1 + .006, IN, 0, .13, r=.02, wset=W_walnut)
rb('shell_base_n', -IN, OUT - .02, IN - .035, IN + .01, 0, .13, r=.02, wset=W_walnut)

# ───────────── 식물 ─────────────
def pot(name, c, r=.09, h=.125, m=None):
    lathe(name, [(r * .72, 0), (r * .98, h * .12), (r, h * .86), (r * 1.1, h * .9), (r * 1.1, h), (r * .9, h), (r * .9, h * .9)], c, m or M_terra, seg=48)
    cyl(name + '_soil', r * .9, .01, Vector(c) + Vector((0, 0, h * .88)), M_soil, verts=48, bevel=0)
def succulent(name, c, s=1., m=None, pm=None):
    """꽃처럼 펼쳐진 다육이: 바깥 잎 여섯 장과 안쪽 잎 석 장. 잎끼리 겹치지 않게 간격과 높이를 둔다."""
    s *= 1.4; pot(name, c, .06 * s, .085 * s, pm); z = c[2] + .085 * s
    for k in range(6):
        a = k * math.pi / 3
        sphere(f'{name}_l{k}', .026 * s, (c[0] + .045 * s * math.cos(a), c[1] + .045 * s * math.sin(a), z + .012 * s), m or M_leaf, seg=12, rings=8, scale=(1.15, .65, .4)).rotation_euler = (0, rad(-25), a)
    for k in range(3):
        a = k * 2 * math.pi / 3 + math.pi / 6
        sphere(f'{name}_l{6 + k}', .02 * s, (c[0] + .016 * s * math.cos(a), c[1] + .016 * s * math.sin(a), z + .03 * s), m or M_leaf2, seg=12, rings=8, scale=(1.1, .7, .45)).rotation_euler = (0, rad(-55), a)
def cactus(name, c, s=1., pm=None, arm=(1, 0)):
    """arm: 팔이 뻗는 수평 방향 (벽에 붙여 둘 때는 벽과 나란히)."""
    ax, ay = arm; s *= 1.35; pot(name, c, .055 * s, .08 * s, pm); z = c[2] + .08 * s
    sphere(name + '_b', .04 * s, (c[0], c[1], z + .07 * s), M_leaf2, seg=12, rings=8, scale=(1, 1, 2.2))
    sphere(name + '_a', .022 * s, (c[0] + .05 * s * ax, c[1] + .05 * s * ay, z + .09 * s), M_leaf2, seg=10, rings=6, scale=(1, 1, 1.9))
    sphere(name + '_c', .02 * s, (c[0] - .045 * s * ax, c[1] - .045 * s * ay, z + .06 * s), M_leaf2, seg=10, rings=6, scale=(1, 1, 1.6))
    sphere(name + '_f', .013 * s, (c[0], c[1], z + .165 * s), M_terra, seg=8, rings=6, scale=(1, 1, .7))
def pothos(name, c, drops, s=1., pm=None, r=.075):
    """화분에서 늘어지는 덩굴. drops: (화분 가운데에서 덩굴이 꺾여 내려가는 자리까지의 수평 벡터, 늘어지는 길이)들.
    수평 벡터는 선반·가구 가장자리를 5cm쯤 지나야 한다 (잎이 가구를 파고들지 않게)."""
    s *= 1.3; pot(name, c, r * s, .1 * s, pm); top = Vector(c) + Vector((0, 0, .1 * s))
    # 화분 가장자리를 따라 바깥으로 누운 잎 여섯 장 (서로 겹치지 않게 간격을 둔다. 덩굴은 그 위로 솟았다가 넘어간다)
    for k in range(6):
        a = k * math.pi / 3 + .35
        o = sphere(f'{name}_t{k}', .036 * s, top + Vector((.074 * s * math.cos(a), .074 * s * math.sin(a), (.02 + .009 * (k % 2)) * s)), M_leaf if k % 2 else M_leaf2, seg=12, rings=8, scale=(1.05, .72, .3))
        o.rotation_euler = (0, rad(18), a)
    for vi, (d, L) in enumerate(drops):
        d = Vector((d[0], d[1], 0)); dh = d.normalized(); nrm = Vector((-dh.y, dh.x, 0))
        pts = [top + Vector((0, 0, -.012)), top + dh * (.028 * s) + Vector((0, 0, .075 * s)), top + dh * (.095 * s) + Vector((0, 0, .07 * s)), top + d + Vector((0, 0, -.02 * s))]
        n = max(2, round(L / (.072 * s)))
        hang = [top + d + Vector((.006 * math.sin(k * 2.1 + vi), .006 * math.cos(k * 1.3), -.02 * s - L * k / n)) for k in range(1, n + 1)]
        tube(f'{name}_v{vi}', pts + hang, .0045 * s, M_leaf2, res=6)
        for k, p_ in enumerate(hang):
            # 잎은 줄기 양옆으로 번갈아, 앞뒤로도 조금 어긋나게 단다 (이웃 잎과 겹치지 않는다). 끝은 바깥 아래를 향한다
            side = 1 if (k + vi) % 2 else -1
            o = sphere(f'{name}_v{vi}l{k}', .034 * s, p_ + nrm * side * (.027 * s) + dh * side * (.012 * s) + Vector((0, 0, -.012 * s)), M_leaf if (k + vi) % 2 else M_leaf2, seg=12, rings=8, scale=(1, .3, 1.2))
            o.rotation_euler = (0, -side * .5, math.atan2(dh.y, dh.x) + math.pi / 2)

# ───────────── 책 ─────────────
PASTEL = [hexc(c) for c in ('#d8683f', '#e9b14c', '#8fae7c', '#7193bd', '#f0e2c8', '#c98a8a', '#5f7f8f', '#b99ad0', '#e58f6b', '#9cc0b0', '#3f4a66')]
def book_row(name, p0, along, back, length, h=(.2, .28), d=(.15, .19), lean_end=True, stack=0):
    """선반 위 책 한 줄. p0: 줄이 시작하는 뒤쪽 아래 귀퉁이, along: 줄 방향, back: 벽 쪽 방향(책등은 그 반대쪽).
    줄은 length 를 넘지 않는다. 마지막 권은 앞 권에 기대 세운다(앞 권보다 낮게, 아래 모서리가 선반에 닿게)."""
    b = Batch(name, [M_books]); along = Vector(along).normalized(); back = Vector(back).normalized()
    yaw = math.atan2(along.y, along.x); t = 0.; prev = None; TH = .2
    while True:
        w = R.uniform(.042, .072); hh = R.uniform(*h); dd = R.uniform(*d)
        lean = hh * math.sin(TH) + .006                      # 기댄 책이 옆으로 더 차지하는 폭
        if t + w > length: break
        last = lean_end and prev is not None and t + w + .075 + lean > length
        if last and t + w + lean > length: break
        c = Vector(p0) + along * (t + w / 2) - back * (dd / 2 + .01) + Vector((0, 0, hh / 2))
        if last:
            hh = min(hh, prev * .97)
            c = Vector(p0) + along * (t + w / 2 + hh / 2 * math.sin(TH) + .001) - back * (dd / 2 + .01) + Vector((0, 0, hh / 2 * math.cos(TH) + w / 2 * math.sin(TH) + .0005))
            b.box((w, dd, hh), c, rot=yaw, colour=R.choice(PASTEL), tilt=(0., -TH)); t += w + lean; break
        b.box((w, dd, hh), c, rot=yaw, colour=R.choice(PASTEL)); t += w + .003; prev = hh
    z = 0.
    for s_ in range(stack):   # 줄 끝에 눕힌 책 더미 (줄 끝에서 30cm를 더 쓴다)
        w, dd, th = R.uniform(.2, .24), R.uniform(.15, .18), R.uniform(.045, .055)
        b.box((w, dd, th), Vector(p0) + along * (t + .165) - back * .125 + Vector((0, 0, z + th / 2)), rot=yaw + R.uniform(-.18, .18), colour=R.choice(PASTEL)); z += th + .0015
    return finish(b.build(), None, bevel=.008, seg=2), t
def book_stack(name, c, n, yaw=0.):
    b = Batch(name, [M_books]); z = c[2]
    for k in range(n):
        hh = R.uniform(.042, .058); b.box((R.uniform(.21, .25), R.uniform(.16, .18), hh), (c[0], c[1], z + hh / 2), rot=yaw + R.uniform(-.25, .25), colour=R.choice(PASTEL)); z += hh + .002
    finish(b.build(), None, bevel=.008, seg=2); return z

# ───────────── 책상 (L자: 북쪽 벽 본체 + 서쪽 벽 날개) ─────────────
DX1, DY0, WX1, WY0 = .58, .58, -.58, -.56      # 본체 동쪽 끝, 본체 앞 가장자리, 날개 동쪽 가장자리, 날개 남쪽 끝
rb('desk_top_n', -IN + .01, DX1, DY0, IN - .01, DESK_Z - .095, DESK_Z, r=.042, seg=4, wset=W_honey)
rb('desk_top_w', -IN + .01, WX1, WY0, DY0, DESK_Z - .095, DESK_Z, r=.042, seg=4, wset=W_honey)
for i, (x, y) in enumerate([(DX1 - .09, DY0 + .09), (DX1 - .09, IN - .1), (-IN + .1, IN - .1)]):
    rb(f'desk_leg{i}', x - .065, x + .065, y - .065, y + .065, 0, DESK_Z - .08, r=.035, seg=4, wset=W_walnut)
rb('desk_apron_n', -IN + .06, DX1 - .06, IN - .09, IN - .05, DESK_Z - .2, DESK_Z - .06, r=.012, wset=W_walnut)
# 날개 아래 서랍장
rb('desk_drawers', -IN + .04, WX1 - .04, WY0 + .04, WY0 + .5, .04, DESK_Z - .065, r=.03, seg=3, wset=W_walnut)
for k in range(3):
    z0 = .08 + k * .195
    rb(f'desk_drawer{k}', WX1 - .06, WX1 - .02, WY0 + .07, WY0 + .47, z0, z0 + .175, r=.018, wset=W_honey)
    sphere(f'desk_knob{k}', .03, (WX1 - .012, WY0 + .27, z0 + .09), M_brass, seg=12, rings=8)
# 모니터 받침 선반
RX0, RX1, RY0 = -.66, .1, .86
rb('desk_riser_top', RX0, RX1, RY0, IN - .04, DESK_Z + .075, DESK_Z + .125, r=.024, seg=3, wset=W_walnut)
for i, x in enumerate((RX0 + .04, RX1 - .04)):
    rb(f'desk_riser_leg{i}', x - .035, x + .035, RY0 + .03, IN - .07, DESK_Z, DESK_Z + .09, r=.016, wset=W_walnut)

# ───────────── 모니터 ─────────────
def monitor(name, w, h, smat, stand=.075, screen_name=None):
    """원점이 받침 바닥 가운데, 화면은 -Y를 본다."""
    zc = stand + h / 2 + .04
    box(name + '_bezel', (w + .075, .08, h + .075), (0, 0, zc), M_dark, bevel=.036, seg=5)
    plane(screen_name or name + '_screen', w, h, (0, -.0405, zc), smat)
    box(name + '_neck', (.09, .06, stand + h * .4), (0, .06, (stand + h * .4) / 2 + .012), M_dark, bevel=.022)
    cyl(name + '_foot', .14, .034, (0, .03, .017), M_dark, verts=48, bevel=.013)
    return zc
MAIN_W, MAIN_H = .72, .405
with Grp() as g: MAIN_ZC = monitor('mon_main', MAIN_W, MAIN_H, M_scr_main)
MAIN_YAW = rad(14); MAIN_P = Vector((-.26, 1.04, DESK_Z + .125)); g.place(MAIN_P, MAIN_YAW)
with Grp() as g: SIDE_ZC = monitor('mon_side', .32, .5689, M_scr_side, stand=.07)
g.place((-.95, .93, DESK_Z), rad(44))

# ───────────── 자판, 마우스 ─────────────
with Grp() as g:
    box('kb_case', (.47, .17, .03), (0, 0, .015), M_cream, bevel=.014, seg=3)
    kb = Batch('kb_keys', [M_keys]); cols = [hexc('#f4ecdc'), hexc('#f4ecdc'), hexc('#f4ecdc'), hexc(TERRA), hexc(SAGE), hexc('#f4ecdc')]
    for rr in range(5):
        x = -.213
        widths = [[1] * 14, [1.4] + [1] * 12 + [1.4], [1.7] + [1] * 11 + [2.1], [2.2] + [1] * 10 + [2.6], [1.3, 1.3, 1.3, 6.1, 1.3, 1.3, 1.3]][rr]
        scale = .426 / (sum(widths))
        for ci, wv in enumerate(widths):
            w = wv * scale; edge = ci in (0, len(widths) - 1)
            col = hexc(TERRA) if (rr == 0 and ci == 0) or (rr == 3 and ci == len(widths) - 1) else hexc(SAGE) if (edge and rr in (1, 2)) or (rr == 4 and ci != 3) else hexc('#f4ecdc')
            kb.box((w - .005, .0255, .016), (x + w / 2, .06 - rr * .0305, .038), colour=col); x += w
    finish(kb.build(), None, bevel=.0045, seg=2)
for o in g.objs: o.matrix_basis = Matrix.Diagonal((1.22, 1.22, 1.5, 1)) @ o.matrix_basis
g.place((-.28, .745, DESK_Z), rad(4))
cyl('kb_mousepad', .125, .008, (.22, .775, DESK_Z + .004), M_terra, verts=40, bevel=.003)
sphere('mouse', .046, (.22, .775, DESK_Z + .008 + .0255), M_white, seg=16, rings=10, scale=(.85, 1.3, .55)).rotation_euler = (0, 0, rad(-12))

# ───────────── 스탠드 (방의 주 조명) ─────────────
LAMP = Vector((-1.0, .2, DESK_Z))
cyl('lamp_base', .11, .04, LAMP + Vector((0, 0, .02)), M_brass, verts=48, bevel=.015)
cyl('lamp_stem', .018, .34, LAMP + Vector((0, 0, .2)), M_brass, verts=14, bevel=0)
lathe('lamp_shade', [(.1, .34), (.19, .34), (.197, .352), (.125, .6), (.118, .6), (.186, .354)], LAMP, M_shade, seg=56, cap=False)
sphere('lamp_bulb', .045, LAMP + Vector((0, 0, .44)), M_candle, seg=12, rings=8)

# ───────────── 책상 위 소품 ─────────────
def mug(name, c, m, r=.055, h=.11):
    lathe(name, [(r * .85, 0), (r, .01), (r, h), (r * .86, h), (r * .86, .012)], c, m, seg=40)
    torus(name + '_h', .032, .011, Vector(c) + Vector((r - .004, 0, h * .5)), m, rot=(rad(90), rad(90), 0), seg=20, ring=8, arc=.5)
    cyl(name + '_tea', r * .85, .004, Vector(c) + Vector((0, 0, h * .8)), toy(name + '_teac', '#6b4428', rough=.2, coat=.5), verts=40, bevel=0)
def can(name, c, m, lying=0.):
    o = cyl(name, .038, .14, Vector(c) + Vector((0, 0, .07 if not lying else .038)), m, verts=32, bevel=.009)
    t = cyl(name + '_top', .032, .004, Vector(c) + Vector((0, 0, .141 if not lying else .038)), M_metal, verts=32, bevel=0)
    if lying:
        o.rotation_euler = (rad(90), 0, lying); t.rotation_euler = (rad(90), 0, lying); t.location += Vector((math.sin(lying) * .071, -math.cos(lying) * .071, 0)) * -1
def duck(name, c, yaw=0.):
    with Grp() as g:
        sphere(name + '_body', .04, (0, 0, .034), M_mustard, seg=14, rings=10, scale=(1.25, 1, .85))
        sphere(name + '_head', .027, (.03, 0, .078), M_mustard, seg=12, rings=8)
        sphere(name + '_beak', .012, (.058, 0, .074), M_terra, seg=8, rings=6, scale=(1.3, 1, .5))
        sphere(name + '_tail', .014, (-.05, 0, .05), M_mustard, seg=8, rings=6, scale=(1, .8, .8))
        for sy in (-1, 1): sphere(f'{name}_eye{sy}', .0045, (.045, sy * .014, .086), M_black, seg=6, rings=4)
    for o in g.objs: o.matrix_basis = Matrix.Scale(1.45, 4) @ o.matrix_basis
    g.place(c, yaw)
def sticky(name, c, n, mi, size=.1, lift=.0):
    """포스트잇 한 장. c: 가운데, n: 붙은 면의 바깥 방향."""
    n = Vector(n).normalized(); o = plane(name, size, size, Vector(c) + n * (.003 + lift), M_notes[mi % 6])
    o.rotation_euler = n.to_track_quat('Z', 'Y').to_euler() if abs(n.z) > .9 else (rad(90), R.uniform(-.07, .07), math.atan2(n.y, n.x) + math.pi / 2)   # 벽에 평평하게 붙이고 종이 면 안에서만 살짝 돌린다
    return o

mug('dk_mug', (-.93, -.1, DESK_Z), M_sage)
zt = book_stack('dk_books', (-.95, -.38, DESK_Z), 3, yaw=rad(80))
succulent('dk_succ', (-.95, -.38, zt), s=.9, pm=M_cream)
duck('dk_duck', (-.0, .965, DESK_Z + .127), yaw=rad(-55))
# 헤드폰 걸이
HP = Vector((-.78, .38, DESK_Z))
cyl('dk_hp_base', .06, .02, HP + Vector((0, 0, .01)), M_cream, verts=40, bevel=.006)
cyl('dk_hp_pole', .012, .24, HP + Vector((0, 0, .13)), M_cream, verts=12, bevel=0)
cyl('dk_hp_arm', .014, .07, HP + Vector((0, 0, .256)), M_cream, rot=(0, rad(90), 0), verts=14, bevel=.004)
with Grp() as g:
    # 머리띠는 귀덮개 위에서 끝나고(귀덮개를 뚫지 않는다), 짧은 이음대가 귀덮개 윗면에 꽂힌다. 귀덮개 안쪽에는 어두운 쿠션
    o = torus('dk_hp_band', .085, .009, (0, 0, 0), M_dark, seg=30, ring=10, arc=150 / 360)
    o.matrix_basis = Matrix.Rotation(rad(90), 4, 'X') @ Matrix.Rotation(rad(15), 4, 'Z')
    ex, ez = .085 * math.cos(rad(15)), .085 * math.sin(rad(15))      # 머리띠 끝 자리
    for sx in (-1, 1):
        cyl(f'dk_hp_yoke{sx}', .0065, ez + .012, (sx * ex, 0, (ez - .012) / 2 + .003), M_dark, verts=12, bevel=0)
        cyl(f'dk_hp_cup{sx}', .045, .03, (sx * (ex + .004), 0, -.045 - .004), M_terra, rot=(0, rad(90), 0), verts=28, bevel=.011)
        cyl(f'dk_hp_pad{sx}', .037, .02, (sx * (ex - .019), 0, -.045 - .004), M_dark, rot=(0, rad(90), 0), verts=24, bevel=.008)
for o in g.objs: o.matrix_basis = Matrix.Scale(1.2, 4) @ o.matrix_basis
g.place(HP + Vector((0, 0, .27 - (.085 - .009) * 1.2 + .0005)), rad(90))
# 캔, 과자, 포스트잇 뭉치, 공책과 펜
can('dk_can0', (.45, 1.13, DESK_Z), M_blue); can('dk_can1', (.34, 1.155, DESK_Z), M_terra)
blob('dk_snack', (.19, .14, .07), (.42, .965, DESK_Z + .035), M_mustard, rot=(0, 0, rad(25)), levels=2, pinch=.8)
box('dk_notepad', (.1, .1, .03), (-.72, .72, DESK_Z + .015), toy('npad', '#f7dc74'), bevel=.004, rot=(0, 0, rad(12)))
box('dk_notebook', (.16, .2, .016), (-.3, .985, DESK_Z + .008), M_blue, bevel=.006, rot=(0, 0, rad(-8)))
cyl('dk_pen', .0065, .14, (.052, .74, DESK_Z + .0065), M_terra, rot=(rad(90), 0, rad(6)), verts=14, bevel=.002)
# 하드디스크 더미 (작은 NAS 흉내)
for k in range(3): box(f'dk_hdd{k}', (.19, .14, .04), (-1.02, .52, DESK_Z + .022 + k * .043), M_grey if k % 2 else M_slate, bevel=.012, rot=(0, 0, rad(4 - k * 5)))
# 모니터 베젤 오른쪽에 붙은 포스트잇 (화면은 가리지 않는다)
mfwd = Vector((math.sin(MAIN_YAW), -math.cos(MAIN_YAW), 0)); mright = Vector((math.cos(MAIN_YAW), math.sin(MAIN_YAW), 0))
MAIN_C = MAIN_P + Vector((0, 0, MAIN_ZC)) + mfwd * .0405
sticky('note_mon0', MAIN_C + mright * (MAIN_W / 2 + .05) + Vector((0, 0, -.11)) + mfwd * .001, mfwd, 2, size=.085)
sticky('note_mon1', MAIN_C + mright * (MAIN_W / 2 + .048) + Vector((0, 0, .07)) + mfwd * .001, mfwd, 4, size=.085)

# ───────────── 책상 아래 PC, 전선 ─────────────
PC = Vector((.3, .92, 0))
rb('pc_case', PC.x - .11, PC.x + .11, PC.y - .22, PC.y + .22, 0, .48, M_slate, r=.03, seg=3)
for i, z in enumerate((.15, .34)):
    torus(f'pc_fan{i}', .062, .009, (PC.x, PC.y - .222, z), M_fan, rot=(rad(90), 0, 0), seg=28, ring=8)
    cyl(f'pc_hub{i}', .022, .01, (PC.x, PC.y - .222, z), M_black, rot=(rad(90), 0, 0), verts=14, bevel=0)
M_cable = toy('cable', '#1d1e22', rough=.6, coat=0); M_cable_r = toy('cable_r', '#b8442e', rough=.6, coat=0)
# 책상 뒤(벽과 앞판 사이 틈)로 올라가는 굵은 선, 바닥에 늘어진 선, 다리 뒤로 돌아 랙으로 가는 빨간 랜선
tube('pc_cable0', [(.3, 1.165, .38), (.12, 1.2, .2), (-.3, 1.19, .06), (-.6, 1.14, .03), (-.76, 1.16, .25), (-.74, 1.226, .5), (-.74, 1.226, .63)], .008, M_cable)
tube('pc_cable1', [(.24, 1.165, .28), (.14, 1.17, .08), (0, 1.1, .016), (-.2, .96, .016), (-.12, .82, .016), (.06, .88, .016), (.13, 1.08, .016), (.16, 1.16, .035)], .007, M_cable)
tube('pc_cable2', [(.34, 1.165, .42), (.4, 1.2, .36), (.49, 1.233, .32), (.6, 1.228, .3), (.67, 1.19, .3), (.726, 1.17, .3)], .008, M_cable_r)

# ───────────── 북쪽 벽: 긴 선반 ─────────────
NS_Z, NS_X0, NS_X1, NS_D = 1.57, -1.2, .34, .27
rb('ns_shelf', NS_X0, NS_X1, IN - NS_D, IN, NS_Z - .07, NS_Z, r=.03, seg=4, wset=W_honey)
for i, x in enumerate((NS_X0 + .2, NS_X1 - .08)):
    rb(f'ns_bracket{i}', x - .03, x + .03, IN - NS_D + .085, IN, NS_Z - .2, NS_Z - .05, r=.024, wset=W_walnut)
rb('ns_led', NS_X0 + .06, NS_X1 - .06, IN - NS_D + .04, IN - NS_D + .065, NS_Z - .084, NS_Z - .068, M_led_warm, r=.005, seg=1)
succulent('ns_succ', (NS_X0 + .14, IN - .13, NS_Z), 1.)
book_row('ns_books0', (NS_X0 + .3, IN - .005, NS_Z), (1, 0, 0), (0, 1, 0), .4)
cactus('ns_cactus', (NS_X0 + .87, IN - .13, NS_Z), 1., pm=M_cream)
# VR 헤드셋: 흰 몸체 앞면에 세로로 긴 검은 센서 창 셋, 얼굴 쪽 검은 쿠션, 옆 팔에서 이어지는 뒤 머리띠와 위 머리띠
with Grp() as g:
    box('ns_vr_body', (.19, .075, .095), (0, 0, .0475), M_white, bevel=.034, seg=5)
    for i, x in enumerate((-.048, 0, .048)):
        box(f'ns_vr_lens{i}', (.023, .008, .05), (x, -.0375, .05), M_lens, bevel=.0038, seg=3)
    box('ns_vr_pad', (.16, .03, .078), (0, .048, .0475), M_dark, bevel=.014, seg=3)
    for sx in (-1, 1): box(f'ns_vr_arm{sx}', (.016, .09, .03), (sx * .098, .068, .052), M_white, bevel=.007, seg=2)
    o = torus('ns_vr_strap', .098, .01, (0, .108, .052), M_grey, seg=24, ring=8, arc=.5); o.scale = (1, .38, 1.6)
    tube('ns_vr_top', [(0, .03, .09), (0, .075, .122), (0, .125, .1), (0, .143, .06)], .008, M_grey, res=8)
for o in g.objs: o.matrix_basis = Matrix.Scale(1.3, 4) @ o.matrix_basis
g.place((NS_X0 + 1.15, IN - .205, NS_Z), rad(-8))
book_row('ns_books1', (NS_X1 - .22, IN - .005, NS_Z), (1, 0, 0), (0, 1, 0), .19, lean_end=True)

# ───────────── 북쪽 벽 동쪽: 화이트보드와 서버 랙 ─────────────
BX0, BX1, BZ0, BZ1 = .52, 1.3, 1.16, 1.745
rb('wb_frame', BX0 - .03, BX1 + .03, IN - .035, IN + .0, BZ0 - .03, BZ1 + .03, M_white, r=.016, seg=3)
plane('wb_board', BX1 - BX0, BZ1 - BZ0, ((BX0 + BX1) / 2, IN - .037, (BZ0 + BZ1) / 2), M_board)
rb('wb_tray', BX0 + .1, BX1 - .1, IN - .075, IN - .03, BZ0 - .05, BZ0 - .025, M_white, r=.008, seg=2)
for i, m in enumerate((M_terra, M_blue, M_dark)): cyl(f'wb_pen{i}', .013, .11, (BX0 + .2 + i * .11, IN - .055, BZ0 - .0115), m, rot=(0, rad(90), 0), verts=10, bevel=.003)
box('wb_eraser', (.09, .035, .03), (BX1 - .2, IN - .055, BZ0 - .0095), M_sage, bevel=.008)
sticky('note_wall0', (.41, IN, 1.31), (0, -1, 0), 0); sticky('note_wall1', (.42, IN, 1.185), (0, -1, 0), 1); sticky('note_wall2', (.29, IN, 1.29), (0, -1, 0), 3)
sticky('note_wall3', (.3, IN, 1.165), (0, -1, 0), 5)
# 서버 랙: 앞면이 남쪽을 본다
RK_X0, RK_X1, RK_Y0, RK_Z1 = .72, 1.3, .72, .8
rb('rack_body', RK_X0, RK_X1, RK_Y0, IN - .04, .04, RK_Z1, M_slate, r=.035, seg=4)
for i, (x, y) in enumerate([(RK_X0 + .07, RK_Y0 + .07), (RK_X1 - .07, RK_Y0 + .07), (RK_X0 + .07, IN - .11), (RK_X1 - .07, IN - .11)]):
    sphere(f'rack_wheel{i}', .04, (x, y, .04), M_black, seg=12, rings=8)
RF_X0, RF_X1, RF_Z0, RF_Z1 = RK_X0 + .05, RK_X1 - .05, .1, .75
plane('rack_face', RF_X1 - RF_X0, RF_Z1 - RF_Z0, ((RF_X0 + RF_X1) / 2, RK_Y0 - .002, (RF_Z0 + RF_Z1) / 2), M_rackface)
RACK_LEDS = []
for u_ in range(5):
    for k in range(4):
        RACK_LEDS.append(((RF_X0 + (.802 + k * .0512) * (RF_X1 - RF_X0), RK_Y0 - .004, RF_Z0 + (u_ + .6875) * (RF_Z1 - RF_Z0) / 5), 'blue' if k % 2 == 0 else 'green'))
# 랙 위: 앞과 왼쪽으로 늘어지는 덩굴(랙 가장자리를 5cm 지나서 내려간다), 공유기
pothos('rack_plant', (RK_X0 + .17, RK_Y0 + .17, RK_Z1), [((0, -.22), .22), ((-.22, 0), .3)], s=1.1, pm=M_cream)
RT = Vector((RK_X1 - .15, RK_Y0 + .2, RK_Z1))
box('rack_router', (.2, .15, .05), RT + Vector((0, 0, .025)), M_white, bevel=.012)
for i in range(2): cyl(f'rack_ant{i}', .007, .13, RT + Vector((-.07 + i * .14, .055, .1)), M_white, verts=8, bevel=.003, rot=(rad(-10), 0, 0))
tube('rack_cable1', [RT + Vector((0, .078, .025)), RT + Vector((.015, .16, .06)), (RT.x + .03, IN - .05, RK_Z1 + .04), (RT.x + .03, IN - .024, RK_Z1 - .06), (RT.x + .03, IN - .024, RK_Z1 - .3)], .006, M_cable)

# ───────────── 서쪽 벽: 선반, 걸이판, 포스터 ─────────────
WS_Z, WS_Y0, WS_Y1, WS_D = 1.6, -.5, .62, .27
rb('ws_shelf', -IN, -IN + WS_D, WS_Y0, WS_Y1, WS_Z - .07, WS_Z, r=.03, seg=4, wset=W_honey)
for i, y in enumerate((WS_Y0 + .16, WS_Y1 - .16)):
    rb(f'ws_bracket{i}', -IN, -IN + WS_D - .085, y - .03, y + .03, WS_Z - .2, WS_Z - .05, r=.024, wset=W_walnut)
rb('ws_led', -IN + WS_D - .065, -IN + WS_D - .04, WS_Y0 + .06, WS_Y1 - .06, WS_Z - .084, WS_Z - .068, M_led_warm, r=.005, seg=1)
book_row('ws_books0', (-IN + .005, WS_Y1 - .04, WS_Z), (0, -1, 0), (-1, 0, 0), .42)
rb('ws_box', -IN + .03, -IN + .23, -.16, .12, WS_Z, WS_Z + .17, M_card, r=.02)
rb('ws_boxlid', -IN + .02, -IN + .24, -.17, .13, WS_Z + .15, WS_Z + .21, M_terra, r=.02)
pothos('ws_pothos', (-IN + .135, WS_Y0 + .12, WS_Z), [((0, -.17), .36), ((.19, -.02), .2)])
# 걸이판
PG_Y0, PG_Y1, PG_Z0, PG_Z1 = -.38, .5, .95, 1.385
rb('peg_board', -IN, -IN + .025, PG_Y0, PG_Y1, PG_Z0, PG_Z1, M_cream, r=.012, seg=3)
# 구멍은 판 앞면에 그림으로 붙인다 (textures.py 의 pegboard: 구멍 간격·자리는 거기 인자와 맞춘다)
o = plane('peg_face', PG_Y1 - PG_Y0 - .03, PG_Z1 - PG_Z0 - .03, (-IN + .0265, (PG_Y0 + PG_Y1) / 2, (PG_Z0 + PG_Z1) / 2), M_pegface); o.rotation_euler = (rad(90), 0, rad(90))
rb('peg_shelf', -IN + .02, -IN + .13, PG_Y0 + .06, PG_Y0 + .38, PG_Z0 + .12, PG_Z0 + .145, r=.01, wset=W_walnut)
lathe('peg_cup', [(.034, 0), (.04, .008), (.04, .09), (.034, .09), (.034, .01)], (-IN + .075, PG_Y0 + .13, PG_Z0 + .145), M_blue, seg=36)
for i, (m, a) in enumerate(((M_terra, .12), (M_mustard, -.1), (M_sage, .02))): cyl(f'peg_pencil{i}', .006, .13, (-IN + .075 + a * .12, PG_Y0 + .13 + (i - 1) * .014, PG_Z0 + .222), m, rot=(a, a * .6, 0), verts=8, bevel=.002)
cactus('peg_cactus', (-IN + .08, PG_Y0 + .3, PG_Z0 + .145), .62, pm=M_cream, arm=(0, 1))
for i, y in enumerate((.12, .3)):
    cyl(f'peg_hook{i}', .008, .06, (-IN + .05, y, PG_Z1 - .12), M_brass, rot=(0, rad(90), 0), verts=10, bevel=.002)
torus('peg_keyring', .03, .005, (-IN + .07, .3, PG_Z1 - .15), M_brass, rot=(0, rad(90), 0), seg=20, ring=6)
box('peg_keytag', (.012, .045, .07), (-IN + .07, .3, PG_Z1 - .215), M_terra, bevel=.006)
box('peg_caliper', (.012, .05, .24), (-IN + .045, .12, PG_Z1 - .24), M_metal, bevel=.004)
box('peg_caliper_jaw', (.016, .1, .03), (-IN + .045, .095, PG_Z1 - .135), M_metal, bevel=.004)
sticky('note_peg0', (-IN + .025, -.2, PG_Z1 - .1), (1, 0, 0), 1); sticky('note_peg1', (-IN + .025, -.08, PG_Z1 - .13), (1, 0, 0), 0)
# 포스터 액자 (책장 위 벽)
PO_Y, PO_Z = -.94, 1.52
rb('poster_frame', -IN, -IN + .03, PO_Y - .2, PO_Y + .2, PO_Z - .26, PO_Z + .26, r=.012, wset=W_walnut)
o = plane('poster_print', .34, .46, (-IN + .031, PO_Y, PO_Z), M_poster); o.rotation_euler = (rad(90), 0, rad(90))

# ───────────── 서쪽 벽 남쪽: 낮은 책장 ─────────────
# 옆판 둘 사이에 뒤판과 선반 석 장을 끼우고, 윗판은 옆판 위에 얹어 살짝 내민다 (면이 겹치지 않게 판마다 자리를 나눈다)
rb('bc_side0', -IN, -IN + BC_D, BC_Y0, BC_Y0 + .04, 0, BC_H - .02, r=.014, wset=W_walnut)
rb('bc_side1', -IN, -IN + BC_D, BC_Y1 - .04, BC_Y1, 0, BC_H - .02, r=.014, wset=W_walnut)
rb('bc_back', -IN + .001, -IN + .02, BC_Y0 + .035, BC_Y1 - .035, .03, BC_H - .02, r=.004, wset=W_walnut)
for i, z in enumerate((.05, .37, .69)):
    rb(f'bc_board{i}', -IN + .015, -IN + BC_D - .004, BC_Y0 + .035, BC_Y1 - .035, z - .04, z, r=.01, wset=W_honey)
rb('bc_board3', -IN, -IN + BC_D + .02, BC_Y0 - .02, BC_Y1 + .02, BC_H - .04, BC_H, r=.014, wset=W_honey)
book_row('bc_books0', (-IN + .03, BC_Y1 - .05, .69), (0, -1, 0), (-1, 0, 0), .44, h=(.18, .27), d=(.16, .2))
book_row('bc_books1', (-IN + .03, BC_Y1 - .05, .37), (0, -1, 0), (-1, 0, 0), .16, h=(.18, .27), d=(.16, .2), lean_end=False, stack=3)
rb('bc_bin', -IN + .04, -IN + BC_D - .02, BC_Y0 + .06, BC_Y0 + .28, .05, .27, M_sage, r=.03, seg=3)
book_row('bc_books2', (-IN + .03, BC_Y1 - .05, .05), (0, -1, 0), (-1, 0, 0), .2, h=(.2, .27), d=(.16, .2))
# 책장 위: 지구본 대신 작은 스피커와 식물
pothos('bc_plant', (-IN + .16, BC_Y0 + .16, BC_H), [((.215, 0), .3), ((0, -.24), .2)], s=1.15, pm=M_mustard)
box('bc_speaker', (.13, .15, .2), (-IN + .13, BC_Y1 - .14, BC_H + .1), M_cream, bevel=.03, seg=4)
for i, (z, r_) in enumerate(((BC_H + .075, .042), (BC_H + .15, .022))): cyl(f'bc_spk{i}', r_, .012, (-IN + .197, BC_Y1 - .14, z), M_dark, rot=(0, rad(90), 0), verts=18, bevel=.004)

# ───────────── 바닥: 러그, 의자, 상자, 화분 ─────────────
cyl('rug_round', .8, .016, (.02, -.12, .008), M_rug, verts=64, bevel=.006)
lathe('rug_ring', [(.6, .0155), (.61, .0185), (.68, .0185), (.69, .0155)], (.02, -.12, 0), M_rug2, seg=64, cap=False)
lathe('rug_ring2', [(.5, .0155), (.505, .018), (.53, .018), (.535, .0155)], (.02, -.12, 0), M_rug2, seg=64, cap=False)
# 의자: 방금 일어난 듯 비스듬히 빼 둔 빈 의자
with Grp() as g:
    for k in range(5):
        a = k * 2 * math.pi / 5
        box(f'chair_leg{k}', (.27, .045, .035), (.135 * math.cos(a), .135 * math.sin(a), .075), M_metal, bevel=.014, rot=(0, rad(8), a))
        sphere(f'chair_wheel{k}', .036, (.27 * math.cos(a), .27 * math.sin(a), .036), M_black, seg=12, rings=8, scale=(1, 1, 1))
    cyl('chair_hub', .045, .08, (0, 0, .1), M_metal, verts=16, bevel=.01)
    cyl('chair_post', .024, .3, (0, 0, .27), M_metal, verts=12, bevel=0)
    cyl('chair_plate', .15, .03, (0, 0, .412), W_walnut['X'], verts=28, bevel=.012)
    blob('chair_seat', (.56, .54, .2), (0, 0, .51), M_fabric, levels=3)
    tube('chair_stay', [(0, .06, .385), (0, .3, .385), (0, .395, .43), (0, .415, .6), (0, .395, .8), (0, .36, .87)], .022, toy('chairstay', WALNUT, rough=.45, coat=.2), res=10, ring=10)
    blob('chair_back', (.54, .15, .42), (0, .31, .87), toy('chairwood', HONEY, rough=.45, coat=.2), rot=(rad(-8), 0, 0), levels=3)
    blob('chair_pad', (.46, .1, .34), (0, .25, .88), M_fabric, rot=(rad(-8), 0, 0), levels=3)
for o in g.objs: o.matrix_basis = Matrix.Scale(1.1, 4) @ o.matrix_basis
g.place((.1, -.18, .0186), rad(205))   # 러그 위
# 종이 상자(날개를 벌려 연 채로, 위에 방석), 바닥의 캔, 슬리퍼 — 모두 러그 밖이거나 러그 위 높이에 놓는다
BXX0, BXX1, BXY0, BXY1, BXH = .86, 1.26, -.46, -.1, .3
rb('fl_box', BXX0, BXX1, BXY0, BXY1, 0, BXH, M_card, r=.014)
FL = .17; fa = rad(38)
box('fl_boxflap0', (BXX1 - BXX0, FL, .012), ((BXX0 + BXX1) / 2, BXY0 - FL / 2 * math.cos(fa), BXH + FL / 2 * math.sin(fa)), M_card, bevel=.004, rot=(-fa, 0, 0))
box('fl_boxflap1', (BXX1 - BXX0, FL, .012), ((BXX0 + BXX1) / 2, BXY1 + FL / 2 * math.cos(fa), BXH + FL / 2 * math.sin(fa)), M_card, bevel=.004, rot=(fa, 0, 0))
blob('fl_cushion', (.3, .3, .1), ((BXX0 + BXX1) / 2, (BXY0 + BXY1) / 2, BXH + .052), M_terra, levels=3)
can('fl_can0', (-.6, -.96, 0), M_terra, lying=rad(40)); can('fl_can1', (-.74, -1.1, 0), M_blue)
for i, (x, y, a) in enumerate(((.42, .32, 20), (.56, .28, 8))):   # 러그 위
    blob(f'fl_slipper{i}', (.12, .26, .05), (x, y, .0185 + .026), M_blue, rot=(0, 0, rad(a)), levels=2)
    blob(f'fl_slipper_top{i}', (.126, .13, .075), (x - math.sin(rad(a)) * .06, y + math.cos(rad(a)) * .06, .0185 + .05), M_blue, rot=(0, 0, rad(a)), levels=2)
# 로봇 청소기 (러그 밖)
RV = Vector((.52, -1.1, 0))
cyl('fl_robot', .17, .075, RV + Vector((0, 0, .0375)), M_white, verts=40, bevel=.022)
cyl('fl_robot_top', .075, .02, RV + Vector((0, 0, .082)), M_dark, verts=28, bevel=.008)
sphere('fl_robot_led', .014, RV + Vector((.1, -.08, .075)), M_fan, seg=8, rings=6, scale=(1, 1, .5))
# 큰 화분 (랙 앞): 잎마다 방향과 높이를 달리해 서로 겹치지 않게, 랙 쪽으로는 뻗지 않게
FP = Vector((1.02, .3, 0))
lathe('fl_pot', [(.1, 0), (.14, .02), (.17, .26), (.185, .27), (.185, .3), (.15, .3), (.15, .26)], FP, M_cream, seg=56)
cyl('fl_pot_soil', .15, .01, FP + Vector((0, 0, .265)), M_soil, verts=48, bevel=0)
for k, (deg, reach, L) in enumerate(((150, .17, .28), (212, .2, .46), (268, .17, .3), (325, .2, .5), (22, .15, .38), (95, .05, .66))):
    a = rad(deg); dr = Vector((math.cos(a), math.sin(a), 0)); tip = FP + dr * reach + Vector((0, 0, .27 + L))
    tube(f'fl_stem{k}', [FP + dr * .03 + Vector((0, 0, .262)), FP + dr * (.03 + reach * .25) + Vector((0, 0, .27 + L * .6)), tip], .009, M_leaf2, res=6)
    o = sphere(f'fl_leaf{k}', .115, tip + dr * .095 + Vector((0, 0, .03)), M_leaf if k % 2 else M_leaf2, seg=24, rings=12, scale=(1.15, .85, .14)); o.rotation_euler = (0, rad(-18), a)

# ───────────── 꼬마전구 줄 (서쪽 벽 위쪽) ─────────────
M_fairy = glow('fairy', '#ffc27a', 11.)
BULBS = []
def string_lights(name, pts, n, sag=.08):
    path = []
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        for k in range(12):
            t = k / 12; path.append(a.lerp(b, t) + Vector((0, 0, -sag * 4 * t * (1 - t))))
    path.append(Vector(pts[-1]))
    tube(name, path, .004, M_cable, res=4)
    bb = Batch(name + '_b', [M_fairy])
    for k in range(n):
        f = (k + .5) / n * (len(path) - 1); i = int(f); p = path[i].lerp(path[min(i + 1, len(path) - 1)], f - i) + Vector((0, 0, -.022))
        bb.box((.03, .03, .036), p); BULBS.append(p)
    finish(bb.build(), None, bevel=.013, seg=3)
string_lights('ws_lights', [(-IN + .04, -1.3, WH - .07), (-IN + .04, -.62, WH - .09), (-IN + .04, .1, WH - .07), (-IN + .04, .8, WH - .09), (-IN + .04, IN - .045, WH - .07)], 15, .055)
string_lights('ns_lights', [(-IN + .05, IN - .04, WH - .07), (-.5, IN - .04, WH - .09), (.3, IN - .04, WH - .07), (1.36, IN - .04, WH - .09)], 12, .055)

# ───────────── 유리 상자 (미리보기 렌더에만. 웹에서는 셰이더로 따로 그린다) ─────────────
if A['glass'] == '1':
    gb = box('case_glass', (CASE * 2, CASE * 2, CASE_Z1 - CASE_Z0), (0, 0, (CASE_Z0 + CASE_Z1) / 2), glass('caseglass', (1, 1, 1), rough=0.), bevel=.012, seg=2)
    sd = gb.modifiers.new('solid', 'SOLIDIFY'); sd.thickness = .014; sd.offset = -1

# ───────────── 조명 ─────────────
Wd = S.world = bpy.data.worlds.new('night')
try: Wd.use_nodes = True
except Exception: pass
bg = next(n for n in Wd.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs['Color'].default_value = (.012, .012, .018, 1); bg.inputs['Strength'].default_value = 1
def light(name, kind, loc, rot, energy, color, size=.1, spot=None):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind in ('POINT', 'SPOT'): ld.shadow_soft_size = size
    if kind == 'AREA': ld.size = size
    if spot: ld.spot_size, ld.spot_blend = spot
    o = bpy.data.objects.new(name, ld); o.location = loc; o.rotation_euler = rot; S.collection.objects.link(o)
    try: o.visible_camera = False; o.visible_glossy = False; o.visible_transmission = False
    except Exception: pass
    return o
WARM = (1., .64, .34)
light('L_lamp', 'POINT', LAMP + Vector((0, 0, .42)), (0, 0, 0), 85, WARM, .06)
light('L_lamp_up', 'SPOT', LAMP + Vector((0, 0, .52)), (rad(180), 0, 0), 15, WARM, .04, (rad(120), .9))
light('L_ns', 'AREA', ((NS_X0 + NS_X1) / 2, IN - NS_D + .05, NS_Z - .08), (rad(25), 0, 0), 22, WARM, .1).data.shape = 'RECTANGLE'
bpy.data.lights['L_ns'].size = NS_X1 - NS_X0 - .2; bpy.data.lights['L_ns'].size_y = .04
light('L_ws', 'AREA', (-IN + WS_D - .05, (WS_Y0 + WS_Y1) / 2, WS_Z - .08), (0, rad(-25), 0), 14, WARM, .1).data.shape = 'RECTANGLE'
bpy.data.lights['L_ws'].size = .04; bpy.data.lights['L_ws'].size_y = WS_Y1 - WS_Y0 - .2
light('L_fill', 'AREA', (.5, -.5, 4.2), (0, 0, 0), 55, (.62, .72, 1.), 3.2)                       # 유리 천장 너머의 푸르스름한 밤 공기
light('L_front', 'AREA', (3.2, -3.2, 2.4), (rad(62), 0, rad(45)), 42, (1., .8, .62), 2.5)        # 카메라 쪽에서 살짝 받쳐 주는 빛
for i, p in enumerate(BULBS[1::3]): light(f'L_fairy{i}', 'POINT', p + Vector((.06, -.06, -.02)), (0, 0, 0), 1.5, WARM, .02)
light('L_mon', 'AREA', MAIN_C + mfwd * .12, ((rad(90)), 0, MAIN_YAW), 7, (.55, .7, 1.), .5)
light('L_pc', 'POINT', (PC.x, PC.y - .3, .26), (0, 0, 0), .8, (.4, .8, 1.), .05)
light('L_rack', 'POINT', ((RK_X0 + RK_X1) / 2, RK_Y0 - .25, .5), (0, 0, 0), 1.6, (.5, .7, 1.), .05)

# ───────────── 카메라 ─────────────
TARGET = Vector((0, 0, .94)); HOME_YAW, HOME_EL, HOME_DIST, LENS = rad(45), rad(27), 12.5, 85
def orbit(yaw, el, dist=HOME_DIST): return TARGET + dist * Vector((math.cos(el) * math.sin(yaw), -math.cos(el) * math.cos(yaw), math.sin(el)))
cam = bpy.data.cameras.new('cam'); cam.lens = LENS; cam.sensor_width = 36
co = bpy.data.objects.new('cam', cam); S.collection.objects.link(co); S.camera = co
EYE = orbit(HOME_YAW, HOME_EL)
MON_N = mfwd
CAMS = {'home': (EYE, TARGET, LENS), 'left': (orbit(HOME_YAW - rad(38), rad(22)), TARGET, LENS), 'right': (orbit(HOME_YAW + rad(38), rad(22)), TARGET, LENS),
        'top': (orbit(HOME_YAW, rad(58)), TARGET, LENS), 'low': (orbit(HOME_YAW + rad(10), rad(12)), TARGET, LENS),
        'monitor': (MAIN_C + MON_N * .75, MAIN_C, 24), 'desk': (orbit(HOME_YAW, rad(30), 5.), Vector((-.4, .6, .9)), LENS)}
pos, tgt, lens = CAMS.get(A['cam'], CAMS['home'])
if A['look']:   # 구역 확대: --look x,y,z --view 방위각,높이각,거리 (도, 미터)
    tgt = Vector([float(v) for v in A['look'].split(',')]); vy, ve, vd = [float(v) for v in (A['view'] or '45,27,4').split(',')]
    pos = tgt + vd * Vector((math.cos(rad(ve)) * math.sin(rad(vy)), -math.cos(rad(ve)) * math.cos(rad(vy)), math.sin(rad(ve)))); lens = LENS
co.location = pos; cam.lens = lens
co.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()

# ───────────── 렌더 설정 ─────────────
dev = use_gpu(S)
S.cycles.samples = int(A['samples']); S.cycles.use_denoising = True
try: S.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
S.cycles.max_bounces = 8; S.cycles.diffuse_bounces = 4; S.cycles.glossy_bounces = 4; S.cycles.transmission_bounces = 8
S.cycles.sample_clamp_indirect = 6; S.cycles.blur_glossy = 1.0
S.cycles.use_light_tree = True
w_, h_ = map(int, A['res'].split('x')); S.render.resolution_x, S.render.resolution_y = w_, h_; S.render.resolution_percentage = 100
S.view_settings.view_transform = 'AgX'
try: S.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
S.view_settings.exposure = 0.8
S.render.filepath = A['out']; S.render.image_settings.file_format = 'PNG'

apply_all()
# 웹과 굽기에 넘길 위치 정보 (bake.py, meta.py가 읽는다)
S['rack_leds'] = [[*p, 0 if c == 'blue' else 1] for p, c in RACK_LEDS]
S['eye'] = list(EYE); S['target'] = list(TARGET)
S['orbit'] = [HOME_YAW, HOME_EL, HOME_DIST]
S['case'] = [CASE, CASE_Z0, CASE_Z1]
# 보이는 면 판단용 자리들: 돌려 볼 수 있는 범위의 바깥 둘레 + 모니터로 다가간 자리
S['views_orbit'] = [list(orbit(HOME_YAW + rad(dy), rad(el))) for dy in (-48, -24, 0, 24, 48) for el in (9, 27, 46, 64)]
S['views_zoom'] = [list(MAIN_C + MON_N * d + Vector((0, 0, dz))) for d in (.4, .7, 1.2, 2.2) for dz in (-.05, .08)]
if A['blend']: bpy.ops.wm.save_as_mainfile(filepath=A['blend'])
if A['render']: bpy.ops.render.render(write_still=True)
print('build ok', dev, len(S.objects), 'objects', sum(len(o.data.polygons) for o in S.objects if o.type == 'MESH'), 'faces')
