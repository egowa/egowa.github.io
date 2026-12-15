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
M_wall = noisy('wallpaint', hexc('#aaa09e'), rough=.75, scale=14, amt=.035, bump=.02)
M_cream = toy('cream', CREAM); M_white = toy('white', '#f6f1e6', rough=.4)
M_dark = toy('dark', INK, rough=.42, coat=.2); M_black = toy('black', '#17181c', rough=.35, coat=.3)
M_lens = toy('lens', '#0b0c0f', rough=.7, coat=0)   # 고글 앞 센서 창: 주변 불빛이 비쳐 갈색으로 뜨지 않게 무광
M_grey = toy('grey', '#8d9099'); M_slate = toy('slate', '#4a4f5d', rough=.5, coat=.15)
M_terra = toy('terra', TERRA); M_mustard = toy('mustard', MUSTARD); M_sage = toy('sage', SAGE); M_blue = toy('blue', BLUE)
M_leaf = toy('leaf', '#6f9a58', rough=.5, coat=.2); M_leaf2 = toy('leaf2', '#4f7f4a', rough=.5, coat=.2); M_soil = toy('soil', '#4a3528', rough=.9, coat=0)
M_fabric = toy('fabric', '#ead9c2', rough=.85, coat=0, sheen=.6); M_rug2 = toy('rugt', '#d27a52', rough=.95, coat=0, sheen=.8)
M_metal = toy('metal', '#b9bcc4', rough=.3, metal=1., coat=0); M_brass = toy('brass', '#c9a25a', rough=.32, metal=1., coat=0)
M_card = toy('cardboard', '#c69a66', rough=.85, coat=0)
W_honey = wood_set('honey', hexc(HONEY), hexc('#b97a40'), rough=.42, coat=.18, figure=.35, fine=.5)
W_walnut = wood_set('walnut', hexc(WALNUT), hexc('#6d4226'), rough=.45, coat=.18, figure=.35, fine=.5)
W_table = wood_set('tabletop', hexc('#3a2a22'), hexc('#241812'), rough=.38, coat=.3, figure=.5, fine=.35)
M_planks = vcol_mat('planks', rough=.46, coat=.15, grain=.29)
M_covers = vcol_mat('covers', rough=.65, coat=.04)
M_books = vcol_mat('books', rough=.55, coat=.08, paper='#efe6d2')
M_keys = img_mat('keys', T + 'keys.png', rough=.48)
M_teal = toy('enamel', '#346566', rough=.34, coat=.3)
M_copper = toy('copper', '#bc7952', rough=.38, metal=.62)
M_trim = toy('satin', '#d7ac6b', rough=.38, metal=.48)
M_glint = glow('status', '#86ffe0', 2.8)
M_shade = glow('shade', '#ffae50', .85, base='#ffd9a3')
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
# 받침 테두리와 노출된 마루의 마감재
rb('shell_bead_s',-1.526,1.526,-1.584,-1.572,-.218,-.203,M_trim,r=.005,seg=2)
rb('shell_bead_e',1.572,1.584,-1.526,1.526,-.218,-.203,M_trim,r=.005,seg=2)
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

# 벽의 바깥 끝에는 모서리 기둥, 하단에는 얇은 체리목 띠.
rb('shell_post_w',-OUT-.006,-IN+.006,-OUT-.012,-OUT+.058,-.004,WH+.005,r=.019,wset=W_walnut)
rb('shell_post_n',OUT-.058,OUT+.012,IN-.006,OUT+.006,-.004,WH+.005,r=.019,wset=W_walnut)
rb('shell_rail_n',-1.22,1.327,1.235,1.251,.847,.882,r=.007,wset=W_walnut)
rb('shell_rail_w',-1.251,-1.235,-1.34,1.23,.847,.882,r=.007,wset=W_walnut)
# ───────────── 식물 ─────────────
def pot(name, c, r=.09, h=.125, m=None):
    lathe(name, [(r*.7,0),(r*.82,h*.042),(r*.82,h*.11),(r*.94,h*.21),
                 (r,h*.81),(r*1.07,h*.88),(r*1.07,h*.965),(r*1.03,h),(r*.9,h),(r*.9,h*.82)],
          c,m or M_terra,seg=28)
    torus(name+'_band',r*.955,h*.027,Vector(c)+Vector((0,0,h*.29)),M_trim,seg=24,ring=4)
    cyl(name + '_soil', r * .9, .01, Vector(c) + Vector((0, 0, h * .88)), M_soil, verts=48, bevel=0)
def succulent(name, c, s=1., m=None, pm=None):
    """꽃처럼 펼쳐진 다육이: 바깥 잎 여섯 장과 안쪽 잎 석 장. 잎끼리 겹치지 않게 간격과 높이를 둔다."""
    s *= 1.4; pot(name, c, .06 * s, .085 * s, pm); z = c[2] + .085 * s
    for k in range(6):
        a = k * math.pi / 3
        leaf = sphere(f'{name}_l{k}', .031*s,(c[0]+.041*s*math.cos(a),c[1]+.041*s*math.sin(a),z+.012*s),
                      m or (M_leaf if k%2 else M_sage),seg=10,rings=6,scale=(1.15,.48,.43))
        for v in leaf.data.vertices:
            v.co.y *= 1-.32*v.co.x/(.036*s)
        leaf.rotation_euler = (0,rad(-35),a)
    for k in range(3):
        a = k * 2 * math.pi / 3 + math.pi / 6
        sphere(f'{name}_l{6 + k}', .02 * s, (c[0] + .016 * s * math.cos(a), c[1] + .016 * s * math.sin(a), z + .03 * s), m or M_leaf2, seg=12, rings=8, scale=(1.1, .7, .45)).rotation_euler = (0, rad(-55), a)
def cactus(name, c, s=1., pm=None, arm=(1, 0)):
    """arm: 팔이 뻗는 수평 방향 (벽에 붙여 둘 때는 벽과 나란히)."""
    ax, ay = arm; s *= 1.35; pot(name, c, .055 * s, .08 * s, pm); z = c[2] + .08 * s
    sphere(name + '_b', .04 * s, (c[0], c[1], z + .07 * s), M_leaf2, seg=12, rings=8, scale=(1, 1, 2.2))
    sphere(name + '_a', .022 * s, (c[0] + .05 * s * ax, c[1] + .05 * s * ay, z + .09 * s), M_leaf2, seg=10, rings=6, scale=(1, 1, 1.9))
    sphere(name + '_c', .02 * s, (c[0] - .045 * s * ax, c[1] - .045 * s * ay, z + .06 * s), M_leaf2, seg=10, rings=6, scale=(1, 1, 1.6))
    for k in range(5):
        a = k*math.tau/5
        sphere(name+'_f', .011*s,(c[0]+.011*s*math.cos(a),c[1]+.011*s*math.sin(a),z+.162*s),
               M_terra, seg=8,rings=4, scale=(1,.8,.72))
    sphere(name+'_pollen',.008*s,(c[0],c[1],z+.169*s),M_mustard,seg=8,rings=4)

def vine_leaf(name, start, axis, normal, width, m):
    # 하트 모양으로 넓게 벌어졌다가 아래로 휘는 잎끝
    axis = Vector(axis)
    across = axis.cross(normal).normalized()
    bm = bmesh.new()
    rows = []
    for i,span in enumerate((.12,.88,1,.88,.67,.38,.035)):
        t = i/6
        row = []
        for u in (-1,0,1):
            p = start + axis*t + across*(u*width*span)
            p += normal*(width*(.42*math.sin(math.pi*t)-.25*abs(u)*span-.19*t*t))
            if i==1 and u: p-=axis*.19
            row.append(bm.verts.new(p))
        rows.append(row)
    for lo,hi in zip(rows,rows[1:]):
        for j in range(2): bm.faces.new((lo[j],lo[j+1],hi[j+1],hi[j]))
    leaf = mesh_obj(name,bm,[m])
    for face in leaf.data.polygons: face.use_smooth = True
    leaf.modifiers.new('skin','SOLIDIFY').thickness = width*.12

