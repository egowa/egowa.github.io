# room.blend 의 물체들이 서로 파고들거나(간섭) 허공에 떠 있지 않은지 검사한다.
# 실행: blender -b --python check.py -- [깊이mm=3] [틈mm=4]
#  - 간섭: 닫힌 메시 B 안에 들어간 A의 꼭짓점을 찾아, 가장 깊이 들어간 거리를 잰다. 같은 조립체(이름 앞 두 마디가 같은 물체)끼리는 건너뛴다.
#  - 뜸: 조립체마다 가장 낮은 점들에서 아래로 광선을 쏴, 받치는 면까지의 틈을 잰다 (벽에 붙은 물건은 사람이 가려 읽는다).
import os as _os, sys, re
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
nums = [float(a) for a in sys.argv[sys.argv.index('--') + 1:]] if '--' in sys.argv else []
DEPTH = (nums[0] if nums else 3) / 1000; GAP = (nums[1] if len(nums) > 1 else 4) / 1000
bpy.ops.wm.open_mainfile(filepath=HERE + 'out/room.blend')
S = bpy.context.scene

def key(n):
    """조립체 이름: 앞 두 마디에서 끝의 숫자를 뗀 것 (dk_hp_band → dk_hp, desk_leg0 → desk_leg)."""
    t = n.split('_'); k = '_'.join(t[:2]) if len(t) > 1 else t[0]
    return re.sub(r'\d+$', '', k)
# 일부러 맞물린 조립체 묶음 (가구 몸통과 다리처럼 한 덩어리로 만든 것): 이 안에서는 간섭을 따지지 않는다
FAMILY = [('desk_',), ('mon_main',), ('mon_side',), ('chair_',), ('shell_', 'floor_'), ('bc_side', 'bc_back', 'bc_board'), ('rack_body', 'rack_wheel', 'rack_face'),
          ('ns_shelf', 'ns_bracket', 'ns_led'), ('ws_shelf', 'ws_bracket', 'ws_led'), ('peg_board', 'peg_face', 'peg_hook', 'peg_shelf'), ('wb_frame', 'wb_board', 'wb_tray'),
          ('poster_',), ('pc_case', 'pc_fan', 'pc_hub'), ('kb_case', 'kb_keys'), ('lamp_',), ('rug_',), ('fl_pot', 'fl_stem', 'fl_leaf'), ('fl_box',), ('fl_slipper',), ('fl_robot',),
          ('bc_speaker', 'bc_spk'), ('rack_router', 'rack_ant'), ('ws_box',), ('table_', 'shell_plinth')]
# 한 조립체 안이어도 서로 파고들면 안 되는 짝 (의자 받침대가 방석을 뚫는다든지)
DENY = [('dk_hp_band', 'dk_hp_cup'), ('dk_hp_band', 'dk_hp_pad'), ('dk_hp_cup', 'dk_hp_pole'), ('dk_hp_pad', 'dk_hp_pole'), ('chair_stay', 'chair_seat'), ('chair_stay', 'chair_pad'), ('ns_bracket', 'ns_led'), ('ws_bracket', 'ws_led')]
ALL = bool(_os.environ.get('CHECK_ALL'))   # CHECK_ALL=1 이면 조립체 안쪽(일부러 맞물린 곳)까지 전부 적는다: 새 가구를 만들었을 때 한 번 훑어본다
def family(n):
    if ALL: return n
    for i, pre in enumerate(FAMILY):
        if n.startswith(pre): return i
    return key(n)
# 식물은 잎이 줄기·화분에 붙어 있다. 같은 식물 안에서는 줄기·화분·흙·몸통과 닿는 것만 봐주고, 잎끼리는 검사한다
PLANT = re.compile(r'^(.*(?:pothos|plant|succ|cactus))(?:_(.*))?$|^(fl)_(pot.*|stem\d+|leaf\d+)$')
def plant_part(n):
    m = PLANT.match(n)
    if not m: return None
    return (m.group(1), m.group(2) or '') if m.group(1) else ('fl_plant', m.group(4))
def skip(a, b):
    if any((a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)) for x, y in DENY): return False
    pa, pb = plant_part(a), plant_part(b)
    if pa and pb and pa[0] == pb[0]:
        trunk = lambda t: t == '' or bool(re.fullmatch(r'v\d+|soil|b|pot.*|stem\d+', t))
        return trunk(pa[1]) or trunk(pb[1])
    return family(a) == family(b)

objs = [o for o in S.objects if o.type == 'MESH' and not o.name.startswith('case_')]
info = {}
for o in objs:
    me = o.data; mw = o.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    bm = bmesh.new(); bm.from_mesh(me)
    closed = len(bm.edges) > 0 and all(len(e.link_faces) == 2 for e in bm.edges); bm.free()
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs))); hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    info[o.name] = dict(vs=vs, bvh=BVHTree.FromPolygons(vs, polys), closed=closed, lo=lo, hi=hi)
names = sorted(info)
DIRS = [Vector((.577, .577, .577)), Vector((-.3, .9, .316)), Vector((.8, -.2, -.566))]
def inside(bvh, p):
    """세 방향으로 광선을 쏴 만나는 횟수가 홀수면 안. 둘 이상이 '안'이라 하면 안으로 본다."""
    votes = 0
    for d in DIRS:
        n = 0; o = p.copy()
        for _ in range(64):
            h = bvh.ray_cast(o, d)
            if h[0] is None: break
            n += 1; o = h[0] + d * 1e-5
        votes += n % 2
    return votes >= 2
