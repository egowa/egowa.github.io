# 구운 결과를 웹용으로 줄여 테마의 static/room 에 넣는다.
# 실행: python pack.py   (Pillow 필요, room.glb 압축에는 room/web 에서 npm install 한 Node가 필요)
import os, json, subprocess, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
B, T = HERE + 'out/bake/', HERE + 'tex/'
DST = HERE + '../../themes/egowa-room/static/room/'
GROUPS = ['shell', 'floor', 'desk', 'rack', 'furn', 'bed']
os.makedirs(DST, exist_ok=True)
for g in GROUPS:
    Image.open(B + f'bake_{g}.png').convert('RGB').save(DST + f'bake_{g}.webp', quality=88, method=6)
# 창밖 도시: 젖은 유리 너머로 흐리게 보이므로 4096이면 충분 (휴대폰 GPU 최대 크기 안쪽)
Image.open(T + 'city.png').convert('RGB').resize((4096, 1536), Image.LANCZOS).save(DST + 'city.webp', quality=82, method=6)
# 빗방울 법선 지도: 알파(물기)가 0인 곳의 색은 쓰지 않는다
Image.open(T + 'drops.png').save(DST + 'drops.webp', quality=90, alpha_quality=90, method=6)
subprocess.run(['node', HERE + '../web/pack-glb.mjs', B + 'room.glb', DST + 'room.glb'], check=True)
meta = json.load(open(HERE + 'out/scene.json')); meta['bake_groups'] = GROUPS
json.dump(meta, open(DST + 'scene.json', 'w'), separators=(',', ':'))
for old in ('city.jpg', 'drops.png'):
    if os.path.exists(DST + old): os.remove(DST + old)
for f in sorted(os.listdir(DST)): print(f'{os.path.getsize(DST + f) / 1024:8.0f} KB  {f}')