def pothos(name, c, drops, s=1., pm=None, r=.075):
    """화분에서 늘어지는 덩굴. drops: (화분 가운데에서 덩굴이 꺾여 내려가는 자리까지의 수평 벡터, 늘어지는 길이)들.
    수평 벡터는 선반·가구 가장자리를 5cm쯤 지나야 한다 (잎이 가구를 파고들지 않게)."""
    s *= 1.3; pot(name, c, r * s, .1 * s, pm); top = Vector(c) + Vector((0, 0, .1 * s))
    # 화분 가장자리를 따라 바깥으로 누운 잎 여섯 장 (서로 겹치지 않게 간격을 둔다. 덩굴은 그 위로 솟았다가 넘어간다)
    cyl(name+'_stem',.012*s,.041*s,top+Vector((0,0,.001*s)),M_leaf2,verts=10)
    for k in range(6):
        a = k * math.pi / 3 + .35
        vine_leaf(f'{name}_t{k}',top+Vector((0,0,.012*s)),
                  Vector((.107*math.cos(a),.107*math.sin(a),.023+.022*(k%2)))*s,
                  Vector((0,0,1)),.035*s,M_leaf if k%2 else M_leaf2)
    for vi, (d, L) in enumerate(drops):
        d = Vector((d[0], d[1], 0)); dh = d.normalized(); nrm = Vector((-dh.y, dh.x, 0))
        pts = [top + Vector((0, 0, -.012)), top + dh * (.028 * s) + Vector((0, 0, .075 * s)), top + dh * (.095 * s) + Vector((0, 0, .07 * s)), top + d + Vector((0, 0, -.02 * s))]
        n = max(2, round(L / (.072 * s)))
        hang = [top + d + Vector((.006 * math.sin(k * 2.1 + vi), .006 * math.cos(k * 1.3), -.02 * s - L * k / n)) for k in range(1, n + 1)]
        tube(f'{name}_v{vi}', pts + hang, .0045 * s, M_leaf2, res=6)
        for k, p_ in enumerate(hang):
            # 잎은 줄기 양옆으로 번갈아, 앞뒤로도 조금 어긋나게 단다 (이웃 잎과 겹치지 않는다). 끝은 바깥 아래를 향한다
            side = 1 if (k + vi) % 2 else -1
            axis = (nrm*side*.047 + dh*.009 + Vector((0,0,-.068)))*s
            vine_leaf(f'{name}_v{vi}l{k}',p_,axis,dh,.034*s,M_leaf if side==1 else M_leaf2)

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
        # 책등 윗부분의 제본 띠와 제목 라벨
        for dz, height, width, material in ((.8,.009,.78,M_brass), (.65,.035,.59,M_cream), (.14,.008,.78,M_cream)):
            pos = c - back * (dd / 2) + Vector((0,0,(dz - .5) * hh))
            box(name + '_band', (width * w,.003,height), pos, material, bevel=0, rot=(0,0,yaw))
        b.box((w, dd, hh), c, rot=yaw, colour=R.choice(PASTEL)); t += w + .003; prev = hh
    z = 0.
    for s_ in range(stack):   # 줄 끝에 눕힌 책 더미 (줄 끝에서 30cm를 더 쓴다)
        w, dd, th = R.uniform(.2, .24), R.uniform(.15, .18), R.uniform(.045, .055)
        center = Vector(p0) + along*(t+.165) - back*.125 + Vector((0,0,z+th/2))
        angle = yaw + R.uniform(-.18,.18)
        color = R.choice(PASTEL)
        cover = Batch(name+'_cover',[M_covers])
        for side in (-1,1):
            cover.box((w,dd,.006),center+Vector((0,0,side*(th/2-.003))),rot=angle,colour=color)
        cover.box((w-.012,dd-.012,th-.012),center,rot=angle,colour=hexc('#eedbbe'))
        cover.box((w-.003,.01,th-.01),center+Vector((math.sin(angle),-math.cos(angle),0))*(dd/2-.004),rot=angle,colour=color)
        finish(cover.build(),None,bevel=.002,seg=2)
        z += th+.0005
    return finish(b.build(), None, bevel=.008, seg=2), t
def book_stack(name, c, n, yaw=0.):
    # 책등은 둥글게, 종이는 표지 안쪽으로 들여 책 사이의 얇은 그림자를 만든다.
    b = Batch(name,[M_covers])
    z = c[2]
    for k in range(n):
        h = R.uniform(.042,.058)
        w,d = R.uniform(.21,.25), R.uniform(.16,.18)
        a = yaw + R.uniform(-.25,.25)
        color = R.choice(PASTEL)
        for zz in (z+.003,z+h-.003):
            b.box((w,d,.006),(c[0],c[1],zz),rot=a,colour=color)
        b.box((w-.01,d-.01,h-.012),(c[0],c[1],z+h/2),rot=a,colour=hexc('#f4dfbc'))
        x,y = c[0]+math.sin(a)*(d/2-.004), c[1]-math.cos(a)*(d/2-.004)
        b.box((w-.003,.009,h-.01),(x,y,z+h/2),rot=a,colour=color)
        z += h+.0004
    finish(b.build(),None,bevel=.0024,seg=2)
    return z

# ───────────── 책상 (L자: 북쪽 벽 본체 + 서쪽 벽 날개) ─────────────
DX1, DY0, WX1, WY0 = .58, .58, -.58, -.56      # 본체 동쪽 끝, 본체 앞 가장자리, 날개 동쪽 가장자리, 날개 남쪽 끝
rb('desk_top_n', -IN + .01, DX1, DY0, IN - .01, DESK_Z - .095, DESK_Z, r=.042, seg=4, wset=W_honey)
rb('desk_top_w', -IN + .01, WX1, WY0, DY0, DESK_Z - .095, DESK_Z, r=.042, seg=4, wset=W_honey)
for i, (x, y) in enumerate([(DX1 - .082, DY0 + .172), (DX1 - .09, IN - .1), (-IN + .1, IN - .1)]):
    rb(f'desk_leg{i}', x - .065, x + .065, y - .065, y + .065, .025, DESK_Z - .08, r=.035, seg=4, wset=W_walnut)
    cyl(f'desk_ferrule{i}',.059,.052,(x,y,.026),M_copper,verts=20,bevel=.005)
rb('desk_apron_n', -IN + .06, DX1 - .06, IN - .09, IN - .05, DESK_Z - .2, DESK_Z - .06, r=.012, wset=W_walnut)
# 날개 아래 서랍장
rb('desk_drawers', -IN + .04, WX1 - .04, WY0 + .04, WY0 + .5, .04, DESK_Z - .065, r=.03, seg=3, wset=W_walnut)
for k in range(3):
    z0 = .08 + k * .195
    rb(f'desk_drawer{k}', WX1 - .06, WX1 - .02, WY0 + .07, WY0 + .47, z0, z0 + .175, r=.018, wset=W_honey)
    lathe(f'desk_knob{k}', [(.033,0),(.033,.005),(.015,.01),(.014,.026),(.029,.03),(.032,.039),(.026,.046)],
          (WX1-.021,WY0+.27,z0+.09), M_trim, seg=22, rot=(0,rad(90),0))
    for sign in (-1,1):
        box(f'desk_drawer_edge{k}', (.005,.322,.008), (WX1-.02,WY0+.27,z0+.0875+sign*.061), W_walnut['Y'], bevel=.002)
