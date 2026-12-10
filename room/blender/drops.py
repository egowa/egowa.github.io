# 창 빗방울 텍스처: RG = 법선 xy, B = 높이, A = 물기(마스크). 이음매 없이 반복된다.
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import numpy as np, random, sys
from PIL import Image
W = 1024; rnd = random.Random(7)
H = np.zeros((W, W), np.float32)
yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)

def stamp(cx, cy, rx, ry, amp=1.0, sag=.25):
    x0, x1 = int(cx - rx - 2), int(cx + rx + 3); y0, y1 = int(cy - ry - 2), int(cy + ry + 3)
    ys = np.arange(y0, y1) % W; xs = np.arange(x0, x1) % W
    gy, gx = np.meshgrid(np.arange(y0, y1) - cy, np.arange(x0, x1) - cx, indexing='ij')
    # 아래쪽이 조금 더 불룩한 물방울 (화면 아래가 +y)
    gyn = gy / ry; gyn = np.where(gyn > 0, gyn / (1 + sag), gyn * (1 + sag * .4))
    d2 = (gx / rx) ** 2 + gyn ** 2
    h = np.sqrt(np.clip(1 - d2, 0, 1)) * amp
    sub = H[np.ix_(ys, xs)]; H[np.ix_(ys, xs)] = np.maximum(sub, h)

# 아주 작은 안개 물방울
for _ in range(2600): stamp(rnd.uniform(0, W), rnd.uniform(0, W), r := rnd.uniform(1.2, 2.6), r * 1.05, .45)
# 붙어 있는 물방울
for _ in range(420): stamp(rnd.uniform(0, W), rnd.uniform(0, W), r := rnd.triangular(3.5, 15, 5), r * rnd.uniform(1.0, 1.18), 1.0)
# 흘러내린 자국 + 끝의 큰 방울
for _ in range(16):
    x = rnd.uniform(0, W); y = rnd.uniform(0, W); L = rnd.uniform(90, 300); r = rnd.uniform(9, 17)
    for i in range(0, int(L), 2):
        xx_ = x + np.sin(i * .03 + x) * 4
        stamp(xx_, y + i, w := rnd.uniform(1.6, 3.0), w, .35)
    stamp(x + np.sin(L * .03 + x) * 4, y + L, r, r * 1.2, 1.0, .35)

def blur(a, k=1):
    for _ in range(k): a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a
Hs = blur(H, 1)
gx = (np.roll(Hs, -1, 1) - np.roll(Hs, 1, 1)) * 2.2
gy = (np.roll(Hs, -1, 0) - np.roll(Hs, 1, 0)) * 2.2
n = np.stack([-gx, -gy, np.ones_like(gx) * .35], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
img = np.zeros((W, W, 4), np.uint8)
img[..., 0] = np.clip(n[..., 0] * 127.5 + 127.5, 0, 255)
img[..., 1] = np.clip(-n[..., 1] * 127.5 + 127.5, 0, 255)   # 텍스처 v는 위가 +
img[..., 2] = np.clip(Hs * 255, 0, 255)
img[..., 3] = np.clip(blur((H > 0.01).astype(np.float32), 1) * 255, 0, 255)
Image.fromarray(img, 'RGBA').save(sys.argv[1] if len(sys.argv) > 1 else HERE + 'tex/drops.png', optimize=True)
print('ok', (H > .01).mean())
