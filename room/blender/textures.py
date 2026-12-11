# 서재에 쓰는 이미지 텍스처를 만든다: 모니터 화면, 랙 장비 앞면, 창밖 비 오는 밤거리, 식물 도판 액자, 포스트잇, 페르시아 러그, 빗방울.
# 실행: python textures.py            (전부)
#       python textures.py drops      (렌더용 창 물방울만)
# 글꼴은 아래 FONT_DIRS에서 찾는다 (Windows 글꼴 폴더, 리눅스 /usr/share/fonts, 이 폴더의 fonts/). 없으면 PIL 기본 글꼴.
import os as _os, sys, re, glob, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
T = HERE + 'tex/'
_os.makedirs(T, exist_ok=True)
rnd = random.Random(7)

FONT_DIRS = [HERE + 'fonts', 'C:/Windows/Fonts', _os.path.expanduser('~/AppData/Local/Microsoft/Windows/Fonts'), '/usr/share/fonts', '/usr/local/share/fonts', _os.path.expanduser('~/.fonts')]
_cache = {}
def font(cands, size):
    """후보 파일 이름(대소문자 무시) 중 처음 찾은 글꼴."""
    key = (tuple(cands), size)
    if key in _cache: return _cache[key]
    for c in cands:
        for d in FONT_DIRS:
            for p in glob.glob(d + '/**/*', recursive=True) if d.startswith('/usr') else glob.glob(d + '/*'):
                if _os.path.basename(p).lower() == c.lower():
                    _cache[key] = ImageFont.truetype(p, size); return _cache[key]
    _cache[key] = ImageFont.load_default(size); return _cache[key]
MONO = lambda s, b=False: font(['JetBrainsMonoNerdFont-Bold.ttf' if b else 'JetBrainsMonoNerdFont-Regular.ttf', 'JetBrainsMono-Bold.ttf' if b else 'JetBrainsMono-Regular.ttf', 'consolab.ttf' if b else 'consola.ttf', 'DejaVuSansMono-Bold.ttf' if b else 'DejaVuSansMono.ttf'], s)
SANS_KO = lambda s, b=False: font(['Pretendard-SemiBold.otf' if b else 'Pretendard-Medium.otf', 'malgunbd.ttf' if b else 'malgun.ttf', 'NotoSansCJK-Bold.ttc' if b else 'NotoSansCJK-Regular.ttc'], s)
SERIF_I = lambda s: font(['georgiai.ttf', 'GARAIT.TTF', 'timesi.ttf', 'DejaVuSerif-Italic.ttf'], s)
SERIF = lambda s: font(['GARA.TTF', 'georgia.ttf', 'times.ttf', 'DejaVuSerif.ttf'], s)
HAND = lambda s: font(['Inkfree.ttf', 'segoepr.ttf', 'DejaVuSans.ttf'], s)

def posts():
    """글 제목·날짜를 content/posts 에서 읽는다 (최신 먼저)."""
    out = []
    for p in glob.glob(HERE + '../../content/posts/*/index.md'):
        t = open(p, encoding='utf-8').read()
        m = re.search(r'^title\s*[:=]\s*["\']?(.+?)["\']?\s*$', t, re.M); d = re.search(r'^date\s*[:=]\s*["\']?(\d{4}-\d{2}-\d{2})', t, re.M)
        if m and d and not re.search(r'^draft\s*[:=]\s*true', t, re.M): out.append((d.group(1), m.group(1)))
    return sorted(out, reverse=True)