rb('desk_drawer_plinth',-1.19,-.815,-.485,-.09,0,.055,r=.012,wset=W_walnut)
# 모니터 받침 선반
RX0, RX1, RY0 = -.66, .1, .86
rb('desk_riser_top', RX0, RX1, RY0, IN - .04, DESK_Z + .075, DESK_Z + .125, r=.024, seg=3, wset=W_walnut)
for i, x in enumerate((RX0 + .04, RX1 - .04)):
    rb(f'desk_riser_leg{i}', x - .035, x + .035, RY0 + .03, IN - .07, DESK_Z, DESK_Z + .09, r=.016, wset=W_walnut)

# ───────────── 모니터 ─────────────
def monitor(name, w, h, smat, stand=.075, screen_name=None):
    """원점이 받침 바닥 가운데, 화면은 -Y를 본다."""
    zc = stand + h / 2 + .04
    # 패널 전면 위치는 글 목록 캔버스와 정확히 일치시킨다.
    box(name + '_bezel', (w+.044, .043, h+.058), (0,-.019,zc-.007), M_black, bevel=.016, seg=4)
    box(name + '_back', (w+.035, .045, h+.045), (0,.016,zc-.007), M_slate, bevel=.021, seg=4)
    plane(screen_name or name + '_screen', w, h, (0, -.041, zc), smat)
    chin = zc-h/2-.018
    box(name+'_chin', (w+.021,.005,.022), (0,-.041,chin), M_slate, bevel=.002)
    box(name+'_logo', (.047,.002,.005), (0,-.044,chin), M_metal, bevel=.0008)
    box(name+'_status', (.012,.002,.005), (w/2-.02,-.044,chin), M_glint, bevel=.0008)
    box(name+'_neck', (.067,.04,zc), (0,.059,zc/2+.014), M_dark, bevel=.013)
    cyl(name+'_hinge', .029, .104, (0,.052,zc), M_metal, rot=(0,rad(90),0), verts=20)
    lathe(name+'_foot', [(.131,0),(.14,.005),(.14,.013),(.131,.02),(.069,.025),(.043,.035)],
          (0,.03,0), M_dark, seg=36)
    torus(name+'_rim', .137,.0035,(0,.03,.015),M_trim,seg=36,ring=4)
    return zc
MAIN_W, MAIN_H = .72, .405
with Grp() as g: MAIN_ZC = monitor('mon_main', MAIN_W, MAIN_H, M_scr_main)
MAIN_YAW = rad(14); MAIN_P = Vector((-.26, 1.04, DESK_Z + .125)); g.place(MAIN_P, MAIN_YAW)
with Grp() as g: SIDE_ZC = monitor('mon_side', .32, .5689, M_scr_side, stand=.07)
g.place((-.95, .93, DESK_Z), rad(44))

# ───────────── 자판, 마우스 ─────────────
def keycaps():
    # 아래는 넓고 윗면은 좁은 키캡. 모든 키와 인쇄를 한 메시로 만든다.
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    widths = [[1]*14, [1.4]+[1]*12+[1.4], [1.7]+[1]*11+[2.1],
              [2.2]+[1]*10+[2.6], [1.3]*3+[6.1]+[1.3]*3]
    for row, sizes in enumerate(widths):
        x, y = -.215, .061-row*.0305
        for col, size in enumerate(sizes):
            w = size*.43/sum(sizes)
            rings = []
            top = .045 + .001*(row-3)**2
            for z, inset in ((.031,.0014),(top-.003,.003),(top,.005)):
                a,b = w/2-inset, .01525-inset
                c = .002
                rings.append([bm.verts.new((x+w/2+dx,y+dy,z)) for dx,dy in
                              ((-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c))])
            for base, rim in zip(rings,rings[1:]):
                for k in range(8):
                    face = bm.faces.new((base[k-1],base[k],rim[k],rim[k-1]))
                    for loop in face.loops: loop[uv].uv = ((col+.07)/14,1-(row+.07)/5)
            face = bm.faces.new(rings[-1])
            for loop in face.loops:
                co = loop.vert.co
                loop[uv].uv = ((col+.5+.46*(co.x-x-w/2)/a)/14, 1-(row+.5-.46*(co.y-y)/b)/5)
            x += w
    mesh_obj('kb_keys',bm,[M_keys])

with Grp() as g:
    box('kb_case', (.467,.17,.020), (0,0,.010), M_teal, bevel=.011, seg=3)
    box('kb_edge', (.468,.169,.005), (0,0,.0215), M_trim, bevel=.003)
    box('kb_top', (.464,.167,.006), (0,0,.026), M_cream, bevel=.004)
    box('kb_plate', (.439,.157,.004), (0,0,.030), M_dark, bevel=.002)
    keycaps()
for o in g.objs: o.matrix_basis = Matrix.Diagonal((1.22, 1.22, 1.4, 1)) @ o.matrix_basis
g.place((-.28, .745, DESK_Z), rad(4))
cyl('kb_mousepad', .125, .008, (.22, .775, DESK_Z + .004), M_terra, verts=48, bevel=.003)
torus('kb_binding',.117,.002,(.22,.775,.748),M_cream,seg=48,ring=4)
with Grp() as g:
    cyl('mouse_base', .04,.013,(0,0,.0065),M_dark,verts=26,bevel=.005).scale.y = 1.54
    shell = sphere('mouse', .042,(0,0,.013),M_white,seg=24,rings=12,scale=(1,1.55,1))
    for v in shell.data.vertices:
        v.co.z = max(-.003, v.co.z*(1-4*v.co.y))
        v.co.x *= 1-2*v.co.y
    tube('mouse_split', [(0,.006,.054),(0,.03,.046),(0,.053,.032),(0,.064,.016)],.0017,M_slate,res=4)
    cyl('mouse_wheel',.012,.011,(0,.025,.043),M_teal,rot=(0,rad(90),0),verts=16)
g.place((.22,.775,.748),rad(-12))

# ───────────── 스탠드 (방의 주 조명) ─────────────
LAMP = Vector((-1.0, .2, DESK_Z))
cyl('lamp_base', .11, .04, LAMP + Vector((0, 0, .02)), M_brass, verts=48, bevel=.015)
cyl('lamp_stem', .018, .34, LAMP + Vector((0, 0, .2)), M_brass, verts=14, bevel=0)
# 접힌 갓은 한 겹의 주름과 위아래의 바이어스 테이프로 만든다.
def pleated_shade(folds=32):
    bm = bmesh.new()
    rows = []
    for z, radius in ((.34, .193), (.358, .192), (.585, .126), (.6, .124)):
        row = []
        for i in range(2 * folds):
            a = i * math.pi / folds
            r = radius + (.006 if i % 2 else -.006)
            row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rows.append(row)
    for low, high in zip(rows, rows[1:]):
        for i in range(len(low)):
            bm.faces.new((low[i-1], low[i], high[i], high[i-1]))
    shade = mesh_obj('lamp_shade', bm, [M_shade])
    shade.location = LAMP
    # 웹에서 뒷면을 제거해도 갓 안쪽이 보이도록 안감을 둔다.
    shade.modifiers.new('lining', 'SOLIDIFY').thickness = .003
    cyl('lamp_diffuser', .124, .004, LAMP + Vector((0,0,.565)), M_candle, verts=48, bevel=0)
    for edge, z, radius in (('hem', .34, .193), ('rim', .6, .124)):
        torus('lamp_' + edge, radius, .008, LAMP + Vector((0, 0, z)), M_cream, seg=64, ring=6)
pleated_shade()
lathe('lamp_socket', [(.042,.032), (.04,.05), (.024,.065), (.023,.09)], LAMP, W_walnut['Z'], seg=24)
tube('lamp_pull', [(-.876,.18,1.136), (-.876,.18,1.015), (-.876,.18,.96)], .0028, M_brass, res=2)
sphere('lamp_bead', .015, (-.876,.18,.956), W_walnut['Z'], scale=(1,1,1.4))
sphere('lamp_bulb', .045, LAMP + Vector((0, 0, .44)), M_candle, seg=12, rings=8)

