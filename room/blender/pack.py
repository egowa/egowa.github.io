# 구운 결과를 웹용으로 줄여 테마의 static/room 에 넣는다.
# 실행: python pack.py   (Pillow 필요, room.glb 압축에는 room/web 에서 npm install 한 Node가 필요)
import os, json, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'
B = HERE + 'out/bake/'
DST = HERE + '../../themes/egowa-room/static/room/'
GROUPS = json.load(open(B + 'groups.json'))['groups']
os.makedirs(DST, exist_ok=True)
for f in os.listdir(DST):   # 예전 묶음 텍스처 정리
    if f.startswith('bake_') and f[5:-5].removesuffix('_m') not in GROUPS: os.remove(DST + f)
def clean_margin(im, tris, grow=16):
    """UV 섬 바깥(여백)을 섬 가장자리 색으로 다시 채운다. 굽고 나서 노이즈를 지울 때 검은 바탕이 여백과 섬 가장자리에 스며,
    멀리서 보면(밉맵) 물체 모서리에 어두운 점선이 생기기 때문이다."""
    W = im.width; mask = Image.new('L', (W, W), 0); d = ImageDraw.Draw(mask)
    for t in tris: d.polygon([(float(u) * W - .5, (1 - float(v)) * W - .5) for u, v in t], fill=255)
    known = np.asarray(mask) > 0
    a = np.asarray(im).astype(np.float32); a[~known] = 0
    for _ in range(grow):
        acc = np.zeros_like(a); cnt = np.zeros(known.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ks = np.roll(known, (dy, dx), (0, 1)); acc += np.roll(a, (dy, dx), (0, 1)) * ks[..., None]; cnt += ks
        new = ~known & (cnt > 0); a[new] = acc[new] / cnt[new][:, None]; known |= new
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))
MOBILE = []   # 4096 라이트맵은 휴대폰용 절반 크기(_m)도 둔다 (GPU 메모리)
for g in GROUPS:
    im = Image.open(B + f'bake_{g}.png').convert('RGB')
    im = clean_margin(im, np.load(B + f'uv_{g}.npy'))
    im.save(DST + f'bake_{g}.webp', quality=86, method=6)
    if im.width > 2048:
        im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(DST + f'bake_{g}_m.webp', quality=86, method=6); MOBILE.append(g)
    elif os.path.exists(DST + f'bake_{g}_m.webp'): os.remove(DST + f'bake_{g}_m.webp')
for f in ('city.webp', 'drops.webp'):   # 예전 방(비 오는 서재)의 파일
    if os.path.exists(DST + f): os.remove(DST + f)
subprocess.run(['node', HERE + '../web/pack-glb.mjs', B + 'room.glb', DST + 'room.glb'], check=True)
meta = json.load(open(HERE + 'out/scene.json')); meta['bake_groups'] = GROUPS; meta['mobile_tex'] = MOBILE
json.dump(meta, open(DST + 'scene.json', 'w'), separators=(',', ':'))
total = 0
for f in sorted(os.listdir(DST)):
    s = os.path.getsize(DST + f); total += s; print(f'{s / 1024:8.0f} KB  {f}')
print(f'{total / 1024:8.0f} KB  합계')
