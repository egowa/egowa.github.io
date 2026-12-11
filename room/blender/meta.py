# room.blend 에서 웹에 필요한 위치 정보(카메라, 화면 네 귀퉁이, 패치 포트)를 뽑는다.
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import bpy, json, math, mathutils, sys
out = sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=HERE + 'out/room.blend')
S = bpy.context.scene
gl = lambda v: [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
cam = S.camera; fwd = cam.matrix_world.to_quaternion() @ mathutils.Vector((0, 0, -1))
meta = {'camera': {'pos': gl(cam.matrix_world.translation), 'target': gl(cam.matrix_world.translation + fwd * 2),
                   'vfov': math.degrees(2 * math.atan(cam.data.sensor_width / 2 / cam.data.lens * S.render.resolution_y / S.render.resolution_x)),
                   'lens': cam.data.lens, 'sensor': cam.data.sensor_width, 'aspect': S.render.resolution_x / S.render.resolution_y}}
def quad(n):
    o = bpy.data.objects[n]; v = [o.matrix_world @ x.co for x in o.data.vertices]
    return [gl(v[0]), gl(v[1]), gl(v[3]), gl(v[2])]   # 왼아래, 오른아래, 오른위, 왼위
for n in ('mon_main_screen', 'mon_side_screen', 'glass_l', 'glass_r', 'city', 'patch_panel_front', 'switch_front'):
    meta[n] = quad(n)
bl, br, tr, tl = [mathutils.Vector(p) for p in meta['patch_panel_front']]
ports = []
for i in range(15):
    u = (130 + (2400 - 260) / 16 * (i + .5)) / 2400
    top = tl + (tr - tl) * u; bot = bl + (br - bl) * u
    p = bot + (top - bot) * .44   # 포트 구멍 높이 (텍스처 92~176px / 240)
    ports.append([round(c, 5) for c in p])
meta['ports'] = ports
bl, br, tr, tl = [mathutils.Vector(p) for p in meta['switch_front']]
meta['switch_leds'] = [[round(c, 5) for c in (bl + (br - bl) * ((520 + (2400 - 640) / 16 * (i + .5) - 30) / 2400) + (tl - bl) * (1 - 67 / 240))] for i in range(16)]
# 눌러서 다른 페이지로 가는 물건들: 이름이 같은 접두사로 시작하는 물체를 모두 감싸는 상자 (웹 좌표)
def bounds(*prefixes):
    lo = [1e9] * 3; hi = [-1e9] * 3
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.name.startswith(prefixes): continue
        oe = o.evaluated_get(dg)
        for v in oe.data.vertices:
            p = gl(oe.matrix_world @ v.co)
            lo = [min(a, b) for a, b in zip(lo, p)]; hi = [max(a, b) for a, b in zip(hi, p)]
    return [lo, hi]
meta['hotspots'] = {'bookcase': bounds('f_case', 'f_cbook', 'f_cflat', 'f_camera', 'f_speaker'), 'cork': bounds('f_cork', 'f_note', 'f_pin'),
                    'door': bounds('f_door')}
# 줌한 모니터 화면을 가리는 물체(포스트잇): 화면 위에 겹치는 선명한 글 목록 캔버스에서 이 부분은 비워 둔다
meta['screen_occluders'] = [bounds('sticky')]
json.dump(meta, open(out, 'w'), indent=1)
print(json.dumps(meta['camera']), meta['ports'][0], meta['mon_main_screen'][0])