# ── 가운데 모니터: 블로그 글 목록 (웹에서는 실시간 캔버스가 덮는다. 렌더·굽기용) ──
def main_screen():
    W, H = 2560, 1440
    im = Image.new('RGB', (W, H), (18, 20, 30)); d = ImageDraw.Draw(im)
    for y in range(H): d.line([(0, y), (W, y)], fill=(int(20 + 14 * y / H), int(24 + 10 * y / H), int(38 + 20 * y / H)))
    d.rectangle([0, 0, W, 48], fill=(13, 14, 18)); d.text((30, 24), '1  2  3', font=MONO(24), fill=(122, 162, 255), anchor='lm')
    d.text((W - 30, 24), '02:14', font=MONO(24), fill=(166, 173, 189), anchor='rm')
    bx, by, bw, bh = 54, 80, W - 108, H - 120
    d.rounded_rectangle([bx, by, bx + bw, by + bh], 16, fill=(18, 19, 22), outline=(122, 162, 255), width=3)
    d.rectangle([bx + 2, by + 2, bx + bw - 2, by + 70], fill=(26, 27, 31))
    d.rounded_rectangle([bx + 150, by + 16, bx + bw - 150, by + 56], 20, fill=(38, 40, 45)); d.text((bx + 180, by + 36), 'egowa.github.io/posts/', font=SANS_KO(22), fill=(154, 156, 162), anchor='lm')
    lx = bx + 90; y = by + 160
    d.text((lx, y), '글', font=SANS_KO(46, True), fill=(236, 236, 238)); d.text((lx + 70, y + 12), f'{len(posts())}편 · 최신 글이 위', font=SANS_KO(26), fill=(125, 128, 136))
    y += 110
    for i, (dt, t) in enumerate(posts()[:12]):
        if i == 0: d.rounded_rectangle([lx - 24, y - 12, lx + 1270, y + 58], 12, fill=(38, 42, 56))
        d.text((lx + 30, y + 22), f'{len(posts()) - i:02d}', font=MONO(24), fill=(159, 184, 255) if i == 0 else (98, 101, 108), anchor='rm')
        d.text((lx + 70, y + 22), t[:44], font=SANS_KO(32, i == 0), fill=(255, 255, 255) if i == 0 else (207, 208, 212), anchor='lm')
        d.text((lx + 1250, y + 22), dt.replace('-', '. ') + '.', font=SANS_KO(24), fill=(111, 113, 120), anchor='rm')
        y += 80
    px = lx + 1400
    d.line([(px - 60, by + 140), (px - 60, by + bh - 140)], fill=(38, 40, 46), width=2)
    if posts():
        d.text((px, by + 170), f'No.{len(posts())}  ·  {posts()[0][0]}', font=SANS_KO(26, True), fill=(122, 162, 255))
        d.text((px, by + 230), posts()[0][1][:18], font=SANS_KO(52, True), fill=(244, 244, 245))
        for k in range(8): d.rectangle([px, by + 360 + k * 48, px + rnd.randint(600, 900), by + 380 + k * 48], fill=(70, 72, 78))
        d.rounded_rectangle([px, by + bh - 240, px + 260, by + bh - 164], 38, fill=(122, 162, 255)); d.text((px + 130, by + bh - 202), '글 읽기  ↵', font=SANS_KO(30, True), fill=(13, 16, 32), anchor='mm')
    im.save(T + 'screen_main.png')

# ── 코드 편집기 화면 (왼쪽·오른쪽 모니터, 노트북) ──
KW = ('let', 'in', 'with', 'import', 'from', 'def', 'return', 'const', 'function', 'if', 'else', 'for', 'async', 'await', 'enable', 'true', 'false')
def code_lines(d, x, y, lines, size, lh, numbers=True):
    f = MONO(size)
    for i, t in enumerate(lines):
        if numbers: d.text((x, y + i * lh), f'{i + 1:>3}', font=f, fill=(78, 84, 98))
        xx = x + (size * 3 if numbers else 0)
        for tok in re.split(r'(\s+|[{}();=.,:"\[\]])', t):
            if not tok: continue
            col = (220, 222, 230)
            if tok.strip() in KW: col = (198, 160, 255)
            elif tok.startswith('"') or tok.endswith('"'): col = (163, 214, 140)
            elif re.fullmatch(r'[0-9.]+', tok.strip() or 'x'): col = (247, 168, 108)
            elif tok in '{}()[];=.,:': col = (137, 221, 255)
            elif tok.strip().startswith('#') or tok.strip().startswith('//'): col = (110, 118, 135)
            d.text((xx, y + i * lh), tok, font=f, fill=col)
            xx += d.textlength(tok, font=f)

