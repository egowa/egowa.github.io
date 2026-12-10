# 구운 결과를 웹용으로 줄여 테마의 static/room 에 넣는다.
# 실행: python pack.py   (Pillow 필요)
import os, shutil, sys
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
B, T = HERE + 'out/bake/', HERE + 'tex/'
DST = HERE + '../../themes/egowa-room/static/room/'
os.makedirs(DST, exist_ok=True)
for g in ('shell', 'desk', 'rack'):
    Image.open(B + f'bake_{g}.png').convert('RGB').save(DST + f'bake_{g}.webp', quality=92, method=6)
Image.open(T + 'city.png').convert('RGB').save(DST + 'city.jpg', quality=86, optimize=True, progressive=True)
shutil.copy(T + 'drops.png', DST + 'drops.png')
shutil.copy(B + 'room.glb', DST + 'room.glb')
shutil.copy(HERE + 'out/scene.json', DST + 'scene.json')
for f in sorted(os.listdir(DST)): print(f'{os.path.getsize(DST + f) / 1024:8.0f} KB  {f}')
