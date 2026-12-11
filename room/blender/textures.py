# 방에 쓰는 이미지 텍스처를 만든다 (모니터 화면, 장비 전면, 창밖 도시)
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
import json, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

T = HERE + 'tex/'
FONT = _os.environ.get('PRETENDARD_DIR', HERE + 'fonts') + '/Pretendard-%s.otf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
MONOB = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'
f = lambda w, s: ImageFont.truetype(FONT % w, s)
m = lambda s, b=False: ImageFont.truetype(MONOB if b else MONO, s)
posts = json.load(open(_os.environ['POSTS_JSON'])) if 'POSTS_JSON' in _os.environ else []
rnd = random.Random(7)

# ── 메인 모니터: 블로그 화면을 Hyprland 창 안에 ──
def main_screen():
    W, H = 2560, 1440
    im = Image.new('RGB', (W, H), (18, 20, 26))
    # 배경화면: 짙은 남색 그라데이션
    for y in range(H):
        t = y / H
        ImageDraw.Draw(im).line([(0, y), (W, y)], fill=(int(20 + 18 * t), int(24 + 10 * t), int(38 + 14 * t)))
    d = ImageDraw.Draw(im)
    # 상단 바 (waybar 느낌)
    d.rectangle([0, 0, W, 44], fill=(14, 15, 19))
    d.text((24, 10), '1  2  3  4', font=m(22), fill=(140, 150, 170))
    d.text((W - 300, 10), '02:14   ▮▮▮ 84%', font=m(22), fill=(170, 180, 200))
    # 브라우저 창
    # 브라우저 안 페이지: 웹에서 실제로 그리는 글 목록 화면을 찍어 둔 그림이 있으면 쓰고, 없으면 비슷한 밝기의 대강 그림
    if _os.path.exists(T + 'screen_main_raw.png'): page = Image.open(T + 'screen_main_raw.png').convert('RGB').resize((1640, 923))
    else:
        page = Image.new('RGB', (1640, 923), (19, 20, 22)); pd = ImageDraw.Draw(page)
        pd.rectangle([0, 0, 1640, 60], fill=(28, 29, 33))
        for i in range(13):
            y = 150 + i * 56; pd.rectangle([120, y, 120 + rnd.randint(380, 760), y + 18], fill=(150, 152, 158) if i else (230, 230, 232))
            pd.rectangle([1050, y, 1050 + rnd.randint(200, 420), y + 14], fill=(90, 92, 98))
    x0, y0 = 70, 84
    d.rounded_rectangle([x0 - 3, y0 - 3, x0 + 1640 + 3, y0 + 923 + 3], 14, outline=(122, 162, 255), width=3)
    im.paste(page, (x0, y0))
    # 터미널 창 (오른쪽)
    tx, ty, tw, th = 1760, 84, 730, 1290
    d.rounded_rectangle([tx - 3, ty - 3, tx + tw + 3, ty + th + 3], 14, outline=(70, 74, 86), width=3)
    d.rectangle([tx, ty, tx + tw, ty + th], fill=(16, 17, 21))
    lines = [('egowa@arch', (122, 162, 255)), ('$ ssh pve', (220, 220, 230)), ('Linux pve 6.8.12-4-pve', (150, 150, 160)), ('', 0),
             ('root@pve:~# qm list', (220, 220, 230)), (' VMID NAME        STATUS', (150, 150, 160)), (' 100  ubuntu-mc   running', (125, 220, 140)),
             (' 101  docker      running', (125, 220, 140)), (' 102  nixos-lab   stopped', (200, 120, 120)), ('', 0),
             ('root@pve:~# docker ps --format', (220, 220, 230)), (' adguardhome   Up 12 days', (125, 220, 140)), (' headscale     Up 12 days', (125, 220, 140)),
             (' jellyfin      Up 3 days', (125, 220, 140)), (' authentik     Up 12 days', (125, 220, 140)), ('', 0),
             ('root@pve:~# tailscale status', (220, 220, 230)), (' 100.64.0.1  pve       linux  -', (150, 150, 160)),
             (' 100.64.0.2  arch      linux  -', (150, 150, 160)), (' 100.64.0.3  ipad      iOS    idle', (150, 150, 160)), ('', 0), ('root@pve:~# ▌', (220, 220, 230))]
    yy = ty + 24
    for t, c in lines:
        if c: d.text((tx + 26, yy), t, font=m(26), fill=c)
        yy += 40
    # 아래쪽 작은 창: 시스템 사용량 막대
    bx, by = 70, 1050
    d.rounded_rectangle([bx - 3, by - 3, bx + 1640 + 3, by + 324 + 3], 14, outline=(70, 74, 86), width=3)
    d.rectangle([bx, by, bx + 1640, by + 324], fill=(16, 17, 21))
    for i in range(8):
        v = rnd.uniform(.15, .85)
        d.text((bx + 26, by + 26 + i * 36), f'cpu{i}', font=m(22), fill=(150, 150, 160))
        d.rectangle([bx + 120, by + 32 + i * 36, bx + 120 + int(700 * v), by + 50 + i * 36], fill=(125, 220, 140) if v < .7 else (240, 190, 90))
    d.text((bx + 900, by + 26), 'mem  11.2G / 32G', font=m(24), fill=(200, 200, 210))
    d.text((bx + 900, by + 70), 'net  ▲ 1.2M  ▼ 18.4M', font=m(24), fill=(200, 200, 210))
    im.save(T + 'screen_main.png')