# ───────────── 책상 위 소품 ─────────────
def mug(name, c, m):
    lathe(name, [(.038,0),(.042,.006),(.053,.018),(.057,.071),(.055,.104),(.053,.11),
                 (.048,.11),(.047,.102),(.047,.02)],c,m,seg=36)
    origin = Vector(c)
    tube(name+'_h',[origin+Vector((x,0,z)) for x,z in ((.049,.084),(.089,.082),(.092,.048),(.052,.024))],
         .01,m,res=5,ring=8)
    torus(name+'_lip',.051,.0035,origin+Vector((0,0,.11)),M_cream,seg=32,ring=6)
    cyl(name+'_tea',.0475,.004,origin+Vector((0,0,.092)),toy('coffee','#583424',rough=.18),verts=32,bevel=0)
    torus(name+'_foam',.043,.003,origin+Vector((0,0,.093)),toy('foam','#d69d61'),seg=28,ring=4)
def can(name, c, m, lying=0.):
    with Grp() as parts:
        lathe(name, [(.03,-.07), (.037,-.06), (.038,-.05), (.038,.049), (.032,.062), (.031,.068)], (0,0,0), m, seg=24)
        lathe(name + '_lid', [(.033,.065), (.033,.07), (.029,.07), (.028,.067)], (0,0,0), M_metal, seg=24)
        lathe(name + '_label', [(.0386,-.033), (.0386,-.024)], (0,0,0), M_white, seg=24, cap=False)
        sphere(name + '_print', .018, (.021,-.032,.013), M_cream, seg=10, rings=6, scale=(1,.18,1)).rotation_euler.z = .58
        torus(name + '_tab', .008, .0025, (0,0,.069), M_dark, seg=10, ring=4)
    if lying:
        # 눕힌 캔의 인쇄가 바닥을 향하지 않도록 중심축을 돌린다.
        for ob in parts.objs:
            ob.matrix_basis = Matrix.Rotation(math.pi,4,'Z') @ ob.matrix_basis
    parts.place(Vector(c) + Vector((0,0,.039 if lying else .07)), lying, (rad(90) if lying else 0, 0))
def duck(name, c, yaw=0.):
    with Grp() as g:
        sphere(name + '_body', .04, (0, 0, .034), M_mustard, seg=14, rings=10, scale=(1.25, 1, .85))
        sphere(name + '_head', .027, (.03, 0, .078), M_mustard, seg=12, rings=8)
        sphere(name + '_beak', .012, (.058, 0, .074), M_terra, seg=8, rings=6, scale=(1.3, 1, .5))
        sphere(name + '_tail', .014, (-.05, 0, .05), M_mustard, seg=8, rings=6, scale=(1, .8, .8))
        for sy in (-1,1):
            sphere(name+'_wing',.018,(-.007,sy*.034,.04),M_mustard,seg=10,rings=6,scale=(1.6,.54,.85)).rotation_euler.y=.25
        for sy in (-1, 1): sphere(f'{name}_eye{sy}', .0045, (.046, sy * .020, .086), M_black, seg=6, rings=4)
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
        cyl('dk_hp_badge', .027,.006,(sx*(ex+.019),0,-.049),M_teal,rot=(0,rad(90),0),verts=22)
        torus('dk_hp_ring',.026,.003,(sx*(ex+.021),0,-.049),M_trim,rot=(0,rad(90),0),seg=22,ring=4)
        torus('dk_hp_cushion',.029,.009,(sx*(ex-.027),0,-.049),M_black,rot=(0,rad(90),0),seg=20,ring=6)
        cyl(f'dk_hp_pad{sx}', .037, .02, (sx * (ex - .019), 0, -.045 - .004), M_dark, rot=(0, rad(90), 0), verts=24, bevel=.008)
for o in g.objs: o.matrix_basis = Matrix.Scale(1.2, 4) @ o.matrix_basis
g.place(HP + Vector((0, 0, .27 - (.085 - .009) * 1.2 + .0005)), rad(90))
# 캔, 과자, 포스트잇 뭉치, 공책과 펜
can('dk_can0', (.45, 1.13, DESK_Z), M_blue); can('dk_can1', (.34, 1.155, DESK_Z), M_terra)
with Grp() as g:
    blob('dk_snack', (.184,.132,.069), (0,0,.035), M_mustard, pinch=.83)
    for sign in (-1,1):
        box('dk_snack_seal',(.021,.122,.009),(sign*.09,0,.033),M_terra,bevel=.004)
    sphere('dk_snack_logo',.035,(0,0,.066),M_terra,scale=(1,1.28,.18),seg=14,rings=6)
    sphere('dk_snack_chip',.02,(0,0,.072),M_cream,scale=(1,.7,.15),seg=12,rings=6)
g.place((.42,.965,DESK_Z),rad(25))
box('dk_notepad', (.1, .1, .03), (-.72, .72, DESK_Z + .015), toy('npad', '#f7dc74'), bevel=.004, rot=(0, 0, rad(12)))
box('dk_notepad_top',(.1,.1,.003),(-.72,.72,DESK_Z+.031),M_cream,bevel=.001,rot=(0,0,rad(8)))
with Grp() as g:
    for z in (.002,.023):
        box('dk_notebook', (.16,.2,.004), (0,0,z), M_blue, bevel=.0018)
    box('dk_notebook_paper',(.15,.19,.018),(0,0,.012),M_cream,bevel=.002)
    box('dk_notebook_spine',(.014,.204,.028),(-.075,0,.0125),M_teal,bevel=.005)
    box('dk_notebook_band',(.012,.202,.005),(.052,0,.026),M_terra,bevel=.002)
g.place((-.735,.084,DESK_Z+.002),rad(-12))
with Grp() as g:
    cyl('dk_pen',.007,.119,(0,-.006,0),M_terra,rot=(rad(90),0,0),verts=12)
    cyl('dk_pen_cone',.007,.02,(0,-.075,0),M_trim,r2=.001,rot=(rad(90),0,0),verts=12,bevel=0)
    cyl('dk_pen_cap',.008,.024,(0,.057,0),M_teal,rot=(rad(90),0,0),verts=12)
    box('dk_pen_clip',(.006,.043,.005),(0,.039,.008),M_trim,bevel=.002)
g.place((.052,.74,DESK_Z+.008),rad(6))
for k in range(3):
    with Grp() as g:
        box(f'dk_hdd{k}', (.19,.14,.04), (0,0,.02), M_grey if k%2 else M_slate, bevel=.009)
        box('dk_hdd_label',(.088,.081,.002),(-.02,0,.04),M_cream,bevel=.001)
        box('dk_hdd_port',(.004,.055,.012),(.095,-.011,.02),M_black,bevel=.001)
        box('dk_hdd_led',(.003,.01,.007),(.095,.04,.02),M_glint,bevel=.001)
    g.place((-1.02,.52,DESK_Z+k*.042),rad(4-k*5))
# 모니터 베젤 오른쪽에 붙은 포스트잇 (화면은 가리지 않는다)
mfwd = Vector((math.sin(MAIN_YAW), -math.cos(MAIN_YAW), 0)); mright = Vector((math.cos(MAIN_YAW), math.sin(MAIN_YAW), 0))
MAIN_C = MAIN_P + Vector((0, 0, MAIN_ZC)) + mfwd * .041
sticky('note_mon0', MAIN_C + mright * (MAIN_W / 2 + .05) + Vector((0, 0, -.11)) + mfwd * .001, mfwd, 2, size=.085)
sticky('note_mon1', MAIN_C + mright * (MAIN_W / 2 + .048) + Vector((0, 0, .07)) + mfwd * .001, mfwd, 4, size=.085)

