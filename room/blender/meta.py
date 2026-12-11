# room.blend 에서 웹에 필요한 위치 정보(카메라, 화면·유리·창밖 네 귀퉁이, 랙 LED, 누를 수 있는 물건)를 뽑는다.
# 실행: blender -b --python meta.py -- out/scene.json
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, json, math, mathutils, sys
from mathutils import Vector
out = sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=HERE + 'out/room.blend')
S = bpy.context.scene
gl = lambda v: [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]   # Blender(Z 위) → three.js(Y 위)
EYE = Vector(S['eye'])
cam = S.camera; fwd = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
meta = {'camera': {'pos': gl(EYE), 'target': gl(EYE + fwd * 2),
                   'vfov': math.degrees(2 * math.atan(cam.data.sensor_width / 2 / cam.data.lens * S.render.resolution_y / S.render.resolution_x)),
                   'lens': cam.data.lens, 'sensor': cam.data.sensor_width, 'aspect': S.render.resolution_x / S.render.resolution_y}}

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
for n in ('mon_main_screen', 'mon_side_screen', 'glass_l', 'glass_r', 'city'):
    meta[n] = quad(n)

# 랙 LED: 위치와 색 (0 파랑, 1 초록)
meta['leds'] = [[*gl(Vector(p[:3]) + Vector((0, 0, 0))), int(p[3])] for p in S['rack_leds']]

def bounds(*prefixes, exact=()):
    lo = [1e9] * 3; hi = [-1e9] * 3
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type != 'MESH' or not (o.name.startswith(prefixes) or o.name in exact): continue
        oe = o.evaluated_get(dg)
        for v in oe.data.vertices:
            p = gl(oe.matrix_world @ v.co)
            lo = [min(a, b) for a, b in zip(lo, p)]; hi = [max(a, b) for a, b in zip(hi, p)]
    return [lo, hi]
# 눌러서 다른 페이지로: 사다리 책장 → 주제, 책상 모퉁이 벽 액자 → 소개
meta['hotspots'] = {'bookcase': bounds('n1_', 'books_n1', 'ladder_'), 'about': bounds('wallframe')}
# 줌한 모니터 화면을 가리는 물체(가운데 모니터 베젤의 포스트잇)
meta['screen_occluders'] = [bounds(exact=('sticky_mon0',))]
json.dump(meta, open(out, 'w'), indent=1)
print(json.dumps(meta['camera']), meta['mon_main_screen'])