# ── 세로 모니터: 터미널 두 개 (nvim + 로그) ──
def side_screen():
    W, H = 1080, 1920
    im = Image.new('RGB', (W, H), (14, 15, 19)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([20, 60, W - 20, 1120], 14, outline=(122, 162, 255), width=3)
    code = ['{ config, pkgs, ... }:', '{', '  services.tailscale = {', '    enable = true;', '    useRoutingFeatures = "both";',
            '  };', '', '  sops.secrets."headscale/key" = {', '    sopsFile = ./secrets.yaml;', '  };', '', '  home-manager.users.egowa = {',
            '    programs.git.enable = true;', '    programs.tmux.enable = true;', '  };', '}']
    for i, t in enumerate(code):
        d.text((50, 90 + i * 42), f'{i + 1:>3} ', font=m(26), fill=(90, 96, 110))
        col = (190, 160, 255) if '=' in t else (220, 220, 230)
        d.text((130, 90 + i * 42), t, font=m(26), fill=col)
    d.rectangle([20, 1080, W - 20, 1118], fill=(122, 162, 255)); d.text((40, 1084), ' NORMAL  configuration.nix', font=m(24, True), fill=(14, 15, 19))
    d.rounded_rectangle([20, 1150, W - 20, H - 30], 14, outline=(70, 74, 86), width=3)
    for i in range(16):
        t = f'Dec 11 02:{10 + i // 3:02d}  adguard: query {rnd.choice(["github.com", "nixos.org", "tailscale.com", "jellyfin.local"])} A'
        d.text((44, 1176 + i * 42), t, font=m(22), fill=(150, 156, 168) if i % 4 else (125, 220, 140))
    im.save(T + 'screen_side.png')

# ── 패치 패널 1U (16포트, 15개가 글) ──
def patch_panel():
    W, H = 2400, 240
    im = Image.new('RGB', (W, H), (34, 35, 38)); d = ImageDraw.Draw(im)
    for x in range(0, W, 3): d.line([(x, 0), (x, H)], fill=(36 + (x * 7) % 5, 37, 40))  # 헤어라인 금속
    d.rectangle([0, 0, 70, H], fill=(28, 29, 31)); d.rectangle([W - 70, 0, W, H], fill=(28, 29, 31))
    for sx in (35, W - 35):
        d.ellipse([sx - 14, H / 2 - 14, sx + 14, H / 2 + 14], fill=(70, 72, 76))
    n = 16; pw = (W - 260) / n
    for i in range(n):
        cx = 130 + pw * (i + .5)
        d.rectangle([cx - 46, 40, cx + 46, 70], fill=(235, 235, 230))  # 라벨
        lab = f'{15 - i:02d}' if i < 15 else '--'
        d.text((cx, 55), lab, font=m(26, True), fill=(30, 30, 30), anchor='mm')
        d.rounded_rectangle([cx - 40, 92, cx + 40, 176], 6, fill=(10, 10, 11))  # 포트 구멍
        d.rectangle([cx - 30, 160, cx + 30, 176], fill=(4, 4, 5))
        d.text((cx, 205), str(i + 1), font=m(20), fill=(150, 150, 150), anchor='mm')
    im.save(T + 'patch_panel.png')

# ── 스위치 1U (16포트 + LED 마스크) ──
def switch():
    W, H = 2400, 240
    im = Image.new('RGB', (W, H), (22, 23, 26)); em = Image.new('RGB', (W, H), (0, 0, 0))
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(em)
    d.text((110, 120), 'GS316', font=m(34, True), fill=(200, 200, 205), anchor='lm')
    d.text((110, 165), '16-port gigabit', font=m(20), fill=(130, 130, 135), anchor='lm')
    n = 16; x0 = 520; pw = (W - x0 - 120) / n
    for i in range(n):
        cx = x0 + pw * (i + .5)
        d.rounded_rectangle([cx - 46, 96, cx + 46, 190], 6, fill=(8, 8, 9))
        on = i < 15 or rnd.random() < .5
        if on:
            e.rectangle([cx - 40, 60, cx - 20, 74], fill=(90, 255, 120))
            e.rectangle([cx + 20, 60, cx + 40, 74], fill=(255, 190, 60) if rnd.random() < .7 else (0, 0, 0))
        d.rectangle([cx - 40, 60, cx - 20, 74], fill=(40, 60, 40)); d.rectangle([cx + 20, 60, cx + 40, 74], fill=(60, 50, 30))
    e.ellipse([60, 108, 80, 128], fill=(90, 160, 255)); d.ellipse([60, 108, 80, 128], fill=(30, 40, 60))
    im.save(T + 'switch.png'); em.save(T + 'switch_em.png')

# ── 미니 PC / NAS 전면 ──
def box_front(name, label, w, h, slots=0):
    im = Image.new('RGB', (w, h), (40, 41, 45)); em = Image.new('RGB', (w, h), (0, 0, 0))
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(em)
    for y in range(0, h, 4): d.line([(0, y), (w, y)], fill=(42 + (y * 3) % 4, 43, 47))
    d.text((40, h - 46), label, font=m(26, True), fill=(185, 185, 190))
    e.ellipse([w - 70, h - 54, w - 46, h - 30], fill=(90, 170, 255)); d.ellipse([w - 70, h - 54, w - 46, h - 30], fill=(30, 40, 55))
    for s in range(slots):
        sx = 40 + s * ((w - 80) / slots)
        d.rounded_rectangle([sx + 6, 30, sx + (w - 80) / slots - 6, h - 80], 8, fill=(24, 25, 28), outline=(60, 62, 66), width=2)
        e.ellipse([sx + 24, h - 120, sx + 38, h - 106], fill=(90, 255, 120))
    im.save(T + name + '.png'); em.save(T + name + '_em.png')

# ── 창밖 도시 (밤): 한국 아파트 단지, 멀수록 흐리고 푸르게, 교회 붉은 십자가 ──
def city():
    W, H = 6144, 2304
    im = Image.new('RGB', (W, H)); sd = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H   # 위는 짙은 남색, 지평선 쪽은 도시 불빛에 물든 보라·주황
        c = (int(10 + 70 * t ** 3), int(13 + 34 * t ** 3), int(30 + 46 * t ** 2.2))
        sd.line([(0, y), (W, y)], fill=c)
    def slab(ld, x, w, top, floors, col, tint, lit, scale):
        ld.rectangle([x, top, x + w, H], fill=col + (255,))
        fh = (H - top) / floors
        units = max(2, int(w / (46 * scale)))
        uw = w / units
        for f_ in range(floors):
            y0 = top + f_ * fh + fh * .22
            for u in range(units):
                if rnd.random() < lit:
                    k = rnd.uniform(.5, 1.0); warm = rnd.random() < .78
                    c = (int(255 * tint[0] * k), int(214 * tint[1] * k), int(150 * tint[2] * k)) if warm else (int(170 * k), int(205 * k), int(255 * k))
                    ld.rectangle([x + u * uw + uw * .12, y0, x + u * uw + uw * .88, y0 + fh * .5], fill=c + (255,))
                else:
                    ld.rectangle([x + u * uw + uw * .12, y0, x + u * uw + uw * .88, y0 + fh * .5], fill=tuple(min(255, v + 6) for v in col) + (255,))
            ld.line([(x, top + f_ * fh), (x + w, top + f_ * fh)], fill=tuple(max(0, v - 4) for v in col) + (255,), width=max(1, int(2 * scale)))
        if rnd.random() < .5: ld.ellipse([x + w * .5 - 6 * scale, top - 16 * scale, x + w * .5 + 6 * scale, top - 4 * scale], fill=(255, 50, 50, 255))
    layers = [  # (거리 비율, 꼭대기 범위, 색, 불빛 색조, 불 켜진 비율, 크기, 흐림)
        (.3, (900, 1250), (26, 28, 52), (.6, .66, .95), .32, .55, 3.5),
        (.55, (1050, 1450), (19, 20, 38), (.85, .78, .7), .4, .8, 2.0),
        (1.0, (1250, 1650), (12, 12, 22), (1, .84, .6), .46, 1.15, 0.0)]
    for depth, (t0, t1), col, tint, lit, sc, blur in layers:
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        x = -40
        while x < W:
            w = int(rnd.uniform(260, 520) * sc); top = int(rnd.uniform(t0, t1))
            floors = int((H - top) / (34 * sc))
            slab(ld, x, w, top, floors, col, tint, lit, sc)
            x += w + int(rnd.uniform(40, 260) * sc)
        if depth == 1.0:   # 가까운 줄: 붉은 네온 십자가 몇 개, 상가 간판 불빛
            for _ in range(5):
                cx, cy = rnd.uniform(200, W - 200), rnd.uniform(1300, 1700)
                ld.rectangle([cx - 5, cy - 46, cx + 5, cy + 46], fill=(255, 40, 50, 255)); ld.rectangle([cx - 28, cy - 22, cx + 28, cy - 12], fill=(255, 40, 50, 255))
            for _ in range(40):
                sx, sy = rnd.uniform(0, W), rnd.uniform(2050, 2250)
                c = rnd.choice([(255, 90, 120), (90, 200, 255), (255, 210, 90), (255, 255, 255)])
                ld.rectangle([sx, sy, sx + rnd.uniform(40, 140), sy + rnd.uniform(14, 30)], fill=c + (255,))
        if blur: layer = layer.filter(ImageFilter.GaussianBlur(blur))
        im.paste(layer, (0, 0), layer)
    im = im.filter(ImageFilter.GaussianBlur(3.2))
    im.save(T + 'city.png')

def droplets():
    W = 2048; im = Image.new('L', (W, W), 0); d = ImageDraw.Draw(im)
    for _ in range(5200):   # 작은 물방울
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, W), rnd.choice([2, 3, 3, 4, 5, 6, 8])
        for k in range(r, 0, -1): d.ellipse([x - k, y - k * 1.1, x + k, y + k * 1.1], fill=int(255 * (1 - (k / r) ** 2) ** .5))
    for _ in range(70):     # 흘러내린 자국
        x, y = rnd.uniform(0, W), rnd.uniform(0, W * .6); L = rnd.uniform(80, 420)
        for i in range(int(L)):
            xx = x + math.sin(i * .05 + x) * 3; d.ellipse([xx - 2, y + i - 2, xx + 2, y + i + 2], fill=150)
        d.ellipse([x - 7, y + L - 8, x + 7, y + L + 8], fill=255)
    im.filter(ImageFilter.GaussianBlur(1.2)).save(T + 'droplets.png')