# ───────────── 책상 아래 PC, 전선 ─────────────
PC = Vector((.3, .92, 0))
rb('pc_case', PC.x - .11, PC.x + .11, PC.y - .22, PC.y + .22, 0, .48, M_slate, r=.03, seg=3)
for i, z in enumerate((.15, .34)):
    cyl('pc_fan_well',.077,.012,(PC.x,PC.y-.222,z),M_black,rot=(rad(90),0,0),verts=28)
    for k in range(7):
        a = k*math.tau/7
        blade = sphere('pc_fan_blade', .023,(PC.x+.039*math.cos(a),PC.y-.231,z+.039*math.sin(a)),
                       M_slate,seg=8,rings=4,scale=(1,.16,.44))
        blade.rotation_euler.y = .43-a
    torus(f'pc_fan{i}', .062, .009, (PC.x, PC.y - .234, z), M_fan, rot=(rad(90), 0, 0), seg=28, ring=8)
    cyl(f'pc_hub{i}', .022, .01, (PC.x, PC.y - .234, z), M_black, rot=(rad(90), 0, 0), verts=14, bevel=0)
box('pc_power',(.055,.009,.013),(.30,.696,.438),M_glint,bevel=.004)
for k in range(6):
    box('pc_slot',(.004,.175,.013),(.41,.93,.306+.021*k),M_dark,bevel=.002)
M_cable = toy('cable', '#1d1e22', rough=.6, coat=0); M_cable_r = toy('cable_r', '#b8442e', rough=.6, coat=0)
# 책상 뒤(벽과 앞판 사이 틈)로 올라가는 굵은 선, 바닥에 늘어진 선, 다리 뒤로 돌아 랙으로 가는 빨간 랜선
tube('pc_cable0', [(.3, 1.165, .38), (.12, 1.2, .2), (-.3, 1.19, .06), (-.6, 1.14, .03), (-.76, 1.16, .25), (-.74, 1.226, .5), (-.74, 1.226, .63)], .008, M_cable)
tube('pc_cable1', [(.24, 1.165, .28), (.14, 1.17, .08), (0, 1.1, .016), (-.2, .96, .016), (-.12, .82, .016), (.06, .88, .016), (.13, 1.08, .016), (.16, 1.16, .035)], .007, M_cable)
tube('pc_cable2', [(.34, 1.165, .42), (.4, 1.2, .36), (.49, 1.233, .32), (.6, 1.228, .3), (.67, 1.19, .3), (.726, 1.17, .3)], .008, M_cable_r)

# ───────────── 북쪽 벽: 긴 선반 ─────────────
NS_Z, NS_X0, NS_X1, NS_D = 1.57, -1.2, .34, .27
rb('ns_shelf', NS_X0, NS_X1, IN - NS_D, IN, NS_Z - .07, NS_Z, r=.03, seg=4, wset=W_honey)
for i, x in enumerate((NS_X0 + .2, NS_X1 - .08)):
    rb(f'ns_bracket{i}', x - .03, x + .03, IN - .045, IN, NS_Z - .2, NS_Z - .07, r=.012, wset=W_walnut)
for x in (NS_X0+.2,NS_X1-.08):
    tube('ns_brace',[(x,1.209,NS_Z-.182),(x,1.163,NS_Z-.147),(x,1.074,NS_Z-.074)],.011,M_trim,res=3)
rb('ns_led', NS_X0 + .06, NS_X1 - .06, IN - NS_D + .04, IN - NS_D + .065, NS_Z - .084, NS_Z - .068, M_led_warm, r=.005, seg=1)
succulent('ns_succ', (NS_X0 + .14, IN - .13, NS_Z), 1.)
book_row('ns_books0', (NS_X0 + .3, IN - .005, NS_Z), (1, 0, 0), (0, 1, 0), .4)
cactus('ns_cactus', (NS_X0 + .87, IN - .13, NS_Z), 1., pm=M_cream)
# 선반 위 Meta Quest 3
from quest3 import headset
headset((-.036,1.007,NS_Z))
book_row('ns_books1', (NS_X1 - .22, IN - .005, NS_Z), (1, 0, 0), (0, 1, 0), .19, lean_end=True)

# ───────────── 북쪽 벽 동쪽: 화이트보드와 서버 랙 ─────────────
BX0, BX1, BZ0, BZ1 = .52, 1.3, 1.16, 1.745
rb('wb_frame', BX0 - .03, BX1 + .03, IN - .035, IN + .0, BZ0 - .03, BZ1 + .03, M_white, r=.016, seg=3)
plane('wb_board', BX1 - BX0, BZ1 - BZ0, ((BX0 + BX1) / 2, IN - .037, (BZ0 + BZ1) / 2), M_board)
rb('wb_tray', BX0 + .1, BX1 - .1, IN - .075, IN - .03, BZ0 - .05, BZ0 - .025, M_white, r=.008, seg=2)
for i, m in enumerate((M_terra, M_blue, M_dark)):
    x = BX0+.193+i*.116
    cyl(f'wb_pen{i}',.0115,.101,(x,IN-.055,BZ0-.012),M_cream,rot=(0,rad(90),0),verts=12)
    cyl(f'wb_pen_cap{i}',.014,.033,(x+.035,IN-.055,BZ0-.012),m,rot=(0,rad(90),0),verts=12)
for x,z,m in ((.546,1.718,M_terra),(1.27,1.718,M_teal),(.584,1.718,M_mustard)):
    cyl('wb_magnet',.015,.012,(x,IN-.042,z),m,rot=(rad(90),0,0),verts=16,bevel=.004)
box('wb_felt',(.085,.035,.008),(BX1-.2,IN-.055,BZ0-.023),M_dark,bevel=.003)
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
# 랙의 전면 인쇄와 실시간 LED 사이를 피해 레일과 손잡이를 배치한다.
for k in range(5):
    z = RF_Z0+.13*k
    box('rack_face_rail',(.49,.014,.009),(1.01,.714,z),M_black,bevel=.003)
    for x in (.752,1.268):
        tube('rack_face_pull',[(x,.721,z+.026),(x,.688,z+.033),(x,.688,z+.094),(x,.721,z+.101)],
             .007,M_metal,res=3,ring=4)
for k in range(9):
    box('rack_louver',(.006,.256,.016),(1.302,.966,.471+.024*k),M_dark,bevel=.003)
RACK_LEDS = []
for u_ in range(5):
    for k in range(4):
        RACK_LEDS.append(((RF_X0 + (.802 + k * .0512) * (RF_X1 - RF_X0), RK_Y0 - .004, RF_Z0 + (u_ + .6875) * (RF_Z1 - RF_Z0) / 5), 'blue' if k % 2 == 0 else 'green'))
# 랙 위: 앞과 왼쪽으로 늘어지는 덩굴(랙 가장자리를 5cm 지나서 내려간다), 공유기
pothos('rack_plant', (RK_X0 + .17, RK_Y0 + .17, RK_Z1), [((0, -.22), .22), ((-.22, 0), .3)], s=1.1, pm=M_cream)
RT = Vector((RK_X1 - .15, RK_Y0 + .2, RK_Z1))
box('rack_router', (.2, .15, .05), RT + Vector((0, 0, .025)), M_white, bevel=.012)
box('rack_router_strip',(.16,.006,.017),RT+Vector((0,-.074,.024)),M_dark,bevel=.003)
for i in range(5):
    box('rack_router_led',(.011,.004,.006),RT+Vector((-.052+i*.025,-.078,.024)),M_glint,bevel=.001)
for i in range(2): cyl(f'rack_ant{i}', .007, .13, RT + Vector((-.07 + i * .14, .055, .1)), M_white, verts=8, bevel=.003, rot=(rad(-10), 0, 0))
tube('rack_cable1', [RT + Vector((0, .078, .025)), RT + Vector((.015, .16, .06)), (RT.x + .03, IN - .05, RK_Z1 + .04), (RT.x + .03, IN - .024, RK_Z1 - .06), (RT.x + .03, IN - .024, RK_Z1 - .3)], .006, M_cable)