def editor(name, W, H, files, lines, side=None, status='NORMAL'):
    im = Image.new('RGB', (W, H), (16, 17, 22)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 38], fill=(11, 12, 15))
    x = 12
    for i, f in enumerate(files):
        tw = d.textlength(f, font=MONO(20)) + 40
        d.rectangle([x, 4, x + tw, 38], fill=(28, 30, 38) if i == 0 else (17, 18, 22)); d.text((x + 20, 21), f, font=MONO(20), fill=(220, 222, 230) if i == 0 else (120, 125, 140), anchor='lm'); x += tw + 4
    split = W * .62 if side else W
    code_lines(d, 20, 60, lines, 24, 36)
    if side:
        d.line([(split, 40), (split, H - 40)], fill=(40, 42, 52), width=2)
        for i, (t, c) in enumerate(side): d.text((split + 24, 60 + i * 34), t, font=MONO(21), fill=c)
    d.rectangle([0, H - 40, W, H], fill=(122, 162, 255)); d.text((16, H - 20), f' {status}  {files[0]}', font=MONO(20, True), fill=(14, 15, 19), anchor='lm')
    d.text((W - 16, H - 20), 'utf-8  ln 12, col 8 ', font=MONO(20, True), fill=(14, 15, 19), anchor='rm')
    im.save(T + name + '.png')

def screens():
    editor('screen_side', 1920, 1080, ['flake.nix', 'home.nix', 'hosts/pve.nix'],
           ['{', '  description = "egowa homelab";', '', '  inputs = {', '    nixpkgs.url = "github:nixos/nixpkgs";', '    home-manager.url = "github:nix-community/home-manager";',
            '    sops-nix.url = "github:Mic92/sops-nix";', '  };', '', '  outputs = { self, nixpkgs, ... }@inputs: {', '    nixosConfigurations.pve = nixpkgs.lib.nixosSystem {',
            '      system = "x86_64-linux";', '      modules = [', '        ./hosts/pve.nix', '        inputs.sops-nix.nixosModules.sops', '      ];', '    };', '  };', '}', '', '# TODO: headscale ACL', ''],
           side=[('$ nix flake check', (220, 222, 230)), ('evaluating...', (130, 136, 150)), ('  checks.x86_64-linux', (130, 136, 150)), ('  ok', (125, 220, 140)), ('', 0),
                 ('$ git status', (220, 222, 230)), ('On branch main', (130, 136, 150)), ('  modified: hosts/pve.nix', (240, 190, 90)), ('', 0),
                 ('$ tailscale status', (220, 222, 230)), ('100.64.0.1  pve    linux', (130, 136, 150)), ('100.64.0.2  arch   linux', (130, 136, 150)), ('100.64.0.4  study  linux', (130, 136, 150))])
    editor('screen_right', 1920, 1080, ['main.js', 'room.css'],
           ['import { WebGLRenderer, Scene } from "three";', '', '// study room: load the baked light', 'const scene = new Scene();', 'const loader = new GLTFLoader();',
            '', 'async function boot() {', '  const meta = await (await fetch("scene.json")).json();', '  const room = await loader.loadAsync("room.glb");', '  room.scene.traverse(o => {',
            '    if (!o.isMesh) return;', '    o.material = baked[o.name];', '  });', '  scene.add(room.scene);', '}', '', 'function frame(now) {', '  renderer.render(scene, camera);',
            '  requestAnimationFrame(frame);', '}', ''])
    im = Image.new('RGB', (1280, 800), (14, 15, 19)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 30], fill=(30, 31, 36)); d.text((640, 15), 'egowa@study: ~', font=MONO(18), fill=(170, 175, 190), anchor='mm')
    log = ['$ hugo server -D', 'Start building sites …', '                   | KO', '-------------------+-----', '  Pages            |  58', '  Static files     |  14',
           'Built in 412 ms', 'Web Server is available at //localhost:1313/', '', '$ ▌']
    for i, t in enumerate(log): d.text((24, 50 + i * 34), t, font=MONO(22), fill=(125, 220, 140) if 'Built' in t else (210, 212, 220))
    im.save(T + 'screen_laptop.png')

