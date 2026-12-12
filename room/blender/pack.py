# 구운 결과를 웹용으로 줄여 테마의 static/room 에 넣는다.
# 실행: python pack.py   (Pillow 필요, room.glb 압축에는 room/web 에서 npm install 한 Node가 필요)
import os, json, subprocess, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
B, T = HERE + 'out/bake/', HERE + 'tex/'
DST = HERE + '../../themes/egowa-room/static/room/'
GROUPS = json.load(open(B + 'groups.json'))['groups']
os.makedirs(DST, exist_ok=True)
for f in os.listdir(DST):   # 예전 묶음 텍스처 정리
    if f.startswith('bake_') and f[5:-5].removesuffix('_m') not in GROUPS: os.remove(DST + f)
MOBILE = []   # 4096 라이트맵은 휴대폰용 절반 크기(_m)도 둔다 (GPU 메모리)
for g in GROUPS:
    im = Image.open(B + f'bake_{g}.png').convert('RGB')
    im.save(DST + f'bake_{g}.webp', quality=86, method=6)
    if im.width > 2048:
        im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(DST + f'bake_{g}_m.webp', quality=86, method=6); MOBILE.append(g)
    elif os.path.exists(DST + f'bake_{g}_m.webp'): os.remove(DST + f'bake_{g}_m.webp')
# 창밖: 젖은 유리 너머로 흐리게 보이므로 4096이면 충분 (휴대폰 GPU 최대 크기 안쪽)
Image.open(T + 'outside.png').convert('RGB').resize((4096, 1536), Image.LANCZOS).save(DST + 'city.webp', quality=82, method=6)
# 빗방울 법선 지도: 알파(물기)가 0인 곳의 색은 쓰지 않는다
Image.open(T + 'drops.png').save(DST + 'drops.webp', quality=90, alpha_quality=90, method=6)
subprocess.run(['node', HERE + '../web/pack-glb.mjs', B + 'room.glb', DST + 'room.glb'], check=True)
meta = json.load(open(HERE + 'out/scene.json')); meta['bake_groups'] = GROUPS; meta['mobile_tex'] = MOBILE
json.dump(meta, open(DST + 'scene.json', 'w'), separators=(',', ':'))
total = 0
for f in sorted(os.listdir(DST)):
    s = os.path.getsize(DST + f); total += s; print(f'{s / 1024:8.0f} KB  {f}')
print(f'{total / 1024:8.0f} KB  합계')
