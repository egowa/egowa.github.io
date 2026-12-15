# room.blend 에서 웹에 필요한 위치 정보(카메라 둘레, 유리 상자, 화면 네 귀퉁이, 랙 LED, 누를 수 있는 물건)를 뽑는다.
# 실행: blender -b --python meta.py -- out/scene.json
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, json, math, mathutils, sys
from mathutils import Vector
out = sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=HERE + 'out/room.blend')
S = bpy.context.scene
gl = lambda v: [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]   # Blender(Z 위) → three.js(Y 위)
EYE = Vector(S['eye']); cam = S.camera
yaw, el, dist = S['orbit']; half, z0, z1 = S['case']
# 카메라: target 둘레를 yaw(수평)·el(높이각)·dist(거리)로 돈다. three.js 에서 자리 = target + dist·(cos el·sin yaw, sin el, cos el·cos yaw)
meta = {'camera': {'target': gl(Vector(S['target'])), 'yaw': yaw, 'el': el, 'dist': dist,
                   'vfov': math.degrees(2 * math.atan(cam.data.sensor_width / 2 / cam.data.lens))},
        'case': [[-half, z0, -half], [half, z1, half]]}

def quad(n):
    """판 네 귀퉁이를 보는 쪽에서 왼아래, 오른아래, 오른위, 왼위 순으로 (글자가 뒤집히지 않게)."""
    o = bpy.data.objects[n]; mw = o.matrix_world
    v = [mw @ x.co for x in o.data.vertices]
    c = sum(v, Vector()) / 4
    nrm = (mw.to_3x3() @ o.data.polygons[0].normal).normalized()
    if nrm.dot(EYE - c) < 0: nrm = -nrm
    up = Vector((0, 0, 1)); right = up.cross(nrm).normalized(); up2 = nrm.cross(right).normalized()
    key = lambda p, sx, sy: sx * (p - c).dot(right) + sy * (p - c).dot(up2)
    bl = min(v, key=lambda p: key(p, 1, 1)); tr = max(v, key=lambda p: key(p, 1, 1))
    br = max(v, key=lambda p: key(p, 1, -1)); tl = min(v, key=lambda p: key(p, 1, -1))
    return [gl(bl), gl(br), gl(tr), gl(tl)]
for n in ('mon_main_screen', 'mon_side_screen'):
    meta[n] = quad(n)

# 랙 LED: 위치와 색 (0 파랑, 1 초록)
meta['leds'] = [[*gl(Vector(p[:3])), int(p[3])] for p in S['rack_leds']]

def bounds(*prefixes, exact=()):
    lo = [1e9] * 3; hi = [-1e9] * 3
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type != 'MESH' or not ((prefixes and o.name.startswith(prefixes)) or o.name in exact): continue
        oe = o.evaluated_get(dg)
        for v in oe.data.vertices:
            p = gl(oe.matrix_world @ v.co)
            lo = [min(a, b) for a, b in zip(lo, p)]; hi = [max(a, b) for a, b in zip(hi, p)]
    return [lo, hi]
# 눌러서 다른 페이지로: 낮은 책장 → 주제, 화이트보드 → 소개, 서버 랙 → GitHub
meta['hotspots'] = {'bookcase': bounds('bc_'), 'about': bounds('wb_'), 'github': bounds('rack_body', 'rack_face', 'rack_wheel')}
# 줌한 모니터 화면을 가리는 물체가 있으면 여기에 상자로 적는다 (지금은 없다)
meta['screen_occluders'] = []
json.dump(meta, open(out, 'w'), indent=1)
print(json.dumps(meta['camera']), meta['mon_main_screen'])