# ── 랙 장비 앞면 다섯 단 (아래부터 0~4). LED는 웹에서 깜빡이므로 여기서는 어둡게 ──
def rack_units():
    W, RH = 2048, 384; H = RH * 5
    im = Image.new('RGB', (W, H), (20, 21, 24)); em = Image.new('RGB', (W, H), (0, 0, 0))
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(em)
    for i in range(5):
        y0 = H - (i + 1) * RH
        base = [(34, 35, 39), (28, 29, 33), (36, 37, 41), (30, 31, 35), (26, 27, 30)][i]
        d.rectangle([0, y0, W, y0 + RH], fill=base)
        for y in range(y0, y0 + RH, 4): d.line([(0, y), (W, y)], fill=tuple(c + (y * 3) % 3 for c in base))
        d.rectangle([0, y0, 60, y0 + RH], fill=(18, 18, 20)); d.rectangle([W - 60, y0, W, y0 + RH], fill=(18, 18, 20))
        for sx in (30, W - 30):
            for sy in (y0 + 70, y0 + RH - 70): d.ellipse([sx - 12, sy - 12, sx + 12, sy + 12], fill=(60, 62, 66))
        if i in (1, 3):     # 서버: 드라이브 베이 4칸 + 통풍 구멍
            for k in range(4):
                x = 110 + k * 260; d.rounded_rectangle([x, y0 + 60, x + 230, y0 + RH - 60], 10, fill=(22, 23, 26), outline=(70, 72, 78), width=3)
                d.rectangle([x + 20, y0 + 90, x + 200, y0 + 110], fill=(55, 57, 62))
            for gx in range(1180, 1560, 22):
                for gy in range(y0 + 80, y0 + RH - 80, 22): d.ellipse([gx, gy, gx + 12, gy + 12], fill=(10, 10, 11))
            d.text((1180, y0 + RH - 50), ['', 'pve-01', '', 'pve-02'][i], font=MONO(34, True), fill=(180, 182, 190), anchor='lm')
        elif i == 2:       # 스위치: 포트 16개
            d.text((110, y0 + RH / 2), 'GS316', font=MONO(44, True), fill=(200, 200, 205), anchor='lm')
            for k in range(16):
                x = 420 + k * 70; d.rectangle([x, y0 + 150, x + 56, y0 + 230], fill=(6, 6, 7))
                if k < 12: d.rectangle([x + 4, y0 + 230, x + 52, y0 + 300], fill=(30, 60, 160) if k % 3 else (30, 30, 34))
        elif i == 0:       # UPS
            d.rounded_rectangle([110, y0 + 70, 700, y0 + RH - 70], 14, fill=(14, 15, 17)); d.text((140, y0 + RH / 2), 'UPS 1500', font=MONO(40, True), fill=(160, 165, 175), anchor='lm')
            d.rectangle([760, y0 + 120, 1100, y0 + RH - 120], fill=(10, 30, 40)); e.rectangle([770, y0 + 130, 1090, y0 + RH - 130], fill=(20, 90, 120))
        else:              # 패치 패널
            for k in range(16):
                x = 110 + k * 72; d.rectangle([x, y0 + 140, x + 56, y0 + 220], fill=(8, 8, 9)); d.rectangle([x, y0 + 90, x + 56, y0 + 120], fill=(225, 225, 220))
        # LED 자리 (build.py 의 랙 LED 위치와 맞춘다: u = 0.80 + k*0.0512, 칸 안 높이 0.6875)
        for k in range(4):
            u = (.13 + k * .022 + .215) / .43; cx = u * W; cy = y0 + (1 - .6875) * RH
            d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(18, 18, 20))
            e.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(10, 40, 110) if k % 2 == 0 else (20, 110, 40))
    im.save(T + 'rack_unit.png'); em.save(T + 'rack_unit_em.png')