def depth_in(a, b):
    """a의 꼭짓점이 b 안으로 가장 깊이 들어간 거리와 그 자리."""
    A, B = info[a], info[b]
    if not B['closed']: return 0, None
    best = 0; where = None
    for v in A['vs']:
        if any(v[i] < B['lo'][i] or v[i] > B['hi'][i] for i in range(3)): continue
        if not inside(B['bvh'], v): continue
        d = (B['bvh'].find_nearest(v)[0] - v).length
        if d > best: best = d; where = v
    return best, where

print('\n== 간섭 (깊이 %.0f mm 넘는 것) ==' % (DEPTH * 1000))
found = []
for i, a in enumerate(names):
    for b in names[i + 1:]:
        A, B = info[a], info[b]
        if any(A['hi'][k] < B['lo'][k] or B['hi'][k] < A['lo'][k] for k in range(3)): continue
        if skip(a, b): continue
        d1, w1 = depth_in(a, b); d2, w2 = depth_in(b, a)
        d, w = (d1, w1) if d1 >= d2 else (d2, w2)
        if d > DEPTH: found.append((d, a, b, w))
for d, a, b, w in sorted(found, reverse=True):
    print('%5.1f mm  %-22s %-22s  (%.2f, %.2f, %.2f)' % (d * 1000, a, b, *w))
print('간섭', len(found), '쌍')

# 뜸: 조립체별 가장 낮은 점에서 아래로 (자기 조립체를 뺀 나머지 면에 쏜다)
groups = {}
for n in names: groups.setdefault(family(n), []).append(n)
def others(g):
    vs = []; ps = []
    for n in names:
        if family(n) == g: continue
        base = len(vs); vs += info[n]['vs']
        ps += [tuple(base + i for i in p.vertices) for p in bpy.data.objects[n].data.polygons]
    return BVHTree.FromPolygons(vs, ps)
print('\n== 뜸 (바닥 아래 틈이 %.0f mm 넘는 조립체. 벽에 붙거나 매달린 것은 정상) ==' % (GAP * 1000))
float_n = 0
for g, ns in sorted(groups.items(), key=lambda kv: str(kv[0])):
    vs = [v for n in ns for v in info[n]['vs']]; z0 = min(v.z for v in vs)
    low = [v for v in vs if v.z < z0 + .002][:40]
    world = others(g); gaps = []
    for v in low:
        h = world.ray_cast(v + Vector((0, 0, .006)), Vector((0, 0, -1)))
        if h[0] is not None: gaps.append(v.z - h[0].z)
    if not gaps: continue
    m = min(gaps)
    if m > GAP: float_n += 1; print('%6.1f mm  %-20s 바닥 z=%.3f' % (m * 1000, ns[0] if isinstance(g, int) else g, z0))
print('뜬 조립체', float_n, '개')

# 겹친 면: 서로 다른 물체의 면 둘이 같은 평면에서 같은 쪽을 보며 겹치면, 어느 쪽이 보일지 정해지지 않아 얼룩·점선이 생긴다.
# (축에 나란한 4cm² 넘는 면만 본다. 마주 보며 맞닿은 면은 정상이라 세지 않는다.)
print('\n== 같은 평면에 겹친 면 ==')
flat = {}
for n in names:
    o = bpy.data.objects[n]; mw = o.matrix_world; out = []
    for p in o.data.polygons:
        if p.area < 4e-4: continue
        nr = (mw.to_3x3() @ p.normal).normalized()
        ax = max(range(3), key=lambda i: abs(nr[i]))
        if abs(nr[ax]) < .9998: continue
        vs = [mw @ o.data.vertices[i].co for i in p.vertices]
        u, v = [i for i in range(3) if i != ax]
        out.append((ax, 1 if nr[ax] > 0 else -1, sum(q[ax] for q in vs) / len(vs), min(q[u] for q in vs), max(q[u] for q in vs), min(q[v] for q in vs), max(q[v] for q in vs)))
    flat[n] = out
cop = []
for i, a in enumerate(names):
    for b in names[i + 1:]:
        A, B = info[a], info[b]
        if any(A['hi'][k] < B['lo'][k] - 1e-4 or B['hi'][k] < A['lo'][k] - 1e-4 for k in range(3)): continue
        best = 0
        for fa in flat[a]:
            for fb in flat[b]:
                if fa[0] != fb[0] or fa[1] != fb[1] or abs(fa[2] - fb[2]) > 2e-4: continue
                w = min(fa[4], fb[4]) - max(fa[3], fb[3]); h = min(fa[6], fb[6]) - max(fa[5], fb[5])
                if w > 0 and h > 0: best = max(best, w * h)
        if best > 1e-4: cop.append((best, a, b))
for ar, a, b in sorted(cop, reverse=True): print('%7.1f cm2  %-22s %-22s' % (ar * 1e4, a, b))
print('겹친 면', len(cop), '쌍')