# ───────────── 서쪽 벽: 선반, 걸이판, 포스터 ─────────────
WS_Z, WS_Y0, WS_Y1, WS_D = 1.6, -.5, .62, .27
rb('ws_shelf', -IN, -IN + WS_D, WS_Y0, WS_Y1, WS_Z - .07, WS_Z, r=.03, seg=4, wset=W_honey)
for i, y in enumerate((WS_Y0 + .16, WS_Y1 - .16)):
    rb(f'ws_bracket{i}', -IN, -IN + .045, y - .03, y + .03, WS_Z - .19, WS_Z - .07, r=.012, wset=W_walnut)
for y in (WS_Y0+.16,WS_Y1-.16):
    tube('ws_brace',[(-1.209,y,WS_Z-.172),(-1.163,y,WS_Z-.146),(-1.074,y,WS_Z-.074)],.011,M_trim,res=3)
rb('ws_led', -IN + WS_D - .065, -IN + WS_D - .04, WS_Y0 + .06, WS_Y1 - .06, WS_Z - .084, WS_Z - .068, M_led_warm, r=.005, seg=1)
book_row('ws_books0', (-IN + .005, WS_Y1 - .04, WS_Z), (0, -1, 0), (-1, 0, 0), .42)
rb('ws_box', -IN + .03, -IN + .23, -.16, .12, WS_Z, WS_Z + .17, M_card, r=.02)
box('ws_box_tag',(.008,.122,.057),(-1.02,-.02,WS_Z+.081),M_trim,bevel=.003)
box('ws_box_card',(.004,.096,.035),(-1.015,-.02,WS_Z+.081),M_cream,bevel=.001)
rb('ws_boxlid', -IN + .02, -IN + .24, -.17, .13, WS_Z + .15, WS_Z + .21, M_terra, r=.02)
pothos('ws_pothos', (-IN + .135, WS_Y0 + .12, WS_Z), [((0, -.17), .36), ((.19, -.02), .2)])
# 걸이판
PG_Y0, PG_Y1, PG_Z0, PG_Z1 = -.38, .5, .95, 1.385
rb('peg_board', -IN, -IN + .025, PG_Y0, PG_Y1, PG_Z0, PG_Z1, M_cream, r=.012, seg=3)
# 구멍은 판 앞면에 그림으로 붙인다 (textures.py 의 pegboard: 구멍 간격·자리는 거기 인자와 맞춘다)
o = plane('peg_face', PG_Y1 - PG_Y0 - .03, PG_Z1 - PG_Z0 - .03, (-IN + .0265, (PG_Y0 + PG_Y1) / 2, (PG_Z0 + PG_Z1) / 2), M_pegface); o.rotation_euler = (rad(90), 0, rad(90))
rb('peg_shelf', -IN + .02, -IN + .13, PG_Y0 + .06, PG_Y0 + .38, PG_Z0 + .12, PG_Z0 + .145, r=.01, wset=W_walnut)
lathe('peg_cup', [(.034, 0), (.04, .008), (.04, .09), (.034, .09), (.034, .01)], (-IN + .075, PG_Y0 + .13, PG_Z0 + .145), M_blue, seg=36)
for i, (m, a) in enumerate(((M_terra,.12),(M_mustard,-.1),(M_sage,.02))):
    with Grp() as pencil:
        cyl(f'peg_pencil{i}',.006,.13,(0,0,.065),m,verts=6,bevel=0)
        cyl('peg_pencil_wood',.006,.017,(0,0,.138),M_cream,verts=6,r2=.001,bevel=0)
        cyl('peg_pencil_tip',.002,.006,(0,0,.147),M_dark,verts=6,r2=.0004,bevel=0)
    pencil.place((-IN+.075+a*.083, PG_Y0+.13+(i-1)*.013, PG_Z0+.157),tilt=(a,a*.6))
cactus('peg_cactus', (-IN + .08, PG_Y0 + .3, PG_Z0 + .145), .62, pm=M_cream, arm=(0, 1))
for i, y in enumerate((.12, .3)):
    cyl(f'peg_hook{i}', .008, .06, (-IN + .05, y, PG_Z1 - .12), M_brass, rot=(0, rad(90), 0), verts=10, bevel=.002)
torus('peg_keyring', .03, .005, (-IN + .07, .3, PG_Z1 - .15), M_brass, rot=(0, rad(90), 0), seg=20, ring=6)
box('peg_keytag', (.012, .045, .07), (-IN + .07, .3, PG_Z1 - .215), M_terra, bevel=.006)
box('peg_caliper_slide',(.022,.064,.047),(-1.199,.12,1.173),M_teal,bevel=.006)
box('peg_caliper_tip',(.017,.078,.014),(-1.20,.085,1.18),M_metal,bevel=.004)
cyl('peg_caliper_wheel',.012,.014,(-1.186,.125,1.175),M_trim,verts=12,rot=(0,rad(90),0))
cyl('peg_keytag_pin',.009,.004,(-1.173,.3,1.186),M_trim,verts=12,rot=(0,rad(90),0))
box('peg_caliper', (.012, .032, .24), (-IN + .045, .12, PG_Z1 - .24), M_metal, bevel=.004)
box('peg_caliper_jaw', (.016, .1, .03), (-IN + .045, .095, PG_Z1 - .135), M_metal, bevel=.004)
sticky('note_peg0', (-IN + .025, -.2, PG_Z1 - .1), (1, 0, 0), 1); sticky('note_peg1', (-IN + .025, -.08, PG_Z1 - .13), (1, 0, 0), 0)
# 포스터 액자 (책장 위 벽)
PO_Y, PO_Z = -.94, 1.52
rb('poster_frame', -IN, -IN + .03, PO_Y - .2, PO_Y + .2, PO_Z - .26, PO_Z + .26, r=.012, wset=W_walnut)
rb('poster_mat',-IN+.029,-IN+.035,PO_Y-.18,PO_Y+.18,PO_Z-.24,PO_Z+.24,M_cream,r=.002)
o = plane('poster_print', .34, .46, (-IN + .036, PO_Y, PO_Z), M_poster); o.rotation_euler = (rad(90), 0, rad(90))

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
for i, (z, r_) in enumerate(((BC_H+.073,.046),(BC_H+.154,.023))):
    center = Vector((-IN+.194,BC_Y1-.14,z))
    lathe(f'bc_spk{i}',[(r_,0),(r_,.01),(.87*r_,.016),(.68*r_,.012),(.39*r_,.006)],
          center,M_black,rot=(0,rad(90),0),seg=24)
    torus('bc_spk_trim',r_*.94,.003,center+Vector((.014,0,0)),M_trim,rot=(0,rad(90),0),seg=24,ring=4)
    sphere('bc_spk_dome',r_*.42,center+Vector((.009,0,0)),M_slate,seg=12,rings=6,scale=(.57,1,1))
box('bc_bin_handle',(.012,.111,.04),(-.97,-1.05,.205),M_teal,bevel=.005)
box('bc_bin_slot',(.008,.076,.017),(-.964,-1.05,.205),M_dark,bevel=.004)
for z in (.05,.37,.69):
    for y in (BC_Y0+.02,BC_Y1-.02):
        cyl('bc_peg',.009,.005,(-.95,y,z-.021),M_trim,rot=(0,rad(90),0),verts=10,bevel=.001)


# ───────────── 바닥: 러그, 의자, 상자, 화분 ─────────────
# 러그의 둥근 옆면과 윗면 모두 같은 실색으로 이어진다.
woven = img_mat('woven', T+'woven.png', rough=.97)
rug = cyl('rug_round', .8,.016,(.02,-.12,.008),woven,verts=96,bevel=.006)
uv_rug = rug.data.uv_layers.new(name='UVMap')
for l in rug.data.loops:
    p = rug.data.vertices[l.vertex_index].co
    uv_rug.data[l.index].uv = (.5+p.x/1.61,.5+p.y/1.61)