# ── 창밖: 비 오는 밤의 옛 주택가 (가로등, 젖은 지붕, 나무) ──
def outside():
    W, H = 6144, 2304
    im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(14 + 26 * t ** 2), int(18 + 24 * t ** 2), int(30 + 26 * t ** 1.5)))
    def layer(blur):
        return Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # 먼 지붕선과 굴뚝
    for depth, (top0, top1), col, lit, sc, blur in [(.3, (900, 1150), (24, 27, 40), .18, .6, 4), (.6, (1050, 1350), (16, 18, 28), .28, .85, 2), (1., (1250, 1550), (9, 10, 16), .35, 1.2, 0)]:
        ly = layer(blur); ld = ImageDraw.Draw(ly); x = -50
        while x < W:
            w = int(rnd.uniform(380, 700) * sc); top = int(rnd.uniform(top0, top1)); roof = int(rnd.uniform(90, 200) * sc)
            ld.polygon([(x, top), (x + w / 2, top - roof), (x + w, top), (x + w, H), (x, H)], fill=col + (255,))
            if rnd.random() < .7:
                cx = x + rnd.uniform(.2, .8) * w; ld.rectangle([cx, top - roof * .9, cx + 40 * sc, top - roof * .2], fill=col + (255,))
            floors = int((H - top) / (230 * sc))
            for f in range(floors):
                for k in range(int(w / (150 * sc))):
                    wx = x + 40 * sc + k * 150 * sc; wy = top + 60 * sc + f * 230 * sc
                    if wx + 70 * sc > x + w: continue
                    if rnd.random() < lit:
                        warm = rnd.uniform(.55, 1.)
                        ld.rectangle([wx, wy, wx + 70 * sc, wy + 110 * sc], fill=(int(255 * warm), int(190 * warm), int(110 * warm), 255))
                        ld.line([(wx + 35 * sc, wy), (wx + 35 * sc, wy + 110 * sc)], fill=col + (255,), width=max(1, int(5 * sc)))
                        ld.line([(wx, wy + 55 * sc), (wx + 70 * sc, wy + 55 * sc)], fill=col + (255,), width=max(1, int(5 * sc)))
                    else:
                        ld.rectangle([wx, wy, wx + 70 * sc, wy + 110 * sc], fill=tuple(min(255, c + 8) for c in col) + (255,))
            x += w + int(rnd.uniform(20, 160) * sc)
        if blur: ly = ly.filter(ImageFilter.GaussianBlur(blur))
        im.paste(ly, (0, 0), ly)
    # 가로수 실루엣
    tr = layer(0); td = ImageDraw.Draw(tr)
    def branch(x, y, a, L, w, depth):
        if depth == 0 or L < 8: return
        x2, y2 = x + math.cos(a) * L, y - math.sin(a) * L
        td.line([(x, y), (x2, y2)], fill=(5, 6, 9, 255), width=max(1, int(w)))
        for da in (-rnd.uniform(.2, .6), rnd.uniform(.2, .6)):
            branch(x2, y2, a + da, L * rnd.uniform(.62, .8), w * .68, depth - 1)
    for tx in (900, 2600, 4300, 5600):
        branch(tx + rnd.uniform(-100, 100), H, math.pi / 2, 420, 46, 9)
    im.paste(tr.filter(ImageFilter.GaussianBlur(2)), (0, 0), tr.filter(ImageFilter.GaussianBlur(2)))
    # 가로등 불빛과 번짐
    glow = Image.new('RGB', (W, H), (0, 0, 0)); gd = ImageDraw.Draw(glow)
    for gx, gy in [(1700, 1500), (3900, 1560), (5300, 1480)]:
        for r in range(260, 0, -6):
            k = (1 - r / 260) ** 2.4; gd.ellipse([gx - r, gy - r, gx + r, gy + r], fill=(int(255 * k), int(170 * k), int(80 * k)))
        d.rectangle([gx - 6, gy, gx + 6, H], fill=(6, 7, 10))
    im = ImageChops.add(im, glow.filter(ImageFilter.GaussianBlur(18)))
    # 젖은 길: 아래쪽에 불빛이 번진 반사
    refl = im.crop((0, 1200, W, 1700)).transpose(Image.FLIP_TOP_BOTTOM).resize((W, H - 1900)).filter(ImageFilter.GaussianBlur(14))
    refl = Image.eval(refl, lambda v: int(v * .45))
    im.paste(refl, (0, 1900))
    im = im.filter(ImageFilter.GaussianBlur(3))
    im.save(T + 'outside.png')

def droplets():
    W = 2048; im = Image.new('L', (W, W), 0); d = ImageDraw.Draw(im)
    for _ in range(5200):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, W), rnd.choice([2, 3, 3, 4, 5, 6, 8])
        for k in range(r, 0, -1): d.ellipse([x - k, y - k * 1.1, x + k, y + k * 1.1], fill=int(255 * (1 - (k / r) ** 2) ** .5))
    for _ in range(70):
        x, y = rnd.uniform(0, W), rnd.uniform(0, W * .6); L = rnd.uniform(80, 420)
        for i in range(int(L)):
            xx = x + math.sin(i * .05 + x) * 3; d.ellipse([xx - 2, y + i - 2, xx + 2, y + i + 2], fill=150)
        d.ellipse([x - 7, y + L - 8, x + 7, y + L + 8], fill=255)
    im.filter(ImageFilter.GaussianBlur(1.2)).save(T + 'droplets.png')