# ── 방 뒤쪽 소품: 월패드 화면, 도어락, 액자 사진 (창밖 도시 그림에서 잘라 쓴다) ──
def extras():
    im = Image.new('RGB', (640, 400), (10, 14, 22)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 640, 54], fill=(18, 28, 46)); d.text((24, 27), '12.11  02:14', font=m(28, True), fill=(190, 210, 240), anchor='lm')
    d.text((40, 150), '22.5°', font=f('SemiBold', 110), fill=(220, 232, 250))
    d.text((44, 285), '실내 온도   습도 41%', font=f('Medium', 30), fill=(130, 150, 180))
    for i, t in enumerate(['조명', '난방', '환기']):
        d.rounded_rectangle([400, 90 + i * 96, 610, 170 + i * 96], 14, fill=(24, 36, 58)); d.text((505, 130 + i * 96), t, font=f('Medium', 30), fill=(170, 190, 220), anchor='mm')
    im.save(T + 'wallpad.png')
    im = Image.new('RGB', (200, 360), (16, 16, 18)); em = Image.new('RGB', (200, 360), (0, 0, 0)); d, e = ImageDraw.Draw(im), ImageDraw.Draw(em)
    for r in range(4):
        for c in range(3):
            x, y = 40 + c * 60, 70 + r * 62
            d.rounded_rectangle([x - 18, y - 18, x + 18, y + 18], 6, fill=(30, 30, 34)); d.text((x, y), '123456789*0#'[r * 3 + c], font=m(26), fill=(70, 72, 80), anchor='mm')
    e.ellipse([92, 318, 108, 334], fill=(60, 140, 255)); im.save(T + 'doorlock.png'); em.save(T + 'doorlock_em.png')
    city_im = Image.open(T + 'city.png')
    for i, box_ in enumerate([(1200, 900, 2400, 1800), (3900, 1100, 4700, 2100), (300, 1300, 1500, 2200)]):
        ph = city_im.crop(box_).resize((600, int(600 * (box_[3] - box_[1]) / (box_[2] - box_[0]))))
        from PIL import ImageEnhance
        ph = ImageEnhance.Brightness(ph).enhance(1.25)
        im = Image.new('RGB', (ph.width + 80, ph.height + 80), (236, 234, 228)); im.paste(ph, (40, 40)); im.save(T + f'photo{i}.png')

import sys
if 'drops' in sys.argv: droplets()
elif 'extras' in sys.argv: extras()
elif 'city' in sys.argv: city()
else:
    main_screen(); side_screen(); patch_panel(); switch()
    box_front('minipc', 'pve-01', 1000, 300); box_front('minipc2', 'pve-02', 1000, 300); box_front('nas', 'nas', 1400, 520, slots=4)
    city(); extras()
print('ok')