torus('rug_binding',.794,.006,(.02,-.12,.011),M_rug2,seg=96,ring=6)
# 의자: 방금 일어난 듯 비스듬히 빼 둔 빈 의자
with Grp() as g:
    for k in range(5):
        a = k * 2 * math.pi / 5
        box(f'chair_leg{k}', (.27, .045, .035), (.135 * math.cos(a), .135 * math.sin(a), .075), M_metal, bevel=.014, rot=(0, rad(8), a))
        with Grp() as wheel:
            cyl('chair_caster',.012,.034,(0,0,.054),M_trim,verts=12)
            cyl(f'chair_wheel{k}',.035,.044,(0,0,.035),M_black,verts=20,bevel=.006,rot=(rad(90),0,0))
            for sign in (-1,1):
                cyl('chair_cap',.016,.006,(0,sign*.022,.035),M_trim,verts=12,bevel=.002,rot=(rad(90),0,0))
        wheel.place((.27*math.cos(a),.27*math.sin(a),0),a+.38)
    cyl('chair_hub', .045, .08, (0, 0, .1), M_metal, verts=16, bevel=.01)
    lathe('chair_sleeve',[(.041,.132),(.041,.18),(.035,.185),(.035,.232),(.031,.238)],(0,0,0),M_dark,seg=18)
    torus('chair_collar',.032,.004,(0,0,.23),M_trim,ring=6,seg=18)
    cyl('chair_post', .024, .3, (0, 0, .27), M_metal, verts=12, bevel=0)
    cyl('chair_plate', .15, .03, (0, 0, .412), W_walnut['X'], verts=28, bevel=.012)
    velvet = noisy('velvet', hexc('#387477'), rough=.82, scale=130, amt=.13, bump=.05)
    for side in (-1, 1):
        x = side * .287
        tube('chair_arm', [(side*.19,.1,.446), (x,.1,.49), (x,.08,.63), (x,.025,.688)], .016, M_brass, res=4, ring=8)
        blob('chair_rest', (.077,.31,.068), (x,-.006,.692), W_walnut['Y'], levels=2)
    seat = blob('chair_seat', (.56, .54, .2), (0, 0, .51), velvet, levels=2)
    tube('chair_stay', [(0, .06, .385), (0, .3, .385), (0, .395, .43), (0, .415, .6), (0, .395, .8), (0, .36, .87)], .022, M_brass, res=10, ring=10)
    # 합판이 등을 감싸는 곡률. 등판 중앙의 결합판은 지지대를 덮는다.
    back = blob('chair_back', (.54,.112,.39), (0,.318,.87), W_walnut['X'], rot=(rad(-8),0,0), levels=2)
    for v in back.data.vertices:
        v.co.y -= .56*v.co.x**2
    box('chair_mount',(.135,.023,.103),(0,.374,.85),M_copper,bevel=.011,rot=(rad(-8),0,0))
    tube('chair_lever',[(.09,-.03,.398),(.2,-.04,.395),(.265,-.066,.37)],.008,M_metal,res=3)
    blob('chair_grip',(.075,.043,.028),(.272,-.066,.369),M_teal,levels=1)
    pad = blob('chair_pad', (.56,.14,.432), (0,.251,.877), velvet, rot=(rad(-8),0,0), levels=2)
    for v in pad.data.vertices:
        v.co.y -= .56*v.co.x**2
    for side in (-1, 1):
        cyl('chair_rivet', .018, .014, (side*.047,.387,.853), M_trim, verts=16, bevel=.004, rot=(rad(82),0,0))
    # 좌판 가운데 단면을 따라 파이핑을 붙인다.
    evaluated = seat.evaluated_get(bpy.context.evaluated_depsgraph_get())
    seam = [v.co.copy() for v in evaluated.data.vertices if abs(v.co.z) < .0001]
    seam.sort(key=lambda p: math.atan2(p.y, p.x))
    tube('chair_piping', [p + seat.location for p in seam], .005, M_sage, res=1, closed=True)
for o in g.objs: o.matrix_basis = Matrix.Scale(1.1, 4) @ o.matrix_basis
g.place((.1, -.18, .0186), rad(205))   # 러그 위
# 접어 둔 담요와 잠든 고양이. 얼굴은 상자 앞 모서리 너머로 살짝 내민다.
def cat_bed():
    ginger = toy('ginger', '#e4904e', rough=.75, sheen=.3)
    blush = toy('blush', '#ee9274')
    with Grp() as cat:
        box('fl_basket', (.42,.36,.255), (0,0,.1275), M_card, bevel=.035, seg=4)
        box('fl_basket_rim', (.435,.375,.05), (0,0,.233), W_walnut['X'], bevel=.02, seg=3)
        box('fl_basket_tag', (.134,.01,.061), (0,-.18,.136), M_brass, bevel=.005)
        box('fl_basket_label', (.104,.005,.035), (0,-.186,.136), M_cream, bevel=.002)
        blob('fl_blanket', (.435,.382,.095), (0,0,.301), M_terra)
        sphere('fl_cat_body', .143, (-.027,.042,.42), ginger, seg=24, rings=14, scale=(1.22,.93,.815))
        tube('fl_cat_tail', [(-.142,.04,.38),(-.175,-.069,.377),(-.13,-.137,.36),(-.064,-.152,.363)], .032, ginger, res=5, ring=10)
        sphere('fl_cat_tip', .035, (-.041,-.152,.363), M_cream, scale=(1.3,1,1))
        for side in (-1,1):
            sphere('fl_cat_paw', .038, (.084+side*.058,-.15,.347), M_cream, scale=(1,1.38,.76))
        with Grp() as face:
            sphere('fl_cat_head', .113, (0,0,0), ginger, seg=24, rings=16, scale=(1.1,.88,.88))
            for x in (-.028,0,.028):
                sphere('fl_cat_stripe',.012,(x,-.059,.068 if x else .071),M_terra,seg=10,rings=6,
                       scale=(.68,2.4,.74)).rotation_euler.x=.68
            for side in (-1,1):
                x = side*.084
                blob('fl_cat_ear', (.084,.078,.105), (x,-.002,.071), ginger, rot=(0,side*.31,0), pinch=.18)
                blob('fl_cat_inner', (.045,.029,.061), (x,-.028,.078), blush, rot=(0,side*.31,0), pinch=.12)
                sphere('fl_cat_cheek', .029, (side*.019,-.092,-.023), M_cream, scale=(1.1,.52,.76))
                tube('fl_cat_eye', [(side*.027,-.099,.011),(side*.048,-.094,.002),(side*.069,-.084,.011)], .0045, M_black, res=4)
            sphere('fl_cat_nose', .01, (0,-.109,-.011), M_dark, scale=(1,.7,.72))
        face.place((.084,-.087,.44), .14, (-.29,.18))
        # 쿠션 양쪽으로 접혀 나온 상자 날개
        for s in (-1,1):
            box('fl_basket_fold',(.072,.27,.011),(s*.236,0,.219),M_card,bevel=.004,rot=(0,s*.69,0))
    cat.place((1.07,-.355,0), rad(31))