# ── 식물 도판 (빛바랜 종이에 세피아 잉크) ──
INK = (74, 50, 28)
def parchment(W, H):
    im = Image.new('RGB', (W, H), (226, 211, 176)); px = im.load()
    n = Image.effect_noise((W, H), 40).convert('L').filter(ImageFilter.GaussianBlur(2))
    im = Image.composite(Image.new('RGB', (W, H), (205, 186, 146)), im, n.point(lambda v: max(0, v - 110) * 2))
    vg = Image.new('L', (W, H), 255); vd = ImageDraw.Draw(vg)
    for k in range(60): vd.rectangle([k * 4, k * 4, W - k * 4, H - k * 4], outline=255 - int(255 * (1 - k / 60) ** 2))
    dark = Image.new('RGB', (W, H), (170, 140, 95))
    im = Image.composite(im, dark, vg.filter(ImageFilter.GaussianBlur(30)))
    return im

def frond(d, x, y, L, a, w, depth=1):
    pts = []
    for i in range(40):
        t = i / 39; pts.append((x + math.cos(a + .4 * t) * L * t, y - math.sin(a + .4 * t) * L * t))
    d.line(pts, fill=INK, width=max(1, int(w)))
    for i in range(3, 39, 2):
        t = i / 39; px_, py_ = pts[i]; s = (1 - t) * L * .22 + 6
        for sg in (-1, 1):
            b = a + .4 * t + sg * 1.1
            tip = (px_ + math.cos(b) * s, py_ - math.sin(b) * s)
            mid = (px_ + math.cos(b + sg * .25) * s * .5, py_ - math.sin(b + sg * .25) * s * .5)
            d.polygon([(px_, py_), mid, tip, (px_ + math.cos(b - sg * .25) * s * .5, py_ - math.sin(b - sg * .25) * s * .5)], outline=INK, fill=(150, 140, 95))

def leaf(d, cx, cy, L, a):
    pts = []
    for i in range(41):
        t = i / 40; wv = math.sin(math.pi * t) ** .9 * L * .32
        pts.append((t, wv))
    left = [(cx + math.cos(a) * t * L - math.sin(a) * wv, cy - math.sin(a) * t * L - math.cos(a) * wv) for t, wv in pts]
    right = [(cx + math.cos(a) * t * L + math.sin(a) * wv, cy - math.sin(a) * t * L + math.cos(a) * wv) for t, wv in pts]
    d.polygon(left + right[::-1], fill=(132, 140, 90), outline=INK)
    d.line([(cx, cy), (cx + math.cos(a) * L, cy - math.sin(a) * L)], fill=INK, width=3)
    for i in range(4, 38, 4):
        t = i / 40; bx, by = cx + math.cos(a) * t * L, cy - math.sin(a) * t * L
        for sg in (-1, 1):
            vb = a + sg * .9; ln = math.sin(math.pi * t) * L * .28
            d.line([(bx, by), (bx + math.cos(vb) * ln, by - math.sin(vb) * ln)], fill=INK, width=2)

def prints():
    W, H = 800, 1040
    names = [('Polypodium vulgare', 'Pl. XII'), ('Quercus robur', 'Pl. IV'), ('Agaricus campestris', 'Pl. XXI'), ('Pteridium aquilinum', 'Pl. VII'), ('Hedera helix', 'Pl. IX'), ('Nautilus pompilius', 'Pl. XXX')]
    for i, (nm, pl) in enumerate(names):
        im = parchment(W, H); d = ImageDraw.Draw(im)
        d.rectangle([40, 40, W - 40, H - 40], outline=INK, width=2); d.rectangle([52, 52, W - 52, H - 52], outline=INK, width=1)
        cx, cy = W // 2, int(H * .78)
        if i in (0, 3):
            for k, a in enumerate((1.25, 1.57, 1.9)): frond(d, cx + (k - 1) * 40, cy, 560 - abs(k - 1) * 120, a, 5)
        elif i == 1:
            for k, a in enumerate((.6, 1.1, 1.6, 2.1, 2.6)): leaf(d, cx, cy - 60, 260, a)
            for k in range(3): d.ellipse([cx - 160 + k * 120, cy + 30, cx - 110 + k * 120, cy + 100], fill=(150, 110, 60), outline=INK, width=3)
        elif i == 2:
            for k, (ox, s) in enumerate([(-120, .8), (90, 1.), (10, .55)]):
                bx, by = cx + ox, cy
                d.rectangle([bx - 26 * s, by - 260 * s, bx + 26 * s, by], fill=(214, 196, 160), outline=INK, width=3)
                d.pieslice([bx - 170 * s, by - 420 * s, bx + 170 * s, by - 160 * s], 180, 360, fill=(160, 112, 70), outline=INK, width=3)
                for g in range(-150, 151, 14): d.line([(bx + g * s, by - 290 * s), (bx, by - 262 * s)], fill=INK, width=1)
        elif i == 4:
            pts = [(cx - 200 + t * 4, cy - t * 5 + 60 * math.sin(t / 25)) for t in range(0, 130, 2)]
            d.line(pts, fill=INK, width=6)
            for k in range(6, len(pts), 7):
                x, y = pts[k]; a = 1.57 + (1 if k % 2 else -1) * .9
                leaf(d, x, y, 110, a)
        else:
            r = 9.
            for t in range(0, 760, 2):
                a = math.radians(t); rr = r * math.exp(.2 * a)
                x, y = cx + rr * math.cos(a), cy - 300 + rr * math.sin(a)
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=INK)
                if t % 24 == 0: d.line([(cx, cy - 300), (x, y)], fill=(120, 90, 60), width=2)
        d.text((W // 2, H - 110), nm, font=SERIF_I(40), fill=INK, anchor='mm')
        d.text((W // 2, 100), pl, font=SERIF(34), fill=INK, anchor='mm')
        im = im.filter(ImageFilter.GaussianBlur(.6)); im.save(T + f'print{i}.png')

def notes():
    texts = [['fix DNS', 'cache!'], ['ECH', 'write-up'], ['nix flake', 'update'], ['backup', 'pve-02'], ['git rebase', '-i ?'], ['PR #5', 'review']]
    cols = [(250, 222, 92), (250, 222, 92), (247, 205, 120), (250, 222, 92), (190, 220, 245), (250, 222, 92)]
    for i, (lines, c) in enumerate(zip(texts, cols)):
        W = 256; im = Image.new('RGB', (W, W), c); d = ImageDraw.Draw(im)
        for y in range(W): d.line([(0, y), (W, y)], fill=tuple(int(v * (1 - .12 * y / W)) for v in c))
        d.rectangle([0, 0, W, 40], fill=tuple(int(v * .9) for v in c))
        for k, t in enumerate(lines): d.text((24, 70 + k * 62), t, font=HAND(44), fill=(40, 40, 70))
        im.save(T + f'note{i}.png')

# ── 페르시아 러그: 붉은 바탕, 남색 테두리, 가운데 메달리온 ──
def rug():
    W, H = 1600, 2320
    RED, NAVY, CREAM, GOLD, DRED, TEAL = (140, 36, 28), (35, 45, 68), (214, 196, 160), (196, 150, 72), (92, 22, 20), (40, 82, 86)
    im = Image.new('RGB', (W, H), RED); d = ImageDraw.Draw(im)
    # 색이 띠처럼 조금씩 다른 염색 얼룩(abrash)
    for y in range(0, H, 6):
        k = .93 + .07 * math.sin(y / 97) + rnd.uniform(-.02, .02)
        d.rectangle([0, y, W, y + 6], fill=tuple(int(v * k) for v in RED))
    def sym(fn):   # 네 귀퉁이 대칭으로 그리기
        for sx in (1, -1):
            for sy in (1, -1): fn(sx, sy)
    cx, cy = W / 2, H / 2
    # 바탕 무늬: 작은 꽃과 별을 대칭으로 흩뿌림
    for _ in range(260):
        x, y = rnd.uniform(240, cx - 40), rnd.uniform(240, cy - 40); s = rnd.uniform(10, 22); c = rnd.choice([NAVY, CREAM, GOLD, DRED, TEAL])
        def flower(sx, sy, x=x, y=y, s=s, c=c):
            px, py = cx + sx * (cx - x), cy + sy * (cy - y)
            for k in range(6):
                a = k * math.pi / 3; d.ellipse([px + math.cos(a) * s * .6 - s * .35, py + math.sin(a) * s * .6 - s * .35, px + math.cos(a) * s * .6 + s * .35, py + math.sin(a) * s * .6 + s * .35], fill=c)
            d.ellipse([px - s * .3, py - s * .3, px + s * .3, py + s * .3], fill=CREAM if c != CREAM else DRED)
        sym(flower)
    # 덩굴 줄기
    for _ in range(40):
        x0, y0 = rnd.uniform(240, cx), rnd.uniform(240, cy); pts = [(x0 + 60 * math.sin(t / 8), y0 + t * 4) for t in range(30)]
        sym(lambda sx, sy, pts=pts: d.line([(cx + sx * (cx - x), cy + sy * (cy - y)) for x, y in pts], fill=NAVY, width=3))
    # 귀퉁이 장식 (사분원)
    def corner(sx, sy):
        px, py = cx - sx * (cx - 230), cy - sy * (cy - 230)
        for r, c in [(330, NAVY), (290, TEAL), (250, NAVY), (180, CREAM), (150, DRED)]:
            d.pieslice([px - r, py - r, px + r, py + r], *({(1, 1): (0, 90), (-1, 1): (90, 180), (-1, -1): (180, 270), (1, -1): (270, 360)}[(sx, sy)]), fill=c)
    sym(corner)
    # 가운데 메달리온: 마름모 + 원 + 꽃잎
    for k, (rx, ry, c) in enumerate([(430, 620, NAVY), (395, 575, GOLD), (370, 540, NAVY), (330, 480, DRED)]):
        d.polygon([(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)], fill=c)
    for r, c in [(290, CREAM), (270, NAVY), (230, RED), (170, CREAM), (150, TEAL), (110, NAVY), (60, GOLD), (30, DRED)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)
    for k in range(16):
        a = k * math.pi / 8; px, py = cx + math.cos(a) * 200, cy + math.sin(a) * 200
        d.ellipse([px - 26, py - 26, px + 26, py + 26], fill=GOLD if k % 2 else CREAM); d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=DRED)
    for sy in (-1, 1):   # 위아래 펜던트
        py = cy + sy * 700
        d.polygon([(cx, py - 90), (cx + 90, py), (cx, py + 90), (cx - 90, py)], fill=NAVY); d.ellipse([cx - 40, py - 40, cx + 40, py + 40], fill=GOLD)
    # 테두리: 바깥 가드, 넓은 남색 띠(꽃 반복), 안쪽 가드
    def frame(m, w, c): d.rectangle([m, m, W - m, H - m], outline=c, width=w)
    frame(0, 40, DRED); frame(40, 12, CREAM); frame(52, 150, NAVY); frame(202, 12, CREAM); frame(214, 14, DRED)
    step = 70
    for t in range(0, max(W, H), step):
        for (x, y) in [(t, 127), (t, H - 127), (127, t), (W - 127, t)]:
            if 100 < x < W - 100 and 100 < y < H - 100:
                d.ellipse([x - 26, y - 26, x + 26, y + 26], fill=RED); d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=GOLD); d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=NAVY)
                d.polygon([(x + 36, y), (x + 50, y - 10), (x + 64, y), (x + 50, y + 10)], fill=CREAM) if x + 64 < W - 100 else None
    # 닳음과 털 결
    n = Image.effect_noise((W, H), 60).convert('L')
    im = Image.composite(im, Image.eval(im, lambda v: int(v * .72)), n.point(lambda v: 255 if v > 70 else 120))
    im = im.filter(ImageFilter.GaussianBlur(1.4))
    wear = Image.effect_noise((W // 8, H // 8), 90).convert('L').resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(20))
    im = Image.composite(Image.eval(im, lambda v: int(v * 1.12)), im, wear.point(lambda v: max(0, v - 150) * 3))
    im.save(T + 'rug.png')

if __name__ == '__main__':
    if 'drops' in sys.argv: droplets()
    else:
        main_screen(); screens(); rack_units(); outside(); droplets(); prints(); notes(); rug()
    print('ok')