cat_bed()
can('fl_can0', (-.6, -.96, 0), M_terra, lying=rad(40)); can('fl_can1', (-.74, -1.1, 0), M_blue)
for i, (x, y, a) in enumerate(((.42, .32, 20), (.56, .28, 8))):   # 러그 위
    with Grp() as g:
        sole = cyl(f'fl_slipper{i}',.065,.026,(0,0,.013),M_cream,verts=28,bevel=.009)
        sole.scale.y = 1.92
        liner = cyl('fl_slipper_liner',.06,.013,(0,0,.028),M_teal,verts=26,bevel=.005)
        liner.scale.y = 1.94
        # 뒤꿈치 쪽은 열고 앞코 쪽으로 좁아지는 반원통.
        bm = bmesh.new()
        arch = []
        for y_, w_, h_ in ((-.022,.061,.066),(.023,.063,.071),(.073,.052,.056),(.107,.032,.026),(.119,.008,.003)):
            arch.append([bm.verts.new((w_*math.cos(j*math.pi/10),y_,.029+h_*math.sin(j*math.pi/10))) for j in range(11)])
        for lo,hi in zip(arch,arch[1:]):
            for j in range(10): bm.faces.new((lo[j],hi[j],hi[j+1],lo[j+1]))
        tube('fl_slipper_trim',[v.co.copy() for v in arch[0]],.007,M_fabric,res=2)
        toe = mesh_obj(f'fl_slipper_top{i}',bm,[M_blue])
        for face in toe.data.polygons: face.use_smooth = True
        toe.modifiers.new('lining','SOLIDIFY').thickness = .007
    g.place((x,y,.016),rad(a))
# 로봇 청소기 (러그 밖)
RV = Vector((.52, -1.1, 0))
lathe('fl_robot',[(.137,0),(.156,.009),(.167,.023),(.167,.058),(.162,.069),(.148,.076)], RV,M_white,seg=48)
lathe('fl_robot_bumper',[(.168,.019),(.171,.024),(.171,.042),(.168,.047)],RV,M_dark,seg=48,cap=False)
torus('fl_robot_seam',.133,.0025,RV+Vector((0,0,.076)),M_grey,ring=4,seg=44)
lidar = RV+Vector((-.035,.031,.075))
lathe('fl_robot_top',[(.058,0),(.058,.007),(.051,.01),(.051,.028),(.056,.03)],lidar,M_dark,seg=32)
cyl('fl_robot_lid',.056,.012,lidar+Vector((0,0,.034)),M_cream,verts=32,bevel=.005)
for off in (-.016,.016):
    cyl('fl_robot_led',.009,.004,RV+Vector((.065+off,-.065+off,.077)),M_glint if off>0 else M_slate,verts=12)
for i in range(3):
    angle = -.44+i*.62
    p = RV + Vector((.141,-.047,.008))
    tube('fl_robot_brush',[p,p+Vector((.062*math.cos(angle),.062*math.sin(angle),0))],.005,M_dark,res=1,ring=4)
# 큰 화분 (랙 앞): 잎마다 방향과 높이를 달리해 서로 겹치지 않게, 랙 쪽으로는 뻗지 않게
FP = Vector((1.02, .3, 0))
lathe('fl_pot', [(.1, .009), (.14, .02), (.17, .26), (.185, .27), (.185, .3), (.15, .3), (.15, .26)], FP, M_cream, seg=56)
lathe('fl_pot_foot',[(.132,0),(.148,.008),(.148,.028),(.143,.035)], FP,M_teal,seg=40)
for z,r in ((.049,.144),(.065,.146),(.251,.17)):
    torus('fl_pot_glaze',r,.004,FP+Vector((0,0,z)),M_trim,ring=4,seg=40)
cyl('fl_pot_soil', .15, .01, FP + Vector((0, 0, .265)), M_soil, verts=48, bevel=0)
for k, (deg, reach, L) in enumerate(((158, .15, .29), (209, .17, .43), (262, .139, .331), (318, .155, .494), (23, .13, .39), (102, .062, .626))):
    a = rad(deg); dr = Vector((math.cos(a), math.sin(a), 0)); tip = FP + dr * reach + Vector((0, 0, .27 + L))
    tube(f'fl_stem{k}', [FP + dr * .03 + Vector((0, 0, .262)), FP + dr * (.03 + reach * .25) + Vector((0, 0, .27 + L * .6)), tip], .009, M_leaf2, res=6)
    # 윗면과 아랫면을 연결한 얇은 잎. 가운데 잎맥을 기준으로 살짝 접는다.
    bm = bmesh.new()
    cross = Vector((-dr.y, dr.x, 0))
    rows, spine = [], []
    for i in range(11):
        t = i / 10
        arc = math.sin(math.pi * t)
        center = tip + dr * (.232*t) + Vector((0,0,.07*arc + (-.027 + .049*(k%3))*t))
        spine.append(center)
        width = .093 * arc**.6 * (1.24 - .54*t) + .003
        row = []
        for u in (-1,-.52,0,.52,1):
            z = width * (.18 * abs(u) + .22 * u * math.sin(k*3+t))
            row.append(bm.verts.new(center + cross * (u*width) + Vector((0,0,z))))
        rows.append(row)
    for lo, hi in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((lo[j], hi[j], hi[j+1], lo[j+1]))
    leaf = mesh_obj(f'fl_leaf{k}', bm, [M_leaf if k%2 else M_leaf2])
    for face in leaf.data.polygons: face.use_smooth = True
    leaf.modifiers.new('skin','SOLIDIFY').thickness = .005
    tube(f'fl_vein{k}', spine[:9], .0032, M_sage, res=2, ring=4)

# ───────────── 꼬마전구 줄 (서쪽 벽 위쪽) ─────────────
M_fairy = glow('fairy', '#ffae52', 5.8)
BULBS = []
def string_lights(name, pts, n, sag=.08):
    path = []
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        for k in range(12):
            t = k / 12; path.append(a.lerp(b, t) + Vector((0, 0, -sag * 4 * t * (1 - t))))
    path.append(Vector(pts[-1]))
    tube(name, path, .004, M_cable, res=4)
    for k in range(n):
        f = (k + .5) / n * (len(path) - 1); i = int(f); p = path[i].lerp(path[min(i + 1, len(path) - 1)], f - i) + Vector((0, 0, -.022))
        cyl(name+'_socket',.011,.019,p+Vector((0,0,.016)),M_trim,verts=8,bevel=0)
        sphere(name+'_b',.016,p,M_fairy,seg=10,rings=6,scale=(1,1,1.23))
        BULBS.append(p)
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
light('L_lamp', 'POINT', LAMP + Vector((0, 0, .42)), (0, 0, 0), 67, WARM, .06)
light('L_lamp_up', 'SPOT', LAMP + Vector((0, 0, .52)), (rad(180), 0, 0), 15, WARM, .04, (rad(120), .9))
light('L_ns', 'AREA', ((NS_X0 + NS_X1) / 2, IN - NS_D + .05, NS_Z - .08), (rad(25), 0, 0), 15, WARM, .1).data.shape = 'RECTANGLE'
bpy.data.lights['L_ns'].size = NS_X1 - NS_X0 - .2; bpy.data.lights['L_ns'].size_y = .04
light('L_ws', 'AREA', (-IN + WS_D - .05, (WS_Y0 + WS_Y1) / 2, WS_Z - .08), (0, rad(-25), 0), 10, WARM, .1).data.shape = 'RECTANGLE'
bpy.data.lights['L_ws'].size = .04; bpy.data.lights['L_ws'].size_y = WS_Y1 - WS_Y0 - .2
light('L_fill', 'AREA', (.5, -.5, 4.2), (0, 0, 0), 68, (.42, .61, 1.), 3.2)                       # 유리 천장 너머의 푸르스름한 밤 공기
light('L_front', 'AREA', (3.2, -3.2, 2.4), (rad(62), 0, rad(45)), 36, (.67, .76, 1.), 2.5)        # 카메라 쪽에서 살짝 받쳐 주는 빛
for i, p in enumerate(BULBS[1::3]): light(f'L_fairy{i}', 'POINT', p + Vector((.06, -.06, -.02)), (0, 0, 0), .48, (1., .49, .18), .035)
light('L_mon', 'AREA', MAIN_C + mfwd * .12, ((rad(90)), 0, MAIN_YAW), 10, (.28, .61, 1.), .5)
light('L_rim', 'AREA', (2.3, .8, 2.95), (0, rad(37), 0), 42, (.42, .64, 1.), 1.4)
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
